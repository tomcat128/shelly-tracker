"""Archive of past days (/warnsystem/archiv): hourly hall values, model, outdoor station.

For a chosen day the page shows, per hour, what the early warning model computes from the
hall sensor (dew point, estimated floor, probability) next to the outdoor station (WS90:
air, dew point, forest side probability, rain, wind), plus what was observed on that day
(Analyse/beobachtungen.csv, shipped with the image).
"""
from __future__ import annotations

import csv
import logging
from datetime import date, datetime, time, timedelta, timezone
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select

from . import warn
from .aggregate import Interval, aggregate
from .db import HourlyStat, Reading
from .warnpage import FOOTNOTE, WEEKDAYS, _hours_card, _num, _pct, dew_class, render_page

log = logging.getLogger(__name__)
router = APIRouter()

ARCHIVE_FROM = date(2026, 11, 23)  # tracker data on the server starts here
RAIN_METRIC = "precipitation:0.value"  # mm, cumulative
WIND_METRIC, GUST_METRIC = "speed:0.value", "speed:1.value"  # m/s
OUTDOOR_METRICS = [warn.T_METRIC, warn.RH_METRIC, warn.TD_METRIC, RAIN_METRIC, WIND_METRIC, GUST_METRIC]
DEFAULT_OBSERVATIONS = Path(__file__).resolve().parent.parent / "Analyse" / "beobachtungen.csv"


# -- data ----------------------------------------------------------------------------
def load_observations(path: str = "") -> dict[date, dict]:
    """{day: {"state": nass|trocken|unbekannt, "note": ...}}; missing file: empty."""
    file = Path(path) if path else DEFAULT_OBSERVATIONS
    try:
        with file.open(encoding="utf-8") as fh:
            return {date.fromisoformat(r["datum"].strip()): {"state": r["zustand"].strip().lower(),
                                                             "note": (r.get("notiz") or "").strip()}
                    for r in csv.DictReader(fh) if r.get("datum")}
    except FileNotFoundError:
        return {}
    except (KeyError, ValueError) as exc:
        log.warning("Observations file %s unreadable: %s", file, exc)
        return {}


def hourly_stats(session, device_id: str, start: datetime, end: datetime, tz: ZoneInfo,
                 metrics: list[str]) -> dict[datetime, dict[str, tuple]]:
    """{hour (naive UTC): {metric: (count, sum, min, max)}}."""
    out: dict[datetime, dict] = {}
    for key, _n, stats in aggregate(session, device_id, Interval(1, "h"), tz, start, end, metrics):
        out[key.astimezone(timezone.utc).replace(tzinfo=None)] = {m: s for m, s in stats.items() if s[0]}
    return out


def _mean(stats: dict, metric: str) -> float | None:
    s = stats.get(metric)
    return s[1] / s[0] if s else None


def data_range(session, device_id: str, tz: ZoneInfo) -> tuple[date, date] | None:
    """First and last local day with values of a device."""
    first = [session.scalar(select(func.min(HourlyStat.hour)).where(HourlyStat.device_id == device_id)),
             session.scalar(select(func.min(Reading.ts)).where(Reading.device_id == device_id))]
    last = [session.scalar(select(func.max(HourlyStat.hour)).where(HourlyStat.device_id == device_id)),
            session.scalar(select(func.max(Reading.ts)).where(Reading.device_id == device_id))]
    first, last = [x for x in first if x], [x for x in last if x]
    if not first:
        return None
    local = lambda ts: ts.replace(tzinfo=timezone.utc).astimezone(tz).date()  # noqa: E731
    return local(min(first)), local(max(last))


