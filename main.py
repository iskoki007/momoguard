# -*- coding: utf-8 -*-

import os
import cv2
import time
import threading
import numpy as np
import onnxruntime as ort

from collections import deque
from datetime import datetime, timezone, timedelta

from flask import Flask, Response, jsonify

from cloudinary_upload import upload_image

from line_notify import (
    send_line_fire,
    send_line_start
)

from database import save_event



# =====================================================
# FLASK
# =====================================================

app = Flask(__name__)


# =====================================================
# CONFIG
# =====================================================

MODEL_PATH = "best.onnx"

CONF_THRESHOLD = 0.18

ALERT_INTERVAL = 20

SAVE_DIR = "detection"

os.makedirs(
    SAVE_DIR,
    exist_ok=True
)


# =====================================================
# CLASS
# =====================================================

SMOKE_CLASS_ID = 0
FIRE_CLASS_ID = 1



# =====================================================
# GLOBAL
# =====================================================

session = None

input_name = None


latest_frame = None

frame_lock = threading.Lock()

# =====================================================
# SEPARATE DETECTION CAMERA
# main.py = AI Detection camera
# camera_service.py = Live Stream camera
# =====================================================

detect_camera = None


def open_detection_camera():

    global detect_camera


    devices = [
        "/dev/video0",
        "/dev/video1",
        "/dev/video2",
        "/dev/video3",
        "/dev/video4"
    ]


    for device in devices:

        print("TRY DETECTION CAMERA:", device)

        cap = cv2.VideoCapture(
            device,
            cv2.CAP_V4L2
        )


        if cap.isOpened():

            cap.set(
                cv2.CAP_PROP_FOURCC,
                cv2.VideoWriter_fourcc(
                    'M','J','P','G'
                )
            )

            cap.set(
                cv2.CAP_PROP_FRAME_WIDTH,
                640
            )

            cap.set(
                cv2.CAP_PROP_FRAME_HEIGHT,
                480
            )

            cap.set(
                cv2.CAP_PROP_FPS,
                30
            )


            ret, frame = cap.read()


            if ret:

                detect_camera = cap

                print(
                    "DETECTION CAMERA FOUND:",
                    device
                )

                return True


        cap.release()


    print("DETECTION CAMERA OPEN FAILED")

    return False



def get_detection_frame():

    if detect_camera is None:
        return None

    ret, frame = detect_camera.read()

    if not ret:
        print("DETECTION CAMERA READ FAILED")
        return None

    return frame




running = True


fire_status = "NORMAL"

last_detect_type = "NONE"

last_best_conf = 0.0

last_box = None


last_alert_time = 0


detection_history = deque(
    maxlen=3
)


history_buffer = deque(
    maxlen=50
)


system_status = {

    "camera": False,

    "model": False,

    "status": "STARTING",

    "type": "NONE",

    "confidence": 0

}


# =====================================================
# LOAD MODEL
# =====================================================


def load_model():

    global session
    global input_name


    try:

        session = ort.InferenceSession(

            MODEL_PATH,

            providers=[
                "CPUExecutionProvider"
            ]

        )


        input_name = session.get_inputs()[0].name


        system_status["model"] = True


        print(
            "ONNX MODEL LOADED"
        )


    except Exception as e:


        print(
            "MODEL LOAD ERROR:",
            e
        )



# =====================================================
# TIME
# =====================================================


def thai_time():

    return datetime.now(

        timezone(

            timedelta(hours=7)

        )

    )
# =====================================================
# PREPROCESS
# =====================================================


def preprocess(frame):

    img = cv2.resize(
        frame,
        (640,640)
    )


    img = cv2.cvtColor(
        img,
        cv2.COLOR_BGR2RGB
    )


    img = img.transpose(
        2,
        0,
        1
    )


    img = np.expand_dims(
        img,
        axis=0
    )


    img = img.astype(
        np.float32
    ) / 255.0


    return img





# =====================================================
# BOX CONVERSION
# =====================================================


def convert_box(
        x,
        y,
        w,
        h,
        frame_width,
        frame_height
):


    scale_x = frame_width / 640

    scale_y = frame_height / 640



    x1 = int(
        (x - w/2) * scale_x
    )

    y1 = int(
        (y - h/2) * scale_y
    )

    x2 = int(
        (x + w/2) * scale_x
    )

    y2 = int(
        (y + h/2) * scale_y
    )


    x1 = max(
        0,
        min(x1, frame_width-1)
    )

    y1 = max(
        0,
        min(y1, frame_height-1)
    )

    x2 = max(
        0,
        min(x2, frame_width-1)
    )

    y2 = max(
        0,
        min(y2, frame_height-1)
    )


    return (
        x1,
        y1,
        x2,
        y2
    )





# =====================================================
# DRAW BOX
# =====================================================


def draw_detection_box(
        frame,
        box,
        confidence,
        detect_type
):


    if box is None:

        return



    x1,y1,x2,y2 = box



    cv2.rectangle(
        frame,
        (x1,y1),
        (x2,y2),
        (0,0,255),
        3
    )


    text = (
        f"{detect_type} "
        f"{confidence*100:.1f}%"
    )


    cv2.putText(

        frame,

        text,

        (
            x1,
            max(30,y1-10)
        ),

        cv2.FONT_HERSHEY_SIMPLEX,

        0.7,

        (0,0,255),

        2

    )





