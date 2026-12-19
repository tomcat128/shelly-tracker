"""Early warning page (/warnsystem) and its JSON (/api/warnsystem)."""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from html import escape

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

from . import push, warn
from .db import PushSubscription

router = APIRouter()


def _model_key(request: Request) -> str:
    """Weather model from ?modell= (key of warn.MODEL_CHOICES); unknown or missing: the default."""
    key = (request.query_params.get("modell") or warn.DEFAULT_MODEL).strip().lower()
    return key if key in warn.MODEL_CHOICES else warn.DEFAULT_MODEL


def _summary(request: Request) -> dict:
    state = request.app.state
    key = _model_key(request)
    forecast = state.forecast.for_model(key) if hasattr(state.forecast, "for_model") else state.forecast
    with state.session_factory() as session:
        assessment = warn.assess(session, state.settings, state.tz, forecast)
    s = warn.summary(assessment, state.tz, with_tendency=state.settings.warn_tendency)
    s["weather_model"] = {"key": key, "name": warn.MODEL_CHOICES[key], "default": key == warn.DEFAULT_MODEL,
                          "choices": warn.MODEL_CHOICES}
    return s


@router.get("/api/warnsystem", tags=["warnsystem"])
def warnsystem_json(request: Request) -> dict:
    """How likely the track is wet from condensation: now, today and tomorrow, the day after
    tomorrow by part of the day (rounded to 10 %), a rough tendency for the three days after that
    (class only, `tendency`, null when switched off), plus hourly values (measured and forecast).
    `?modell=` chooses the weather model for the forecast (icon (default), ecmwf, gfs, meteofrance,
    meteoswiss); push notifications and the forecast log always use the default. Public, like the page."""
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
        days = _days(s, tz)
        body = (_now_strip(s) + _model_picker(s) + '<div class="outlook">' + _today_card(s, days[0]) + _tomorrow_card(s, days[1])
                + _day_after_card(s, days[2]) + "</div>" + _tendency_card(s)
                + _today_dialog(s, days[0], datetime.now(tz).strftime("%Y-%m-%dT%H")) + _tomorrow_dialog(s, days[1]) + _day_after_dialog(s, days[2])
                + card + _hours_card([h for h in s["hours"] if h["hour"] >= s["now"]["hour"]][:36]))
    return HTMLResponse(render_page(
        title="Frühwarnung: Bahn nass?", heading="Frühwarnung: Ist die Bahn nass?",
        sub='Rollsportanlage · Kondenswasser auf der Betonfläche · <a href="warnsystem/archiv">Archiv vergangener Tage ›</a>',
        body=body, explain=_explain(s), script=script, root="./",
        footer=f"Stand {stand} · aktualisiert sich alle 5 Minuten · Wettervorhersage: "
               '<a href="https://open-meteo.com/">Open-Meteo.com</a> (CC BY 4.0)'))


def render_page(*, title: str, heading: str, sub: str, body: str, footer: str, root: str,
                explain: str = "", script: str = "", reload: bool = True) -> str:
    """Page frame shared by /warnsystem and /warnsystem/archiv."""
    dialog_script = DIALOG_SCRIPT if reload else DIALOG_SCRIPT.replace("setTimeout(reload, 300000);", "")
    refresh = '<noscript><meta http-equiv="refresh" content="300"></noscript>' if reload else ""
    return PAGE.format(title=title, heading=heading, sub=sub, body=body, explain=explain, footer=footer,
                       root=root, script=script, dialog_script=dialog_script, refresh=refresh)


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


def _wet_span(d: dict) -> str:
    """'wahrscheinlich nass ab ca. 18 Uhr (bis 22 Uhr)' for a day block with a wet span, else ''."""
    if not d.get("wet_from"):
        return ""
    start, end = int(d["wet_from"][11:13]), int(d["wet_until"][11:13]) + 1
    return (f'<p class="small"><b>wahrscheinlich nass ab ca. {start} Uhr</b> (bis {end} Uhr)</p>'
            '<p class="small muted">sichtbar meist etwas später, zuerst an der Südseite (Waldseite)</p>')


WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
SHORT_LABELS = {"low": "trocken", "possible": "möglich", "likely": "wahrscheinlich", "high": "sehr wahrscheinlich"}


def _days(s: dict, tz) -> list[dict]:
    """Local dates (today, tomorrow, day after) with their hourly values."""
    out = []
    first = datetime.fromisoformat(s["now"]["hour"]).date()
    for k in range(3):
        day = first + timedelta(days=k)
        out.append({"date": day, "label": f"{WEEKDAYS[day.weekday()]}, {day.day:02d}.{day.month:02d}.",
                    "hours": [h for h in s["hours"] if datetime.fromisoformat(h["hour"]).date() == day]})
    return out


def _open_attrs(dialog: str, title: str) -> str:
    return (f'role="button" tabindex="0" data-dialog="{dialog}" '
            f'aria-haspopup="dialog" aria-label="{escape(title)}: Datenbasis anzeigen"')


