import os

os.environ["SHELLY_TRACKER_NO_AUTOAPP"] = "1"

import json

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.testclient import TestClient

from app import push
from app.config import DeviceConfig, Settings
from app.db import PushSubscription
from app.main import create_app
from app.shelly import ShellyCloud
from app import warn
from test_warn import HT, WS, FakeForecast, put_hours

ENDPOINT = "https://fcm.googleapis.com/fcm/send/test-subscription"


class Browser:
    """Receiving side of a push subscription: keys + decryption (RFC 8291)."""

    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.auth = os.urandom(16)
        self.p256dh = push.b64u(push._public_bytes(self.key.public_key()))

    def subscription(self, endpoint=ENDPOINT, level="possible"):
        return {"endpoint": endpoint, "keys": {"p256dh": self.p256dh, "auth": push.b64u(self.auth)},
                "level": level}

    def decrypt(self, body: bytes) -> dict:
        salt, idlen = body[:16], body[20]
        as_public, ciphertext = body[21:21 + idlen], body[21 + idlen:]
        shared = self.key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_public))
        ua_public = push.b64u_decode(self.p256dh)
        ikm = push._hmac(push._hmac(self.auth, shared), b"WebPush: info\x00" + ua_public + as_public + b"\x01")
        prk = push._hmac(salt, ikm)
        cek = push._hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16]
        nonce = push._hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12]
        plain = AESGCM(cek).decrypt(nonce, ciphertext, None)
        assert plain.endswith(b"\x02")
        return json.loads(plain[:-1])


class PushService:
    def __init__(self, status=201):
        self.status = status
        self.requests: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self.status)


@pytest.fixture
def service():
    return PushService()


@pytest.fixture(autouse=True)
def no_quiet_hours(monkeypatch):
    monkeypatch.setattr(push, "QUIET_START", 24)
    monkeypatch.setattr(push, "QUIET_END", 0)


