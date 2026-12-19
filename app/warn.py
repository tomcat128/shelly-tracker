"""Early warning: how likely is the track wet from condensation ("the floor sweats")?

Water condenses on the concrete when the dew point of the air is above the floor
temperature. The floor temperature is not measured; it is estimated as the mean air
temperature of the hall over the previous 48 hours (the heavy slab follows the air slowly).

Probability per hour = P_MAX * s(excess) * s(humidity) with logistic curves s, where
excess = dew point - estimated floor temperature. Fitted (log loss, coarse grid) on all days
from 04.09. to 10.12.2026: the wet days in Analyse/beobachtungen.csv, every other day counts
as dry (see Analyse/README.md). P_MAX < 1 because one dry day (16.11.) looks exactly like the
wet days in all measured values.

- now:      hall sensor (HT1) of the last hours; the outdoor station (WS90) as an
            indicator for the forest side, where the track gets wet first.
- forecast: hourly forecast for the next days (Open-Meteo, DWD ICON among others), corrected
            by the mean difference between forecast and hall sensor over the last 24 hours.
- tendency: the three days after the day after tomorrow, only as a rough class (see TENDENCY_*).
"""
from __future__ import annotations

import logging
import math
import statistics
import threading
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select

from .aggregate import Interval, aggregate
from .db import Device, utcnow

log = logging.getLogger(__name__)

# Model (Stand: see MODEL_STAND). Change only together with Analyse/README.md.
MODEL_STAND = "14.12.2026, an 98 Tagen geprüft (6 nass, übrige trocken; 30.11. unklar)"
FLOOR_HOURS = 48
MIN_FLOOR_HOURS = 24  # fewer hourly values in the window: no estimate
MAX_GAP_FILL = 6  # h: shorter gaps in the hall values (e.g. a new cloud key) are interpolated
# Fitted with Analyse/kalibrierung.py; moderate slopes chosen over the sharpest fit (5 wet days only).
EXCESS_MID, EXCESS_SLOPE = 1.5, 4.0  # K
RH_MID, RH_SLOPE = 91.0, 0.8  # %
P_MAX = 0.9
WATER_STAYS = (1.0, 0.85, 0.7)  # condensed water does not vanish at once: weights for t, t-1h, t-2h
DAY_HOURS = range(6, 22)  # a day is judged on 06:00-21:59 local time, when the track is used
# Day after tomorrow: probability per part of the day, rounded to 10 % because two days ahead
# the forecast error of temperature and dew point (~2 K) is about the margin that decides wet or
# dry. Later days are not assessed at all.
DAY_PARTS = (("morning", "Morgen", range(6, 10)), ("midday", "Mittag", range(10, 14)),
             ("afternoon", "Nachmittag", range(14, 18)), ("evening", "Abend", range(18, 22)))
ROUGH_STEP = 0.1
# Tendency for the three days after that: no percentage, only a direction. Three to five days ahead
# the forecast error of temperature and dew point (assumed TENDENCY_SIGMA) is larger than the margin
# that decides wet or dry, so the excess curve is widened by it (logistic folded with a normal
# distribution, probit approximation) and the day is put into one of two classes.
# Switched off with WARN_TENDENCY=false.
TENDENCY_DAYS = 3
TENDENCY_SIGMA = 2.5  # K
TENDENCY_LEVELS = [  # (from widened probability, key, label)
    (0.5, "likely", "eher nass möglich"),
    (0.0, "low", "eher trocken möglich"),
]
FORECAST_DAYS = 3 + TENDENCY_DAYS  # today included

WET_FROM = 0.5  # "wahrscheinlich nass" and higher: the track counts as wet (forecast log, wet span)

LEVELS = [  # (from probability, key, label)
    (0.8, "high", "sehr wahrscheinlich nass"),
    (0.5, "likely", "wahrscheinlich nass"),
    (0.2, "possible", "möglicherweise nass"),
    (0.0, "low", "voraussichtlich trocken"),
]

T_METRIC, RH_METRIC, TD_METRIC = "temperature:0.tC", "humidity:0.rh", "dewpoint:0.value"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
# Weather models logged alongside the shown forecast (Analyse/modellvergleich.py: the median of all
# five did better than ICON alone, above all two days ahead). Only logged for now, not shown.
ENSEMBLE_MODELS = {"icon_seamless": "ICON", "ecmwf_ifs025": "ECMWF", "gfs_seamless": "GFS",
                   "meteofrance_seamless": "Météo-France", "meteoswiss_icon_ch2": "MeteoSwiss"}