def _model_picker(s: dict) -> str:
    """Drop-down for the weather model of the forecast (reloads the page with ?modell=)."""
    m = s["weather_model"]
    options = "".join(f'<option value="{k}"{" selected" if k == m["key"] else ""}>{escape(name)}'
                      f'{" (Standard)" if k == warn.DEFAULT_MODEL else ""}</option>'
                      for k, name in m["choices"].items())
    note = ("" if m["default"] else
            f'<p class="small muted">Vorhersage mit {escape(m["name"])}. Benachrichtigungen und das '
            f'Vorhersage-Protokoll rechnen weiter mit {warn.MODEL_CHOICES[warn.DEFAULT_MODEL]}.</p>')
    return f"""<form class="model-pick" method="get" action="">
    <label for="modell">Wettermodell für die Vorhersage</label>
    <select id="modell" name="modell" onchange="this.form.submit()">{options}</select>
    <noscript><button type="submit">Anzeigen</button></noscript>
    {note}
  </form>"""


def _now_strip(s: dict) -> str:
    """Current state as a flat strip above the outlook: the value and the measurements behind it."""
    n, hall = s["now"], s["now"]["hall"]
    excess = hall["dewpoint_above_floor"]
    dew = dew_class(excess).strip()
    facts = [("Halle", f"{_num(hall['temperature'])} °C · {_num(hall['humidity'], 0)} %"),
             ("Taupunkt", f'<span class="{dew}">{_num(hall["dewpoint"])} °C</span>'),
             ("Boden geschätzt*", f"{_num(hall['floor_estimate'])} °C"),
             ("Taupunkt − Boden", f'<span class="{dew}">{_num(excess, sign=True)} K</span>')]
    if n.get("forest_side_probability") is not None:
        facts.append(("Waldseite (Außenluft)", _pct(n["forest_side_probability"])))
    items = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts)
    return f"""<section class="card now-strip lvl-{n['level']}" aria-label="Jetzt">
    <div class="now-head"><h2>Jetzt <span class="muted">{_clock(n['hour'])}</span></h2>
      <span class="now-pct">{_pct(n['probability'])}</span><span class="badge">{escape(n['label'])}</span></div>
    <dl class="now-facts">{items}</dl>
    <p class="now-src">Messwerte des Hallensensors (Stundenmittel ab {_clock(n['hour'])}){
      ", Waldseite von der Wetterstation" if n.get("forest_side_probability") is not None else ""}.
      * Boden = Mittel der Hallenluft der letzten 48 Stunden.</p>
  </section>"""


def _today_card(s: dict, day: dict) -> str:
    n, t = s["now"], s.get("today") or {}
    top = t or {"probability": n["probability"], "level": n["level"], "label": n["label"],
                "peak": n["hour"], "measured": True, "complete": False}
    source = "gemessen" if top["measured"] else "Vorhersage"
    note = ("bis jetzt gemessen, danach Vorhersage" if top.get("complete")
            else "ohne Vorhersage: nur die bisherigen Messwerte")
    return f"""<section class="card day lvl-{top['level']}" {_open_attrs('dlg-today', 'Heute')}>
    <h2>Heute <span class="muted">{day['label']} · {DAY_SPAN}</span></h2>
    <div class="pct">{_pct(top['probability'])}</div>
    <span class="badge">{escape(top['label'])}</span>
    {_wet_span(top)}<p class="small">höchster Wert gegen {_clock(top['peak'])} ({source})</p>
    <p class="small muted">{note}</p>
    <span class="more">Datenbasis ›</span>
  </section>"""


def _tomorrow_card(s: dict, day: dict) -> str:
    d = s.get("tomorrow")
    if d is None:
        return (f'<section class="card day"><h2>Morgen <span class="muted">{day["label"]}</span></h2>'
                f'<p class="muted">{escape(_tomorrow_missing(s))}</p></section>')
    return f"""<section class="card day lvl-{d['level']}" {_open_attrs('dlg-tomorrow', 'Morgen')}>
    <h2>Morgen <span class="muted">{day['label']} · {DAY_SPAN}</span></h2>
    <div class="pct">{_pct(d['probability'])}</div>
    <span class="badge">{escape(d['label'])}</span>
    {_wet_span(d)}<p class="small">höchster Wert gegen {_clock(d['peak'])} (Vorhersage)</p>
    <span class="more">Datenbasis ›</span>
  </section>"""


