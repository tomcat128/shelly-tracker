import os

os.environ["SHELLY_TRACKER_NO_AUTOAPP"] = "1"

from datetime import datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app import warn
from app.config import DeviceConfig, Settings
from app.db import HourlyStat, utcnow
from app.main import create_app
from app.shelly import ShellyCloud

HT = "7c2c67aabbcc"
WS = "XB1234567890"


def test_probability_matches_observed_days():
    # values at 15 Uhr of observed days (Analyse/README.md)
    assert warn.wet_probability(3.4, 94) > 0.8   # 10.12. wet
    assert warn.wet_probability(2.7, 94) > 0.8   # 10.11. wet
    assert warn.wet_probability(2.1, 92) > 0.5   # 25.10. wet
    assert warn.wet_probability(2.8, 86) < 0.2   # 14.10. dry
    assert warn.wet_probability(-0.5, 88) < 0.05  # 15.11. dry
    assert warn.wet_probability(-3.0, 97) < 0.01  # humid, but floor warmer than dew point
    assert warn.wet_probability(10, 100) <= warn.P_MAX


def test_dewpoint_and_humidity_roundtrip():
    td = warn.dewpoint(10.0, 80.0)
    assert 6.5 < td < 6.8
    assert abs(warn.humidity(10.0, td) - 80.0) < 0.01


class FakeForecast:
    """Open-Meteo answer: warm and humid from the next hour on."""

    def __init__(self, fail=False, fail_models=False):
        self.fail, self.fail_models = fail, fail_models
        self.calls = 0
        self.model_calls = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        if "models" in request.url.params:
            return self.models_handler(request)
        self.calls += 1
        if self.fail:
            return httpx.Response(503, text="down")
        start = utcnow().replace(minute=0, second=0, microsecond=0) - timedelta(hours=48)
        times, t, rh, td = [], [], [], []
        for k in range(48 + 24 * warn.FORECAST_DAYS):
            ts = start + timedelta(hours=k)
            times.append(ts.strftime("%Y-%m-%dT%H:%M"))
            warm = k > 48 + 20  # tomorrow: mild and humid air after the cold days
            t.append(9.0 if warm else 2.0)
            rh.append(96.0 if warm else 85.0)
            td.append(round(warn.dewpoint(t[-1], rh[-1]), 2))
        return httpx.Response(200, json={"hourly": {"time": times, "temperature_2m": t,
                                                    "relative_humidity_2m": rh, "dew_point_2m": td}})

    def models_handler(self, request: httpx.Request) -> httpx.Response:
        """Several models: like the default answer, but GFS stays cold and dry, MeteoSwiss has no values."""
        self.model_calls += 1
        if self.fail_models:
            return httpx.Response(503, text="down")
        base = self.handler(httpx.Request("GET", "https://example/forecast")).json()["hourly"]
        self.calls -= 1
        out = {"time": base["time"]}
        for key in warn.ENSEMBLE_MODELS:
            for v in ("temperature_2m", "relative_humidity_2m", "dew_point_2m"):
                values = base[v]
                if key == "gfs_seamless":
                    values = [{"temperature_2m": 2.0, "relative_humidity_2m": 85.0}.get(v, round(warn.dewpoint(2.0, 85.0), 2))] * len(values)
                if key == "meteoswiss_icon_ch2":
                    values = [None] * len(values)
                out[f"{v}_{key}"] = values
        return httpx.Response(200, json={"hourly": out})


