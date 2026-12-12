# -*- coding: utf-8 -*-

from flask import Flask, request
import requests

from database import get_fire_history
from config import CHANNEL_ACCESS_TOKEN

try:
    from config import MOMOGUARD_IP
except ImportError:
    MOMOGUARD_IP = 'localhost'


app = Flask(__name__)


# ==============================
# SYSTEM URL
# ==============================

HISTORY_URL = f"http://{MOMOGUARD_IP}:5001"
CAMERA_URL = f"http://{MOMOGUARD_IP}:5002"



# ==============================
# SEND MESSAGE TO LINE
# ==============================

def send_reply(reply_token, text):

    url = "https://api.line.me/v2/bot/message/reply"

    headers = {
        "Authorization": "Bearer " + CHANNEL_ACCESS_TOKEN,
        "Content-Type": "application/json"
    }


    body = {
        "replyToken": reply_token,
        "messages": [
            {
                "type": "text",
                "text": text
            }
        ]
    }


    response = requests.post(
        url,
        headers=headers,
        json=body
    )


    print("LINE STATUS:", response.status_code)



# ==============================
# WEBHOOK
# ==============================

@app.route("/callback", methods=["POST"])
def callback():

    print("WEBHOOK RECEIVED")


    data = request.get_json(
        silent=True
    )


    if data is None:

        return "OK", 200



    for event in data.get("events", []):


        if event.get("type") != "message":

            continue


        message = event.get(
            "message",
            {}
        )


        if message.get("type") != "text":

            continue



        msg = message.get(
            "text",
            ""
        ).strip().lower()



        print("USER:", msg)



        # --------------------------
        # HISTORY
        # --------------------------

        if msg == "history":


            try:

                history = get_fire_history()


                text = "MomoGuard Fire History\n\n"


                if not history:

                    text += "No fire event found"


                else:

                    for i,row in enumerate(history[:5],1):

                        text += (
                            f"{i}\n"
                            f"Time: {row[0]}\n"
                            f"Type: {row[1]}\n"
                            f"Confidence: {row[2]*100:.2f}%\n"
                            f"Status: {row[4]}\n\n"
                        )


                    text += (
                        "Dashboard:\n"
                        + HISTORY_URL
                    )


            except Exception as e:

                text = (
                    "Database Error\n"
                    + str(e)
                )



        # --------------------------
        # CAMERA
        # --------------------------

        elif msg == "camera":


            text = (
                "MomoGuard Live Camera\n\n"
                "Open:\n"
                + CAMERA_URL
            )



        # --------------------------
        # STATUS
        # --------------------------

        elif msg == "status":


            text = (
                "MomoGuard Status\n\n"
                "AI Detection : ONLINE\n"
                "Database : READY\n"
                "LINE Bot : ONLINE"
            )



        # --------------------------
        # DEFAULT
        # --------------------------

        else:


            text = (
                "MomoGuard Menu\n\n"
                "Commands:\n"
                "history\n"
                "camera\n"
                "status"
            )



        send_reply(
            event.get("replyToken"),
            text
        )



    return "OK",200




# ==============================
# START
# ==============================

if __name__ == "__main__":

    print(
        "MomoGuard LINE Webhook Start"
    )


    app.run(
        host="0.0.0.0",
        port=5000
    )