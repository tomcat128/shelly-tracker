"""Push notifications for the early warning (Web Push, RFC 8030/8291/8292).

Visitors of /warnsystem can subscribe in the browser. A background job checks the
assessment every few minutes and notifies a subscriber when the status of the track
gets worse and reaches the level the subscriber chose ("möglicherweise nass" or higher):

- status = the higher of "now" and the rest of today (until 22 Uhr, warn.DAY_HOURS, measured + forecast);
- each level is announced at most once per day and subscriber; a higher level later that
  day is announced again, a lower one is not (no flapping around a threshold);
- no notifications at night (QUIET_START-QUIET_END); a raised level is sent in the morning.

Web Push is implemented here with `cryptography` (already a dependency): VAPID (ES256 JWT)
and the aes128gcm payload encryption. The VAPID key is created on first use and kept in
the database (table app_settings).
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import httpx
from cryptography.hazmat.primitives import hashes, hmac, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from . import warn
from .db import AppSetting, PushSubscription, utcnow

log = logging.getLogger(__name__)

LEVEL_RANK = {"low": 0, "possible": 1, "likely": 2, "high": 3}
SUBSCRIBE_LEVELS = ("possible", "likely", "high")
MAX_SUBSCRIPTIONS = 1000
MAX_FAILURES = 3  # remove a subscription after this many failed sends in a row
CHECK_EVERY = 600  # s
FIRST_CHECK_DELAY = 120  # s after start
QUIET_START, QUIET_END = 22, 7  # local hours without notifications
TTL = 6 * 3600  # s the push service keeps an undelivered message
RECORD_SIZE = 4096

# Push services of the browsers. Only these receive requests (no arbitrary URLs from clients).
PUSH_HOSTS = ("fcm.googleapis.com", "push.services.mozilla.com", "notify.windows.com",
              "push.apple.com")


# -- encoding helpers ----------------------------------------------------------------
def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def b64u_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _hmac(key: bytes, data: bytes) -> bytes:
    h = hmac.HMAC(key, hashes.SHA256())
    h.update(data)
    return h.finalize()


def _public_bytes(key: ec.EllipticCurvePublicKey) -> bytes:
    return key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


# -- VAPID ---------------------------------------------------------------------------
class Vapid:
    def __init__(self, private_key: ec.EllipticCurvePrivateKey, subject: str):
        self.key = private_key
        self.subject = subject
        self.public_key = b64u(_public_bytes(private_key.public_key()))

    @classmethod
    def load(cls, session_factory: sessionmaker, subject: str = "") -> "Vapid":
        """Key from the database; created and stored on first use. Without a configured
        subject the one stored by remember_subject() is used."""
        with session_factory() as session:
            if not subject:
                row = session.get(AppSetting, "vapid_subject")
                subject = row.value if row else ""
            row = session.get(AppSetting, "vapid_private_key")
            if row is None:
                key = ec.generate_private_key(ec.SECP256R1())
                pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()).decode()
                session.add(AppSetting(key="vapid_private_key", value=pem))
                session.commit()
                log.info("Push: created a new VAPID key")
            else:
                key = serialization.load_pem_private_key(row.value.encode(), password=None)
        return cls(key, subject)

    def remember_subject(self, session_factory: sessionmaker, page_url: str) -> None:
        """Use the URL of the warning page as contact if none is configured."""
        if self.subject or not page_url.startswith("https://"):
            return
        self.subject = page_url
        with session_factory() as session:
            session.merge(AppSetting(key="vapid_subject", value=page_url))
            session.commit()

    def authorization(self, endpoint: str) -> str:
        parts = urlsplit(endpoint)
        claims = {"aud": f"{parts.scheme}://{parts.netloc}", "exp": int(time.time()) + 12 * 3600}
        if self.subject:
            claims["sub"] = self.subject
        header = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
        body = b64u(json.dumps(claims, separators=(",", ":")).encode())
        signing_input = f"{header}.{body}".encode()
        r, s = decode_dss_signature(self.key.sign(signing_input, ec.ECDSA(hashes.SHA256())))
        signature = b64u(r.to_bytes(32, "big") + s.to_bytes(32, "big"))
        return f"vapid t={header}.{body}.{signature}, k={self.public_key}"


# -- payload encryption (RFC 8291, aes128gcm) ----------------------------------------
def encrypt(payload: bytes, p256dh: str, auth: str, salt: bytes | None = None,
            server_key: ec.EllipticCurvePrivateKey | None = None) -> bytes:
    ua_public = b64u_decode(p256dh)
    auth_secret = b64u_decode(auth)
    server_key = server_key or ec.generate_private_key(ec.SECP256R1())
    as_public = _public_bytes(server_key.public_key())
    shared = server_key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public))
    salt = salt or os.urandom(16)

    prk_key = _hmac(auth_secret, shared)
    ikm = _hmac(prk_key, b"WebPush: info\x00" + ua_public + as_public + b"\x01")
    prk = _hmac(salt, ikm)
    cek = _hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16]
    nonce = _hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12]
    if len(payload) + 17 > RECORD_SIZE:
        raise ValueError("push payload too large")
    ciphertext = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)
    header = salt + RECORD_SIZE.to_bytes(4, "big") + bytes([len(as_public)]) + as_public
    return header + ciphertext


def valid_subscription(endpoint: str, p256dh: str, auth: str) -> str | None:
    """Reason why a subscription is not accepted, or None."""
    if not isinstance(endpoint, str) or len(endpoint) > 1024:
        return "Ungültiger Endpunkt"
    parts = urlsplit(endpoint)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not any(host == h or host.endswith("." + h) for h in PUSH_HOSTS):
        return "Unbekannter Push-Dienst"
    try:
        key = b64u_decode(p256dh)
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), key)
        if len(b64u_decode(auth)) != 16:
            raise ValueError
    except Exception:  # noqa: BLE001
        return "Ungültige Schlüssel"
    return None


def subscription_id(endpoint: str) -> str:
    return hashlib.sha256(endpoint.encode()).hexdigest()


# -- sending -------------------------------------------------------------------------
class Sender:
    """Sends encrypted messages to the browsers' push services."""

    def __init__(self, vapid: Vapid, transport: httpx.BaseTransport | None = None):
        self.vapid = vapid
        self._client = httpx.Client(timeout=15, transport=transport)

    def close(self) -> None:
        self._client.close()

    def send(self, sub: PushSubscription, message: dict, urgency: str = "normal") -> int:
        """HTTP status of the push service (0 on a network error)."""
        body = encrypt(json.dumps(message, ensure_ascii=False).encode(), sub.p256dh, sub.auth)
        try:
            resp = self._client.post(sub.endpoint, content=body, headers={
                "Authorization": self.vapid.authorization(sub.endpoint),
                "Content-Encoding": "aes128gcm",
                "Content-Type": "application/octet-stream",
                "TTL": str(TTL),
                "Urgency": urgency,
            })
        except httpx.HTTPError as exc:
            log.warning("Push: sending failed: %s", exc)
            return 0
        if resp.status_code >= 400:
            log.warning("Push: %s answered %d %s", urlsplit(sub.endpoint).hostname, resp.status_code,
                        resp.text[:200])
        return resp.status_code

    def deliver(self, session, sub: PushSubscription, message: dict, urgency: str = "normal") -> bool:
        """Send and keep the subscription list clean. Caller commits."""
        status = self.send(sub, message, urgency)
        if status in (404, 410):  # subscription expired or revoked
            session.delete(sub)
            return False
        if not 200 <= status < 300:
            sub.failures += 1
            if sub.failures >= MAX_FAILURES:
                session.delete(sub)
            return False
        sub.failures = 0
        return True


