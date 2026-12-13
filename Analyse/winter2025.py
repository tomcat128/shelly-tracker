#!/usr/bin/env python3
"""Winter 2025: Tage, an denen die Bahn nass gewesen sein könnte (ohne Hallensensor).

Für 2025 gibt es keine Hallenwerte. Das Skript schätzt die Hallenluft aus den Stundenwerten der
DWD-Station Konstanz (2712) und rechnet damit das Modell aus app/warn.py (6–22 Uhr):

- Hallenluft = Außenluft, geglättet über TAU Stunden, plus ein fester Versatz für Temperatur und
  Taupunkt. TAU und Versatz werden an der Zeit ab 04.09.2026 gelernt, in der es beides gibt.
- Prüfung: dieselbe Schätzung für Sep–Dez 2026 gegen die gemeldeten Tage aus beobachtungen.csv.
- Ergebnis: Tage im gewählten Zeitraum ab 20 %, dazu gemeldete Tage aus diesem Zeitraum.

Die DWD-Daten (Bereich „recent“, etwa die letzten 500 Tage) werden bei jedem Lauf geladen.

    .venv/bin/python Analyse/winter2025.py
    .venv/bin/python Analyse/winter2025.py --von 2025-11-01 --bis 2025-12-31
"""
from __future__ import annotations

import argparse
import io
import math
import sys
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import kalibrierung as k  # noqa: E402
from app import warn  # noqa: E402

DWD = "https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/hourly/{kind}/recent/stundenwerte_{code}_02712_akt.zip"
TAUS = (0.5, 1, 2, 3, 4, 6)  # h
PARAMS = {"excess_mid": warn.EXCESS_MID, "excess_slope": warn.EXCESS_SLOPE, "rh_mid": warn.RH_MID,
          "rh_slope": warn.RH_SLOPE, "p_max": warn.P_MAX}


def dwd_table(kind: str, code: str) -> list[list[str]]:
    with urllib.request.urlopen(DWD.format(kind=kind, code=code), timeout=60) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    name = next(n for n in z.namelist() if n.startswith("produkt_"))
    lines = z.read(name).decode("latin-1").splitlines()[1:]
    return [[x.strip() for x in line.split(";")] for line in lines if line.strip()]


def load_dwd() -> tuple[dict[datetime, tuple[float, float]], dict[datetime, float]]:
    """({hour UTC: (temperature, humidity)}, {hour UTC: rain mm})."""
    air = {datetime.strptime(f[1], "%Y%m%d%H"): (float(f[3]), float(f[4]))
           for f in dwd_table("air_temperature", "TU") if float(f[3]) > -900 and float(f[4]) > -900}
    rain = {datetime.strptime(f[1], "%Y%m%d%H"): float(f[3])
            for f in dwd_table("precipitation", "RR") if float(f[3]) > -900}
    return air, rain


def hall_estimate(air, tau: float, dt: float, dtd: float) -> dict[datetime, tuple[float, float]]:
    """Hall air from outdoor air: exponential smoothing over tau hours plus an offset."""
    out, et, etd = {}, None, None
    alpha = 1 - math.exp(-1 / tau)
    for ts in sorted(air):
        t, rh = air[ts]
        td = warn.dewpoint(t, rh)
        et = t if et is None else et + alpha * (t - et)
        etd = td if etd is None else etd + alpha * (td - etd)
        ht = et + dt
        out[ts] = (ht, warn.humidity(ht, min(etd + dtd, ht)))
    return out


def fit(air, hall) -> tuple[float, float, float]:
    common = [ts for ts in hall if ts in air]
    best = None
    for tau in TAUS:
        raw = hall_estimate(air, tau, 0, 0)
        dt = sum(hall[ts][0] - raw[ts][0] for ts in common) / len(common)
        dtd = sum(warn.dewpoint(*hall[ts]) - warn.dewpoint(*raw[ts]) for ts in common) / len(common)
        est = hall_estimate(air, tau, dt, dtd)
        err = sum(math.sqrt(sum(f(ts) ** 2 for ts in common) / len(common)) for f in (
            lambda ts: hall[ts][0] - est[ts][0],
            lambda ts: warn.dewpoint(*hall[ts]) - warn.dewpoint(*est[ts])))
        if best is None or err < best[0]:
            best = (err, tau, dt, dtd)
    print(f"Hallenluft aus DWD gelernt an {len(common)} Stunden: Glättung {best[1]} h, "
          f"Temperatur {best[2]:+.1f} K, Taupunkt {best[3]:+.1f} K (Fehler T+Td zusammen {best[0]:.1f} K)")
    return best[1], best[2], best[3]


def day_probs(hours) -> dict[date, float]:
    return {d: max(k.probability(e, rh, **PARAMS) for e, rh in v) for d, v in k.day_features(hours).items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--von", type=date.fromisoformat, default=date(2025, 11, 1))
    parser.add_argument("--bis", type=date.fromisoformat, default=date(2025, 12, 31))
    args = parser.parse_args()

    air, rain = load_dwd()
    hall = k.load_csv_hours()
    try:
        end = max(hall)
        hall.update({ts: v for ts, v in k.load_server_hours(end - timedelta(hours=48), "HT1").items() if ts > end})
    except Exception as exc:  # noqa: BLE001
        print(f"Server nicht erreichbar ({exc}), nur CSV-Dateien")
    est = hall_estimate(air, *fit(air, hall))
    labels = k.load_labels()

    real = day_probs(hall)
    from_dwd = day_probs({ts: v for ts, v in est.items() if ts >= min(hall) - timedelta(hours=60)})
    both = [d for d in real if d in from_dwd and d < datetime.now(k.TZ).date()]
    print("\nPrüfung 2026 (Halle gemessen / aus DWD geschätzt), gemeldete und auffällige Tage:")
    for d in both:
        state = labels.get(d.isoformat(), "")
        if state or max(real[d], from_dwd[d]) >= 0.2:
            print(f"  {d:%a %d.%m.%Y}  {state or '(trocken)':10} {real[d]:5.0%} {from_dwd[d]:5.0%}")
    for th in (0.2, 0.5):
        wet = [d for d in both if labels.get(d.isoformat()) == "nass"]
        dry = [d for d in both if labels.get(d.isoformat(), "trocken") == "trocken"]
        print(f"  ab {th:.0%}: nasse Tage {sum(from_dwd[d] >= th for d in wet)}/{len(wet)}, "
              f"trockene Tage {sum(from_dwd[d] >= th for d in dry)}/{len(dry)}")

    start = datetime.combine(args.von, datetime.min.time()) - timedelta(days=4)
    probs = day_probs({ts: v for ts, v in est.items() if start <= ts <= datetime.combine(args.bis, datetime.max.time())})
    print(f"\n{args.von:%d.%m.%Y}–{args.bis:%d.%m.%Y}: Tage ab 20 % oder gemeldet (Regen = DWD, 6–22 Uhr)")
    for d in sorted(probs):
        state = labels.get(d.isoformat())
        if not args.von <= d <= args.bis or (probs[d] < 0.2 and not state):
            continue
        day_rain = sum(v for ts, v in rain.items()
                       if (loc := ts.replace(tzinfo=timezone.utc).astimezone(k.TZ)).date() == d
                       and loc.hour in warn.DAY_HOURS)
        print(f"  {d:%a %d.%m.%Y}  {probs[d]:5.0%}  Regen {day_rain:4.1f} mm  {state or ''}")


if __name__ == "__main__":
    main()
