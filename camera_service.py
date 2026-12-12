# -*- coding: utf-8 -*-
"""Camera capture service for standalone MomoGuard live view.
Do not run at the same time as main.py.
"""
import cv2
import threading
import time

camera = None
latest_frame = None
frame_lock = threading.Lock()
state_lock = threading.RLock()
camera_running = False
camera_thread = None

DEVICES = ('/dev/video0', '/dev/video1', '/dev/video2')
FORMATS = ('MJPG', 'YUYV', None)


def _try_open(device, fmt):
    cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
    if not cap.isOpened():
        cap.release()
        return None, None
    if fmt:
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fmt))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 15)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    for _ in range(12):
        ok, frame = cap.read()
        if ok and frame is not None and frame.size:
            return cap, frame
        time.sleep(0.12)
    cap.release()
    return None, None


def open_camera():
    global camera, latest_frame
    with state_lock:
        if camera is not None and camera.isOpened():
            return True
        for device in DEVICES:
            for fmt in FORMATS:
                print('[CAMERA] Trying', device, 'format', fmt or 'default', flush=True)
                cap, frame = _try_open(device, fmt)
                if cap is not None:
                    camera = cap
                    with frame_lock:
                        latest_frame = frame.copy()
                    print('[CAMERA] Ready:', device, fmt or 'default', flush=True)
                    return True
        print('[CAMERA] No device produced a valid frame', flush=True)
        return False


def camera_loop():
    global latest_frame, camera_running
    failures = 0
    while camera_running:
        cap = camera
        if cap is None:
            break
        try:
            ok, frame = cap.read()
        except cv2.error:
            ok, frame = False, None
        if not ok or frame is None or frame.size == 0:
            failures += 1
            if failures == 1 or failures % 20 == 0:
                print('[CAMERA] Read failed:', failures, flush=True)
            time.sleep(0.2)
            continue
        failures = 0
        with frame_lock:
            latest_frame = frame.copy()
        time.sleep(0.02)


def get_frame():
    with frame_lock:
        return None if latest_frame is None else latest_frame.copy()


def is_camera_ready():
    return get_frame() is not None and camera_running


def start_camera():
    global camera_running, camera_thread
    with state_lock:
        if camera_running and camera_thread is not None and camera_thread.is_alive():
            return True
        if not open_camera():
            return False
        camera_running = True
        camera_thread = threading.Thread(target=camera_loop, name='momoguard-camera', daemon=True)
        camera_thread.start()
        return True


def stop_camera():
    global camera_running, camera, camera_thread, latest_frame
    with state_lock:
        camera_running = False
        thread = camera_thread
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        if camera is not None:
            camera.release()
        camera = None
        camera_thread = None
        with frame_lock:
            latest_frame = None
        print('[CAMERA] Stopped', flush=True)
