"""Early warning page (/warnsystem) and its JSON (/api/warnsystem)."""
from __future__ import annotations

import time
from datetime import datetime
from html import escape

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

from . import push, warn
from .db import PushSubscription

router = APIRouter()


def _summary(request: Request) -> dict:
    state = request.app.state
    with state.session_factory() as session:
        assessment = warn.assess(session, state.settings, state.tz, state.forecast)
    return warn.summary(assessment, state.tz)


@router.get("/api/warnsystem", tags=["warnsystem"])
def warnsystem_json(request: Request) -> dict:
    """How likely the track is wet from condensation: now, today and tomorrow, the day after
    tomorrow by part of the day (rounded to 10 %), plus hourly values (measured and forecast).
    Public, like the page."""
    return _summary(request)


@router.get("/warnsystem/", include_in_schema=False)
def warnsystem_slash() -> RedirectResponse:
    return RedirectResponse("../warnsystem", status_code=307)


@router.get("/warnsystem", response_class=HTMLResponse, include_in_schema=False)
def warnsystem_page(request: Request) -> HTMLResponse:
    s = _summary(request)
    tz = request.app.state.tz
    stand = escape(datetime.now(tz).strftime("%d.%m.%Y %H:%M"))
    push_on = getattr(request.app.state, "push_sender", None) is not None
    card, script = (PUSH_CARD, PUSH_SCRIPT) if push_on else ("", "")
    if not s["available"]:
        body = (f'<section class="card"><h2>Keine Einschätzung möglich</h2>'
                f'<p class="muted">{escape(s["reason"] or "")}</p></section>') + card
    else:
        body = _now_card(s) + '<div class="days">' + _day_card("Heute", s["today"], "bis 22 Uhr") \
            + _day_card("Morgen", s["tomorrow"], "8–22 Uhr", missing=_tomorrow_missing(s)) + "</div>" \
            + _day_after_card(s.get("day_after")) + card + _hours_card(s["hours"])
    return HTMLResponse(PAGE.format(body=body, explain=_explain(s), stand=stand, script=script))


# -- push notifications ----------------------------------------------------------------
class PushKeys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class PushSubscribe(BaseModel):
    endpoint: str = Field(max_length=1024)
    keys: PushKeys
    level: str = "possible"


class PushEndpoint(BaseModel):
    endpoint: str = Field(max_length=1024)


def _sender(request: Request) -> push.Sender:
    sender = getattr(request.app.state, "push_sender", None)
    if sender is None:
        raise HTTPException(404, "Benachrichtigungen sind abgeschaltet")
    return sender


def _page_url(request: Request) -> str:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = request.headers.get("x-forwarded-host", request.headers.get("host", ""))
    return f"{proto}://{host}{request.scope.get('root_path', '')}/warnsystem"


@router.get("/api/warnsystem/push", tags=["warnsystem"])
def push_info(request: Request) -> dict:
    """Public VAPID key for subscribing in the browser."""
    sender = getattr(request.app.state, "push_sender", None)
    return {"enabled": sender is not None, "public_key": sender.vapid.public_key if sender else None,
            "levels": {k: warn_label(k) for k in push.SUBSCRIBE_LEVELS}}


@router.post("/api/warnsystem/push/subscribe", tags=["warnsystem"])
def push_subscribe(body: PushSubscribe, request: Request) -> dict:
    """Subscribe (or change the level of) a browser push subscription."""
    sender = _sender(request)
    if body.level not in push.SUBSCRIBE_LEVELS:
        raise HTTPException(422, "Unbekannte Stufe")
    reason = push.valid_subscription(body.endpoint, body.keys.p256dh, body.keys.auth)
    if reason:
        raise HTTPException(422, reason)
    factory = request.app.state.session_factory
    sender.vapid.remember_subject(factory, _page_url(request))
    sub_id = push.subscription_id(body.endpoint)
    with factory() as session:
        sub = session.get(PushSubscription, sub_id)
        if sub is None:
            count = session.query(PushSubscription).count()
            if count >= push.MAX_SUBSCRIPTIONS:
                raise HTTPException(429, "Zu viele Abonnements")
            sub = PushSubscription(id=sub_id, endpoint=body.endpoint)
            session.add(sub)
        elif sub.min_level != body.level:
            sub.notified_day = sub.notified_level = None  # new level: announce the current status again
        sub.p256dh, sub.auth, sub.min_level, sub.failures = body.keys.p256dh, body.keys.auth, body.level, 0
        session.commit()
    return {"subscribed": True, "level": body.level}