def make_app(tmp_path, service, push_on=True):
    settings = Settings(shelly_host="cloud.example", shelly_auth_key="secret",
                        database_url=f"sqlite:///{tmp_path}/test.db", timezone="Europe/Berlin",
                        warn_push=push_on,
                        devices=[DeviceConfig(id=WS, code="WS90"), DeviceConfig(id=HT, code="HT1")])
    cloud = ShellyCloud(settings.base_url, "secret", transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    forecast = warn.Forecast(47.66, 9.18, transport=httpx.MockTransport(FakeForecast(fail=True).handler))
    return create_app(settings, cloud=cloud, start_poller=False, forecast=forecast,
                      push_transport=httpx.MockTransport(service.handler))


def humid(app):
    """Two cold days, then mild humid air: condensation, level 'high'."""
    put_hours(app, HT, [(ago, 2.0, 85.0) for ago in range(5, 60)] + [(ago, 8.0, 95.0) for ago in range(1, 5)])


def test_subscribe_and_notify_once_per_level(tmp_path, service):
    app = make_app(tmp_path, service)
    browser = Browser()
    with TestClient(app) as client:
        info = client.get("/api/warnsystem/push").json()
        assert info["enabled"] and len(push.b64u_decode(info["public_key"])) == 65
        assert client.post("/api/warnsystem/push/subscribe", json=browser.subscription(),
                           headers={"x-forwarded-proto": "https"}).json()["subscribed"]
        assert client.post("/api/warnsystem/push/status", json={"endpoint": ENDPOINT}).json() == \
            {"subscribed": True, "level": "possible"}
        assert app.state.push_sender.vapid.subject == "https://testserver/warnsystem"

        notifier = app.state.notifier
        assert notifier.run_once() == 0  # no data yet: nothing to announce
        humid(app)
        assert notifier.run_once() == 1
        req = service.requests[-1]
        assert str(req.url) == ENDPOINT
        assert req.headers["Content-Encoding"] == "aes128gcm" and req.headers["Urgency"] == "high"
        assert req.headers["Authorization"].startswith("vapid t=")
        message = browser.decrypt(req.content)
        assert message["title"].startswith("Bahn sehr wahrscheinlich nass") and message["level"] == "high"
        assert "Halle 8,0 °C" in message["body"]

        assert notifier.run_once() == 0  # same level, same day: no repeat
        with app.state.session_factory() as s:
            assert s.get(PushSubscription, push.subscription_id(ENDPOINT)).notified_level == "high"

        # changing the level announces the current status again
        client.post("/api/warnsystem/push/subscribe", json=browser.subscription(level="high"))
        assert notifier.run_once() == 1

        # test message, rate limited
        assert client.post("/api/warnsystem/push/test", json={"endpoint": ENDPOINT}).json()["sent"]
        assert browser.decrypt(service.requests[-1].content)["title"] == "Frühwarnung: Test"
        assert client.post("/api/warnsystem/push/test", json={"endpoint": ENDPOINT}).status_code == 429

        client.post("/api/warnsystem/push/unsubscribe", json={"endpoint": ENDPOINT})
        assert not client.post("/api/warnsystem/push/status", json={"endpoint": ENDPOINT}).json()["subscribed"]

        page = client.get("/warnsystem").text
        assert 'id="push-btn"' in page and "Meldungen abonnieren" in page and "warnsystem.webmanifest" in page
        sw = client.get("/warnsystem-sw.js")
        assert sw.status_code == 200 and "showNotification" in sw.text
        assert client.get("/warnsystem.webmanifest").json()["display"] == "standalone"


def test_level_below_choice_and_gone_subscription(tmp_path):
    service = PushService(status=410)
    app = make_app(tmp_path, service)
    with TestClient(app) as client:
        client.post("/api/warnsystem/push/subscribe", json=Browser().subscription())
        other = "https://web.push.apple.com/other"
        client.post("/api/warnsystem/push/subscribe", json=Browser().subscription(endpoint=other, level="high"))
        # mild condensation risk: 'possible' or 'likely', below 'high'
        put_hours(app, HT, [(ago, 4.0, 85.0) for ago in range(5, 60)] + [(ago, 7.0, 93.0) for ago in range(1, 5)])
        s = warn.summary(warn.assess(app.state.session_factory(), app.state.settings, app.state.tz, None), app.state.tz)
        assert s["now"]["level"] in ("possible", "likely")
        assert app.state.notifier.run_once() == 0  # the push service says 410: subscription is gone
        assert [str(r.url) for r in service.requests] == [ENDPOINT]  # 'high' subscriber not asked
        with app.state.session_factory() as db:
            assert db.get(PushSubscription, push.subscription_id(ENDPOINT)) is None
            assert db.get(PushSubscription, push.subscription_id(other)) is not None


def test_rejects_foreign_endpoints_and_bad_levels(tmp_path, service):
    app = make_app(tmp_path, service)
    browser = Browser()
    with TestClient(app) as client:
        bad = browser.subscription(endpoint="https://internal.example/x")
        assert client.post("/api/warnsystem/push/subscribe", json=bad).status_code == 422
        assert client.post("/api/warnsystem/push/subscribe", json=browser.subscription(level="low")).status_code == 422
        broken = browser.subscription()
        broken["keys"]["auth"] = "xx"
        assert client.post("/api/warnsystem/push/subscribe", json=broken).status_code == 422


def test_push_disabled(tmp_path, service):
    app = make_app(tmp_path, service, push_on=False)
    with TestClient(app) as client:
        assert client.get("/api/warnsystem/push").json()["enabled"] is False
        assert client.post("/api/warnsystem/push/subscribe", json=Browser().subscription()).status_code == 404
        assert 'id="push-btn"' not in client.get("/warnsystem").text


def test_quiet_hours(monkeypatch):
    from datetime import datetime
    monkeypatch.setattr(push, "QUIET_START", 22)
    monkeypatch.setattr(push, "QUIET_END", 7)
    assert push.is_quiet(datetime(2026, 12, 11, 23)) and push.is_quiet(datetime(2026, 12, 11, 6))
    assert not push.is_quiet(datetime(2026, 12, 11, 7)) and not push.is_quiet(datetime(2026, 12, 11, 21))


def test_vapid_key_is_kept(tmp_path, service):
    app = make_app(tmp_path, service)
    with TestClient(app):
        key1 = app.state.push_sender.vapid.public_key
    with TestClient(app):
        assert app.state.push_sender.vapid.public_key == key1


def test_message_names_the_wet_start():
    now = {"probability": 0.03, "hour": "2026-12-13T15:00+01:00",
           "hall": {"temperature": 4.4, "humidity": 91.0}}
    s = {"available": True, "now": now,
         "rest_of_today": {"probability": 0.88, "peak": "2026-12-13T22:00+01:00", "measured": False,
                           "wet_from": "2026-12-13T18:00+01:00"}}
    msg = push.message_for(push.track_status(s))
    assert msg["body"].startswith("Wahrscheinlich nass ab ca. 18 Uhr. Höchster Wert heute gegen 22:00 Uhr")
