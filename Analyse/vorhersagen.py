#!/usr/bin/env python3
"""Sammelt die Vorhersagen des Frühwarnsystems und prüft sie an den gemeldeten Tagen.

Der Server speichert jeden Abend ab 18 Uhr die Vorhersage für morgen und übermorgen
(/api/warnsystem/vorhersagen). Dieses Skript übernimmt sie nach Analyse/daten/vorhersagen.csv
(damit sie auch im Repo liegen) und vergleicht sie mit Analyse/beobachtungen.csv.

    .venv/bin/python Analyse/vorhersagen.py            # vom Server übernehmen und prüfen
    .venv/bin/python Analyse/vorhersagen.py --jetzt    # aktuelle Vorhersage sofort festhalten
    .venv/bin/python Analyse/vorhersagen.py --offline  # nur die CSV im Repo prüfen

Ab 19.12.2026 speichert der Server zusätzlich die Tageswahrscheinlichkeit von 5 Wettermodellen und
ihren Median (Spalten „median“, „modelle“). Angezeigt wird weiter die normale Vorhersage; das
Skript bewertet beide, damit sich zeigt, ob der Median besser trifft.

Eine Vorhersage gilt ab 50 % als „nass“. Nicht gemeldete Tage gelten nach Ablauf als trocken,
„unbekannt“ wird nicht bewertet (wie in app/predictions.py).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.error
import urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import predictions  # noqa: E402
from app.archive import load_observations  # noqa: E402

TZ = ZoneInfo("Europe/Berlin")
SERVER = "https://shelly.konstanzer-rec.de"
FILE = ROOT / "Analyse" / "daten" / "vorhersagen.csv"
FIELDS = ["erstellt_am", "erstellt_tag", "ziel_tag", "vorlauf", "wahrscheinlichkeit", "stufe", "details",
          "modell", "quelle", "median", "modelle"]
MODEL_SHORT = {"ICON": "ICON", "ECMWF": "ECMWF", "GFS": "GFS", "Météo-France": "MF", "MeteoSwiss": "CH2"}
PART_SHORT = {"night": "Na", "morning": "Vm", "midday": "Mi", "afternoon": "Nm", "evening": "Ab"}


def load() -> dict[tuple[str, str], dict]:
    if not FILE.exists():
        return {}
    with FILE.open(encoding="utf-8") as fh:
        return {(r["erstellt_tag"], r["ziel_tag"]): r for r in csv.DictReader(fh)}


def save(rows: dict[tuple[str, str], dict]) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    with FILE.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS, lineterminator="\n")
        w.writeheader()
        for key in sorted(rows):
            w.writerow(rows[key])


def get(path: str):
    with urllib.request.urlopen(SERVER + path, timeout=60) as resp:
        return json.load(resp)


def details(block: dict) -> str:
    if block.get("parts"):
        parts = block["parts"]
        if isinstance(parts, list):
            parts = {p["part"]: p["probability"] for p in parts}
        return " · ".join(f"{PART_SHORT.get(k, k)} {round(v * 100)} %" for k, v in parts.items())
    peak, wet_from = block.get("peak"), block.get("wet_from")
    text = f"Spitze {peak[11:16]} Uhr" if peak else ""
    return f"ab {int(wet_from[11:13])} Uhr, {text}" if wet_from and text else text


def row(made_at: datetime, lead: int, day: str, p: float, lvl: str, detail: str, model: str, source: str,
        raw: dict | None = None) -> dict:
    local = made_at.astimezone(TZ)
    raw = raw or {}
    median = raw.get("median")
    models = " · ".join(f"{MODEL_SHORT.get(k, k)} {round(v * 100)}" for k, v in (raw.get("models") or {}).items())
    return {"erstellt_am": local.isoformat(timespec="minutes"), "erstellt_tag": local.date().isoformat(),
            "ziel_tag": day, "vorlauf": str(lead), "wahrscheinlichkeit": f"{p:.3f}", "stufe": lvl,
            "details": detail, "modell": model, "quelle": source,
            "median": f"{median:.3f}" if median is not None else "", "modelle": models}


def from_server(rows: dict) -> int:
    try:
        data = get("/api/warnsystem/vorhersagen")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            print("Server speichert noch keine Vorhersagen (altes Image).")
            return 0
        raise
    added = 0
    for p in data["predictions"]:
        key = (p["made_on"], p["day"])
        if key in rows and rows[key]["quelle"] == "server":
            continue
        detail = p.get("detail") or {}
        rows[key] = row(datetime.fromisoformat(p["made_at"]), p["lead"], p["day"], p["probability"], p["level"],
                        details(detail), p["model"], "server", detail)
        added += 1
    return added


def snapshot_now(rows: dict) -> int:
    s = get("/api/warnsystem")
    if not s.get("available") or not s.get("forecast"):
        print("Keine Vorhersage verfügbar:", s.get("reason") or s.get("forecast_error"))
        return 0
    now = datetime.now(TZ)
    added = 0
    for lead, key in predictions.LEADS:
        block = s.get(key)
        if not block or (now.date().isoformat(), block["day"]) in rows:
            continue
        rows[(now.date().isoformat(), block["day"])] = row(now, lead, block["day"], block["probability"],
                                                           block["level"], details(block), s["model"], "manuell")
        added += 1
    return added


def report(rows: dict) -> None:
    observations = load_observations()
    today = datetime.now(TZ).date()
    judged = {1: [], 2: []}
    judged_median = {1: [], 2: []}  # (median, shown forecast, state)
    print(f"{'Tag':<12}{'Vorlauf':<10}{'erstellt':<18}{'Wahrsch.':>9}{'Median':>8}  {'Details':<36}{'beobachtet':<12}Ergebnis")
    for key in sorted(rows, key=lambda k: (k[1], k[0])):
        r = rows[key]
        p, lead = float(r["wahrscheinlichkeit"]), int(r["vorlauf"])
        state = predictions.observed(date.fromisoformat(r["ziel_tag"]), observations, today)
        ok = predictions.verdict(p, state)
        if ok is not None:
            judged[lead].append((p, state, ok))
        median = float(r["median"]) if r.get("median") else None
        result = {True: "getroffen", False: "DANEBEN", None: "offen" if state is None else "nicht prüfbar"}[ok]
        if median is not None and ok is not None:
            judged_median[lead].append((median, p, state))
            ok_median = predictions.verdict(median, state)
            if ok_median != ok:
                result += f" (Median {'getroffen' if ok_median else 'DANEBEN'})"
        med = f"{round(median * 100):>6} %" if median is not None else f"{'–':>8}"
        print(f"{r['ziel_tag']:<12}{'Vorabend' if lead == 1 else '2 Tage':<10}{r['erstellt_am'][:16]:<18}"
              f"{round(p * 100):>8} %{med}  {r['details'][:35]:<36}{state or '–':<12}{result}")
    for lead, name in ((1, "Vorabend"), (2, "2 Tage vorher")):
        j = judged[lead]
        if j:
            brier = sum((p - (s == "nass")) ** 2 for p, s, _ in j) / len(j)
            print(f"{name}: {sum(ok for *_, ok in j)} von {len(j)} getroffen, "
                  f"{sum(s == 'nass' for _, s, _ in j)} nasse Tage, Brier {brier:.3f}")
        m = judged_median[lead]
        if m:
            hits = [sum(bool(predictions.verdict(x[i], x[2])) for x in m) for i in (1, 0)]
            briers = [sum((x[i] - (x[2] == "nass")) ** 2 for x in m) / len(m) for i in (1, 0)]
            print(f"  Tage mit Median ({len(m)}): Anzeige {hits[0]} getroffen, Brier {briers[0]:.3f}; "
                  f"Median {hits[1]} getroffen, Brier {briers[1]:.3f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jetzt", action="store_true", help="aktuelle Vorhersage vom Server festhalten")
    ap.add_argument("--offline", action="store_true", help="nichts vom Server holen")
    args = ap.parse_args()
    rows = load()
    if not args.offline:
        added = snapshot_now(rows) if args.jetzt else from_server(rows)
        if added:
            save(rows)
        print(f"{added} Vorhersage(n) neu in {FILE.relative_to(ROOT)}\n")
    report(rows)


if __name__ == "__main__":
    main()