ENSEMBLE_MIN = 3  # models needed for a median
# Weather model to choose on the page (?modell=): key -> name in ENSEMBLE_MODELS. "icon" is the
# default forecast (Open-Meteo best match, ICON for Konstanz); push and the forecast log always use it.
MODEL_CHOICES = {"icon": "ICON", "ecmwf": "ECMWF", "gfs": "GFS", "meteofrance": "Météo-France",
                 "meteoswiss": "MeteoSwiss"}
DEFAULT_MODEL = "icon"
FORECAST_TTL = 1800  # s
FORECAST_MAX_AGE = 6 * 3600  # s: keep using the last good forecast this long when fetching fails
MAX_BIAS = 5.0  # K


def dewpoint(t: float, rh: float) -> float:
    a, b = 17.62, 243.12
    g = math.log(max(rh, 1.0) / 100) + a * t / (b + t)
    return b * g / (a - g)


def humidity(t: float, td: float) -> float:
    a, b = 17.62, 243.12
    return min(100.0, 100 * math.exp(a * td / (b + td) - a * t / (b + t)))


def _logistic(x: float) -> float:
    return 1 / (1 + math.exp(-max(-60.0, min(60.0, x))))


def wet_probability(excess: float, rh: float) -> float:
    return P_MAX * _logistic(EXCESS_SLOPE * (excess - EXCESS_MID)) * _logistic(RH_SLOPE * (rh - RH_MID))


def level(p: float) -> tuple[str, str]:
    for threshold, key, label in LEVELS:
        if p >= threshold:
            return key, label
    return LEVELS[-1][1], LEVELS[-1][2]


@dataclass
class Hour:
    ts: datetime  # start of the hour, naive UTC
    t: float
    rh: float
    td: float
    measured: bool
    floor: float | None = None
    excess: float | None = None
    p: float | None = None
    filled: bool = False  # interpolated over a gap in the measured values


# -- data --------------------------------------------------------------------
def hourly_means(session, device_id: str, start: datetime, end: datetime, tz: ZoneInfo) -> dict[datetime, dict]:
    """{hour (naive UTC): {metric: mean}} from hourly stats and minute data."""
    out: dict[datetime, dict] = {}
    for key, _n, stats in aggregate(session, device_id, Interval(1, "h"), tz, start, end,
                                    [T_METRIC, RH_METRIC, TD_METRIC]):
        hour = key.astimezone(timezone.utc).replace(tzinfo=None)
        out[hour] = {m: s[1] / s[0] for m, s in stats.items() if s[0]}
    return out


def _device_id(session, code: str) -> str | None:
    if not code:
        return None
    return session.scalar(select(Device.id).where(Device.code == code))


