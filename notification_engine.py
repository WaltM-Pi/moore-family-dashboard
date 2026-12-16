# ========================================
# MOORE FAMILY HUB - NOTIFICATION ENGINE
# ========================================

import json
import sqlite3

from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit
from pywebpush import webpush, WebPushException


CONFIG_DIR = (
    Path.home() / ".config" / "moore-family-hub"
)

DB_PATH = CONFIG_DIR / "notifications.db"
PRIVATE_KEY = CONFIG_DIR / "vapid_private.pem"
PUBLIC_KEY = CONFIG_DIR / "vapid_public.txt"

VAPID_SUBJECT = (
    "https://raspberrypi.taildf0808.ts.net"
)


def connect():

    CONFIG_DIR.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700
    )

    connection = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    return connection


def init_notifications():

    with connect() as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                endpoint TEXT NOT NULL UNIQUE,
                subscription TEXT NOT NULL,
                device_name TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

    DB_PATH.chmod(0o600)


def get_public_key():

    return PUBLIC_KEY.read_text().strip()


def validate_subscription(subscription):

    if not isinstance(subscription, dict):
        raise ValueError("Invalid subscription.")

    endpoint = subscription.get("endpoint", "")
    keys = subscription.get("keys", {})

    if not isinstance(endpoint, str):
        raise ValueError("Invalid endpoint.")

    parsed = urlsplit(endpoint)
    host = parsed.hostname or ""

    allowed_hosts = {
        "fcm.googleapis.com",
        "updates.push.services.mozilla.com",
        "web.push.apple.com"
    }

    allowed = (
        host in allowed_hosts
        or host.endswith(".push.apple.com")
        or host.endswith(".notify.windows.com")
    )

    if (
        parsed.scheme != "https"
        or not allowed
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
        or len(endpoint) > 4096
    ):
        raise ValueError("Unsupported push endpoint.")

    if not isinstance(keys, dict):
        raise ValueError("Invalid subscription keys.")

    for name in ("p256dh", "auth"):

        value = keys.get(name)

        if (
            not isinstance(value, str)
            or not value
            or len(value) > 256
        ):
            raise ValueError("Invalid encryption keys.")


def save_subscription(subscription, device_name):

    validate_subscription(subscription)

    device_name = str(device_name).strip()[:80]

    if not device_name:
        device_name = "Family device"

    now = datetime.now(timezone.utc).isoformat()

    init_notifications()

    with connect() as db:

        db.execute("""
            INSERT INTO subscriptions (
                endpoint,
                subscription,
                device_name,
                enabled,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, 1, ?, ?)

            ON CONFLICT(endpoint) DO UPDATE SET
                subscription = excluded.subscription,
                device_name = excluded.device_name,
                enabled = 1,
                updated_at = excluded.updated_at
        """, (
            subscription["endpoint"],
            json.dumps(subscription),
            device_name,
            now,
            now
        ))


def remove_subscription(endpoint):

    init_notifications()

    with connect() as db:

        db.execute(
            "DELETE FROM subscriptions WHERE endpoint = ?",
            (endpoint,)
        )


def send_notification(endpoint, title, body, tag=None):

    init_notifications()

    with connect() as db:

        row = db.execute("""
            SELECT subscription
            FROM subscriptions
            WHERE endpoint = ?
            AND enabled = 1
        """, (endpoint,)).fetchone()

    if row is None:
        return {
            "success": False,
            "error": "Device not registered"
        }

    subscription = json.loads(row["subscription"])

    validate_subscription(subscription)

    payload = {
        "title": str(title)[:100],
        "body": str(body)[:500]
    }

    if tag:
        payload["tag"] = str(tag)[:100]

    try:

        webpush(
            subscription_info=subscription,
            data=json.dumps(payload),
            vapid_private_key=str(PRIVATE_KEY),
            vapid_claims={
                "sub": VAPID_SUBJECT
            },
            ttl=300,
            timeout=15
        )

        return {"success": True}

    except WebPushException as error:

        status = (
            error.response.status_code
            if error.response is not None
            else None
        )

        if status in (404, 410):
            remove_subscription(endpoint)

        return {
            "success": False,
            "status": status,
            "error": "Push delivery failed"
        }

    except Exception:

        return {
            "success": False,
            "error": "Notification delivery unavailable"
        }

