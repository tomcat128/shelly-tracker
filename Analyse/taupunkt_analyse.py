#!/usr/bin/env python3
"""Taupunkt der Hallenluft gegen geschätzte Bodentemperatur (HT1-Stundenwerte).

Kondenswasser entsteht, wenn der Taupunkt der Luft über der Oberflächentemperatur liegt.
Die Betontemperatur wird nicht gemessen. Sie wird geschätzt als Mittel der Lufttemperatur
der letzten N Stunden, weil die schwere Platte der Luft nur träge folgt.

Kennzahl pro Tag: Taupunkt-Überschuss = max(Taupunkt − geschätzte Bodentemperatur) in K.
Positiv heißt: Die Luft kann am Boden Wasser abgeben.

    python3 Analyse/taupunkt_analyse.py            # Boden = Mittel der letzten 48 h
    python3 Analyse/taupunkt_analyse.py --hours 72
"""
from __future__ import annotations

import argparse
import csv
import math
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "history" / "ht1" / "ht1-stundenwerte-2026-09-04_2026-11-23.csv"
OBSERVED = HERE / "beobachtungen.csv"
THRESHOLD = 1.5  # K: ab hier gilt ein Tag als gefährdet (aus den bisherigen Beobachtungen)


def dewpoint(t: float, rh: float) -> float:
    """Taupunkt in °C (Magnus-Formel, Sonntag 1990)."""
    a, b = 17.62, 243.12
    g = math.log(rh / 100) + a * t / (b + t)
    return b * g / (a - g)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--hours", type=int, default=48, help="Stunden für die Schätzung der Bodentemperatur")
    parser.add_argument("--top", type=int, default=15, help="so viele Tage ausgeben")
    args = parser.parse_args()

    hours = []
    for r in csv.DictReader(DATA.open(encoding="utf-8")):
        t = (float(r["temperatur_min_c"]) + float(r["temperatur_max_c"])) / 2
        rh = float(r["luftfeuchte_pct"])
        hours.append((datetime.strptime(r["stunde_ortszeit"], "%Y-%m-%d %H:%M"), t, rh, dewpoint(t, rh)))
    observed = {r["datum"]: r["zustand"] for r in csv.DictReader(OBSERVED.open(encoding="utf-8"))}

    days: dict[str, dict] = {}
    for i in range(args.hours, len(hours)):
        ts, t, rh, td = hours[i]
        floor = sum(h[1] for h in hours[i - args.hours:i]) / args.hours
        day = days.setdefault(ts.strftime("%Y-%m-%d"), {"excess": -99.0, "hours": 0, "rh": 0.0, "at": None})
        if td - floor > day["excess"]:
            day.update(excess=td - floor, at=(ts.hour, t, rh, td, floor))
        day["hours"] += td > floor
        day["rh"] = max(day["rh"], rh)

    ranked = sorted(days, key=lambda d: -days[d]["excess"])
    print(f"Boden = Mittel der Lufttemperatur der letzten {args.hours} h, {len(days)} Tage\n")
    print("Rang  Datum           Zustand  Überschuss  Std>0  rH max  am stärksten")
    for rank, d in enumerate(ranked[: args.top], 1):
        e = days[d]
        hour, t, rh, td, floor = e["at"]
        weekday = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][datetime.fromisoformat(d).weekday()]
        print(f"{rank:4d}  {weekday}, {d}  {observed.get(d, '?'):7s}  {e['excess']:+7.1f} K  {e['hours']:5d}  "
              f"{e['rh']:5.0f} %  {hour:2d} Uhr: Luft {t:.1f}, Taupunkt {td:.1f}, Boden ≈ {floor:.1f} °C")

    print("\nBeobachtete Tage:")
    for d, state in sorted(observed.items()):
        if d in days:
            print(f"  {d} ({state}): Rang {ranked.index(d) + 1}, Überschuss {days[d]['excess']:+.1f} K")
        else:
            print(f"  {d} ({state}): keine Daten")

    flagged = [d for d in ranked if days[d]["excess"] >= THRESHOLD]
    hits = [d for d in flagged if observed.get(d) == "nass"]
    missed = [d for d, s in observed.items() if s == "nass" and d in days and d not in flagged]
    print(f"\nRegel 'Überschuss ≥ {THRESHOLD} K': {len(flagged)} Tage gefährdet, davon {len(hits)} als nass beobachtet; "
          f"nass, aber nicht erkannt: {len(missed)}")
    unknown = [d for d in flagged if d not in observed]
    if unknown:
        print("  ohne Beobachtung:", ", ".join(unknown))


if __name__ == "__main__":
    main()