class Forecast:
    """Hourly forecast for a location from Open-Meteo, cached."""

    def __init__(self, lat: float, lon: float, transport: httpx.BaseTransport | None = None,
                 enabled: bool = True):
        self.lat, self.lon, self.enabled = lat, lon, enabled
        self._client = httpx.Client(timeout=15, transport=transport)
        self._lock = threading.Lock()
        self._data: dict[datetime, dict] | None = None
        self._fetched = 0.0
        self.last_error: str | None = None
        self._models: dict[str, dict[datetime, dict]] | None = None
        self._models_fetched = 0.0
        self.models_error: str | None = None

    def close(self) -> None:
        self._client.close()

    def hours(self) -> dict[datetime, dict] | None:
        """{hour (naive UTC): {"t", "td", "rh"}} for the last 2 days, today and the next
        FORECAST_DAYS - 1 days, None if unavailable."""
        if not self.enabled:
            return None
        with self._lock:
            age = time.monotonic() - self._fetched
            if self._data is None or age > FORECAST_TTL:
                try:
                    self._data = self._fetch()
                    self._fetched = time.monotonic()
                    self.last_error = None
                except Exception as exc:  # noqa: BLE001 - the page must work without forecast
                    self.last_error = str(exc)[:200]
                    log.warning("Forecast unavailable: %s", self.last_error)
                    if self._data is not None and age > FORECAST_MAX_AGE:
                        self._data = None
            return self._data

    def for_model(self, key: str) -> Forecast | ModelForecast:
        """The forecast to use for a key of MODEL_CHOICES (the default forecast for DEFAULT_MODEL)."""
        return self if key == DEFAULT_MODEL else ModelForecast(self, MODEL_CHOICES[key])

    def model_hours(self) -> dict[str, dict[datetime, dict]]:
        """{model name: hours as hours()} for ENSEMBLE_MODELS, all in one request, cached like hours().
        Models without values are left out; raises if there is no (recent enough) data."""
        if not self.enabled:
            raise ValueError("forecast switched off")
        with self._lock:
            age = time.monotonic() - self._models_fetched
            if self._models is None or age > FORECAST_TTL:
                try:
                    self._models = self._fetch_models()
                    self._models_fetched = time.monotonic()
                    self.models_error = None
                except Exception as exc:
                    self.models_error = str(exc)[:200]
                    log.warning("Weather models unavailable: %s", self.models_error)
                    if self._models is None or age > FORECAST_MAX_AGE:
                        self._models = None
                        raise
            return self._models

    def _fetch_models(self) -> dict[str, dict[datetime, dict]]:
        resp = self._client.get(FORECAST_URL, params={
            "latitude": self.lat, "longitude": self.lon,
            "hourly": "temperature_2m,relative_humidity_2m,dew_point_2m", "models": ",".join(ENSEMBLE_MODELS),
            "past_days": 2, "forecast_days": FORECAST_DAYS, "timezone": "UTC",
        })
        resp.raise_for_status()
        h = resp.json()["hourly"]
        out = {}
        for key, name in ENSEMBLE_MODELS.items():
            cols = [h.get(f"{v}_{key}") or [] for v in ("temperature_2m", "relative_humidity_2m", "dew_point_2m")]
            hours = {datetime.fromisoformat(ts): {"t": float(t), "rh": float(rh), "td": float(td)}
                     for ts, t, rh, td in zip(h["time"], *cols) if None not in (t, rh, td)}
            if hours:
                out[name] = hours
        return out

    def _fetch(self) -> dict[datetime, dict]:
        resp = self._client.get(FORECAST_URL, params={
            "latitude": self.lat, "longitude": self.lon,
            "hourly": "temperature_2m,relative_humidity_2m,dew_point_2m",
            "past_days": 2, "forecast_days": FORECAST_DAYS, "timezone": "UTC",
        })
        resp.raise_for_status()
        h = resp.json()["hourly"]
        out = {}
        for ts, t, rh, td in zip(h["time"], h["temperature_2m"], h["relative_humidity_2m"], h["dew_point_2m"]):
            if None not in (t, rh, td):
                out[datetime.fromisoformat(ts)] = {"t": float(t), "rh": float(rh), "td": float(td)}
        if not out:
            raise ValueError("forecast without hourly values")
        return out


# -- model -------------------------------------------------------------------
def _fill_gaps(series: dict[datetime, Hour]) -> None:
    """Interpolate short gaps between measured hours, so that the floor window and the water that
    stays carry on (a gap of 2 hours would otherwise drop the probability of a wet floor to the raw
    value of the next hour)."""
    measured = sorted(ts for ts, h in series.items() if h.measured)
    for a, b in zip(measured, measured[1:]):
        steps = int((b - a) / timedelta(hours=1))
        if not 1 < steps <= MAX_GAP_FILL + 1:
            continue
        ha, hb = series[a], series[b]
        for k in range(1, steps):
            f = k / steps
            t = ha.t + f * (hb.t - ha.t)
            rh = ha.rh + f * (hb.rh - ha.rh)
            ts = a + timedelta(hours=k)
            series[ts] = Hour(ts, t, rh, dewpoint(t, rh), True, filled=True)


def _apply_model(hours: list[Hour]) -> None:
    """Floor estimate, excess and probability (with water that stays) for each hour."""
    by_ts = {h.ts: h for h in hours}
    for h in hours:
        window = [by_ts[h.ts - timedelta(hours=k)].t for k in range(1, FLOOR_HOURS + 1)
                  if h.ts - timedelta(hours=k) in by_ts]
        if len(window) < MIN_FLOOR_HOURS:
            continue
        h.floor = sum(window) / len(window)
        h.excess = h.td - h.floor
        raw = wet_probability(h.excess, h.rh)
        prev = [by_ts.get(h.ts - timedelta(hours=k)) for k in range(1, len(WATER_STAYS))]
        h.p = max([raw] + [w * p.p for w, p in zip(WATER_STAYS[1:], prev) if p is not None and p.p is not None])