@router.post("/api/warnsystem/push/unsubscribe", tags=["warnsystem"])
def push_unsubscribe(body: PushEndpoint, request: Request) -> dict:
    with request.app.state.session_factory() as session:
        sub = session.get(PushSubscription, push.subscription_id(body.endpoint))
        if sub is not None:
            session.delete(sub)
            session.commit()
    return {"subscribed": False}


@router.post("/api/warnsystem/push/status", tags=["warnsystem"])
def push_status(body: PushEndpoint, request: Request) -> dict:
    with request.app.state.session_factory() as session:
        sub = session.get(PushSubscription, push.subscription_id(body.endpoint))
        return {"subscribed": sub is not None, "level": sub.min_level if sub else None}


TEST_INTERVAL = 60  # s between two test messages of one subscription


@router.post("/api/warnsystem/push/test", tags=["warnsystem"])
def push_test(body: PushEndpoint, request: Request) -> dict:
    """Send a test notification to this subscription only."""
    sender = _sender(request)
    sub_id = push.subscription_id(body.endpoint)
    last = request.app.state.__dict__.setdefault("push_tests", {})
    if time.monotonic() - last.get(sub_id, -TEST_INTERVAL) < TEST_INTERVAL:
        raise HTTPException(429, "Bitte eine Minute warten")
    with request.app.state.session_factory() as session:
        sub = session.get(PushSubscription, sub_id)
        if sub is None:
            raise HTTPException(404, "Nicht abonniert")
        last[sub_id] = time.monotonic()
        ok = sender.deliver(session, sub, {"title": "Frühwarnung: Test", "tag": "warnsystem-test",
                                           "body": "Benachrichtigungen funktionieren. "
                                                   f"Meldung ab: {warn_label(sub.min_level)}."})
        session.commit()
    if not ok:
        raise HTTPException(502, "Der Push-Dienst hat die Meldung abgelehnt")
    return {"sent": True}


def warn_label(key: str) -> str:
    return next(label for _, k, label in warn.LEVELS if k == key)


SERVICE_WORKER = """// Service worker of the early warning: shows push notifications.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = {body: e.data.text()}; }
  e.waitUntil(self.registration.showNotification(d.title || 'Frühwarnung Bahn', {
    body: d.body || '', tag: d.tag || 'warnsystem', renotify: true,
    data: {url: new URL('warnsystem', self.registration.scope).href},
  }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = e.notification.data && e.notification.data.url;
  e.waitUntil(self.clients.matchAll({type: 'window', includeUncontrolled: true}).then(list => {
    for (const c of list) if (c.url.split('?')[0] === url && 'focus' in c) return c.focus();
    return self.clients.openWindow(url);
  }));
});
"""


@router.get("/warnsystem-sw.js", include_in_schema=False)
def service_worker() -> Response:
    return Response(SERVICE_WORKER, media_type="text/javascript",
                    headers={"Cache-Control": "no-cache"})


@router.get("/warnsystem.webmanifest", include_in_schema=False)
def manifest() -> Response:
    data = ('{"name":"Frühwarnung: Ist die Bahn nass?","short_name":"Bahn nass?",'
            '"start_url":"warnsystem","scope":"./","display":"standalone",'
            '"background_color":"#f6f7f9","theme_color":"#1d2330","lang":"de"}')
    return Response(data, media_type="application/manifest+json")