# -- what to announce ----------------------------------------------------------------
def track_status(s: dict) -> dict | None:
    """Status of the track for notifications: the higher of now and the rest of today."""
    if not s.get("available"):
        return None
    now, today = s["now"], s.get("rest_of_today")
    if today and today["probability"] > now["probability"]:
        p, when, measured = today["probability"], today["peak"], today["measured"]
        wet_from = today.get("wet_from")
    else:
        p, when, measured, wet_from = now["probability"], now["hour"], True, None
    key, label = warn.level(p)
    return {"level": key, "label": label, "probability": p, "peak": when, "measured": measured,
            "wet_from": wet_from, "now": now}


def message_for(status: dict) -> dict:
    pct = f"{round(status['probability'] * 100)} %"
    title = f"Bahn {status['label']} ({pct})"
    now = status["now"]
    if status["peak"] == now["hour"] or status["measured"]:
        body = f"Jetzt {round(now['probability'] * 100)} %"
    else:
        body = f"Höchster Wert heute gegen {status['peak'][11:16]} Uhr (Vorhersage), jetzt {round(now['probability'] * 100)} %"
        if status.get("wet_from") and status["wet_from"] > now["hour"]:
            body = f"Wahrscheinlich nass ab ca. {int(status['wet_from'][11:13])} Uhr. " + body
    hall = now["hall"]
    temp = f"{hall['temperature']:.1f}".replace(".", ",").replace("-", "−")
    body += f". Halle {temp} °C, {hall['humidity']:.0f} % Luftfeuchte."
    return {"title": title, "body": body, "level": status["level"], "tag": "warnsystem"}