def day_history(session, settings, tz: ZoneInfo, day: date) -> list[dict]:
    """One row per local hour of `day` with hall, model and outdoor values (None if missing)."""
    start = datetime.combine(day, time(0), tz).astimezone(timezone.utc).replace(tzinfo=None)
    end = datetime.combine(day + timedelta(days=1), time(0), tz).astimezone(timezone.utc).replace(tzinfo=None)

    hall_id = warn._device_id(session, settings.warn_hall_device)
    model: dict[datetime, warn.Hour] = {}
    if hall_id:
        stats = hourly_stats(session, hall_id, start - timedelta(hours=warn.FLOOR_HOURS + 3), end, tz,
                             [warn.T_METRIC, warn.RH_METRIC])
        hours = []
        for ts, v in stats.items():
            t, rh = _mean(v, warn.T_METRIC), _mean(v, warn.RH_METRIC)
            if t is not None and rh is not None:
                hours.append(warn.Hour(ts, t, rh, warn.dewpoint(t, rh), True))
        hours.sort(key=lambda h: h.ts)
        warn._apply_model(hours)
        model = {h.ts: h for h in hours}

    out_id = warn._device_id(session, settings.warn_outdoor_device)
    outdoor = hourly_stats(session, out_id, start - timedelta(hours=1), end, tz, OUTDOOR_METRICS) if out_id else {}

    rows = []
    ts = start
    while ts < end:
        h = model.get(ts)
        o = outdoor.get(ts, {})
        row = {"hour": ts.replace(tzinfo=timezone.utc).astimezone(tz).isoformat(timespec="minutes"),
               "hall": None, "outdoor": None}
        if h is not None:
            row["hall"] = {"temperature": round(h.t, 1), "humidity": round(h.rh, 1), "dewpoint": round(h.td, 1),
                           "floor_estimate": round(h.floor, 1) if h.floor is not None else None,
                           "dewpoint_above_floor": round(h.excess, 1) if h.excess is not None else None,
                           "probability": round(h.p, 3) if h.p is not None else None}
        t_out, rh_out = _mean(o, warn.T_METRIC), _mean(o, warn.RH_METRIC)
        if t_out is not None and rh_out is not None:
            td_out = _mean(o, warn.TD_METRIC)
            td_out = td_out if td_out is not None else warn.dewpoint(t_out, rh_out)
            edge = (warn.wet_probability(td_out - h.floor, rh_out)
                    if h is not None and h.floor is not None else None)
            rain = None
            prev = outdoor.get(ts - timedelta(hours=1), {}).get(RAIN_METRIC)
            cur = o.get(RAIN_METRIC)
            if cur is not None:  # cumulative counter: difference of the hourly maxima
                rain = max(0.0, cur[3] - (prev[3] if prev else cur[2]))
            row["outdoor"] = {"temperature": round(t_out, 1), "humidity": round(rh_out, 1),
                              "dewpoint": round(td_out, 1),
                              "dewpoint_above_floor": round(td_out - h.floor, 1)
                              if h is not None and h.floor is not None else None,
                              "forest_side_probability": round(edge, 3) if edge is not None else None,
                              "rain": round(rain, 1) if rain is not None else None,
                              "wind": _round(_mean(o, WIND_METRIC)), "gust": _round(o[GUST_METRIC][3])
                              if GUST_METRIC in o else None}
        rows.append(row)
        ts += timedelta(hours=1)
    return rows


def _round(x: float | None, digits: int = 1) -> float | None:
    return round(x, digits) if x is not None else None


def day_summary(rows: list[dict]) -> dict:
    """Highest probability 08-22 Uhr (hall model and forest side) and rain of the day."""
    def peak(get):
        cands = [(get(r), r["hour"]) for r in rows if 8 <= int(r["hour"][11:13]) <= 22 and get(r) is not None]
        return max(cands, default=None)
    hall = peak(lambda r: r["hall"] and r["hall"]["probability"])
    edge = peak(lambda r: r["outdoor"] and r["outdoor"]["forest_side_probability"])
    rain = [r["outdoor"]["rain"] for r in rows if r["outdoor"] and r["outdoor"]["rain"] is not None]
    return {"hall": hall, "edge": edge, "rain": round(sum(rain), 1) if rain else None,
            "hours": sum(1 for r in rows if r["hall"])}