def _bias(measured: dict[datetime, Hour], forecast: dict[datetime, dict], now: datetime) -> tuple[float, float, int]:
    """Mean (measured - forecast) of temperature and dew point over the last 24 hours."""
    pairs = [(measured[ts], forecast[ts]) for ts in measured
             if ts in forecast and now - timedelta(hours=24) <= ts < now]
    if len(pairs) < 6:
        return 0.0, 0.0, len(pairs)
    clamp = lambda v: max(-MAX_BIAS, min(MAX_BIAS, v))  # noqa: E731
    dt = clamp(sum(m.t - f["t"] for m, f in pairs) / len(pairs))
    dtd = clamp(sum(m.td - f["td"] for m, f in pairs) / len(pairs))
    return dt, dtd, len(pairs)


@dataclass
class Assessment:
    now: datetime
    available: bool
    reason: str = ""
    current: Hour | None = None
    current_p: float | None = None
    edge_p: float | None = None  # forest side, from the outdoor station
    measured_at: datetime | None = None
    forecast_ok: bool = False
    forecast_error: str | None = None
    bias: tuple[float, float, int] = (0.0, 0.0, 0)
    hours: list[Hour] = field(default_factory=list)  # from local midnight today on, with forecast


def assess(session, settings, tz: ZoneInfo, forecast: Forecast | None, now: datetime | None = None) -> Assessment:
    now = now or utcnow()
    hall_id = _device_id(session, settings.warn_hall_device)
    if hall_id is None:
        return Assessment(now, False, f"Hallensensor {settings.warn_hall_device!r} nicht gefunden")
    start = now - timedelta(hours=FLOOR_HOURS + 30)
    hall = {}
    for ts, v in hourly_means(session, hall_id, start, now, tz).items():
        if T_METRIC in v and RH_METRIC in v:
            hall[ts] = Hour(ts, v[T_METRIC], v[RH_METRIC], dewpoint(v[T_METRIC], v[RH_METRIC]), True)
    current_hour = now.replace(minute=0, second=0, microsecond=0)
    latest = max((ts for ts in hall if ts <= current_hour), default=None)
    if latest is None or current_hour - latest > timedelta(hours=2):
        return Assessment(now, False, "Keine aktuellen Werte vom Hallensensor")

    fc = forecast.hours() if forecast else None
    series = dict(hall)
    _fill_gaps(series)
    bias = (0.0, 0.0, 0)
    if fc:
        bias = _bias(hall, fc, now)
        for ts, f in fc.items():
            if ts > latest and ts not in series:
                t = f["t"] + bias[0]
                td = min(f["td"] + bias[1], t)
                series[ts] = Hour(ts, t, humidity(t, td), td, False)
    hours = sorted(series.values(), key=lambda h: h.ts)
    _apply_model(hours)

    cur = series[latest]
    result = Assessment(now, cur.p is not None, "" if cur.p is not None else
                        "Zu wenige Messwerte der letzten 48 Stunden für die Bodenschätzung",
                        current=cur, current_p=cur.p, measured_at=latest, forecast_ok=bool(fc),
                        forecast_error=forecast.last_error if forecast else None, bias=bias,
                        hours=[h for h in hours if h.ts >= _midnight_utc(latest, tz)])

    out_id = _device_id(session, settings.warn_outdoor_device)
    if out_id and cur.floor is not None:
        outdoor = hourly_means(session, out_id, latest - timedelta(hours=1), now, tz).get(latest, {})
        if T_METRIC in outdoor and RH_METRIC in outdoor:
            td = outdoor.get(TD_METRIC, dewpoint(outdoor[T_METRIC], outdoor[RH_METRIC]))
            result.edge_p = wet_probability(td - cur.floor, outdoor[RH_METRIC])
    return result


def _midnight_utc(ts: datetime, tz: ZoneInfo) -> datetime:
    """Start of the local day of ts (naive UTC in, naive UTC out)."""
    local = ts.replace(tzinfo=timezone.utc).astimezone(tz)
    midnight = datetime.combine(local.date(), datetime.min.time(), tzinfo=tz)
    return midnight.astimezone(timezone.utc).replace(tzinfo=None)


class ModelForecast:
    """One weather model of Forecast.model_hours(), usable wherever a Forecast is (assess)."""

    def __init__(self, forecast: Forecast, name: str):
        self.forecast, self.name = forecast, name
        self.last_error: str | None = None

    def hours(self) -> dict[datetime, dict] | None:
        try:
            hours = self.forecast.model_hours().get(self.name)
        except Exception as exc:  # noqa: BLE001 - the page must work without forecast
            self.last_error = str(exc)[:200]
            return None
        if not hours:
            self.last_error = f"keine Werte von {self.name}"
        return hours or None