def due(sub: PushSubscription, status_level: str, day: str) -> bool:
    rank = LEVEL_RANK[status_level]
    if rank < LEVEL_RANK.get(sub.min_level, 1):
        return False
    if sub.notified_day != day:
        return True
    return rank > LEVEL_RANK.get(sub.notified_level or "low", 0)


class Notifier:
    """Checks the early warning every CHECK_EVERY seconds and sends due notifications."""

    def __init__(self, settings, session_factory: sessionmaker, tz: ZoneInfo, forecast, sender: Sender):
        self.settings = settings
        self.session_factory = session_factory
        self.tz = tz
        self.forecast = forecast
        self.sender = sender
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self.last_run: datetime | None = None
        self.last_error: str | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="push-notifier", daemon=True)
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
        """Send due notifications. Returns the number sent."""
        with self._lock:
            try:
                return self._check(now)
            except Exception as exc:  # noqa: BLE001 - keep the job alive
                self.last_error = str(exc)
                log.exception("Push check failed: %s", exc)
                return 0
            finally:
                self.last_run = utcnow()

    def _check(self, now: datetime | None) -> int:
        now = now or utcnow()
        local = now.replace(tzinfo=timezone.utc).astimezone(self.tz)
        if is_quiet(local):
            return 0
        with self.session_factory() as session:
            if not session.scalar(select(func.count()).select_from(PushSubscription)):
                return 0
            s = warn.summary(warn.assess(session, self.settings, self.tz, self.forecast, now=now), self.tz)
            status = track_status(s)
            if status is None or status["level"] == "low":
                return 0
            day = local.date().isoformat()
            message = message_for(status)
            urgency = "high" if status["level"] in ("likely", "high") else "normal"
            sent = 0
            for sub in session.scalars(select(PushSubscription)).all():
                if not due(sub, status["level"], day):
                    continue
                if self.sender.deliver(session, sub, message, urgency):
                    sub.notified_day, sub.notified_level = day, status["level"]
                    sent += 1
            session.commit()
        if sent:
            log.info("Push: %d notification(s) sent (%s)", sent, status["level"])
        return sent


def is_quiet(now_local: datetime) -> bool:
    return now_local.hour >= QUIET_START or now_local.hour < QUIET_END

