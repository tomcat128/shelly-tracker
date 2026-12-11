"""Early warning page (/warnsystem) and its JSON (/api/warnsystem)."""
from __future__ import annotations

from datetime import datetime
from html import escape

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from . import warn

router = APIRouter()


def _summary(request: Request) -> dict:
    state = request.app.state
    with state.session_factory() as session:
        assessment = warn.assess(session, state.settings, state.tz, state.forecast)
    return warn.summary(assessment, state.tz)


@router.get("/api/warnsystem", tags=["warnsystem"])
def warnsystem_json(request: Request) -> dict:
    """How likely the track is wet from condensation: now, today and tomorrow, plus hourly
    values (measured and forecast). Public, like the page."""
    return _summary(request)


@router.get("/warnsystem/", include_in_schema=False)
def warnsystem_slash() -> RedirectResponse:
    return RedirectResponse("../warnsystem", status_code=307)


@router.get("/warnsystem", response_class=HTMLResponse, include_in_schema=False)
def warnsystem_page(request: Request) -> HTMLResponse:
    s = _summary(request)
    tz = request.app.state.tz
    stand = escape(datetime.now(tz).strftime("%d.%m.%Y %H:%M"))
    if not s["available"]:
        body = (f'<section class="card"><h2>Keine Einschätzung möglich</h2>'
                f'<p class="muted">{escape(s["reason"] or "")}</p></section>')
    else:
        body = _now_card(s) + '<div class="days">' + _day_card("Heute", s["today"], "bis 22 Uhr") \
            + _day_card("Morgen", s["tomorrow"], "8–22 Uhr", missing=_tomorrow_missing(s)) + "</div>" \
            + _hours_card(s["hours"])
    return HTMLResponse(PAGE.format(body=body, explain=_explain(s), stand=stand))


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
</body>
</html>
"""
