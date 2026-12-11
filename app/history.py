"""Older data shipped with the image, for the archive (/warnsystem/archiv).

- Hall sensor (HT1) before the tracker ran: hourly values read from the Shelly Cloud
  (history/ht1/..., see scripts/import_ht1_history.py). Imported into hourly_stats once at
  start, only for hours before the first own value of the device, so nothing is overwritten.
- DWD station Konstanz (2712): hourly precipitation, shown in the archive for days without the
  outdoor station (WS90 only from 23.11.2026). Read from the CSV, not stored.
"""
from __future__ import annotations

import csv
import logging
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from .db import Device, HourlyStat, Reading

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
DWD_RAIN = ROOT / "Analyse" / "daten" / "dwd-konstanz-2712-niederschlag-stunde.csv"
T_METRIC, RH_METRIC = "temperature:0.tC", "humidity:0.rh"
COUNT = 60  # like a full hour of minute values


def import_hall_history(session_factory: sessionmaker, device_code: str, path: str) -> int:
    """Add the shipped HT1 cloud history to hourly_stats. Returns the number of hours added.
    An empty path disables the import (HALL_HISTORY_FILE="")."""
    file = Path(path)
    if not path or not device_code or not file.exists():
        return 0
    with session_factory() as session:
        device_id = session.scalar(select(Device.id).where(Device.code == device_code))
        if device_id is None:
            return 0
        # the history only fills the time before the device's own data (minute values or their
        # hourly roll-up); after the first import that is the history itself, so nothing is added twice
        firsts = [session.scalar(select(func.min(Reading.ts)).where(Reading.device_id == device_id)),
                  session.scalar(select(func.min(HourlyStat.hour)).where(HourlyStat.device_id == device_id))]
        own_from = min((x for x in firsts if x is not None), default=None)
        existing = set(session.scalars(select(HourlyStat.hour).where(
            HourlyStat.device_id == device_id, HourlyStat.metric == T_METRIC)))
        added = 0
        with file.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                hour = datetime.strptime(row["stunde_utc"], "%Y-%m-%d %H:%M")
                if hour in existing or (own_from is not None
                                        and hour >= own_from.replace(minute=0, second=0, microsecond=0)):
                    continue
                values = []
                if row.get("temperatur_min_c") and row.get("temperatur_max_c"):
                    tmin, tmax = float(row["temperatur_min_c"]), float(row["temperatur_max_c"])
                    values.append((T_METRIC, (tmin + tmax) / 2, tmin, tmax))
                if row.get("luftfeuchte_pct"):
                    h = float(row["luftfeuchte_pct"])
                    values.append((RH_METRIC, h, h, h))
                for metric, avg, vmin, vmax in values:
                    session.add(HourlyStat(device_id=device_id, hour=hour, metric=metric, count=COUNT,
                                           sum=avg * COUNT, min=vmin, max=vmax))
                added += bool(values)
        session.commit()
    if added:
        log.info("History: %d hours of %s added from %s", added, device_code, file.name)
    return added


_rain_cache: dict[str, dict[datetime, float]] = {}


def dwd_rain(path: str = "") -> dict[datetime, float]:
    """{start of hour (naive UTC): mm}. DWD stamps an hour with its end, hence the shift."""
    file = Path(path) if path else DWD_RAIN
    key = str(file)
    if key not in _rain_cache:
        out: dict[datetime, float] = {}
        try:
            with file.open(encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    if row.get("niederschlag_mm") not in (None, ""):
                        end = datetime.strptime(row["mess_datum_utc"], "%Y-%m-%d %H:%M")
                        out[end - timedelta(hours=1)] = float(row["niederschlag_mm"])
        except FileNotFoundError:
            pass
        _rain_cache[key] = out
    return _rain_cache[key]
