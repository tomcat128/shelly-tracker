#!/usr/bin/env python3
"""Prüft und kalibriert das Modell des Frühwarnsystems (app/warn.py) an allen Tagen.

Nasse Tage stehen in Analyse/beobachtungen.csv. Jeder andere Tag gilt als trocken, außer er
steht dort ausdrücklich als „unbekannt“. Hallenwerte (HT1, Stundenwerte) kommen aus
history/ht1/*.csv und, für die Zeit danach, vom Server-Tracker.

Für jeden Tag wird die höchste stündliche Wahrscheinlichkeit zwischen 8 und 20 Uhr berechnet,
mit den aktuellen Parametern aus app/warn.py und mit den besten Parametern aus einer groben
Rastersuche. Das Skript ändert nichts; neue Parameter trägt man von Hand in app/warn.py ein.

    .venv/bin/python Analyse/kalibrierung.py                 # mit Daten vom Server
    .venv/bin/python Analyse/kalibrierung.py --offline       # nur die CSV-Dateien im Repo
"""
from __future__ import annotations

import argparse
import csv
import io
import itertools
import math
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import warn  # noqa: E402

TZ = ZoneInfo("Europe/Berlin")
SERVER = "https://shelly.konstanzer-rec.de"
GRID = {
    "excess_mid": [0.0, 0.5, 1.0, 1.5, 2.0, 2.5],
    "excess_slope": [1.0, 2.0, 4.0, 6.0],
    "rh_mid": [87.0, 88.0, 89.0, 90.0, 91.0, 92.0, 93.0],
    "rh_slope": [0.4, 0.8, 1.6],
    "p_max": [0.7, 0.8, 0.9],
}


def load_csv_hours() -> dict[datetime, tuple[float, float]]:
    """{hour (naive UTC): (temperature, humidity)} from history/ht1."""
    hours = {}
    for path in sorted((ROOT / "history" / "ht1").glob("ht1-stundenwerte-*.csv")):
        for r in csv.DictReader(path.open(encoding="utf-8")):
            ts = datetime.strptime(r["stunde_utc"], "%Y-%m-%d %H:%M")
            hours.setdefault(ts, ((float(r["temperatur_min_c"]) + float(r["temperatur_max_c"])) / 2,
                                  float(r["luftfeuchte_pct"])))
    return hours


def load_server_hours(since: datetime, code: str) -> dict[datetime, tuple[float, float]]:
    """Hourly means from the server tracker's export (public API)."""
    url = (f"{SERVER}/api/export?devices={code}&from={since:%Y-%m-%dT%H:%M}Z&interval=1h&agg=avg"
           f"&metrics=temperature,humidity&format=csv-wide&limit=100000")
    with urllib.request.urlopen(url, timeout=60) as resp:
        text = resp.read().decode("utf-8")
    hours = {}
    for r in csv.DictReader(io.StringIO(text), delimiter=";"):
        if r.get("temperature") and r.get("humidity"):
            ts = datetime.fromisoformat(r["timestamp"]).astimezone(timezone.utc).replace(tzinfo=None)
            hours[ts] = (float(r["temperature"]), float(r["humidity"]))
    return hours


def load_labels() -> dict[str, str]:
    path = ROOT / "Analyse" / "beobachtungen.csv"
    return {r["datum"]: r["zustand"].strip().lower() for r in csv.DictReader(path.open(encoding="utf-8"))}


def day_features(hours: dict[datetime, tuple[float, float]]) -> dict[date, list[tuple[float, float]]]:
    """{local date: [(excess, humidity) for each hour 6-22 Uhr (warn.DAY_HOURS)]}."""
    out: dict[date, list] = {}
    for ts, (t, rh) in sorted(hours.items()):
        window = [hours[ts - timedelta(hours=k)][0] for k in range(1, warn.FLOOR_HOURS + 1)
                  if ts - timedelta(hours=k) in hours]
        if len(window) < warn.MIN_FLOOR_HOURS:
            continue
        local = ts.replace(tzinfo=timezone.utc).astimezone(TZ)
        if local.hour in warn.DAY_HOURS:
            excess = warn.dewpoint(t, rh) - sum(window) / len(window)
            out.setdefault(local.date(), []).append((excess, rh))
    return {d: v for d, v in out.items() if len(v) >= 8}