PUSH_CARD = """<section class="card push" id="push">
    <h2>Benachrichtigung</h2>
    <p class="push-lead">Meldung aufs Handy oder den Rechner, wenn die Bahn heute nass werden könnte.</p>
    <div class="push-row">
      <button type="button" class="primary" id="push-btn">Meldungen abonnieren</button>
      <label class="level">ab
        <select id="push-level">
          <option value="possible">möglicherweise nass (ab 20 %)</option>
          <option value="likely">wahrscheinlich nass (ab 50 %)</option>
          <option value="high">sehr wahrscheinlich nass (ab 80 %)</option>
        </select></label>
    </div>
    <p class="push-msg" id="push-msg" role="status" aria-live="polite"></p>
    <button type="button" class="link" id="push-test" hidden>Testmeldung senden</button>
    <p class="muted small">Die Meldung kommt, sobald die Einschätzung für heute (jetzt oder später am Tag)
      die gewählte Stufe erreicht oder weiter steigt: höchstens einmal je Stufe und Tag, nicht zwischen 22 und
      7 Uhr. Gilt für dieses Gerät und diesen Browser. Auf dem iPhone/iPad nur, wenn die Seite über
      „Teilen → Zum Home-Bildschirm“ hinzugefügt und von dort geöffnet wird.</p>
  </section>"""

PUSH_SCRIPT = r"""<script>
(() => {
  const btn = document.getElementById('push-btn'), sel = document.getElementById('push-level');
  const test = document.getElementById('push-test'), msg = document.getElementById('push-msg');
  if (!btn) return;
  const say = (text, bad) => { msg.textContent = text; msg.classList.toggle('bad', !!bad); };
  const ios = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const supported = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window && window.isSecureContext;
  const unsupportedText = ios
    ? 'Auf dem iPhone/iPad geht das nur als App vom Home-Bildschirm: in Safari unten auf „Teilen“ tippen, „Zum Home-Bildschirm“ wählen, die Seite dort öffnen und dann hier abonnieren.'
    : 'Dieser Browser kann keine Benachrichtigungen empfangen. Bitte Chrome, Edge, Firefox oder Safari verwenden (kein privates Fenster).';
  let active = false;
  sel.value = localStorage.getItem('warnsystem-level') || 'possible';
  const post = (path, data) => fetch('api/warnsystem/push/' + path, {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)}).then(async r => {
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.detail || ('Fehler ' + r.status));
      return j;
    });
  const b64 = s => { const p = (s + '='.repeat((4 - s.length % 4) % 4)).replace(/-/g, '+').replace(/_/g, '/');
    return Uint8Array.from(atob(p), c => c.charCodeAt(0)); };
  const current = async () => { const r = await navigator.serviceWorker.getRegistration();
    return r ? r.pushManager.getSubscription() : null; };
  const levelText = () => sel.options[sel.selectedIndex].text.replace(/ \(.*/, '');
  const show = on => {
    active = on; btn.textContent = on ? 'Meldungen abbestellen' : 'Meldungen abonnieren';
    btn.classList.toggle('primary', !on); test.hidden = !on;
    say(on ? '✓ Abonniert: Meldung ab „' + levelText() + '“.' : '');
  };

  async function subscribe() {
    const perm = await Notification.requestPermission();
    if (perm !== 'granted') throw new Error('Benachrichtigungen sind für diese Seite blockiert. Bitte in den Einstellungen des Browsers für shelly.konstanzer-rec.de erlauben.');
    const info = await fetch('api/warnsystem/push').then(r => r.json());
    if (!info.enabled) throw new Error('Benachrichtigungen sind auf dem Server abgeschaltet.');
    await navigator.serviceWorker.register('warnsystem-sw.js');
    const r = await navigator.serviceWorker.ready;
    let sub = await r.pushManager.getSubscription();
    if (!sub) sub = await r.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: b64(info.public_key)});
    await post('subscribe', Object.assign(sub.toJSON(), {level: sel.value}));
  }
  async function unsubscribe() {
    const sub = await current();
    if (sub) { await post('unsubscribe', {endpoint: sub.endpoint}).catch(() => {}); await sub.unsubscribe(); }
  }

  btn.addEventListener('click', async () => {
    if (!supported) { say(unsupportedText, true); return; }
    btn.disabled = true;
    try {
      if (active) { await unsubscribe(); show(false); say('Abbestellt. Es kommen keine Meldungen mehr.'); }
      else { say('Einen Moment …'); await subscribe(); show(true); }
    } catch (e) { say(e.message, true); }
    btn.disabled = false;
  });
  sel.addEventListener('change', async () => {
    localStorage.setItem('warnsystem-level', sel.value);
    if (!active) return;
    try { await subscribe(); show(true); } catch (e) { say(e.message, true); }
  });
  test.addEventListener('click', async () => {
    test.disabled = true;
    try { const sub = await current(); await post('test', {endpoint: sub.endpoint});
      say('Testmeldung gesendet. Sie sollte in wenigen Sekunden erscheinen.'); }
    catch (e) { say(e.message, true); }
    setTimeout(() => { test.disabled = false; }, 3000);
  });

  if (!supported) { if (ios) say(unsupportedText); return; }
  (async () => {
    try {
      const sub = await current();
      if (sub && Notification.permission === 'granted') {
        const st = await post('status', {endpoint: sub.endpoint});
        if (st.subscribed) sel.value = st.level;
        else await post('subscribe', Object.assign(sub.toJSON(), {level: sel.value}));
        show(true);
      }
    } catch (e) { say(e.message, true); }
  })();
})();
</script>"""