# -- routes --------------------------------------------------------------------------
@router.get("/warnsystem/archiv/", include_in_schema=False)
def archive_slash(request: Request) -> RedirectResponse:
    query = f"?{request.url.query}" if request.url.query else ""
    return RedirectResponse(f"../archiv{query}", status_code=307)


@router.get("/api/warnsystem/archiv", tags=["warnsystem"])
def archive_json(request: Request, tag: date | None = Query(None, description="Tag, z.B. 2026-12-10")) -> dict:
    """Hourly values of a past day: hall sensor, model, outdoor station, observation. Public."""
    ctx = _context(request, tag)
    return {"day": ctx["day"].isoformat(), "available_from": ctx["first"].isoformat() if ctx["first"] else None,
            "available_to": ctx["last"].isoformat() if ctx["last"] else None,
            "observation": ctx["observations"].get(ctx["day"]), "summary": ctx["summary"], "hours": ctx["rows"]}


@router.get("/warnsystem/archiv", response_class=HTMLResponse, include_in_schema=False)
def archive_page(request: Request, tag: str | None = Query(None)) -> HTMLResponse:
    try:
        day = date.fromisoformat(tag) if tag else None
    except ValueError:
        day = None
    ctx = _context(request, day)
    stand = datetime.now(request.app.state.tz).strftime("%d.%m.%Y %H:%M")
    return HTMLResponse(render_page(
        title="Archiv: War die Bahn nass?", heading="Archiv: War die Bahn nass?",
        sub='Stundenwerte vergangener Tage · <a href="../warnsystem">‹ zurück zur Frühwarnung</a>',
        body=_body(ctx), root="../", reload=False,
        footer=f"Stand {stand} · Messwerte ab {ARCHIVE_FROM:%d.%m.%Y}"))


def _context(request: Request, day: date | None) -> dict:
    state = request.app.state
    tz, settings = state.tz, state.settings
    observations = {d: o for d, o in load_observations(settings.observations_file).items() if d >= ARCHIVE_FROM}
    today = datetime.now(tz).date()
    with state.session_factory() as session:
        hall_id = warn._device_id(session, settings.warn_hall_device)
        rng = data_range(session, hall_id, tz) if hall_id else None
        first = max(rng[0], ARCHIVE_FROM) if rng else None
        last = min(rng[1], today) if rng else None
        if day is None:  # latest reported wet day with data, else yesterday
            wet = [d for d, o in observations.items() if o["state"] == "nass" and (not first or d >= first)]
            day = max(wet) if wet else today - timedelta(days=1)
        day = max(day, ARCHIVE_FROM)
        rows = day_history(session, settings, tz, day)
    return {"day": day, "first": first, "last": last, "today": today, "rows": rows,
            "summary": day_summary(rows), "observations": observations}


# -- page ----------------------------------------------------------------------------
STATE_LEVEL = {"nass": "high", "trocken": "low", "unbekannt": "possible"}


def _label(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]}, {d.day:02d}.{d.month:02d}.{d.year}"