def _day_after_card(s: dict, day: dict) -> str:
    t = s.get("day_after")
    if t is None:
        return (f'<section class="card day"><h2>Übermorgen <span class="muted">{day["label"]}</span></h2>'
                f'<p class="muted">{escape(_tomorrow_missing(s).replace("morgen", "übermorgen"))}</p></section>')
    parts = "".join(
        f"""<li class="lvl-{x['level']}" title="{escape(x['label'])}"><span class="dot"></span>
        <span class="when">{x['from']}–{x['to']} Uhr</span><b>{_pct(x['probability'])}</b>
        <span class="muted">{SHORT_LABELS[x['level']]}</span></li>"""
        for x in t["parts"])
    return f"""<section class="card day lvl-{t['level']}" {_open_attrs('dlg-dayafter', 'Übermorgen')}>
    <h2>Übermorgen <span class="muted">{day['label']} · {DAY_SPAN}</span></h2>
    <ul class="parts">{parts}</ul>
    <p class="small muted">unsicherer, auf 10 % gerundet</p>
    <span class="more">Datenbasis ›</span>
  </section>"""


def _tendency_card(s: dict) -> str:
    """Rough tendency for the three days after the day after tomorrow, two cards side by side:
    left the days as a table, right the hourly course (24 hours a day) with the 50 % line."""
    items = s.get("tendency")
    if not items:
        return ""
    rows = []
    for t in items:
        day = datetime.fromisoformat(t["day"]).date()
        rows.append(f"""<tr><td>{WEEKDAYS[day.weekday()]}, {day.day:02d}.{day.month:02d}.</td>
        <td class="lvl-{t['level']}"><span class="dot"></span><b>{escape(t['label'])}</b></td>
        <td>{escape(t['part'].lower() + 's') if t['part'] else '–'}</td></tr>""")
    table = f"""<section class="card tendency" aria-label="Tendenz">
    <h2>Tendenz <span class="muted">die drei Tage danach · nur grobe Richtung</span></h2>
    <div class="table-wrap"><table><tr><th>Tag</th><th>Tendenz</th><th>am ehesten</th></tr>{''.join(rows)}</table></div>
    <p class="small muted">Keine Vorhersage im engeren Sinn: Drei bis fünf Tage im Voraus liegt die
      Wettervorhersage oft um 2–3 °C daneben, mehr als der Abstand, der über nass oder trocken entscheidet.
      Die Tendenz zeigt nur, ob sich die gefährliche Wetterlage deutlich abzeichnet (milde, feuchte Luft nach
      kalten Tagen). Ab übermorgen gibt es die genauere Einschätzung oben.</p>
  </section>"""
    return '<div class="tendency-row">' + table + _tendency_chart(s.get("tendency_hours") or [], items) + "</div>"


def _tendency_chart(hours: list[dict], items: list[dict]) -> str:
    if not hours:
        return ""
    labels = {t["day"]: t["label"] for t in items}
    likely_from = warn.TENDENCY_LEVELS[0][0]
    bars, last_day = [], None
    for h in hours:
        day, clock = datetime.fromisoformat(h["hour"]).date(), int(h["hour"][11:13])
        key = warn.TENDENCY_LEVELS[0][1] if h["probability"] >= likely_from else warn.TENDENCY_LEVELS[-1][1]
        new_day = last_day is not None and day != last_day  # dashed line between two days
        last_day = day
        tick = (f'<span class="tick">{WEEKDAYS[day.weekday()]} {day.day:02d}.{day.month:02d}.</span>'
                if clock == 12 else "")
        tip = f"{WEEKDAYS[day.weekday()]}, {day.day:02d}.{day.month:02d}. {clock} Uhr: {labels.get(day.isoformat(), '')}"
        bars.append(f'<div class="bar lvl-{key} fc{" newday" if new_day else ""}" title="{escape(tip)}">'
                    f'<span class="fill" style="height:{max(3, round(h["probability"] * 100))}%"></span>{tick}</div>')
    return f"""<section class="card tendency" aria-label="Tendenz im Verlauf">
    <h2>Tendenz im Verlauf <span class="muted">je Stunde, 0–24 Uhr</span></h2>
    <div class="bars tbars" role="img" aria-label="Verlauf der Tendenz je Stunde für die drei Tage">{''.join(bars)}
      <span class="gridline g100" aria-hidden="true"><i>100 %</i></span>
      <span class="gridline g50" aria-hidden="true"><i>{round(likely_from * 100)} %</i></span></div>
    <div class="legend"><span class="lvl-low">eher trocken möglich</span>
      <span class="lvl-likely">eher nass möglich</span>
      <span class="fc-note">dicke Linie = Grenze {round(likely_from * 100)} %</span>
      <span class="fc-note">senkrechte Linie = Tageswechsel</span></div>
    <p class="small muted">Je höher der Balken, desto knapper liegt der Taupunkt am Boden. Die Werte sind
      grob: Die Unsicherheit der Vorhersage ist eingerechnet.</p>
  </section>"""


