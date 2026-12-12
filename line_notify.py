# -*- coding: utf-8 -*-

import requests

from datetime import datetime, timezone, timedelta

from config import CHANNEL_ACCESS_TOKEN, USER_ID


LINE_URL = "https://api.line.me/v2/bot/message/push"


# =====================================================
# RISK LEVEL
# =====================================================

def get_risk_level(confidence):

    percent = confidence * 100

    if percent >= 80:
        return "HIGH"

    elif percent >= 60:
        return "MEDIUM"

    else:
        return "LOW"



# =====================================================
# DETECT TYPE FORMAT
# =====================================================

def format_detect_type(detect_type):

    text = str(detect_type).upper()


    if "FIRE" in text:

        return "FIRE DETECTED"


    elif "SMOKE" in text:

        return "SMOKE DETECTED"


    else:

        return "ABNORMAL DETECTED"



# =====================================================
# SEND FIRE / SMOKE ALERT
# =====================================================

def send_line_fire(

        confidence,

        image_url,

        detect_type

):


    thai_time = datetime.now(

        timezone(

            timedelta(hours=7)

        )

    )


    time_now = thai_time.strftime(

        "%d/%m/%Y %H:%M:%S"

    )


    risk = get_risk_level(

        confidence

    )


    confidence_percent = confidence * 100


    event = format_detect_type(

        detect_type

    )



    message = (

        "MomoGuard Alert\n\n"

        f"Time: {time_now}\n"

        f"Status: {event}\n"

        f"Risk Level: {risk}\n"

        f"Confidence: {confidence_percent:.1f}%\n\n"

        "Please check the area immediately."

    )



    headers = {


        "Authorization":

            "Bearer " + CHANNEL_ACCESS_TOKEN,


        "Content-Type":

            "application/json"

    }



    messages = [


        {

            "type": "text",

            "text": message

        }

    ]



    if image_url:


        messages.append(

            {

                "type": "image",

                "originalContentUrl": image_url,

                "previewImageUrl": image_url

            }

        )



    payload = {


        "to": USER_ID,


        "messages": messages

    }



    try:


        response = requests.post(

            LINE_URL,

            headers=headers,

            json=payload,

            timeout=15

        )


        print(

            "LINE ALERT:",

            response.status_code

        )


        print(

            response.text

        )


        return response.status_code == 200



    except Exception as e:


        print(

            "LINE ALERT ERROR:",

            e

        )


        return False




# =====================================================
# SEND SYSTEM START MESSAGE
# =====================================================

def send_line_start(message):


    headers = {


        "Authorization":

            "Bearer " + CHANNEL_ACCESS_TOKEN,


        "Content-Type":

            "application/json"

    }



    payload = {


        "to": USER_ID,


        "messages": [


            {


                "type": "text",

                "text": message

            }

        ]

    }



    try:


        response = requests.post(

            LINE_URL,

            headers=headers,

            json=payload,

            timeout=15

        )


        print(

            "LINE START:",

            response.status_code

        )


        print(

            response.text

        )


        return response.status_code == 200



    except Exception as e:


        print(

            "LINE START ERROR:",

            e

        )


        return False