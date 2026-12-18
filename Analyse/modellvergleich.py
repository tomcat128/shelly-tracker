#!/usr/bin/env python3
"""Vergleicht Wettermodelle für das Frühwarnsystem: ICON allein oder mehrere Modelle gemeinsam?

Für jeden beobachteten Tag wird die Vorhersage nachgestellt, die der Server am Vorabend (18 Uhr)
und zwei Tage vorher gemacht hätte: Hallenwerte bis dahin gemessen, danach die damalige
Vorhersage des Wettermodells (Open-Meteo „Previous Runs“: Werte aus dem Lauf 1, 2 bzw. 3 Tage
vorher), korrigiert um die Abweichung zur Halle in den 24 Stunden davor, wie in app/warn.py.

Verglichen werden die einzelnen Modelle und Kombinationen (COMBOS): Median, Mittel und Maximum
der Tageswahrscheinlichkeiten mehrerer Modelle.

    .venv/bin/python Analyse/modellvergleich.py
"""
from __future__ import annotations

import json
import math
import statistics
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Analyse"))
from app import warn  # noqa: E402
from app.warn import Hour  # noqa: E402
from kalibrierung import TZ, load_csv_hours, load_labels, load_server_hours  # noqa: E402

URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
MODELS = {"icon_seamless": "ICON", "ecmwf_ifs025": "ECMWF", "gfs_seamless": "GFS",
          "meteofrance_seamless": "Météo-France", "meteoswiss_icon_ch2": "MeteoSwiss"}
# combinations: (title, models, how)
COMBOS = [
    ("Median ICON/ECMWF/GFS/MF", ("ICON", "ECMWF", "GFS", "Météo-France"), "median"),
    ("Median ohne GFS (ICON/ECMWF/MF)", ("ICON", "ECMWF", "Météo-France"), "median"),
    ("Median ICON/ECMWF/MeteoSwiss", ("ICON", "ECMWF", "MeteoSwiss"), "median"),
    ("Median ICON/ECMWF/MF/MeteoSwiss", ("ICON", "ECMWF", "Météo-France", "MeteoSwiss"), "median"),
    ("Median aller 5", ("ICON", "ECMWF", "GFS", "Météo-France", "MeteoSwiss"), "median"),
    ("Mittel aller 5", ("ICON", "ECMWF", "GFS", "Météo-France", "MeteoSwiss"), "mean"),
    ("Maximum aller 5", ("ICON", "ECMWF", "GFS", "Météo-France", "MeteoSwiss"), "max"),
]
START = date(2026, 9, 1)
ISSUE_HOUR = 18  # local time, as the server stores its forecast every evening


def fetch(model: str, end: date) -> dict[int, dict[datetime, tuple[float, float]]]:
    """{runs back (0-3): {hour (naive UTC): (t, td)}}."""
    names = [f"{v}_previous_day{k}" if k else v for k in range(4) for v in ("temperature_2m", "dew_point_2m")]
    url = (f"{URL}?latitude=47.66&longitude=9.18"  # as warn_lat/warn_lon in app/config.py
           f"&hourly={','.join(names)}&start_date={START}&end_date={end}&timezone=UTC&models={model}")
    with urllib.request.urlopen(url, timeout=60) as resp:
        h = json.load(resp)["hourly"]
    out: dict[int, dict] = {}
    for k in range(4):
        suffix = f"_previous_day{k}" if k else ""
        t, td = h.get("temperature_2m" + suffix), h.get("dew_point_2m" + suffix)
        if not t:
            continue
        out[k] = {datetime.fromisoformat(ts): (a, b) for ts, a, b in zip(h["time"], t, td)
                  if a is not None and b is not None}
    return out


def utc(day: date, hour: int) -> datetime:
    return datetime(day.year, day.month, day.day, hour, tzinfo=TZ).astimezone(timezone.utc).replace(tzinfo=None)


def predict(hall: dict[datetime, tuple[float, float]], runs: dict[int, dict], day: date, lead: int) -> float | None:
    """Day probability (6-22 Uhr) as the server would have given it `lead` days before, at 18 Uhr."""
    issue = utc(day - timedelta(days=lead), ISSUE_HOUR)
    measured = {ts: Hour(ts, t, rh, warn.dewpoint(t, rh), True) for ts, (t, rh) in hall.items()
                if issue - timedelta(hours=warn.FLOOR_HOURS + 30) <= ts < issue}
    if not measured:
        return None
    latest = max(measured)
    pairs = [(m, runs[0][ts]) for ts, m in measured.items() if ts >= issue - timedelta(hours=24) and ts in runs[0]]
    clamp = lambda v: max(-warn.MAX_BIAS, min(warn.MAX_BIAS, v))  # noqa: E731
    dt = clamp(statistics.fmean(m.t - f[0] for m, f in pairs)) if len(pairs) >= 6 else 0.0
    dtd = clamp(statistics.fmean(m.td - f[1] for m, f in pairs)) if len(pairs) >= 6 else 0.0
    series = dict(measured)
    end = utc(day + timedelta(days=1), 0)
    ts = latest + timedelta(hours=1)
    while ts < end:
        back = min(max(1, math.ceil((ts - issue) / timedelta(hours=24))), max(runs))  # no run after the issue
        f = runs[back].get(ts)
        if f:
            t = f[0] + dt
            td = min(f[1] + dtd, t)
            series[ts] = Hour(ts, t, warn.humidity(t, td), td, False)
        ts += timedelta(hours=1)
    hours = sorted(series.values(), key=lambda h: h.ts)
    warn._apply_model(hours)
    top = warn.day_max(hours, day, TZ)
    return top.p if top else None


