
# -*- coding: utf-8 -*-
"""MomoGuard LINE Bot."""

import os
import hmac
import hashlib
import base64
import logging

import requests
from flask import Flask, request, abort
from database import get_fire_history

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("momoguard.line")

# LINE credentials - do not put secrets in code
CHANNEL_SECRET = os.environ.get("LINE_CHANNEL_SECRET", "").strip()
CHANNEL_ACCESS_TOKEN = os.environ.get(
    "LINE_CHANNEL_ACCESS_TOKEN", ""
).strip()

# Compatibility with existing config.py
if not CHANNEL_ACCESS_TOKEN:
    try:
        from config import CHANNEL_ACCESS_TOKEN
    except ImportError:
        CHANNEL_ACCESS_TOKEN = ""

# Raspberry Pi IP (ค่าเริ่มต้นอ่านจาก config.py)
try:
    from config import MOMOGUARD_IP
except ImportError:
    MOMOGUARD_IP = 'localhost'

PI_IP = os.environ.get(
    "MOMOGUARD_IP", MOMOGUARD_IP
).strip()

DASHBOARD_URL = os.environ.get(
    "MOMOGUARD_DASHBOARD_URL",
    "http://" + PI_IP + ":5001"
).strip()

CAMERA_URL = os.environ.get(
    "MOMOGUARD_CAMERA_URL",
    "http://" + PI_IP + ":5002"
).strip()

BOT_VERSION = "MOMOGUARD-20261016"

# Thai text as Unicode escapes
CMD_EMERGENCY = "\u0e41\u0e08\u0e49\u0e07\u0e40\u0e2b\u0e15\u0e38"
CMD_CAMERA = "\u0e14\u0e39\u0e01\u0e25\u0e49\u0e2d\u0e07"
CMD_CAMERA_SHORT = "\u0e01\u0e25\u0e49\u0e2d\u0e07"
CMD_HISTORY = "\u0e1b\u0e23\u0e30\u0e27\u0e31\u0e15\u0e34"
CMD_STATUS = "\u0e15\u0e23\u0e27\u0e08\u0e44\u0e1f"

def verify_signature(body, signature):
    if not CHANNEL_SECRET:
        return False

    expected = base64.b64encode(
        hmac.new(
            CHANNEL_SECRET.encode("utf-8"),
            body,
            hashlib.sha256
        ).digest()
    ).decode("ascii")

    return hmac.compare_digest(
        expected, signature or ""
    )


def reply_line(reply_token, message):
    if not isinstance(message, dict):
        message = {
            "type": "text",
            "text": str(message)[:5000]
        }

    try:
        response = requests.post(
            "https://api.line.me/v2/bot/message/reply",
            headers={
                "Authorization": "Bearer " + CHANNEL_ACCESS_TOKEN,
                "Content-Type": "application/json"
            },
            json={
                "replyToken": reply_token,
                "messages": [message]
            },
            timeout=15
        )

        if not response.ok:
            log.error(
                "LINE API ERROR %s: %s",
                response.status_code,
                response.text[:1200]
            )
            return False

        log.info("LINE REPLY SUCCESS")
        return True

    except requests.RequestException:
        log.exception("LINE NETWORK ERROR")
        return False


def get_camera_message():
    return (
        "MomoGuard Live Camera\n\n"
        "\u0e01\u0e14\u0e25\u0e34\u0e07\u0e01\u0e4c"
        "\u0e40\u0e1e\u0e37\u0e48\u0e2d"
        "\u0e14\u0e39\u0e01\u0e25\u0e49\u0e2d\u0e07:\n"
        + CAMERA_URL
        + "\n\n"
        "Stop main.py and start camera.py first.\n"
        "Local network access required."
    )


def get_history_message():
    try:
        history = get_fire_history(limit=5)
    except Exception:
        log.exception("HISTORY ERROR")
        return "MomoGuard History\nUnable to load history."

    lines = ["MomoGuard History", ""]

    for i, row in enumerate(history or [], 1):
        try:
            timestamp = row[0]
            kind = row[1]
            confidence = row[2]
            status = row[4]

            pct = (
                "N/A"
                if confidence is None
                else "%.2f%%" % (float(confidence) * 100)
            )

            lines.extend([
                str(i),
                "Time: " + str(timestamp),
                "Type: " + str(kind),
                "Confidence: " + pct,
                "Status: " + str(status),
                ""
            ])

        except (IndexError, TypeError, ValueError):
            log.warning("Invalid history row: %r", row)

    if not history:
        lines.append("No history found.")

    return {
        "type": "flex",
        "altText": "MomoGuard History",
        "contents": {
            "type": "bubble",
            "body": {
                "type": "box",
                "layout": "vertical",
                "contents": [
                    {
                        "type": "text",
                        "text": "MomoGuard History",
                        "weight": "bold",
                        "size": "lg"
                    },
                    {
                        "type": "text",
                        "text": "\n".join(lines)[:3000],
                        "wrap": True,
                        "size": "sm"
                    }
                ]
            },
            "footer": {
                "type": "box",
                "layout": "vertical",
                "contents": [
                    {
                        "type": "button",
                        "style": "primary",
                        "action": {
                            "type": "uri",
                            "label": "Open Dashboard",
                            "uri": DASHBOARD_URL
                        }
                    }
                ]
            }
        }
    }