# =====================================================
# AI DETECTION
# =====================================================


def detect_fire(frame):


    tensor = preprocess(frame)



    outputs = session.run(

        None,

        {

            input_name:
            tensor

        }

    )


    output = np.squeeze(
        outputs[0]
    )



    if output.ndim == 2 and output.shape[0] < output.shape[1]:

        output = output.T



    h,w = frame.shape[:2]



    best_conf = 0

    best_box = None

    best_type = "NONE"



    boxes = []

    scores = []

    types = []



    for det in output:


        if len(det) < 6:

            continue



        x,y,bw,bh = det[:4]


        class_score = det[4:]



        class_id = int(
            np.argmax(class_score)
        )


        confidence = float(
            class_score[class_id]
        )



        if confidence < CONF_THRESHOLD:

            continue



        if class_id == FIRE_CLASS_ID:

            detect_type = "FIRE"


        elif class_id == SMOKE_CLASS_ID:

            detect_type = "SMOKE"


        else:

            continue



        x1,y1,x2,y2 = convert_box(

            x,
            y,
            bw,
            bh,
            w,
            h

        )


        box_w = x2-x1

        box_h = y2-y1



        if box_w < 5 or box_h < 5:

            continue



        boxes.append(

            [
                x1,
                y1,
                box_w,
                box_h
            ]

        )


        scores.append(
            confidence
        )


        types.append(
            detect_type
        )



    if len(boxes) == 0:


        return (

            False,

            0,

            None,

            "NONE"

        )



    index = int(
        np.argmax(scores)
    )


    box = boxes[index]


    return (

        True,

        scores[index],

        (

            box[0],

            box[1],

            box[0]+box[2],

            box[1]+box[3]

        ),

        types[index]

    )





# =====================================================
# CAMERA THREAD
# =====================================================


def camera_worker():


    global latest_frame



    print(
        "CAMERA THREAD START"
    )



    while running:


        frame = get_detection_frame()



        if frame is None:

            time.sleep(0.1)

            continue



        with frame_lock:

            latest_frame = frame.copy()



        time.sleep(0.03)
# =====================================================
# SAVE EVENT + ALERT
# =====================================================


def send_fire_alert(
        frame,
        box,
        confidence,
        detect_type
):


    img = frame.copy()



    draw_detection_box(
        img,
        box,
        confidence,
        detect_type
    )



    cv2.putText(
        img,
        f"{detect_type} DETECTED",
        (20,40),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (0,0,255),
        3
    )



    filename = (
        datetime.now()
        .strftime(
            "detect_%Y%m%d_%H%M%S.jpg"
        )
    )


    image_path = os.path.join(
        SAVE_DIR,
        filename
    )



    saved = cv2.imwrite(
        image_path,
        img
    )



    if not saved:

        print(
            "IMAGE SAVE FAILED"
        )

        return False



    image_url = image_path



    # =============================
    # CLOUDINARY
    # =============================

    try:

        image_url = upload_image(
            image_path
        )


        print(
            "IMAGE UPLOADED"
        )


    except Exception as e:

        print(
            "UPLOAD ERROR:",
            e
        )



    # =============================
    # DATABASE
    # =============================

    try:

        save_event(

            confidence=confidence,

            image_url=image_url,

            event_type=detect_type

        )


        print(
            "DATABASE SAVED"
        )


    except Exception as e:


        print(

            "DATABASE ERROR:",

            e

        )



    # =============================
    # LINE
    # =============================

    try:


        send_line_fire(

            confidence,

            image_url,

            detect_type

        )


        print(
            "LINE ALERT SENT"
        )


    except Exception as e:


        print(
            "LINE ERROR:",
            e
        )



    return True





# =====================================================
# DETECTION LOOP
# =====================================================


def detection_loop():

    global latest_frame
    global fire_status
    global last_box
    global last_best_conf
    global last_detect_type
    global last_alert_time


    frame_count = 0



    while running:


        with frame_lock:


            if latest_frame is None:

                time.sleep(0.1)

                continue



            frame = latest_frame.copy()



        frame_count += 1



        detected = False



        if frame_count % 1 == 0:



            try:


                detected, confidence, box, detect_type = detect_fire(

                    frame

                )



            except Exception as e:


                print(
                    "AI ERROR:",
                    e
                )


                detected = False



        if detected:


            detection_history.append(1)



            last_box = box

            last_best_conf = confidence

            last_detect_type = detect_type



            system_status["type"] = detect_type

            system_status["confidence"] = round(
                confidence,
                3
            )


        else:


            detection_history.append(0)



        hits = sum(
            detection_history
        )



        # =========================
        # CONFIRM STATUS
        # =========================


        if hits >= 1:


            fire_status = "DETECTED"



        else:


            fire_status = "NORMAL"



            last_box = None

            last_best_conf = 0

            last_detect_type = "NONE"





        system_status["status"] = fire_status



        # =========================
        # SEND ALERT
        # =========================


        if (

            fire_status == "DETECTED"

            and

            last_box is not None

        ):


            now = time.time()



            if now - last_alert_time >= ALERT_INTERVAL:


                send_fire_alert(

                    frame,

                    last_box,

                    last_best_conf,

                    last_detect_type

                )


                last_alert_time = now





        # Draw box for live view


        if last_box is not None:


            draw_detection_box(

                frame,

                last_box,

                last_best_conf,

                last_detect_type

            )



        with frame_lock:


            latest_frame = frame.copy()



        time.sleep(0.03)