def make_app(tmp_path, fake, **settings_kw):
    settings = Settings(shelly_host="cloud.example", shelly_auth_key="secret",
                        database_url=f"sqlite:///{tmp_path}/test.db", timezone="Europe/Berlin",
                        devices=[DeviceConfig(id=WS, code="WS90"), DeviceConfig(id=HT, code="HT1")], **settings_kw)
    cloud = ShellyCloud(settings.base_url, "secret", transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    forecast = warn.Forecast(47.66, 9.18, transport=httpx.MockTransport(fake.handler))
    return create_app(settings, cloud=cloud, start_poller=False, forecast=forecast)


def put_hours(app, device_id, values):
    """values: [(hours ago, temperature, humidity)] as hourly statistics."""
    now_hour = utcnow().replace(minute=0, second=0, microsecond=0)
    with app.state.session_factory() as s:
        for ago, t, rh in values:
            hour = now_hour - timedelta(hours=ago)
            for metric, v in ((warn.T_METRIC, t), (warn.RH_METRIC, rh)):
                s.add(HourlyStat(device_id=device_id, hour=hour, metric=metric, count=60, sum=v * 60, min=v, max=v))
        s.commit()


@pytest.fixture
def fake():
    return FakeForecast()


def test_warnsystem_cold_then_humid(tmp_path, fake):
    app = make_app(tmp_path, fake)
    with TestClient(app) as client:
        # two cold days, then mild humid air for the last 4 hours: condensation on the cold floor
        put_hours(app, HT, [(ago, 2.0, 85.0) for ago in range(5, 60)] + [(ago, 8.0, 95.0) for ago in range(1, 5)])
        put_hours(app, WS, [(ago, 8.5, 96.0) for ago in range(1, 3)])
        data = client.get("/api/warnsystem").json()
        assert data["available"] and data["forecast"]
        now = data["now"]
        assert now["probability"] > 0.8 and now["level"] == "high"
        assert now["hall"]["dewpoint_above_floor"] > 3
        assert now["forest_side_probability"] > 0.8
        assert data["tomorrow"]["probability"] > 0.5  # forecast: mild and humid after cold days
        assert data["tomorrow"]["measured"] is False
        after = data["day_after"]
        assert [x["part"] for x in after["parts"]] == ["morning", "midday", "afternoon", "evening"]
        assert [(x["from"], x["to"]) for x in after["parts"]] == [(6, 10), (10, 14), (14, 18), (18, 22)]
        assert 6 <= int(data["tomorrow"]["peak"][11:13]) < 22  # only 6-22 Uhr counts
        t = data["tomorrow"]  # wet span: first and last hour >= 50 % within 6-22 Uhr
        assert 6 <= int(t["wet_from"][11:13]) <= int(t["peak"][11:13]) <= int(t["wet_until"][11:13]) < 22
        assert data["tomorrow"]["wet_from"][:10] == data["tomorrow"]["day"]
        today = data["today"]
        assert today["probability"] >= now["probability"] and today["complete"] is True
        rest = data["rest_of_today"]  # None after 22 Uhr: no hour of today left within 6-22 Uhr
        assert rest is None or rest["probability"] >= now["probability"]
        assert data["hours"][0]["hour"][11:16] == "00:00"  # today from midnight on
        assert after["probability"] > 0.5 and after["rough"]
        assert all(abs(x["probability"] * 10 - round(x["probability"] * 10)) < 1e-9 for x in after["parts"])
        assert data["hours"][0]["measured"] is True and data["hours"][-1]["measured"] is False
        page = client.get("/warnsystem")
        assert page.status_code == 200 and "sehr wahrscheinlich nass" in page.text
        assert "Übermorgen" in page.text and "Nachmittag" in page.text and "ca. " in page.text
        assert f"wahrscheinlich nass ab ca. {int(t['wet_from'][11:13])} Uhr" in page.text
        assert 'class="card now-strip' in page.text and "Boden geschätzt" in page.text
        assert 'data-dialog="dlg-now"' not in page.text  # the current state is not clickable
        assert page.text.count('aria-current="time"') == 1  # current hour in today's table
        assert '<tr class="night">' in page.text and "6–22 Uhr" in page.text
        for dialog in ("dlg-today", "dlg-tomorrow", "dlg-dayafter"):
            assert f'<dialog id="{dialog}"' in page.text and f'data-dialog="{dialog}"' in page.text
        assert "Taupunkt − Boden" in page.text
        assert 'class="num dew-crit"' in page.text and "kritisch" in page.text
        tendency = data["tendency"]  # days 3-5: class only, no percentage
        first = datetime.fromisoformat(data["now"]["hour"]).date()
        assert [t["day"] for t in tendency] == [(first + timedelta(days=k)).isoformat() for k in (3, 4, 5)]
        assert all(t["level"] in ("low", "likely") and "probability" not in t for t in tendency)
        assert all((t["part"] is None) == (t["level"] == "low") for t in tendency)
        assert all(h["hour"][:10] <= after["day"] for h in data["hours"])  # hourly values end with the day after
        assert 'aria-label="Tendenz"' in page.text and "nur grobe Richtung" in page.text
        assert 'aria-label="Tendenz im Verlauf"' in page.text and 'class="gridline g50"' in page.text and page.text.count("fc newday") == 2 and "100 %</i>" in page.text
        th = data["tendency_hours"]  # hourly course for the chart: all 24 hours of the three days
        assert len(th) == 3 * 24
        assert {h["hour"][:10] for h in th} == {t["day"] for t in tendency}
        assert client.get("/warnsystem/", follow_redirects=False).status_code == 307
        client.get("/api/warnsystem")
        assert fake.calls == 1  # forecast is cached


def test_warnsystem_dry_and_without_forecast(tmp_path):
    fake = FakeForecast(fail=True)
    app = make_app(tmp_path, fake)
    with TestClient(app) as client:
        put_hours(app, HT, [(ago, 6.0, 75.0) for ago in range(1, 60)])
        data = client.get("/api/warnsystem").json()
        assert data["available"] and not data["forecast"]
        assert data["now"]["probability"] < 0.05 and data["now"]["level"] == "low"
        assert data["tomorrow"] is None and data["day_after"] is None and data["forecast_error"]
        assert data["tendency"] is None
        assert data["today"]["complete"] is False and data["today"]["measured"] is True
        assert data["today"]["wet_from"] is None  # dry: no wet span
        page = client.get("/warnsystem")
        assert page.status_code == 200 and "Wettervorhersage gerade nicht erreichbar" in page.text


def test_warnsystem_without_data(tmp_path, fake):
    app = make_app(tmp_path, fake)
    with TestClient(app) as client:
        data = client.get("/api/warnsystem").json()
        assert data["available"] is False and data["reason"]
        assert client.get("/warnsystem").status_code == 200


def test_wet_span_only_day_hours_above_threshold():
    from datetime import date, datetime
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Europe/Berlin")
    day = date(2026, 12, 13)
    def hour(h, p):  # local hour on 13.12. (CET = UTC+1)
        x = warn.Hour(datetime(2026, 12, 13, h - 1), 5.0, 93.0, 4.0, False)
        x.p = p
        return x
    hours = [hour(5, 0.9), hour(16, 0.2), hour(17, 0.49), hour(18, 0.76), hour(19, 0.87), hour(21, 0.6),
             hour(22, 0.9)]
    first, last = warn.wet_span(hours, day, TZ)
    assert (first.ts.hour + 1, last.ts.hour + 1) == (18, 21)  # 5 and 22 Uhr are outside 6-22 Uhr
    assert warn.wet_span([hour(17, 0.49)], day, TZ) is None


def test_tendency_classes_and_switch(tmp_path, fake):
    # widened curve: a margin of +0.8 K (So 20.12.2026, ICON) gives about 35 % instead of 5 %
    assert warn.wet_probability(0.8, 100) < 0.1 < 0.3 < warn.tendency_probability(0.8, 100) < 0.5
    assert warn.tendency_probability(-3.0, 100) < 0.1 and warn.tendency_probability(2.5, 100) >= 0.5
    assert [k for _t, k, _l in warn.TENDENCY_LEVELS] == ["likely", "low"]  # two classes only
    app = make_app(tmp_path, fake, warn_tendency=False)
    with TestClient(app) as client:
        put_hours(app, HT, [(ago, 6.0, 75.0) for ago in range(1, 60)])
        assert "tendency" not in client.get("/api/warnsystem").json()
        assert 'aria-label="Tendenz"' not in client.get("/warnsystem").text


def test_warnsystem_model_choice(tmp_path, fake):
    app = make_app(tmp_path, fake)
    with TestClient(app) as client:
        put_hours(app, HT, [(ago, 2.0, 85.0) for ago in range(5, 60)] + [(ago, 8.0, 95.0) for ago in range(1, 5)])
        default = client.get("/api/warnsystem").json()
        assert default["weather_model"]["key"] == "icon" and default["weather_model"]["default"]
        assert fake.model_calls == 0  # the default needs only the normal forecast
        gfs = client.get("/api/warnsystem?modell=gfs").json()  # FakeForecast: GFS stays cold and dry
        assert gfs["weather_model"] == {**gfs["weather_model"], "key": "gfs", "name": "GFS", "default": False}
        assert gfs["tomorrow"]["probability"] < 0.5 < default["tomorrow"]["probability"]
        assert gfs["now"] == default["now"]  # measured values do not depend on the model
        client.get("/api/warnsystem?modell=ecmwf")
        assert fake.model_calls == 1  # all models in one cached request
        page = client.get("/warnsystem?modell=gfs").text
        assert '<option value="gfs" selected>GFS</option>' in page and "rechnen weiter mit ICON" in page
        assert '<option value="icon">ICON (Standard)</option>' in page
        assert client.get("/api/warnsystem?modell=unsinn").json()["weather_model"]["key"] == "icon"
        # model without values (MeteoSwiss in FakeForecast): no forecast, page still works
        ch = client.get("/api/warnsystem?modell=meteoswiss").json()
        assert ch["available"] and not ch["forecast"] and ch["tomorrow"] is None
        assert client.get("/warnsystem?modell=meteoswiss").status_code == 200


def test_short_gap_is_interpolated_and_water_stays():
    # wet afternoon, then two hours without values (new cloud key), then still humid
    start = datetime(2026, 12, 17, 0)
    series = {}
    for k in range(66):
        ts = start + timedelta(hours=k)
        t, rh = (2.0, 90.0) if k < 60 else (5.2, 97.0)
        if k not in (62, 63):
            series[ts] = warn.Hour(ts, t, rh, warn.dewpoint(t, rh), True)
    warn._fill_gaps(series)
    gap = [series[start + timedelta(hours=k)] for k in (62, 63)]
    assert all(h.filled and h.measured for h in gap)
    assert abs(gap[0].t - 5.2) < 0.01
    hours = sorted(series.values(), key=lambda h: h.ts)
    warn._apply_model(hours)
    wet, after = series[start + timedelta(hours=61)], series[start + timedelta(hours=64)]
    assert wet.p > 0.5
    assert after.p >= wet.p * 0.85 ** 3 - 0.01  # the water of the afternoon is not forgotten


def test_long_gap_is_not_filled():
    start = datetime(2026, 12, 17, 0)
    a, b = start, start + timedelta(hours=warn.MAX_GAP_FILL + 2)
    series = {ts: warn.Hour(ts, 3.0, 90.0, warn.dewpoint(3.0, 90.0), True) for ts in (a, b)}
    warn._fill_gaps(series)
    assert len(series) == 2