def get_emergency_message():
    return {
        "type": "flex",
        "altText": "MomoGuard Emergency: 199 / 1669",
        "contents": {
            "type": "bubble",
            "size": "mega",
            "body": {
                "type": "box",
                "layout": "vertical",
                "paddingAll": "18px",
                "spacing": "lg",
                "contents": [
                    {
                        "type": "text",
                        "text": (
                            "\U0001f6a8 MomoGuard "
                            + CMD_EMERGENCY
                        ),
                        "weight": "bold",
                        "size": "lg",
                        "color": "#111827",
                        "wrap": True
                    },
                    {
                        "type": "text",
                        "text": (
                            "\u0e40\u0e25\u0e37\u0e2d\u0e01"
                            "\u0e15\u0e34\u0e14\u0e15\u0e48\u0e2d"
                            "\u0e2b\u0e19\u0e48\u0e27\u0e22"
                            "\u0e07\u0e32\u0e19"
                            "\u0e09\u0e38\u0e01\u0e40\u0e09\u0e34\u0e19"
                        ),
                        "size": "sm",
                        "color": "#6B7280",
                        "wrap": True
                    },
                    {"type": "separator"},
                    {
                        "type": "button",
                        "style": "link",
                        "height": "sm",
                        "action": {
                            "type": "uri",
                            "label": (
                                "\U0001f525 "
                                "\u0e42\u0e17\u0e23"
                                "\u0e14\u0e31\u0e1a"
                                "\u0e40\u0e1e\u0e25\u0e34\u0e07 199"
                            ),
                            "uri": "tel:199"
                        }
                    },
                    {
                        "type": "button",
                        "style": "link",
                        "height": "sm",
                        "action": {
                            "type": "uri",
                            "label": (
                                "\U0001f691 "
                                "\u0e42\u0e17\u0e23"
                                "\u0e01\u0e39\u0e49\u0e0a\u0e35\u0e1e 1669"
                            ),
                            "uri": "tel:1669"
                        }
                    }
                ]
            }
        }
    }


def handle_command(message):
    msg = (message or "").strip().lower()

    if msg in (CMD_EMERGENCY, "emergency"):
        return get_emergency_message()

    if msg in (
        CMD_CAMERA,
        CMD_CAMERA_SHORT,
        "camera",
        "live"
    ):
        return get_camera_message()

    if msg in (CMD_HISTORY, "history"):
        return get_history_message()

    if msg in (CMD_STATUS, "status"):
        return (
            "MomoGuard Status\n"
            "LINE Bot: ONLINE\n"
            "AI Detection: NOT CHECKED\n"
            "Camera: NOT CHECKED"
        )

    return (
        "MomoGuard Commands\n\n"
        + CMD_EMERGENCY + "\n"
        + CMD_CAMERA + "\n"
        + CMD_HISTORY + "\n"
        + CMD_STATUS
    )


@app.route("/", methods=["GET"])
def health_check():
    return "MomoGuard LINE Bot " + BOT_VERSION, 200


@app.route("/callback", methods=["POST"])
def callback():
    body = request.get_data()

    signature = request.headers.get(
        "X-Line-Signature", ""
    )

    if not verify_signature(body, signature):
        abort(400, "Invalid LINE signature")

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        abort(400, "Invalid JSON")

    for event in data.get("events", []):
        kind = event.get("type")

        if kind == "message":
            message = event.get("message") or {}

            if message.get("type") != "text":
                continue

            user_text = message.get(
                "text", ""
            ).strip()

        elif kind == "postback":
            user_text = (
                (event.get("postback") or {})
                .get("data", "")
                .strip()
            )

        else:
            continue

        token = event.get("replyToken")

        if not token:
            continue

        log.info("WEBHOOK COMMAND: %r", user_text)
        reply_line(token, handle_command(user_text))

    return "OK", 200


if __name__ == "__main__":
    if not CHANNEL_SECRET:
        raise SystemExit(
            "LINE_CHANNEL_SECRET missing"
        )

    if not CHANNEL_ACCESS_TOKEN:
        raise SystemExit(
            "LINE_CHANNEL_ACCESS_TOKEN missing"
        )

    print(
        "MOMOGUARD LINE BOT START",
        BOT_VERSION,
        flush=True
    )
    print("Camera:", CAMERA_URL, flush=True)
    print("Dashboard:", DASHBOARD_URL, flush=True)

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        use_reloader=False
    )
