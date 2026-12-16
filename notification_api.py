# ========================================
# MOORE FAMILY HUB - NOTIFICATION API
# ========================================

from flask import Blueprint, jsonify, request

from notification_engine import (
    get_public_key,
    save_subscription,
    remove_subscription,
    send_notification,
    validate_subscription
)


notification_api = Blueprint(
    "notification_api",
    __name__,
    url_prefix="/api/notifications"
)

TRUSTED_ORIGIN = (
    "https://raspberrypi.taildf0808.ts.net"
)


@notification_api.before_request
def protect_notification_api():

    if request.method == "POST":

        if request.headers.get("Origin") != TRUSTED_ORIGIN:
            return jsonify({
                "error": "Untrusted origin"
            }), 403

        if not request.is_json:
            return jsonify({
                "error": "JSON required"
            }), 415

        if (
            request.content_length is None
            or request.content_length > 8192
        ):
            return jsonify({
                "error": "Invalid request size"
            }), 413


@notification_api.after_request
def prevent_caching(response):

    response.headers["Cache-Control"] = "no-store"

    return response


@notification_api.get("/public-key")
def public_key():

    return jsonify({
        "publicKey": get_public_key()
    })


@notification_api.post("/subscribe")
def subscribe():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid request"
        }), 400

    try:

        save_subscription(
            data.get("subscription"),
            data.get("device_name") or "Family device"
        )

    except (ValueError, TypeError):

        return jsonify({
            "error": "Invalid push subscription"
        }), 400

    return jsonify({
        "success": True,
        "message": "Notifications enabled"
    })


@notification_api.post("/unsubscribe")
def unsubscribe():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid request"
        }), 400

    subscription = data.get("subscription")

    try:
        validate_subscription(subscription)
    except (ValueError, TypeError):
        return jsonify({
            "error": "Invalid subscription"
        }), 400

    remove_subscription(subscription["endpoint"])

    return jsonify({
        "success": True
    })


@notification_api.post("/test")
def test_notification():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid request"
        }), 400

    subscription = data.get("subscription")

    try:
        validate_subscription(subscription)
    except (ValueError, TypeError):
        return jsonify({
            "error": "Invalid subscription"
        }), 400

    result = send_notification(
        endpoint=subscription["endpoint"],
        title="Moore Family Hub",
        body="Success! Your Family Hub notifications are working.",
        tag="family-hub-test"
    )

    return jsonify(result), (
        200 if result["success"] else 502
    )



# DEVICE AUTHORIZATION AND RATE LIMITING

import hmac
import json
import time
import threading

from contextlib import closing
from notification_engine import connect, init_notifications

_test_times = {}
_test_lock = threading.Lock()


def owns_subscription(subscription):

    init_notifications()

    with closing(connect()) as db:

        row = db.execute(
            "SELECT subscription FROM subscriptions "
            "WHERE endpoint = ? AND enabled = 1",
            (subscription["endpoint"],)
        ).fetchone()

    if row is None:
        return False

    stored = json.loads(row["subscription"])

    return all(
        hmac.compare_digest(
            stored["keys"][key].encode(),
            subscription["keys"][key].encode()
        )
        for key in ("p256dh", "auth")
    )


@notification_api.before_request
def protect_registered_devices():

    if request.method != "POST":
        return

    route = request.path.rsplit("/", 1)[-1]

    if route not in (
        "subscribe",
        "test",
        "unsubscribe",
        "preferences",
        "save-preferences"
    ):
        return

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return

    subscription = data.get("subscription")

    try:
        validate_subscription(subscription)
    except (ValueError, TypeError):
        return

    if route == "subscribe":

        init_notifications()

        with closing(connect()) as db:
            existing = db.execute(
                "SELECT id FROM subscriptions "
                "WHERE endpoint = ?",
                (subscription["endpoint"],)
            ).fetchone()

        if existing and not owns_subscription(subscription):
            return jsonify(
                error="Subscription authorization failed"
            ), 403

        return

    if not owns_subscription(subscription):
        return jsonify(
            error="Device not authorized or registered"
        ), 403

    if route == "test":

        endpoint = subscription["endpoint"]
        now = time.monotonic()

        with _test_lock:

            expired = [
                key for key, stamp in _test_times.items()
                if now - stamp >= 30
            ]

            for key in expired:
                del _test_times[key]

            if endpoint in _test_times:
                return jsonify(
                    error="Wait 30 seconds between test notifications."
                ), 429

            _test_times[endpoint] = now


# INDIVIDUAL DEVICE NOTIFICATION PREFERENCES

def authorized_preference_device(db, subscription):

    validate_subscription(subscription)

    row = db.execute("""
        SELECT id, device_name, subscription
        FROM subscriptions
        WHERE endpoint = ?
          AND enabled = 1
    """, (subscription["endpoint"],)).fetchone()

    if row is None:
        raise PermissionError("Device not registered")

    stored = json.loads(row["subscription"])

    if not all(
        hmac.compare_digest(
            stored["keys"][key].encode(),
            subscription["keys"][key].encode()
        )
        for key in ("p256dh", "auth")
    ):
        raise PermissionError(
            "Subscription authorization failed"
        )

    return row


def preference_request(save=False):

    from notification_preferences import (
        get_preferences,
        save_preferences
    )

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify(error="Invalid request"), 400

    subscription = data.get("subscription")

    try:

        init_notifications()

        with closing(connect()) as db:

            db.execute("BEGIN IMMEDIATE")

            device = authorized_preference_device(
                db, subscription
            )

            if save:

                preferences = save_preferences(
                    db,
                    device["id"],
                    data.get("preferences")
                )

            else:

                preferences = get_preferences(
                    db, device["id"]
                )

            db.commit()

            return jsonify(
                device_name=device["device_name"],
                preferences=preferences
            )

    except PermissionError as error:

        return jsonify(error=str(error)), 403

    except LookupError as error:

        return jsonify(error=str(error)), 404

    except (ValueError, TypeError) as error:

        return jsonify(error=str(error)), 400


@notification_api.post("/preferences")
def read_device_preferences():

    return preference_request()


@notification_api.post("/save-preferences")
def write_device_preferences():

    return preference_request(save=True)