def _table(hours: list[dict], source: bool = False, groups=None, current: str | None = None) -> str:
    """Hourly data basis. groups: [(from, to, title)] inserts a header row per block.
    current: local hour as "YYYY-MM-DDTHH"; that row is highlighted."""
    if not hours:
        return '<p class="muted">Keine Stundenwerte.</p>'
    head = ("<tr><th>Uhr</th><th>Luft</th><th>Feuchte</th><th>Taupunkt</th><th>Boden*</th>"
            "<th>Taupunkt − Boden</th><th>Wahrsch.</th>" + ("<th>Quelle</th>" if source else "") + "</tr>")
    rows = []
    for h in hours:
        hour = int(h["hour"][11:13])
        for g_from, _g_to, title in groups or []:
            if hour == g_from:
                rows.append(f'<tr class="group"><td colspan="{8 if source else 7}">{title}</td></tr>')
        key = warn.level(h["probability"])[0]
        excess = h["dewpoint_above_floor"]
        dew = dew_class(excess)
        is_now = bool(current) and h["hour"][:13] == current
        cls = " ".join(c for c, on in (("now", is_now), ("night", hour not in warn.DAY_HOURS)) if on)
        rows.append(
            (f'<tr class="{cls}"' if cls else "<tr") + (' aria-current="time"' if is_now else "")
            + f'><td>{h["hour"][11:16]}' + (' <span class="now-tag">jetzt</span>' if is_now else "") + "</td>"
            + f"<td class=num>{_num(h['temperature'])} °C</td>"
            f"<td class=num>{_num(h['humidity'], 0)} %</td><td class=\"num{dew}\">{_num(h['dewpoint'])} °C</td>"
            f"<td class=num>{_num(h['floor_estimate'])} °C</td>"
            f"<td class=\"num{dew}\">{_num(excess, sign=True)} K</td>"
            f"<td class=\"num lvl-{key}\"><span class=dot></span>{_pct(h['probability'])}</td>"
            + (f"<td>{_source(h)}</td>" if source else "") + "</tr>")
    return f'<div class="table-wrap"><table>{head}{"".join(rows)}</table></div>'


DAY_SPAN = f"{warn.DAY_HOURS[0]}–{warn.DAY_HOURS[-1] + 1} Uhr"
CRITICAL_EXCESS = warn.EXCESS_MID  # K: from here on condensation is likely (with high humidity)


def dew_class(excess: float | None) -> str:
    """CSS class for a dew point cell: red when critical, orange when above the floor."""
    if excess is None:
        return ""
    if excess >= CRITICAL_EXCESS:
        return " dew-crit"
    return " dew-warn" if excess > 0 else ""


DEW_LEGEND = ('<p class="small dew-legend"><span class="dew-crit">rot</span> Taupunkt mindestens '
              f'{str(CRITICAL_EXCESS).replace(".", ",")} K über dem Boden: kritisch, Kondenswasser wahrscheinlich · '
              '<span class="dew-warn">gelb</span> Taupunkt über dem Boden: Kondenswasser möglich</p>')

FOOTNOTE = (DEW_LEGEND + '<p class="muted small">* Boden = Mittel der Hallenluft der 48 Stunden davor (geschätzt, '
            'nicht gemessen). Kondenswasser bildet sich, wenn der Taupunkt über dem Boden liegt; bei hoher '
            'Luftfeuchte (ab etwa 90 %) bleibt es liegen.</p>'
            f'<p class="muted small">Grau: Stunden außerhalb von {DAY_SPAN}, sie zählen nicht für den Tag.</p>')


def _dialog(dialog_id: str, title: str, content: str) -> str:
    return f"""<dialog id="{dialog_id}" aria-labelledby="{dialog_id}-title">
    <div class="dlg-head"><h3 id="{dialog_id}-title">{title}</h3>
      <form method="dialog"><button class="close" aria-label="Schließen">×</button></form></div>
    <div class="dlg-body">{content}</div>
  </dialog>"""


def _forecast_note(s: dict) -> str:
    c = s.get("forecast_correction") or {}
    corr = ""
    if c.get("hours_compared"):
        corr = (f" Sie ist an die Halle angepasst: In den letzten 24 Stunden lag die Halle um "
                f"{_num(c['temperature'], sign=True)} K (Luft) bzw. {_num(c['dewpoint'], sign=True)} K "
                f"(Taupunkt) neben der Vorhersage ({c['hours_compared']} Stunden verglichen).")
    return (f'<p>Grundlage ist die stündliche Wettervorhersage für Konstanz von Open-Meteo.{corr} '
            f'Für die Bodenschätzung werden gemessene und vorhergesagte Hallenwerte verbunden.</p>')


def _today_dialog(s: dict, day: dict, current: str) -> str:
    content = ('<p>Bis zur aktuellen Stunde Messwerte des Hallensensors, danach die Vorhersage.</p>'
               + (_forecast_note(s) if s["forecast"] else "")
               + _table(day["hours"], source=True, current=current) + FOOTNOTE)
    return _dialog("dlg-today", f"Datenbasis: heute <span class=\"muted\">{day['label']}</span>", content)