# -- pieces --------------------------------------------------------------------
def _pct(p: float) -> str:
    return f"{round(p * 100):d} %"


def _clock(iso: str) -> str:
    return iso[11:16] + " Uhr"


def _now_card(s: dict) -> str:
    n = s["now"]
    hall = n["hall"]
    edge = ""
    fp = n.get("forest_side_probability")
    if fp is not None and fp >= max(0.2, n["probability"] + 0.15):
        edge = (f'<p class="note">An der <b>Waldseite</b> wird die Bahn meist zuerst nass. Die Außenluft '
                f'deutet dort auf <b>{_pct(fp)}</b>.</p>')
    excess = hall["dewpoint_above_floor"]
    excess_text = (f"{_num(excess)} K <b>über</b> dem Boden – Kondenswasser möglich" if excess > 0
                   else f"{_num(-excess)} K unter dem Boden – kein Kondenswasser")
    return f"""<section class="card now lvl-{n['level']}">
    <h2>Jetzt</h2>
    <div class="big"><span class="pct">{_pct(n['probability'])}</span>
      <span class="badge">{escape(n['label'])}</span></div>
    {edge}
    <dl class="facts">
      <div><dt>Luft in der Halle</dt><dd>{_num(hall['temperature'])} °C · {_num(hall['humidity'], 0)} %</dd></div>
      <div><dt>Taupunkt</dt><dd>{_num(hall['dewpoint'])} °C</dd></div>
      <div><dt>Boden (geschätzt)</dt><dd>{_num(hall['floor_estimate'])} °C</dd></div>
      <div><dt>Taupunkt gegenüber Boden</dt><dd>{excess_text}</dd></div>
    </dl>
    <p class="muted small">Messwerte der Stunde ab {_clock(n['hour'])}</p>
  </section>"""


def _day_card(title: str, d: dict | None, hours: str, missing: str = "") -> str:
    if d is None:
        return (f'<section class="card day"><h2>{title} <span class="muted">{hours}</span></h2>'
                f'<p class="muted">{escape(missing or "Keine Werte mehr für heute.")}</p></section>')
    src = "gemessen" if d["measured"] else "Vorhersage"
    return f"""<section class="card day lvl-{d['level']}">
    <h2>{title} <span class="muted">{hours}</span></h2>
    <div class="big"><span class="pct">{_pct(d['probability'])}</span>
      <span class="badge">{escape(d['label'])}</span></div>
    <p class="muted small">höchster Wert gegen {_clock(d['peak'])} ({src})</p>
  </section>"""


WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
SHORT_LABELS = {"low": "trocken", "possible": "möglich", "likely": "wahrscheinlich", "high": "sehr wahrscheinlich"}