def _body(ctx: dict) -> str:
    day, first, last = ctx["day"], ctx["first"], ctx["last"]
    lo = (first or ARCHIVE_FROM).isoformat()
    hi = (last or ctx["today"]).isoformat()
    prev_day, next_day = day - timedelta(days=1), day + timedelta(days=1)
    prev = (f'<a class="nav" href="?tag={prev_day}">‹ Vortag</a>' if prev_day >= (first or ARCHIVE_FROM)
            else '<span class="nav off">‹ Vortag</span>')
    nxt = (f'<a class="nav" href="?tag={next_day}">Folgetag ›</a>' if next_day <= (last or ctx["today"])
           else '<span class="nav off">Folgetag ›</span>')
    chips = "".join(
        f'<a class="chip lvl-{STATE_LEVEL.get(o["state"], "possible")}{" on" if d == day else ""}" '
        f'href="?tag={d}" title="{escape(o["note"])}"><span class="dot"></span>{d:%d.%m.} {escape(o["state"])}</a>'
        for d, o in sorted(ctx["observations"].items(), reverse=True))
    picker = f"""<section class="card">
    <form class="pick" method="get">
      <label>Tag <input type="date" name="tag" value="{day}" min="{lo}" max="{hi}"
        onchange="this.form.submit()"></label>
      <button type="submit">Anzeigen</button>
      <span class="navs">{prev}{nxt}</span>
    </form>
    <div class="chips"><span class="muted small">Gemeldete Tage:</span>
      {chips or '<span class="muted small">noch keine ab dem 23.11.</span>'}</div>
  </section>"""
    return picker + _summary_cards(ctx) + _rows_card(ctx) + _hours_card(
        [{"hour": r["hour"], "probability": r["hall"]["probability"], "measured": True,
          "temperature": r["hall"]["temperature"], "humidity": r["hall"]["humidity"]}
         for r in ctx["rows"] if r["hall"] and r["hall"]["probability"] is not None],
        title="Verlauf", note=f"{_label(day)}, Modell aus den Hallenwerten")


def _summary_cards(ctx: dict) -> str:
    day, s, obs = ctx["day"], ctx["summary"], ctx["observations"].get(ctx["day"])
    if obs:
        lvl = STATE_LEVEL.get(obs["state"], "possible")
        seen = (f'<span class="badge">{escape(obs["state"])}</span>'
                f'<p class="small">{escape(obs["note"]) or "ohne Notiz"}</p>')
    else:
        lvl = "low"
        seen = ('<span class="badge">nicht gemeldet</span><p class="small">Nicht gemeldete Tage gelten als '
                'trocken.</p>')
    if s["hall"]:
        p, at = s["hall"]
        key, label = warn.level(p)
        model = (f'<div class="pct">{_pct(p)}</div><span class="badge">{escape(label)}</span>'
                 f'<p class="small">höchster Wert 8–22 Uhr, gegen {at[11:16]} Uhr</p>')
    else:
        key = ""
        model = '<p class="muted">Keine Hallenwerte für diesen Tag.</p>'
    if s["edge"] or s["rain"] is not None:
        edge_line = (f'<div class="pct">{_pct(s["edge"][0])}</div><p class="small">höchster Wert gegen '
                     f'{s["edge"][1][11:16]} Uhr</p>') if s["edge"] else ""
        rain = f'<p class="small">Regen am Tag: <b>{_num(s["rain"])} mm</b></p>' if s["rain"] is not None else ""
        edge_key = warn.level(s["edge"][0])[0] if s["edge"] else ""
        outdoor = edge_line + rain
    else:
        edge_key, outdoor = "", '<p class="muted">Keine Werte der Wetterstation für diesen Tag.</p>'
    return f"""<div class="outlook">
    <section class="card day lvl-{lvl}"><h2>Beobachtet <span class="muted">{_label(day)}</span></h2>{seen}</section>
    <section class="card day{f' lvl-{key}' if key else ''}"><h2>Modell <span class="muted">Halle</span></h2>{model}</section>
    <section class="card day{f' lvl-{edge_key}' if edge_key else ''}"><h2>Waldseite <span class="muted">Außenluft</span></h2>{outdoor}</section>
  </div>"""


def _cell(v, fmt=lambda x: _num(x)) -> str:
    return f"<td class=num>{fmt(v)}</td>" if v is not None else "<td class=num>–</td>"