def _tomorrow_dialog(s: dict, day: dict) -> str:
    if s.get("tomorrow") is None:
        return ""
    content = _forecast_note(s) + _table(day["hours"]) + FOOTNOTE
    return _dialog("dlg-tomorrow", f"Datenbasis: morgen <span class=\"muted\">{day['label']}</span>", content)


def _day_after_dialog(s: dict, day: dict) -> str:
    t = s.get("day_after")
    if t is None:
        return ""
    groups = [(x["from"], x["to"], f"{x['name']} {x['from']}–{x['to']} Uhr · ca. {_pct(x['probability'])} "
               f"({escape(x['label'])})") for x in t["parts"]]
    last = t["parts"][-1]["to"]
    hours = [h for h in day["hours"] if t["parts"][0]["from"] <= int(h["hour"][11:13]) < last]
    content = (_forecast_note(s)
               + "<p>Je Block zählt der höchste Stundenwert, auf 10 % gerundet. Zwei Tage im Voraus liegt "
                 "die Vorhersage oft um 2 °C daneben – so viel entscheidet über nass oder trocken. Weiter "
                 + ("voraus gibt es nur eine grobe Tendenz.</p>" if s.get("tendency")
                    else "voraus gibt es keine Einschätzung.</p>")
               + _table(hours, groups=groups) + FOOTNOTE)
    return _dialog("dlg-dayafter", f"Datenbasis: übermorgen <span class=\"muted\">{day['label']}</span>", content)


def _tomorrow_missing(s: dict) -> str:
    if not s["forecast"]:
        return "Wettervorhersage gerade nicht erreichbar."
    return "Keine Vorhersage für morgen."


def _source(h: dict) -> str:
    if h.get("filled"):
        return "ergänzt"
    return "gemessen" if h["measured"] else "Vorhersage"