def _day_after_card(t: dict | None) -> str:
    if t is None:
        return ""
    d = datetime.fromisoformat(t["day"])
    day = f"{WEEKDAYS[d.weekday()]}, {d.day:02d}.{d.month:02d}."
    parts = "".join(
        f"""<div class="part lvl-{x['level']}"><div class="part-name">{x['name']}
        <span class="muted">{x['from']}–{x['to']} Uhr</span></div>
        <div class="part-pct">ca. {_pct(x['probability'])}</div>
        <span class="badge" title="{escape(x['label'])}">{SHORT_LABELS[x['level']]}</span></div>"""
        for x in t["parts"])
    return f"""<section class="card dayafter lvl-{t['level']}">
    <h2>Übermorgen <span class="muted">{day} · Vorhersage, unsicherer</span></h2>
    <div class="parts">{parts}</div>
    <p class="muted small">Zwei Tage im Voraus liegt die Wettervorhersage oft um 2 °C daneben – so viel
      entscheidet über nass oder trocken. Die Werte sind deshalb auf 10 % gerundet. Weiter voraus gibt
      es keine Einschätzung.</p>
  </section>"""


def _tomorrow_missing(s: dict) -> str:
    if not s["forecast"]:
        return "Wettervorhersage gerade nicht erreichbar."
    return "Keine Vorhersage für morgen."


def _hours_card(hours: list[dict]) -> str:
    if not hours:
        return ""
    bars = []
    for h in hours:
        key, label = warn.level(h["probability"])
        clock = h["hour"][11:13]
        day_start = clock == "00"
        tip = (f"{h['hour'][8:10]}.{h['hour'][5:7]}. {clock} Uhr: {_pct(h['probability'])} – {label}"
               f" ({'gemessen' if h['measured'] else 'Vorhersage'})")
        tick = f'<span class="tick">{clock}</span>' if int(clock) % 3 == 0 else ""
        bars.append(
            f'<div class="bar lvl-{key}{" fc" if not h["measured"] else ""}{" midnight" if day_start else ""}" '
            f'title="{escape(tip)}"><span class="fill" style="height:{max(4, round(h["probability"] * 100))}%">'
            f"</span>{tick}</div>")
    rows = "".join(
        f"<tr><td>{h['hour'][8:10]}.{h['hour'][5:7]}. {h['hour'][11:16]}</td>"
        f"<td class=num>{_pct(h['probability'])}</td><td>{escape(warn.level(h['probability'])[1])}</td>"
        f"<td class=num>{_num(h['temperature'])} °C</td><td class=num>{_num(h['humidity'], 0)} %</td>"
        f"<td>{'gemessen' if h['measured'] else 'Vorhersage'}</td></tr>"
        for h in hours)
    return f"""<section class="card">
    <h2>Verlauf <span class="muted">nächste Stunden</span></h2>
    <div class="bars" role="img" aria-label="Wahrscheinlichkeit für eine nasse Bahn je Stunde">{''.join(bars)}</div>
    <div class="legend"><span class="lvl-low">voraussichtlich trocken</span><span class="lvl-possible">möglich</span>
      <span class="lvl-likely">wahrscheinlich</span><span class="lvl-high">sehr wahrscheinlich</span>
      <span class="fc-note">heller = Vorhersage</span></div>
    <details><summary>Als Tabelle</summary><div class="table-wrap"><table>
      <tr><th>Stunde</th><th>Wahrsch.</th><th>Einschätzung</th><th>Luft</th><th>Feuchte</th><th>Quelle</th></tr>
      {rows}</table></div></details>
  </section>"""


def _explain(s: dict) -> str:
    fc = ""
    if s.get("forecast_correction"):
        c = s["forecast_correction"]
        fc = (f" Die Vorhersage wird an die Halle angepasst (letzte 24 Stunden: Temperatur "
              f"{_num(c['temperature'], sign=True)} K, Taupunkt {_num(c['dewpoint'], sign=True)} K).")
    return f"""<section class="card explain">
    <h2>So funktioniert die Einschätzung</h2>
    <p>Die Bahn „schwitzt“, wenn warme, feuchte Luft auf den noch kalten Beton trifft: Liegt die
    Betontemperatur unter dem <b>Taupunkt</b> der Luft, schlägt sich Wasser nieder. Die Betontemperatur
    wird aus der Lufttemperatur der letzten 48 Stunden geschätzt. Bei hoher Luftfeuchte (ab etwa 90 %)
    bleibt das Wasser liegen.</p>
    <p>Grundlage sind der Sensor in der Halle, die Wetterstation am Clubheim und für morgen eine
    Wettervorhersage für Konstanz.{fc}</p>
    <p class="muted small">Modellstand {escape(s['model'])}. Die Einschätzung ist eine Schätzung und
    kann danebenliegen – nasse Tage bitte melden, damit sie besser wird.</p>
  </section>"""