class _FixedForecast:
    """Stands in for Forecast with given hourly values (one model of the ensemble)."""

    def __init__(self, hours: dict[datetime, dict]):
        self._hours, self.last_error = hours, None

    def hours(self) -> dict[datetime, dict]:
        return self._hours


def ensemble(session, settings, tz: ZoneInfo, forecast: Forecast, now: datetime | None = None) -> dict:
    """Day probability (6-22 Uhr) for tomorrow (lead 1) and the day after (lead 2) with each model of
    ENSEMBLE_MODELS, computed like the shown forecast (same hall correction), and their median:
    {lead: {"models": {name: p}, "median": p or None}}. Not rounded."""
    now = now or utcnow()
    today = now.replace(tzinfo=timezone.utc).astimezone(tz).date()
    out = {lead: {"models": {}, "median": None} for lead in (1, 2)}
    for name, hours in forecast.model_hours().items():
        a = assess(session, settings, tz, _FixedForecast(hours), now=now)
        if not a.available:
            continue
        future = [h for h in a.hours if h.ts > a.measured_at]
        for lead in out:
            top = day_max(future, today + timedelta(days=lead), tz)
            if top is not None:
                out[lead]["models"][name] = round(top.p, 3)
    for block in out.values():
        if len(block["models"]) >= ENSEMBLE_MIN:
            block["median"] = round(statistics.median(block["models"].values()), 3)
    return out


def day_max(hours: list[Hour], day, tz: ZoneInfo) -> Hour | None:
    """Hour with the highest probability on a local date, only DAY_HOURS (6-22 Uhr) count."""
    cands = [h for h in hours if h.p is not None
             and (local := h.ts.replace(tzinfo=timezone.utc).astimezone(tz)).date() == day
             and local.hour in DAY_HOURS]
    return max(cands, key=lambda h: h.p, default=None)


def wet_span(hours: list[Hour], day, tz: ZoneInfo) -> tuple[Hour, Hour] | None:
    """First and last hour of a local date (DAY_HOURS) with p >= WET_FROM, or None.

    Water becomes visible some time after the first such hour (13.12.2026: about 1 hour, first on
    the forest side), so the first hour is "from about", not "wet already"."""
    wet = sorted((h for h in hours if h.p is not None and h.p >= WET_FROM
                  and (local := h.ts.replace(tzinfo=timezone.utc).astimezone(tz)).date() == day
                  and local.hour in DAY_HOURS), key=lambda h: h.ts)
    return (wet[0], wet[-1]) if wet else None


def day_parts(hours: list[Hour], day, tz: ZoneInfo) -> dict | None:
    """Day after tomorrow: highest probability per part of the day (6-22 Uhr, rounded)."""
    by_hour = {local.hour: h for h in hours if h.p is not None
               and (local := h.ts.replace(tzinfo=timezone.utc).astimezone(tz)).date() == day}
    parts = []
    for key, name, part_hours in DAY_PARTS:
        values = [by_hour[x].p for x in part_hours if x in by_hour]
        if len(values) * 2 < len(part_hours):  # forecast does not cover this part
            return None
        p = round(max(values) / ROUGH_STEP) * ROUGH_STEP
        lvl, label = level(p)
        parts.append({"part": key, "name": name, "from": part_hours[0], "to": part_hours[-1] + 1,
                      "probability": round(p, 2), "level": lvl, "label": label})
    top = max(parts, key=lambda x: x["probability"])
    return {"day": day.isoformat(), "probability": top["probability"], "level": top["level"],
            "label": top["label"], "rough": True, "parts": parts}


def tendency_probability(excess: float, rh: float) -> float:
    """wet_probability with the excess curve widened by the forecast error TENDENCY_SIGMA."""
    slope = EXCESS_SLOPE / math.sqrt(1 + math.pi * (EXCESS_SLOPE * TENDENCY_SIGMA) ** 2 / 8)
    return P_MAX * _logistic(slope * (excess - EXCESS_MID)) * _logistic(RH_SLOPE * (rh - RH_MID))