def probability(excess, rh, excess_mid, excess_slope, rh_mid, rh_slope, p_max) -> float:
    s = lambda x: 1 / (1 + math.exp(-max(-60.0, min(60.0, x))))  # noqa: E731
    return p_max * s(excess_slope * (excess - excess_mid)) * s(rh_slope * (rh - rh_mid))


def evaluate(days, labels, params) -> tuple[float, dict]:
    loss, probs = 0.0, {}
    for d, values in days.items():
        state = labels.get(d.isoformat(), "trocken")
        p = max(probability(e, rh, **params) for e, rh in values)
        probs[d] = p
        if state in ("nass", "trocken"):
            q = min(max(p, 1e-4), 1 - 1e-4)
            loss -= math.log(q) if state == "nass" else math.log(1 - q)
    return loss, probs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--offline", action="store_true", help="nur history/ht1/*.csv verwenden")
    parser.add_argument("--code", default="HT1", help="Gerätecode des Hallensensors auf dem Server")
    args = parser.parse_args()

    hours = load_csv_hours()
    if not args.offline:
        csv_end = max(hours)
        since = csv_end - timedelta(hours=warn.FLOOR_HOURS)
        try:
            server = load_server_hours(since, args.code)
            hours.update({ts: v for ts, v in server.items() if ts > csv_end})
            print(f"Server: {len(server)} Stunden ab {since:%d.%m.%Y}")
        except Exception as exc:  # noqa: BLE001
            print(f"Server nicht erreichbar ({exc}), nur CSV-Dateien")
    labels = load_labels()
    today = datetime.now(TZ).date()
    days = {d: v for d, v in day_features(hours).items() if d < today}
    n_wet = sum(1 for d in days if labels.get(d.isoformat()) == "nass")
    print(f"{len(days)} Tage ({min(days):%d.%m.%Y}–{max(days):%d.%m.%Y}), davon {n_wet} nass, "
          f"übrige gelten als trocken\n")

    current = {"excess_mid": warn.EXCESS_MID, "excess_slope": warn.EXCESS_SLOPE, "rh_mid": warn.RH_MID,
               "rh_slope": warn.RH_SLOPE, "p_max": warn.P_MAX}
    cur_loss, cur_probs = evaluate(days, labels, current)
    results = []
    for combo in itertools.product(*GRID.values()):
        params = dict(zip(GRID, combo))
        results.append((evaluate(days, labels, params)[0], params))
    results.sort(key=lambda r: r[0])
    best_loss, best = results[0]
    _, best_probs = evaluate(days, labels, best)

    print(f"aktuelle Parameter (app/warn.py): Log-Loss {cur_loss:.2f}  {current}")
    print(f"beste Parameter im Raster:        Log-Loss {best_loss:.2f}  {best}\n")
    print("Tag              Beobachtung  aktuell  bestes Raster")
    shown = sorted(days, key=lambda d: -max(cur_probs[d], best_probs[d]))
    for d in sorted(shown[:15]) + [d for d in sorted(days) if labels.get(d.isoformat()) == "nass" and d not in shown[:15]]:
        state = labels.get(d.isoformat(), "(trocken)")
        print(f"{d:%a %d.%m.%Y}   {state:11s}  {cur_probs[d]:6.0%}  {best_probs[d]:8.0%}")

    def count(probs):
        wet_hit = sum(1 for d in days if labels.get(d.isoformat()) == "nass" and probs[d] >= 0.5)
        false = [d for d in days if labels.get(d.isoformat(), "trocken") == "trocken" and probs[d] >= 0.5]
        return wet_hit, false
    for name, probs in (("aktuell", cur_probs), ("bestes Raster", best_probs)):
        hit, false = count(probs)
        print(f"\n{name}: {hit}/{n_wet} nasse Tage ≥ 50 %, Fehlalarme ≥ 50 %: "
              f"{', '.join(f'{d:%d.%m.}' for d in false) or 'keine'}")


if __name__ == "__main__":
    main()
