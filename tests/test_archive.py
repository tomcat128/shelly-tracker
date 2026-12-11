import os

os.environ["SHELLY_TRACKER_NO_AUTOAPP"] = "1"

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from fastapi.testclient import TestClient

from app import archive, warn
from app.config import DeviceConfig, Settings
from app.db import HourlyStat
from app.main import create_app
from app.shelly import ShellyCloud
from test_warn import HT, WS, FakeForecast

TZ = ZoneInfo("Europe/Berlin")


def make_app(tmp_path, observations: str):
    obs = tmp_path / "beobachtungen.csv"
    obs.write_text("datum,zustand,notiz\n" + observations, encoding="utf-8")
    settings = Settings(shelly_host="cloud.example", shelly_auth_key="secret",
                        database_url=f"sqlite:///{tmp_path}/test.db", timezone="Europe/Berlin",
                        warn_push=False, observations_file=str(obs),
                        devices=[DeviceConfig(id=WS, code="WS90"), DeviceConfig(id=HT, code="HT1")])
    cloud = ShellyCloud(settings.base_url, "secret", transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    forecast = warn.Forecast(47.66, 9.18, transport=httpx.MockTransport(FakeForecast(fail=True).handler))
    return create_app(settings, cloud=cloud, start_poller=False, forecast=forecast)


def put(app, device_id, hour, values):
    with app.state.session_factory() as s:
        for metric, v in values.items():
            s.add(HourlyStat(device_id=device_id, hour=hour, metric=metric, count=60, sum=v * 60, min=v, max=v))
        s.commit()


def test_archive_day_with_hall_and_outdoor(tmp_path):
    day = datetime.now(TZ).date() - timedelta(days=1)
    app = make_app(tmp_path, f"{day},nass,ab 15 Uhr nass\n2026-08-10,nass,vor dem Archiv\n")
    start = datetime.combine(day, time(0), TZ).astimezone(timezone.utc).replace(tzinfo=None)
    with TestClient(app) as client:
        # two cold days, then mild humid air from 14 Uhr on
        for k in range(-60, 24):
            hour = start + timedelta(hours=k)
            warm = k >= 13
            put(app, HT, hour, {warn.T_METRIC: 8.0 if warm else 2.0, warn.RH_METRIC: 95.0 if warm else 85.0})
            put(app, WS, hour, {warn.T_METRIC: 8.5 if warm else 2.5, warn.RH_METRIC: 96.0 if warm else 85.0,
                                archive.RAIN_METRIC: 10.0 + max(0, k) * 0.5})
        data = client.get(f"/api/warnsystem/archiv?tag={day}").json()
        assert data["day"] == day.isoformat() and len(data["hours"]) == 24
        assert data["observation"]["state"] == "nass"
        assert data["summary"]["hall"][0] > 0.8 and data["summary"]["edge"][0] > 0.8
        assert data["summary"]["rain"] == 11.5  # 23 hours of 0.5 mm (00 Uhr: no increase)
        assert data["hours"][3]["hall"]["probability"] < 0.05
        assert data["hours"][16]["outdoor"]["forest_side_probability"] > 0.8

        page = client.get(f"/warnsystem/archiv?tag={day}")
        assert page.status_code == 200
        assert "Stundenwerte" in page.text and "ab 15 Uhr nass" in page.text and "Waldseite" in page.text
        assert page.text.count("dew-crit") > 10
        assert "10.08." not in page.text  # observations before the archive start are not listed
        assert 'class="cal-day off"' in page.text  # days without data cannot be chosen
        assert f'href="?tag={day}"' in page.text and 'aria-current="date"' in page.text
        assert data["available_days"][0] == (day - timedelta(days=3)).isoformat()
        assert "Folgetag ›</span>" in page.text  # nothing after the last day with data
        default = client.get("/warnsystem/archiv").text  # default: last wet day
        assert f'<a class="cal-day lvl-high obs on" aria-current="date" href="?tag={day}"' in default
        far = client.get(f"/api/warnsystem/archiv?tag={day - timedelta(days=30)}").json()
        assert far["day"] == data["available_days"][0]  # a day without data snaps to the nearest one
        assert client.get("/warnsystem/archiv/", follow_redirects=False).status_code == 307
        assert "warnsystem/archiv" in client.get("/warnsystem").text


def test_archive_without_data_and_bad_date(tmp_path):
    app = make_app(tmp_path, "")
    with TestClient(app) as client:
        page = client.get("/warnsystem/archiv?tag=kaputt")
        assert page.status_code == 200 and "keine Messwerte" in page.text
        data = client.get("/api/warnsystem/archiv?tag=2026-01-01").json()
        assert data["day"] == archive.ARCHIVE_FROM.isoformat()  # not before the archive start


def test_load_observations(tmp_path):
    f = tmp_path / "b.csv"
    f.write_text('datum,zustand,notiz\n2026-12-10,nass,"ab 15 Uhr, Waldseite"\n', encoding="utf-8")
    assert archive.load_observations(str(f)) == {date(2026, 12, 10): {"state": "nass", "note": "ab 15 Uhr, Waldseite"}}
    assert archive.load_observations(str(tmp_path / "fehlt.csv")) == {}
    assert date(2026, 12, 10) in archive.load_observations()  # the repo file


def test_hall_history_fills_only_the_time_before_own_data(tmp_path):
    from app.history import import_hall_history
    f = tmp_path / "ht1.csv"
    f.write_text("stunde_utc,stunde_ortszeit,temperatur_min_c,temperatur_max_c,luftfeuchte_pct\n"
                 "2026-09-04 05:00,2026-09-04 07:00,19.0,20.0,62\n"
                 "2026-09-04 06:00,2026-09-04 08:00,18.0,18.0,\n"
                 "2026-09-05 06:00,2026-09-05 08:00,18.0,18.0,70\n", encoding="utf-8")
    app = make_app(tmp_path, "")
    with TestClient(app):
        put(app, HT, datetime(2026, 9, 5, 6), {warn.T_METRIC: 17.0, warn.RH_METRIC: 71.0})
        factory = app.state.session_factory
        assert import_hall_history(factory, "HT1", str(f)) == 2  # the hour of own data is kept
        assert import_hall_history(factory, "HT1", str(f)) == 0  # nothing twice
        assert import_hall_history(factory, "HT1", "") == 0
        with factory() as s:
            rows = {(r.hour, r.metric): r for r in s.query(HourlyStat).all()}
        t = rows[(datetime(2026, 9, 4, 5), warn.T_METRIC)]
        assert (t.sum / t.count, t.min, t.max) == (19.5, 19.0, 20.0)
        assert (datetime(2026, 9, 4, 6), warn.RH_METRIC) not in rows
        assert rows[(datetime(2026, 9, 5, 6), warn.T_METRIC)].max == 17.0