def _rows_card(ctx: dict) -> str:
    rows = ctx["rows"]
    if not any(r["hall"] or r["outdoor"] for r in rows):
        return (f'<section class="card"><h2>Stundenwerte</h2><p class="muted">Für den {_label(ctx["day"])} '
                f'gibt es keine Messwerte.</p></section>')
    body = []
    for r in rows:
        h, o = r["hall"] or {}, r["outdoor"] or {}
        hour = int(r["hour"][11:13])
        p = h.get("probability")
        pcell = (f'<td class="num lvl-{warn.level(p)[0]}"><span class=dot></span>{_pct(p)}</td>'
                 if p is not None else "<td class=num>–</td>")
        ep = o.get("forest_side_probability")
        ecell = (f'<td class="num lvl-{warn.level(ep)[0]}"><span class=dot></span>{_pct(ep)}</td>'
                 if ep is not None else "<td class=num>–</td>")
        ex = h.get("dewpoint_above_floor")
        excell = (f'<td class="num{dew_class(ex)}">{_num(ex, sign=True)} K</td>'
                  if ex is not None else "<td class=num>–</td>")
        dew_in = (f'<td class="num{dew_class(ex)}">{_num(h["dewpoint"])} °C</td>'
                  if h.get("dewpoint") is not None else "<td class=num>–</td>")
        ex_out = o.get("dewpoint_above_floor")
        dew_out = (f'<td class="num{dew_class(ex_out)}" title="{_num(ex_out, sign=True) + " K über dem Boden" if ex_out is not None else ""}">'
                   f'{_num(o["dewpoint"])} °C</td>' if o.get("dewpoint") is not None else "<td class=num>–</td>")
        wind = (f"{_num(o['wind'])} ({_num(o['gust'])})" if o.get("wind") is not None and o.get("gust") is not None
                else _num(o["wind"]) if o.get("wind") is not None else None)
        body.append(
            f'<tr class="{"" if 8 <= hour <= 22 else "night"}"><td>{r["hour"][11:16]}</td>'
            + _cell(h.get("temperature"), lambda x: f"{_num(x)} °C") + _cell(h.get("humidity"), lambda x: f"{_num(x, 0)} %")
            + dew_in + _cell(h.get("floor_estimate"), lambda x: f"{_num(x)} °C")
            + excell + pcell
            + _cell(o.get("temperature"), lambda x: f"{_num(x)} °C") + _cell(o.get("humidity"), lambda x: f"{_num(x, 0)} %")
            + dew_out + ecell
            + _cell(o.get("rain"), lambda x: f"{_num(x)}") + (f"<td class=num>{wind}</td>" if wind else "<td class=num>–</td>")
            + "</tr>")
    return f"""<section class="card">
    <h2>Stundenwerte <span class="muted">{_label(ctx['day'])}</span></h2>
    <div class="table-wrap"><table class="archive">
      <tr class="groups"><th></th><th colspan="6">Halle (Sensor HT1) und Modell</th>
        <th colspan="6">Außen (Wetterstation WS90)</th></tr>
      <tr><th>Uhr</th><th>Luft</th><th>Feuchte</th><th>Taupunkt</th><th>Boden*</th><th>Taupunkt − Boden</th>
        <th>Wahrsch.</th><th>Luft</th><th>Feuchte</th><th>Taupunkt</th><th>Waldseite**</th><th>Regen mm</th>
        <th>Wind (Böe)</th></tr>
      {''.join(body)}
    </table></div>
    {FOOTNOTE}
    <p class="muted small">Taupunkt außen: gegenüber demselben geschätzten Boden der Halle eingefärbt.
      ** Waldseite: dasselbe Modell mit dem Taupunkt und der Luftfeuchte der Außenluft. An
      der offenen Waldseite kommt die Außenluft zuerst an, dort wird die Bahn meist zuerst nass. Dieser Wert
      ist nur ein Hinweis und nicht an beobachteten Tagen geprüft. Regen in mm je Stunde, Wind in m/s (stärkste
      Böe). Grau: Stunden außerhalb von 8–22 Uhr.</p>
  </section>"""