def _hours_card(hours: list[dict], title: str = "Verlauf", note: str = "nächste Stunden") -> str:
    if not hours:
        return ""
    bars = []
    for h in hours:
        key, label = warn.level(h["probability"])
        clock = h["hour"][11:13]
        day_start = clock == "00"
        tip = (f"{h['hour'][8:10]}.{h['hour'][5:7]}. {clock} Uhr: {_pct(h['probability'])} – {label}"
               f" ({_source(h)})")
        tick = f'<span class="tick">{clock}</span>' if int(clock) % 3 == 0 else ""
        bars.append(
            f'<div class="bar lvl-{key}{" fc" if not h["measured"] else ""}{" midnight" if day_start else ""}" '
            f'title="{escape(tip)}"><span class="fill" style="height:{max(4, round(h["probability"] * 100))}%">'
            f"</span>{tick}</div>")
    rows = "".join(
        f"<tr><td>{h['hour'][8:10]}.{h['hour'][5:7]}. {h['hour'][11:16]}</td>"
        f"<td class=num>{_pct(h['probability'])}</td><td>{escape(warn.level(h['probability'])[1])}</td>"
        f"<td class=num>{_num(h['temperature'])} °C</td><td class=num>{_num(h['humidity'], 0)} %</td>"
        f"<td>{_source(h)}</td></tr>"
        for h in hours)
    return f"""<section class="card">
    <h2>{title} <span class="muted">{note}</span></h2>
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
    tendency = (" Für die drei Tage nach übermorgen zeigt die Seite nur eine <b>Tendenz</b> ohne Prozentwert:"
                f" dasselbe Modell, aber mit einer um etwa {_num(warn.TENDENCY_SIGMA)} K unsicheren Vorhersage"
                " gerechnet." if s.get("tendency") else "")
    return f"""<section class="card explain">
    <h2>So funktioniert die Einschätzung</h2>
    <p>Die Bahn „schwitzt“, wenn warme, feuchte Luft auf den noch kalten Beton trifft: Liegt die
    Betontemperatur unter dem <b>Taupunkt</b> der Luft, schlägt sich Wasser nieder. Die Betontemperatur
    wird aus der Lufttemperatur der letzten 48 Stunden geschätzt. Bei hoher Luftfeuchte (ab etwa 90 %)
    bleibt das Wasser liegen.</p>
    <p>Grundlage sind der Sensor in der Halle, die Wetterstation am Clubheim und für morgen eine
    Wettervorhersage für Konstanz.{fc} Für heute, morgen und übermorgen zählen nur die
    Stunden von {DAY_SPAN}, wenn die Bahn genutzt wird; die Nacht zählt nicht. Für heute sind die Stunden
    bis jetzt gemessen, die übrigen vorhergesagt; fehlen bis zu 6 Stunden Messwerte, werden sie
    dazwischen ergänzt.{tendency} Über der Vorhersage lässt sich das
    Wettermodell wählen: ICON (Standard), ECMWF, GFS, Météo-France oder MeteoSwiss. Zwei Tage im
    Voraus liegen die Modelle oft weit auseinander; im Rückblick seit September traf ECMWF am besten.</p>
    <p class="muted small">Modellstand {escape(s['model'])}. Die Einschätzung ist eine Schätzung und
    kann danebenliegen – nasse Tage bitte melden, damit sie besser wird.</p>
  </section>"""


def _num(x: float, digits: int = 1, sign: bool = False) -> str:
    text = f"{x:+.{digits}f}" if sign else f"{x:.{digits}f}"
    return text.replace("-", "−").replace(".", ",")


DIALOG_SCRIPT = """<script>
(() => {
  document.querySelectorAll('[data-dialog]').forEach(card => {
    const dlg = document.getElementById(card.dataset.dialog);
    if (!dlg) return;
    const open = () => dlg.showModal();
    card.addEventListener('click', open);
    card.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
    dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
  });
  // reload every 5 minutes, but not while a dialog is open
  const reload = () => document.querySelector('dialog[open]') ? setTimeout(reload, 30000) : location.reload();
  setTimeout(reload, 300000);
})();
</script>"""


PAGE = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{refresh}
<title>{title}</title>
<link rel="manifest" href="{root}warnsystem.webmanifest">
<meta name="theme-color" content="#1d2330">
<style>
  :root {{
    --bg: #f6f7f9; --card: #fff; --text: #1d2330; --muted: #667085; --line: #e4e7ec; --link: #175cd3;
    --now-bg: #eaf1fd;
    --low: #12805c; --low-bg: #e6f4ee; --possible: #9a6700; --possible-bg: #fff4d6;
    --likely: #c4320a; --likely-bg: #fff0e6; --high: #b42318; --high-bg: #fdecea;
    --bar-low: #3fb27f; --bar-possible: #f2b705; --bar-likely: #f47230; --bar-high: #d92d20;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg: #12151b; --card: #1b1f27; --text: #e6e8ec; --muted: #98a2b3; --line: #2c323d; --link: #84adff;
      --now-bg: #1c2a44;
      --low: #4ade80; --low-bg: #12301f; --possible: #fcd34d; --possible-bg: #3a2e0b;
      --likely: #fb923c; --likely-bg: #3b1d0c; --high: #f97066; --high-bg: #3a1513;
      --bar-low: #2f9e6b; --bar-possible: #d29f05; --bar-likely: #e76624; --bar-high: #e5484d;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--text);
         font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
  main {{ max-width: 960px; margin: 0 auto; padding: 28px 16px; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  h2 {{ font-size: 14px; margin: 0 0 10px; color: var(--muted); font-weight: 600;
        text-transform: uppercase; letter-spacing: .04em; }}
  h2 .muted {{ text-transform: none; letter-spacing: 0; font-weight: 400; }}
  .sub {{ color: var(--muted); margin: 0 0 20px; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px;
           padding: 16px 20px; margin-bottom: 14px; }}
  .outlook {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-bottom: 14px; }}
  .outlook .card {{ margin: 0; border-top: 4px solid var(--lvl, var(--line)); display: flex; flex-direction: column;
                    align-items: flex-start; }}
  .outlook .card[data-dialog] {{ cursor: pointer; transition: box-shadow .15s, transform .15s; }}
  .outlook .card[data-dialog]:hover {{ box-shadow: 0 4px 14px rgba(16, 24, 40, .12); transform: translateY(-1px); }}
  .outlook .card[data-dialog]:focus-visible {{ outline: 2px solid var(--link); outline-offset: 2px; }}
  .outlook .pct {{ font-size: 38px; margin-bottom: 6px; }}
  .outlook .small {{ margin: 8px 0 0; }}
  .outlook .note {{ font-size: 13px; padding: 6px 10px; margin-top: 8px; }}
  .more {{ margin-top: auto; padding-top: 12px; color: var(--link); font-size: 14px; }}
  .parts {{ list-style: none; margin: 0; padding: 0; width: 100%; }}
  .parts li {{ display: flex; align-items: center; gap: 6px; white-space: nowrap; padding: 4px 0; border-bottom: 1px solid var(--line);
               font-variant-numeric: tabular-nums; font-size: 14px; }}
  .parts li:last-child {{ border-bottom: 0; }}
  .parts .when {{ min-width: 72px; color: var(--muted); }}
  .parts b {{ min-width: 40px; }}
  .parts .muted {{ font-size: 13px; }}
  .tendency-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 14px; }}
  .tendency-row .card {{ margin: 0; }}
  .tendency {{ border-style: dashed; }}
  .tendency .small {{ margin: 10px 0 0; }}
  .tendency td .dot {{ margin-right: 6px; }}
  .bars.tbars {{ margin-top: 6px; height: 150px; }}
  .tbars .tick {{ white-space: nowrap; font-size: 12px; }}
  .bars.tbars {{ gap: 1px; }}
  .tbars .bar {{ min-width: 2px; }}
  .tbars .fill {{ border-radius: 2px 2px 0 0; }}
  .tbars .bar.newday::before {{ content: ""; position: absolute; left: -1px; top: 0; bottom: 0;
           border-left: 1px dashed var(--muted); }}
  .bars.tbars {{ padding-left: 40px; }}
  .tbars .gridline {{ position: absolute; left: 40px; right: 0; border-top: 1px dashed var(--line);
           pointer-events: none; }}
  .tbars .g100 {{ top: 0; }}
  .tbars .g50 {{ bottom: calc(18px + (100% - 18px) / 2); border-top: 2px dashed var(--muted); opacity: .8; }}
  .tbars .gridline i {{ position: absolute; right: 100%; margin-right: 6px; top: -8px; font-style: normal;
           font-size: 11px; line-height: 14px; color: var(--muted); white-space: nowrap; }}
  .dot {{ width: 10px; height: 10px; border-radius: 50%; background: var(--bar); flex: none; display: inline-block; }}
  td .dot {{ margin-right: 6px; vertical-align: 0; }}
  .forecasts {{ list-style: none; margin: 0; padding: 0; }}
  .forecasts li {{ display: flex; align-items: center; flex-wrap: wrap; gap: 6px; padding: 4px 0; }}
  .forecasts .verdict {{ color: var(--muted); }}
  .dew-warn, tr.night td.dew-warn {{ color: var(--possible); background: var(--possible-bg); font-weight: 600; }}
  .dew-crit, tr.night td.dew-crit {{ color: var(--high); background: var(--high-bg); font-weight: 700;
            box-shadow: inset 3px 0 0 var(--bar-high); }}
  td.dew-crit {{ padding-left: 8px; }}
  span.dew-warn, span.dew-crit {{ padding: 1px 6px; border-radius: 4px; }}
  .dew-legend {{ margin: 10px 0 0; color: var(--muted); }}
  tr.group td {{ background: var(--bg); font-weight: 600; font-size: 13px; padding-left: 8px; }}
  tr.now td:not(.dew-warn):not(.dew-crit) {{ background: var(--now-bg); }}
  tr.now td:first-child {{ box-shadow: inset 3px 0 0 var(--link); font-weight: 600; }}
  .dlg-body th:first-child, .dlg-body td:first-child {{ padding-left: 10px; }}
  .now-tag {{ font-size: 11px; font-weight: 600; color: var(--link); text-transform: uppercase; letter-spacing: .03em; }}
  .now-strip {{ border-left: 4px solid var(--lvl, var(--line)); padding: 10px 16px; display: flex;
                flex-wrap: wrap; align-items: center; gap: 6px 24px; }}
  .now-head {{ display: flex; align-items: center; gap: 10px; }}
  .now-head h2 {{ margin: 0; }}
  .now-pct {{ font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; }}
  .now-facts {{ display: flex; flex-wrap: wrap; gap: 2px 20px; margin: 0; }}
  .now-facts dt {{ font-size: 12px; }}
  .now-facts dd {{ font-size: 14px; }}
  .now-src {{ flex-basis: 100%; margin: 0; font-size: 12px; color: var(--muted); }}
  .model-pick {{ display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; margin: 0 0 14px; }}
  .model-pick label {{ font-size: 14px; color: var(--muted); }}
  .model-pick select, .model-pick button {{ font: inherit; font-size: 14px; color: var(--text); background: var(--card);
           border: 1px solid var(--line); border-radius: 8px; padding: 4px 8px; }}
  .model-pick p {{ flex-basis: 100%; margin: 0; }}
  @media (max-width: 760px) {{ .outlook, .tendency-row {{ grid-template-columns: 1fr; }} }}
  .pick {{ display: flex; align-items: center; gap: 10px 14px; flex-wrap: wrap; }}
  .pick label {{ display: flex; align-items: center; gap: 8px; font-weight: 600; }}
  .pick input, .pick button {{ font: inherit; font-size: 15px; color: var(--text); background: var(--card);
           border: 1px solid var(--line); border-radius: 8px; padding: 6px 10px; }}
  .pick button {{ cursor: pointer; }}
  .navs {{ display: flex; gap: 14px; margin-left: auto; }}
  .pick-label {{ font-weight: 600; }}
  details.cal {{ position: relative; }}
  details.cal summary {{ list-style: none; cursor: pointer; display: inline-flex; align-items: center; gap: 8px;
           font-size: 15px; font-weight: 600; border: 1px solid var(--line); border-radius: 8px; padding: 6px 12px;
           background: var(--card); }}
  details.cal summary::-webkit-details-marker {{ display: none; }}
  details.cal summary::after {{ content: "▾"; color: var(--muted); font-weight: 400; }}
  details.cal[open] summary {{ border-color: var(--link); }}
  .cal-icon {{ width: 14px; height: 13px; border: 2px solid var(--muted); border-top-width: 4px; border-radius: 3px; }}
  .cal-pop {{ position: absolute; z-index: 20; top: calc(100% + 6px); left: 0; width: 292px; background: var(--card);
           border: 1px solid var(--line); border-radius: 12px; padding: 12px; box-shadow: 0 8px 28px rgba(16,24,40,.18);
           max-height: 70vh; overflow-y: auto; }}
  .cal-month + .cal-month {{ margin-top: 14px; }}
  .cal-month[hidden] {{ display: none; }}
  .cal-head {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }}
  .cal-step {{ font: inherit; font-size: 18px; line-height: 1; width: 32px; height: 32px; border-radius: 8px;
           border: 1px solid var(--line); background: var(--card); color: var(--text); cursor: pointer;
           display: inline-flex; align-items: center; justify-content: center; }}
  .cal-step.off {{ color: var(--line); cursor: default; }}
  details.cal:not(.js) .cal-step {{ visibility: hidden; }}
  .cal-grid {{ display: grid; grid-template-columns: repeat(7, 1fr); gap: 3px; }}
  .cal-wd {{ text-align: center; font-size: 12px; color: var(--muted); padding: 2px 0 4px; }}
  .cal-day {{ position: relative; display: flex; align-items: center; justify-content: center; height: 34px;
           border-radius: 8px; font-size: 14px; font-weight: 600; color: var(--text); background: var(--bg);
           border: 1px solid var(--line); }}
  a.cal-day:hover {{ text-decoration: none; border-color: var(--link); color: var(--link); }}
  .cal-day.on {{ background: var(--link); border-color: var(--link); color: #fff; }}
  .cal-day.off {{ color: var(--muted); font-weight: 400; border-color: transparent; cursor: not-allowed;
           text-decoration: line-through; opacity: .7;
           background: repeating-linear-gradient(135deg, transparent 0 4px, var(--line) 4px 5px); }}
  .cal-day.obs::after {{ content: ""; position: absolute; bottom: 3px; left: 50%; width: 6px; height: 6px;
           margin-left: -3px; border-radius: 50%; background: var(--lvl); }}
  .cal-day.on.obs::after {{ background: #fff; }}
  .cal-legend {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 12px 0 0; font-size: 12px;
           color: var(--muted); }}
  .cal-legend > span {{ display: inline-flex; align-items: center; gap: 5px; margin-right: 8px; }}
  .cal-day.sample {{ display: inline-flex; width: 30px; height: 28px; font-size: 12px; }}
  .nav.off {{ color: var(--muted); opacity: .5; }}
  .chips {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; margin-top: 12px; }}
  .chip {{ display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 999px;
           border: 1px solid var(--line); font-size: 13px; color: var(--text); }}
  .chip.on {{ border-color: var(--lvl); background: var(--lvl-bg); font-weight: 600; }}
  .chip:hover {{ text-decoration: none; border-color: var(--lvl); }}
  table.archive tr.groups th {{ font-size: 12px; text-transform: uppercase; letter-spacing: .04em;
           border-bottom: 0; padding-top: 0; }}
  table.archive tr.night td, .dlg-body tr.night td {{ color: var(--muted); }}
  table.archive {{ font-size: 13px; }}
  table.archive td.dwd {{ font-style: italic; color: var(--muted); }}
  table.archive th, table.archive td {{ padding-right: 8px; }}
  table.archive td:nth-child(8), table.archive th:nth-child(8) {{ border-left: 1px solid var(--line); padding-left: 10px; }}
  table.archive tr.groups th:nth-child(3) {{ border-left: 1px solid var(--line); padding-left: 10px; }}
  dialog {{ width: min(760px, calc(100% - 24px)); max-height: calc(100% - 48px); padding: 0; border: 1px solid var(--line);
            border-radius: 12px; background: var(--card); color: var(--text); box-shadow: 0 20px 50px rgba(0,0,0,.3); }}
  dialog::backdrop {{ background: rgba(16, 24, 40, .5); }}
  .dlg-head {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 14px 20px;
               border-bottom: 1px solid var(--line); position: sticky; top: 0; background: var(--card); }}
  .dlg-head h3 {{ margin: 0; font-size: 17px; }}
  .dlg-head .muted {{ font-weight: 400; }}
  .dlg-head form {{ margin: 0; }}
  .close {{ font: inherit; font-size: 26px; line-height: 1; border: 0; background: none; color: var(--muted);
            cursor: pointer; padding: 0 6px; border-radius: 6px; }}
  .close:focus {{ outline: none; }}
  .close:focus-visible {{ outline: 2px solid var(--link); }}
  .close:hover {{ color: var(--text); background: var(--bg); }}
  .dlg-body {{ padding: 6px 20px 18px; }}
  .dlg-body h4 {{ margin: 16px 0 4px; font-size: 15px; }}
  .dlg-body p {{ margin: 10px 0; }}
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
  <h1>{heading}</h1>
  <p class="sub">{sub}</p>
  {body}
  {explain}
  <footer>{footer} · <a href="{root}">Shelly Tracker</a></footer>
</main>
{dialog_script}
{script}
</body>
</html>
"""