def scores(probs: dict[date, float], labels: dict[str, str]) -> dict:
    wet = [d for d in probs if labels.get(d.isoformat()) == "nass"]
    dry = [d for d in probs if labels.get(d.isoformat(), "trocken") == "trocken"]
    clip = lambda p: min(0.99, max(0.01, p))  # noqa: E731
    loss = -sum(math.log(clip(probs[d])) for d in wet) - sum(math.log(1 - clip(probs[d])) for d in dry)
    brier = (sum((1 - probs[d]) ** 2 for d in wet) + sum(probs[d] ** 2 for d in dry)) / (len(wet) + len(dry))
    return {"loss": loss, "brier": brier, "n_wet": len(wet), "n_dry": len(dry),
            "wet50": sum(probs[d] >= 0.5 for d in wet), "wet20": sum(probs[d] >= 0.2 for d in wet),
            "dry50": sum(probs[d] >= 0.5 for d in dry), "dry20": sum(probs[d] >= 0.2 for d in dry)}


def main() -> None:
    hall = load_csv_hours()
    csv_end = max(hall)
    server = load_server_hours(csv_end - timedelta(hours=warn.FLOOR_HOURS), "HT1")
    hall.update({ts: v for ts, v in server.items() if ts > csv_end})
    labels = load_labels()
    today = datetime.now(TZ).date()
    end = today - timedelta(days=1)
    runs = {}
    for model, name in MODELS.items():
        runs[name] = fetch(model, end)
        print(f"{name}: Läufe {sorted(runs[name])}, {len(runs[name][0])} Stunden")

    first = min(hall).date() + timedelta(days=3)
    days = [first + timedelta(days=k) for k in range((end - first).days + 1)]
    days = [d for d in days if labels.get(d.isoformat()) != "unbekannt"]

    # perfect forecast: measured hall values only (as Analyse/kalibrierung.py)
    measured = sorted((Hour(ts, t, rh, warn.dewpoint(t, rh), True) for ts, (t, rh) in hall.items()), key=lambda h: h.ts)
    warn._apply_model(measured)
    perfect = {d: (warn.day_max(measured, d, TZ) or Hour(d, 0, 0, 0, True, p=0.0)).p or 0.0 for d in days}

    for lead, title in ((1, "Vorabend (18 Uhr)"), (2, "zwei Tage vorher (18 Uhr)")):
        probs = {name: {} for name in runs}
        for d in days:
            for name, r in runs.items():
                p = predict(hall, r, d, lead)
                if p is not None:
                    probs[name][d] = p
        common = set.intersection(*(set(probs[n]) for n in probs))
        probs = {n: {d: v for d, v in p.items() if d in common} for n, p in probs.items()}
        how = {"median": statistics.median, "mean": statistics.fmean, "max": max}
        for title_c, names_c, kind in COMBOS:
            probs[title_c] = {d: how[kind]([probs[n][d] for n in names_c]) for d in common}
        probs["Messwerte (perfekte Vorhersage)"] = {d: perfect[d] for d in common}

        print(f"\n=== {title}: {len(common)} Tage ===")
        print(f"{'Methode':34s} {'Log-Loss':>8s} {'Brier':>6s}  nass≥50% nass≥20%  trocken≥50% trocken≥20%")
        for name, p in probs.items():
            s = scores(p, labels)
            print(f"{name:34s} {s['loss']:8.2f} {s['brier']:6.3f}  {s['wet50']:>3d}/{s['n_wet']}    {s['wet20']:>3d}/{s['n_wet']}"
                  f"     {s['dry50']:>3d}/{s['n_dry']}      {s['dry20']:>3d}/{s['n_dry']}")
        print("\nTage (nass gemeldet und Fehlalarme ≥ 50 % einer Methode):")
        names = list(probs)
        short = ["ICON", "ECMWF", "GFS", "MF", "CH2", "Med4", "Me-GFS", "MedICH", "MedEU4", "Med5", "Mit5", "Max5", "Mess"]
        print(f"{'Tag':12s} {'Beob.':8s} " + " ".join(f"{s:>6s}" for s in short))
        for d in sorted(common):
            lab = labels.get(d.isoformat(), "trocken")
            if lab == "nass" or any(probs[n][d] >= 0.5 for n in names):
                print(f"{d:%d.%m.%Y}   {lab:8s} " + " ".join(f"{probs[n][d] * 100:5.0f}%" for n in names))


if __name__ == "__main__":
    main()
