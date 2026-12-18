"""Forecast log: what the early warning said about tomorrow and the day after tomorrow.

Every evening (first check from RECORD_HOUR local time on) the forecasts for the next two
days are stored once, together with the day probability of each weather model in
warn.ENSEMBLE_MODELS and their median (detail "models", "median"; logged only, not shown), so that they can later be checked against the reported days in
Analyse/beobachtungen.csv (/api/warnsystem/vorhersagen, archive page, Analyse/vorhersagen.py).

A forecast counts as "wet" from WET_FROM (level "wahrscheinlich nass" and higher). Days that are
not reported count as dry once they are over, like in the calibration; "unbekannt" is not judged.
"""
from __future__ import annotations

import json
import logging
import threading
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from . import warn
from .db import Prediction, utcnow

log = logging.getLogger(__name__)

RECORD_HOUR = 18  # local time: forecasts are stored once per day from this hour on
CHECK_EVERY = 600  # s
FIRST_CHECK_DELAY = 180  # s after start
WET_FROM = warn.WET_FROM
LEADS = ((1, "tomorrow"), (2, "day_after"))


def record(session_factory: sessionmaker, settings, tz: ZoneInfo, forecast, now: datetime | None = None,
           force: bool = False) -> int:
    """Store today's forecasts for tomorrow and the day after (once per day). Returns rows added."""
    now = now or utcnow()
    local = now.replace(tzinfo=timezone.utc).astimezone(tz)
    if local.hour < RECORD_HOUR and not force:
        return 0
    made_day = local.date().isoformat()
    with session_factory() as session:
        have = set(session.scalars(select(Prediction.lead).where(Prediction.made_day == made_day)))
        if all(lead in have for lead, _ in LEADS):
            return 0
        s = warn.summary(warn.assess(session, settings, tz, forecast, now=now), tz)
        if not s.get("available") or not s.get("forecast"):
            return 0
        # all weather models and their median, only logged (the page shows the default forecast)
        try:
            ens, ens_error = warn.ensemble(session, settings, tz, forecast, now=now), None
        except Exception as exc:  # noqa: BLE001 - the shown forecast is stored anyway
            ens, ens_error = None, str(exc)[:200]
            log.warning("Forecast log: weather models unavailable: %s", ens_error)
        added = 0
        for lead, key in LEADS:
            block = s.get(key)
            if lead in have or not block:
                continue
            detail = {"correction": s.get("forecast_correction")}
            if ens is not None:
                detail["models"], detail["median"] = ens[lead]["models"], ens[lead]["median"]
            else:
                detail["models_error"] = ens_error
            if "parts" in block:
                detail["parts"] = {p["part"]: p["probability"] for p in block["parts"]}
            else:
                detail["peak"] = block["peak"]
                detail["wet_from"] = block.get("wet_from")
            # hourly course (local hour -> probability), so the timing can be checked later
            detail["hours"] = {h["hour"][11:13]: round(h["probability"], 2) for h in s.get("hours", [])
                               if h["hour"][:10] == block["day"] and int(h["hour"][11:13]) in warn.DAY_HOURS}
            session.add(Prediction(made_day=made_day, target_day=block["day"], lead=lead, made_at=now,
                                   probability=block["probability"], level=block["level"],
                                   model=warn.MODEL_STAND, detail=json.dumps(detail, separators=(",", ":"))))
            added += 1
        session.commit()
    if added:
        log.info("Forecast log: %d forecast(s) stored for %s", added, made_day)
    return added


def observed(day: date, observations: dict[date, dict], today: date) -> str | None:
    """nass / trocken / unbekannt, or None while the day is not over and not reported."""
    obs = observations.get(day)
    if obs:
        return obs["state"]
    return "trocken" if day < today else None


def verdict(p: float, state: str | None) -> bool | None:
    """True if the forecast was right, None if it cannot be judged (yet)."""
    if state not in ("nass", "trocken"):
        return None
    return (p >= WET_FROM) == (state == "nass")


def listing(session, observations: dict[date, dict], today: date, target: date | None = None) -> list[dict]:
    """Stored forecasts with the observation and the verdict, newest target day first."""
    query = select(Prediction).order_by(Prediction.target_day.desc(), Prediction.lead)
    if target is not None:
        query = query.where(Prediction.target_day == target.isoformat())
    out = []
    for p in session.scalars(query):
        day = date.fromisoformat(p.target_day)
        state = observed(day, observations, today)
        obs = observations.get(day)
        out.append({"day": p.target_day, "made_on": p.made_day, "lead": p.lead,
                    "made_at": p.made_at.replace(tzinfo=timezone.utc).isoformat(timespec="minutes"),
                    "probability": round(p.probability, 3), "level": p.level,
                    "label": warn.level(p.probability)[1], "detail": json.loads(p.detail) if p.detail else None,
                    "model": p.model, "observed": state, "reported": obs is not None,
                    "note": obs["note"] if obs else None, "correct": verdict(p.probability, state)})
    return out


def score(rows: list[dict]) -> dict:
    """Per lead: forecasts judged, how many right, Brier score (0 = perfect)."""
    out = {}
    for lead, key in LEADS:
        judged = [r for r in rows if r["lead"] == lead and r["correct"] is not None]
        brier = (sum((r["probability"] - (r["observed"] == "nass")) ** 2 for r in judged) / len(judged)
                 if judged else None)
        out[key] = {"judged": len(judged), "correct": sum(r["correct"] for r in judged),
                    "wet_days": sum(r["observed"] == "nass" for r in judged),
                    "brier": round(brier, 3) if brier is not None else None}
    return out


class PredictionLog:
    """Background job: calls record() every CHECK_EVERY seconds."""

    def __init__(self, settings, session_factory: sessionmaker, tz: ZoneInfo, forecast):
        self.settings, self.session_factory, self.tz, self.forecast = settings, session_factory, tz, forecast
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.last_error: str | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="forecast-log", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=30)

    def _run(self) -> None:
        if self._stop.wait(FIRST_CHECK_DELAY):
            return
        while not self._stop.is_set():
            self.run_once()
            self._stop.wait(CHECK_EVERY)

    def run_once(self, now: datetime | None = None) -> int:
        try:
            return record(self.session_factory, self.settings, self.tz, self.forecast, now)
        except Exception as exc:  # noqa: BLE001 - keep the job alive
            self.last_error = str(exc)
            log.exception("Forecast log failed: %s", exc)
            return 0