def tendency(hours: list[Hour], day, tz: ZoneInfo) -> dict | None:
    """Rough direction for a day three to five days ahead: a class, no percentage."""
    cands = [(tendency_probability(h.excess, h.rh), h, local.hour) for h in hours if h.excess is not None
             and (local := h.ts.replace(tzinfo=timezone.utc).astimezone(tz)).date() == day
             and local.hour in DAY_HOURS]
    if len(cands) * 2 < len(DAY_HOURS):  # forecast does not cover the day
        return None
    p, _peak, hour = max(cands, key=lambda c: c[0])
    key, label = next((k, lbl) for threshold, k, lbl in TENDENCY_LEVELS if p >= threshold)
    return {"day": day.isoformat(), "level": key, "label": label,
            "part": None if key == "low" else next(name for _k, name, rng in DAY_PARTS if hour in rng),
            "dewpoint_above_floor": round(max(h.excess for _p, h, _x in cands), 1)}


def summary(a: Assessment, tz: ZoneInfo, with_tendency: bool = False) -> dict:
    """JSON-ready summary for the API and the page. with_tendency: add the rough tendency for the
    three days after the day after tomorrow."""
    def local(ts: datetime) -> str:
        return ts.replace(tzinfo=timezone.utc).astimezone(tz).isoformat(timespec="minutes")

    def block(h: Hour | None, label_day: str, span_hours: list[Hour] | None = None) -> dict | None:
        if h is None:
            return None
        key, label = level(h.p)
        out = {"day": label_day, "probability": round(h.p, 3), "level": key, "label": label,
               "peak": local(h.ts), "measured": h.measured}
        span = wet_span(span_hours or [], date.fromisoformat(label_day), tz)
        out["wet_from"] = local(span[0].ts) if span else None
        out["wet_until"] = local(span[1].ts) if span else None  # start of the last such hour
        return out

    today = a.now.replace(tzinfo=timezone.utc).astimezone(tz).date()
    out = {"available": a.available, "reason": a.reason or None, "model": MODEL_STAND,
           "forecast": a.forecast_ok, "forecast_error": a.forecast_error if not a.forecast_ok else None}
    if not a.available:
        return out
    key, label = level(a.current_p)
    c = a.current
    out["now"] = {
        "probability": round(a.current_p, 3), "level": key, "label": label, "hour": local(a.measured_at),
        "hall": {"temperature": round(c.t, 1), "humidity": round(c.rh, 1), "dewpoint": round(c.td, 1),
                 "floor_estimate": round(c.floor, 1), "dewpoint_above_floor": round(c.excess, 1)},
        "forest_side_probability": round(a.edge_p, 3) if a.edge_p is not None else None,
    }
    future = [h for h in a.hours if h.ts > a.measured_at]
    # today: 6-22 Uhr, measured until now and forecast for the rest (only measured without forecast)
    out["today"] = block(day_max(a.hours, today, tz), today.isoformat(), a.hours)
    if out["today"]:
        out["today"]["complete"] = a.forecast_ok
    rest = [h for h in a.hours if h.ts >= a.measured_at]
    out["rest_of_today"] = block(day_max(rest, today, tz), today.isoformat(), rest)
    out["tomorrow"] = block(day_max(future, today + timedelta(days=1), tz),
                            (today + timedelta(days=1)).isoformat(), future) if a.forecast_ok else None
    out["day_after"] = day_parts(future, today + timedelta(days=2), tz) if a.forecast_ok else None
    if with_tendency:
        days = [today + timedelta(days=3 + k) for k in range(TENDENCY_DAYS)]
        found = [t for d in days if (t := tendency(future, d, tz))] if a.forecast_ok else []
        out["tendency"] = found or None
        out["tendency_hours"] = [
            {"hour": local(h.ts), "probability": round(tendency_probability(h.excess, h.rh), 2)}
            for h in future if found and h.excess is not None
            and h.ts.replace(tzinfo=timezone.utc).astimezone(tz).date() in days] or None
    last_day = today + timedelta(days=2)  # hourly values only up to the day after tomorrow
    out["hours"] = [{"hour": local(h.ts), "probability": round(h.p, 3), "measured": h.measured,
                     **({"filled": True} if h.filled else {}),
                     "temperature": round(h.t, 1), "humidity": round(h.rh, 1), "dewpoint": round(h.td, 1),
                     "floor_estimate": round(h.floor, 1), "dewpoint_above_floor": round(h.excess, 1)}
                    for h in a.hours if h.p is not None
                    and h.ts.replace(tzinfo=timezone.utc).astimezone(tz).date() <= last_day]
    out["forecast_correction"] = {"temperature": round(a.bias[0], 1), "dewpoint": round(a.bias[1], 1),
                                  "hours_compared": a.bias[2]} if a.forecast_ok else None
    return out