def _num(x: float, digits: int = 1, sign: bool = False) -> str:
    text = f"{x:+.{digits}f}" if sign else f"{x:.{digits}f}"
    return text.replace("-", "−").replace(".", ",")


PAGE = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="300">
<title>Frühwarnung: Bahn nass?</title>
<link rel="manifest" href="warnsystem.webmanifest">
<meta name="theme-color" content="#1d2330">
<style>
  :root {{
    --bg: #f6f7f9; --card: #fff; --text: #1d2330; --muted: #667085; --line: #e4e7ec; --link: #175cd3;
    --low: #12805c; --low-bg: #e6f4ee; --possible: #9a6700; --possible-bg: #fff4d6;
    --likely: #c4320a; --likely-bg: #fff0e6; --high: #b42318; --high-bg: #fdecea;
    --bar-low: #3fb27f; --bar-possible: #f2b705; --bar-likely: #f47230; --bar-high: #d92d20;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg: #12151b; --card: #1b1f27; --text: #e6e8ec; --muted: #98a2b3; --line: #2c323d; --link: #84adff;
      --low: #4ade80; --low-bg: #12301f; --possible: #fcd34d; --possible-bg: #3a2e0b;
      --likely: #fb923c; --likely-bg: #3b1d0c; --high: #f97066; --high-bg: #3a1513;
      --bar-low: #2f9e6b; --bar-possible: #d29f05; --bar-likely: #e76624; --bar-high: #e5484d;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--text);
         font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
  main {{ max-width: 760px; margin: 0 auto; padding: 28px 16px; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  h2 {{ font-size: 14px; margin: 0 0 10px; color: var(--muted); font-weight: 600;
        text-transform: uppercase; letter-spacing: .04em; }}
  h2 .muted {{ text-transform: none; letter-spacing: 0; font-weight: 400; }}
  .sub {{ color: var(--muted); margin: 0 0 20px; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px;
           padding: 16px 20px; margin-bottom: 14px; }}
  .now {{ border-left: 6px solid var(--lvl); }}
  .dayafter {{ border-top: 4px solid var(--lvl); }}
  .parts {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }}
  .part {{ border-left: 4px solid var(--lvl); padding: 2px 0 2px 10px; }}
  .part-name {{ font-weight: 600; font-size: 14px; }}
  .part-name .muted {{ font-weight: 400; font-size: 13px; display: block; }}
  .part-pct {{ font-size: 24px; font-weight: 700; font-variant-numeric: tabular-nums; margin: 2px 0 4px; }}
  .part .badge {{ font-size: 12px; padding: 2px 8px; white-space: nowrap; }}
  @media (max-width: 560px) {{ .parts {{ grid-template-columns: 1fr; }}
    .part {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
    .part-pct {{ margin: 0; font-size: 20px; }} }}
  .days {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
  .days .card {{ margin-bottom: 14px; border-top: 4px solid var(--lvl, var(--line)); }}
  @media (max-width: 560px) {{ .days {{ grid-template-columns: 1fr; gap: 0; }} }}
  .lvl-low {{ --lvl: var(--low); --lvl-bg: var(--low-bg); --bar: var(--bar-low); }}
  .lvl-possible {{ --lvl: var(--possible); --lvl-bg: var(--possible-bg); --bar: var(--bar-possible); }}
  .lvl-likely {{ --lvl: var(--likely); --lvl-bg: var(--likely-bg); --bar: var(--bar-likely); }}
  .lvl-high {{ --lvl: var(--high); --lvl-bg: var(--high-bg); --bar: var(--bar-high); }}
  .big {{ display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }}
  .pct {{ font-size: 44px; font-weight: 700; line-height: 1.1; font-variant-numeric: tabular-nums; }}
  .day .pct {{ font-size: 32px; }}
  .badge {{ display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 999px;
            font-weight: 600; font-size: 14px; color: var(--lvl); background: var(--lvl-bg); }}
  .badge::before {{ content: ""; width: 8px; height: 8px; border-radius: 50%; background: currentColor; }}
  .facts {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 8px 16px;
            margin: 14px 0 6px; }}
  .facts div {{ min-width: 0; }}
  dt {{ color: var(--muted); font-size: 13px; }}
  dd {{ margin: 0; font-variant-numeric: tabular-nums; }}
  .note {{ margin: 12px 0 0; padding: 8px 12px; border-radius: 8px; background: var(--bg); }}
  .muted {{ color: var(--muted); }}
  .small {{ font-size: 13px; margin: 6px 0 0; }}
  .bars {{ display: flex; align-items: flex-end; gap: 2px; height: 120px; padding-bottom: 18px;
           position: relative; }}
  .bar {{ flex: 1; height: 100%; display: flex; align-items: flex-end; position: relative; min-width: 4px; }}
  .bar .fill {{ width: 100%; background: var(--bar); border-radius: 4px 4px 0 0; }}
  .bar.fc .fill {{ opacity: .5; }}
  .bar.midnight::before {{ content: ""; position: absolute; left: -1px; top: 0; bottom: 0;
                           border-left: 1px dashed var(--line); }}
  .tick {{ position: absolute; bottom: -18px; left: 50%; transform: translateX(-50%); font-size: 11px;
           color: var(--muted); }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: 13px; color: var(--muted); margin-top: 8px; }}
  .legend span[class^="lvl-"]::before {{ content: ""; display: inline-block; width: 10px; height: 10px;
           border-radius: 3px; background: var(--bar); margin-right: 5px; vertical-align: -1px; }}
  details {{ margin-top: 10px; }}
  summary {{ cursor: pointer; color: var(--link); }}
  .table-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 14px; }}
  th, td {{ text-align: left; padding: 5px 10px 5px 0; border-bottom: 1px solid var(--line); white-space: nowrap; }}
  th {{ color: var(--muted); font-weight: 600; font-size: 13px; }}
  td.num {{ font-variant-numeric: tabular-nums; }}
  .explain p {{ margin: 0 0 8px; }}
  a {{ color: var(--link); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  footer {{ color: var(--muted); font-size: 13px; margin-top: 20px; }}
  .push-lead {{ margin: 0 0 12px; }}
  .push-row {{ display: flex; align-items: center; gap: 10px 16px; flex-wrap: wrap; }}
  .push .level {{ display: flex; align-items: center; gap: 8px; color: var(--muted); font-size: 14px; }}
  .push select {{ font: inherit; font-size: 14px; color: var(--text); background: var(--card);
           border: 1px solid var(--line); border-radius: 6px; padding: 6px 8px; }}
  .push button {{ font: inherit; font-weight: 600; font-size: 15px; cursor: pointer; border-radius: 8px;
           padding: 10px 18px; border: 1px solid var(--line); background: var(--card); color: var(--text); }}
  .push button.primary {{ background: var(--link); border-color: var(--link); color: #fff; }}
  .push button:disabled {{ opacity: .6; cursor: wait; }}
  .push button.link {{ border: 0; padding: 0; background: none; color: var(--link); font-weight: 400;
           font-size: 14px; margin-top: 8px; }}
  .push-msg {{ margin: 12px 0 0; font-size: 14px; }}
  .push-msg:empty {{ display: none; }}
  .push-msg.bad {{ color: var(--likely); }}
</style>
</head>
<body>
<main>
  <h1>Frühwarnung: Ist die Bahn nass?</h1>
  <p class="sub">Rollsportanlage · Kondenswasser auf der Betonfläche</p>
  {body}
  {explain}
  <footer>Stand {stand} · aktualisiert sich alle 5 Minuten · Wettervorhersage:
    <a href="https://open-meteo.com/">Open-Meteo.com</a> (CC BY 4.0) · <a href="./">Shelly Tracker</a></footer>
</main>
{script}
</body>
</html>
"""
