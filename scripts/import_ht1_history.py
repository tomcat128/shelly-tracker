#!/usr/bin/env python3
"""Import the older HT1 history from the Shelly Cloud into the local database.

The Shelly Cloud keeps an hourly history of the H&T sensor (what the Shelly app shows as
charts): per hour the lowest and highest temperature and the humidity. This script fetches
it from the start of the cloud history up to the first hour the tracker recorded itself
(23.11.2026) and writes it to hourly_stats, like the tracker's own hourly statistics.

- Cloud times are UTC (checked against the tracker's own hourly values).
- Only a query for a single day returns hourly values, so it asks one day at a time
  (1 request per second, the cloud's limit).
- Hours that already exist in hourly_stats are never changed: running it again is harmless.
- avg of an imported hour = middle of min and max temperature; count = 60, so that an
  imported hour weighs as much as an hour of own minute data in daily averages.
- The endpoint /statistics/sensor/values is not officially documented and may change.

Uses only the Python standard library. The script asks for the Shelly auth key
(Shelly app: user settings -> Authorization cloud key); it is not stored anywhere.

    python3 scripts/import_ht1_history.py --dry-run   # only fetch and show
    python3 scripts/import_ht1_history.py             # fetch and write
"""
from __future__ import annotations

import argparse
import csv
import getpass
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = "HT1"
DEFAULT_HOST = "shelly-282-eu.shelly.cloud"
FIRST_CLOUD_DAY = date(2026, 9, 4)  # the cloud has no HT1 data before this day
SAMPLES_PER_HOUR = 60
REQUEST_GAP = 1.1  # seconds; cloud limit is 1 request per second
DB_TIME = "%Y-%m-%d %H:%M:%S.%f"  # how SQLAlchemy stores DateTime in SQLite


def fetch_day(host: str, auth_key: str, device_id: str, day: date) -> list[dict]:
    """Hourly history of one UTC day: [{datetime, available, min_temperature, ...}]."""
    host = host.rstrip("/")
    if not host.startswith(("http://", "https://")):
        host = "https://" + host
    data = urllib.parse.urlencode({
        "id": device_id, "auth_key": auth_key, "channel": 0, "date_range": "custom",
        "date_from": f"{day} 00:00:00", "date_to": f"{day} 23:59:59",
    }).encode()
    for attempt in range(3):
        try:
            with urllib.request.urlopen(f"{host}/statistics/sensor/values", data, timeout=30) as resp:
                body = json.load(resp)
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == 2:
                hint = " - wrong auth key?" if exc.code in (401, 403) else ""
                raise SystemExit(f"{day}: HTTP {exc.code} from the Shelly Cloud{hint}") from None
            time.sleep(2 * (attempt + 1))
    if not body.get("isok"):
        raise SystemExit(f"{day}: Shelly Cloud error {body.get('errors')}")
    return (body.get("data") or {}).get("history") or []


def hour_rows(entry: dict) -> list[tuple[str, float, float, float]]:
    """(metric, avg, min, max) for one hour of cloud history."""
    rows = []
    tmin, tmax = entry.get("min_temperature"), entry.get("max_temperature")
    if tmin is not None and tmax is not None:
        rows.append(("temperature:0.tC", (tmin + tmax) / 2, tmin, tmax))
        f = lambda c: round(c * 9 / 5 + 32, 2)  # noqa: E731
        rows.append(("temperature:0.tF", f((tmin + tmax) / 2), f(tmin), f(tmax)))
    if entry.get("humidity") is not None:
        h = entry["humidity"]
        rows.append(("humidity:0.rh", h, h, h))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--db", default=str(ROOT / "data" / "shelly.db"), help="SQLite database")
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"Shelly Cloud server, default {DEFAULT_HOST}")
    parser.add_argument("--from", dest="start", type=date.fromisoformat, default=FIRST_CLOUD_DAY,
                        help=f"first day (UTC), default {FIRST_CLOUD_DAY}")
    parser.add_argument("--csv", default=str(ROOT / "data" / "ht1-cloud-history.csv"),
                        help="also save the fetched cloud values here ('' = no file)")
    parser.add_argument("--dry-run", action="store_true", help="fetch and show, write nothing to the database")
    args = parser.parse_args()

    db = sqlite3.connect(args.db, timeout=30)
    row = db.execute("SELECT id FROM devices WHERE code = ?", (CODE,)).fetchone()
    if row is None:
        sys.exit(f"Device {CODE} not found in {args.db}")
    device_id = row[0]

    # Import up to the first hour the tracker recorded itself (its first minute data).
    first = db.execute("SELECT min(ts) FROM readings WHERE device_id = ?", (device_id,)).fetchone()[0]
    if first is None:
        sys.exit(f"{CODE} has no own data yet - nothing to import up to")
    until = datetime.fromisoformat(first).replace(minute=0, second=0, microsecond=0)
    print(f"{CODE} ({device_id}): fetching {args.start} until {until:%Y-%m-%d %H:%M} UTC from {args.host}")

    auth_key = getpass.getpass("Shelly auth key (input is hidden): ").strip()
    if not auth_key:
        sys.exit("No auth key given")

    hours: list[tuple[datetime, dict]] = []
    day = args.start
    while day <= until.date():
        started = time.monotonic()
        for entry in fetch_day(args.host, auth_key, device_id, day):
            hour = datetime.strptime(entry["datetime"], "%Y-%m-%d %H:%M:%S")
            if entry.get("available") and hour < until:
                hours.append((hour, entry))
        print(f"  {day}: {sum(1 for h, _ in hours if h.date() == day):2d} hours", flush=True)
        day += timedelta(days=1)
        time.sleep(max(0.0, REQUEST_GAP - (time.monotonic() - started)))

    if not hours:
        sys.exit("The cloud returned no hours for this period")
    print(f"{len(hours)} hours from the cloud: {hours[0][0]:%d.%m.%Y %H:%M} to {hours[-1][0]:%d.%m.%Y %H:%M} UTC")

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            out = csv.writer(fh)
            out.writerow(["hour_utc", "min_temperature", "max_temperature", "humidity"])
            for hour, e in hours:
                out.writerow([f"{hour:%Y-%m-%d %H:%M}", e.get("min_temperature"),
                              e.get("max_temperature"), e.get("humidity")])
        print(f"Saved to {args.csv}")

    if args.dry_run:
        print("Dry run: nothing written to the database")
        return

    have = {h for (h,) in db.execute(
        "SELECT DISTINCT hour FROM hourly_stats WHERE device_id = ?", (device_id,))}
    written = skipped = 0
    with db:  # one transaction: all or nothing
        for hour, entry in hours:
            key = hour.strftime(DB_TIME)
            if key in have:
                skipped += 1
                continue
            for metric, avg, vmin, vmax in hour_rows(entry):
                db.execute(
                    "INSERT OR IGNORE INTO hourly_stats (device_id, hour, metric, count, sum, min, max) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (device_id, key, metric, SAMPLES_PER_HOUR, avg * SAMPLES_PER_HOUR, vmin, vmax),
                )
            written += 1
    print(f"Written: {written} hours, already there: {skipped}")


if __name__ == "__main__":
    main()
