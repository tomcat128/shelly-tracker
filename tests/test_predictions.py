import os
import statistics

os.environ["SHELLY_TRACKER_NO_AUTOAPP"] = "1"

from datetime import date, datetime, time, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select

from app import predictions, warn
from app.db import Prediction, utcnow
from test_archive import TZ
from test_archive import make_app as make_archive_app
from test_warn import HT, FakeForecast, make_app, put_hours


def _evening(day: date, hour: int) -> datetime:
    return datetime.combine(day, time(hour), TZ).astimezone(timezone.utc).replace(tzinfo=None)


def test_forecasts_are_recorded_once_per_evening(tmp_path):
    app = make_app(tmp_path, FakeForecast())
    with TestClient(app) as client:
        put_hours(app, HT, [(ago, 2.0, 85.0) for ago in range(1, 60)])
        state = app.state
        now = utcnow()
        today = now.replace(tzinfo=timezone.utc).astimezone(TZ).date()
        args = (state.session_factory, state.settings, state.tz, state.forecast)
        before = now.replace(tzinfo=timezone.utc).astimezone(TZ).hour < predictions.RECORD_HOUR
        assert predictions.record(*args, now=now, force=True) == 2
        assert predictions.record(*args, now=now, force=True) == 0  # once per day
        with state.session_factory() as s:
            rows = s.scalars(select(Prediction).order_by(Prediction.lead)).all()
        assert [(r.lead, r.target_day) for r in rows] == [
            (1, (today + timedelta(days=1)).isoformat()), (2, (today + timedelta(days=2)).isoformat())]
        assert rows[0].probability > 0.5 and rows[0].model == warn.MODEL_STAND  # FakeForecast: humid tomorrow
        if before:  # without force nothing is stored before the evening
            assert predictions.record(*args, now=now) == 0

        data = client.get("/api/warnsystem/vorhersagen").json()
        assert len(data["predictions"]) == 2 and data["wet_from"] == predictions.WET_FROM
        assert all(p["observed"] is None and p["correct"] is None for p in data["predictions"])
        assert "parts" in data["predictions"][0]["detail"] and "peak" in data["predictions"][1]["detail"]
        tomorrow = data["predictions"][1]["detail"]
        assert "wet_from" in tomorrow and set(tomorrow["hours"]) == {f"{h:02d}" for h in warn.DAY_HOURS}
        assert max(tomorrow["hours"].values()) == round(data["predictions"][1]["probability"], 2)
        # all weather models logged: ICON/ECMWF/MF humid, GFS dry, MeteoSwiss without values
        assert set(tomorrow["models"]) == {"ICON", "ECMWF", "GFS", "Météo-France"}
        assert tomorrow["models"]["GFS"] < 0.05 and tomorrow["models"]["ECMWF"] > 0.5
        assert tomorrow["median"] == round(statistics.median(tomorrow["models"].values()), 3) > 0.5
        assert data["predictions"][0]["detail"]["median"] is not None  # day after as well


def test_record_without_weather_models(tmp_path):
    app = make_app(tmp_path, FakeForecast(fail_models=True))
    with TestClient(app) as client:
        put_hours(app, HT, [(ago, 2.0, 85.0) for ago in range(1, 60)])
        s = app.state
        assert predictions.record(s.session_factory, s.settings, s.tz, s.forecast, force=True) == 2
        detail = client.get("/api/warnsystem/vorhersagen").json()["predictions"][1]["detail"]
        assert "models" not in detail and detail["models_error"]


def test_record_needs_the_evening(tmp_path):
    app = make_app(tmp_path, FakeForecast())
    with TestClient(app):
        put_hours(app, HT, [(ago, 2.0, 85.0) for ago in range(1, 60)])
        s = app.state
        noon = _evening(utcnow().replace(tzinfo=timezone.utc).astimezone(TZ).date(), 12)
        assert predictions.record(s.session_factory, s.settings, s.tz, s.forecast, now=noon) == 0


def test_verdict_and_score():
    today = date(2026, 12, 20)
    obs = {date(2026, 12, 10): {"state": "nass", "note": ""}, date(2026, 12, 11): {"state": "unbekannt", "note": ""}}
    assert predictions.observed(date(2026, 12, 10), obs, today) == "nass"
    assert predictions.observed(date(2026, 12, 12), obs, today) == "trocken"  # not reported, over
    assert predictions.observed(today, obs, today) is None  # not over yet
    assert predictions.verdict(0.8, "nass") is True and predictions.verdict(0.3, "nass") is False
    assert predictions.verdict(0.6, "trocken") is False and predictions.verdict(0.1, "trocken") is True
    assert predictions.verdict(0.9, "unbekannt") is None and predictions.verdict(0.9, None) is None
    rows = [{"lead": 1, "probability": 0.8, "observed": "nass", "correct": True},
            {"lead": 1, "probability": 0.6, "observed": "trocken", "correct": False},
            {"lead": 2, "probability": 0.1, "observed": None, "correct": None}]
    sc = predictions.score(rows)
    assert sc["tomorrow"] == {"judged": 2, "correct": 1, "wet_days": 1, "brier": 0.2}
    assert sc["day_after"]["judged"] == 0 and sc["day_after"]["brier"] is None


def test_archive_shows_forecasts_and_verdict(tmp_path):
    day = datetime.now(TZ).date() - timedelta(days=1)
    app = make_archive_app(tmp_path, f"{day},nass,ab 15 Uhr nass\n")
    with TestClient(app) as client:
        with app.state.session_factory() as s:
            s.add(Prediction(made_day=(day - timedelta(days=1)).isoformat(), target_day=day.isoformat(), lead=1,
                             probability=0.85, level="high", model="test"))
            s.add(Prediction(made_day=(day - timedelta(days=2)).isoformat(), target_day=day.isoformat(), lead=2,
                             probability=0.1, level="low", model="test"))
            s.commit()
        data = client.get("/api/warnsystem/vorhersagen").json()
        assert [(p["lead"], p["correct"]) for p in data["predictions"]] == [(1, True), (2, False)]
        assert data["score"]["tomorrow"]["correct"] == 1 and data["score"]["day_after"]["correct"] == 0
        assert len(client.get(f"/api/warnsystem/archiv?tag={day}").json()["predictions"]) == 2
        page = client.get(f"/warnsystem/archiv?tag={day}").text
        assert "Vorhersage für diesen Tag" in page and "✓ getroffen" in page and "✗ daneben" in page
        assert "Vorhersagen im Rückblick" in page