# =====================================================
# WEB STREAM
# =====================================================


def generate_frames():


    while True:


        with frame_lock:


            if latest_frame is None:

                time.sleep(0.1)

                continue


            frame = latest_frame.copy()



        ret, buffer = cv2.imencode(

            ".jpg",

            frame

        )


        if not ret:

            continue



        frame_bytes = buffer.tobytes()



        yield (

            b"--frame\r\n"

            b"Content-Type: image/jpeg\r\n\r\n"

            + frame_bytes

            + b"\r\n"

        )





# =====================================================
# DASHBOARD
# =====================================================


@app.route("/")

def home():


    return """

<!DOCTYPE html>

<html>


<head>

<title>MomoGuard Dashboard</title>


<style>

body{

background:#111;

color:white;

font-family:Arial;

text-align:center;

}


.card{

background:#222;

padding:20px;

margin:20px;

border-radius:15px;

}


img{

width:80%;

border-radius:10px;

}


</style>


</head>


<body>


<h1>MomoGuard Smoke & Fire Detection</h1>


<div class="card">


<h2>Status</h2>


<p id="status">

Loading...

</p>


<p id="type">

</p>


<p id="confidence">

</p>


</div>



<img src="/video_feed">



<script>


setInterval(()=>{


fetch("/status")

.then(r=>r.json())

.then(data=>{


document.getElementById("status").innerHTML =

"Status : " + data.status;


document.getElementById("type").innerHTML =

"Type : " + data.type;


document.getElementById("confidence").innerHTML =

"Confidence : " + data.confidence;



})


},1000);



</script>


</body>


</html>

"""





@app.route("/video_feed")

def video_feed():


    return Response(

        generate_frames(),

        mimetype=

        "multipart/x-mixed-replace; boundary=frame"

    )





@app.route("/status")

def status():


    return jsonify(system_status)





@app.route("/history")

def history():


    return jsonify(

        list(history_buffer)

    )





# =====================================================
# STARTUP LINE
# =====================================================


def send_startup_alert():


    now = thai_time().strftime(

        "%d/%m/%Y %H:%M:%S"

    )


    message = (

        "MomoGuard System Started\n"

        "Smoke & Fire Detection Ready\n"

        "Camera Connected\n"

        f"Time: {now}"

    )


    try:


        send_line_start(

            message

        )


        print(

            "STARTUP LINE SENT"

        )


    except Exception as e:


        print(

            "STARTUP LINE ERROR:",

            e

        )






# =====================================================
# START SYSTEM
# =====================================================


def start_system():


    print("====================")

    print("MomoGuard Starting")

    print("====================")



    load_model()



    try:


        open_detection_camera()


        system_status["camera"] = True


        print(

            "CAMERA READY"

        )


    except Exception as e:


        print(

            "CAMERA ERROR:",

            e

        )



    send_startup_alert()



    threading.Thread(

        target=camera_worker,

        daemon=True

    ).start()



    threading.Thread(

        target=detection_loop,

        daemon=True

    ).start()



    system_status["status"] = "READY"



    print(

        "MomoGuard READY"

    )





# =====================================================
# MAIN
# =====================================================


# =====================================================
# FLASK SERVER THREAD
# =====================================================

def flask_server():

    app.run(
        host="0.0.0.0",
        port=5002,
        debug=False,
        threaded=True
    )


# =====================================================
# MAIN
# =====================================================

if __name__ == "__main__":


    start_system()


    # Flask runs separately
    threading.Thread(
        target=flask_server,
        daemon=True
    ).start()


    print(
        "LOCAL CAMERA WINDOW START"
    )


    cv2.startWindowThread()

    cv2.namedWindow(
        "MomoGuard Detection Camera",
        cv2.WINDOW_NORMAL
    )


    cv2.resizeWindow(
        "MomoGuard Detection Camera",
        800,
        600
    )


    while True:


        with frame_lock:


            if latest_frame is None:

                continue


            frame = latest_frame.copy()



        cv2.putText(
            frame,
            f"{system_status['type']} {system_status['confidence']*100:.1f}%",
            (20,40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0,255,0),
            2
        )

        cv2.imshow(
            "MomoGuard Detection Camera",
            frame
        )


        key = cv2.waitKey(1)


        if key == ord("q"):

            break



    cv2.destroyAllWindows()



# =====================================================
# NOTE
# Camera architecture:
# main.py = AI detection + LINE + Database
# camera_service.py = Live Stream camera
# Keep camera devices separated to prevent V4L2 conflict.
# =====================================================
