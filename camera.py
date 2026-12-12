# -*- coding: utf-8 -*-
"""MomoGuard standalone live camera server. Run only while main.py is stopped."""
import atexit
import threading
import time
import cv2
from flask import Flask, Response, jsonify
from camera_service import start_camera, get_frame, stop_camera

try:
    from config import MOMOGUARD_IP
except ImportError:
    MOMOGUARD_IP = 'localhost'

app = Flask(__name__)
CAMERA_PORT = 5002
JPEG_QUALITY = 80
FRAME_INTERVAL = 0.05
NO_FRAME_INTERVAL = 0.2
camera_started = False
camera_lock = threading.Lock()


def initialize_camera():
    global camera_started
    with camera_lock:
        if camera_started:
            return True
        try:
            print('[CAMERA] Starting camera service...', flush=True)
            success = start_camera()
            if success is not True:
                print('[CAMERA ERROR] Camera did not provide a usable frame.', flush=True)
                try:
                    stop_camera()
                except Exception as cleanup_error:
                    print('[CAMERA CLEANUP ERROR]', cleanup_error, flush=True)
                camera_started = False
                return False
            camera_started = True
            print('[CAMERA] Camera ready.', flush=True)
            return True
        except Exception as error:
            print('[CAMERA ERROR]', repr(error), flush=True)
            camera_started = False
            try:
                stop_camera()
            except Exception:
                pass
            return False


def shutdown_camera():
    global camera_started
    with camera_lock:
        if camera_started:
            try:
                stop_camera()
            except Exception as error:
                print('[CAMERA STOP ERROR]', repr(error), flush=True)
            camera_started = False


atexit.register(shutdown_camera)


def read_camera_frame():
    if not camera_started:
        return None
    try:
        frame = get_frame()
        if frame is None or not hasattr(frame, 'shape') or frame.size == 0:
            return None
        return frame
    except Exception as error:
        print('[FRAME ERROR]', repr(error), flush=True)
        return None


def generate():
    while camera_started:
        try:
            frame = read_camera_frame()
            if frame is None:
                time.sleep(NO_FRAME_INTERVAL)
                continue
            success, buffer = cv2.imencode(
                '.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
            )
            if success:
                yield (
                    b'--frame\r\n'
                    b'Content-Type: image/jpeg\r\n'
                    b'Cache-Control: no-cache\r\n\r\n'
                    + buffer.tobytes() + b'\r\n'
                )
            time.sleep(FRAME_INTERVAL)
        except GeneratorExit:
            return
        except Exception as error:
            print('[STREAM ERROR]', repr(error), flush=True)
            time.sleep(NO_FRAME_INTERVAL)


@app.route('/status')
def camera_status():
    return jsonify({
        'system': 'MomoGuard',
        'mode': 'LIVE_CAMERA',
        'camera_service_started': camera_started,
        'frame_available': read_camera_frame() is not None,
    })


@app.route('/')
def index():
    return '''<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MomoGuard Live Camera</title>
<style>
*{box-sizing:border-box}
body{margin:0;padding:24px;background:#0f172a;color:#f8fafc;font-family:Arial,sans-serif}
.container{max-width:1050px;margin:auto}
.header{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:24px}
h1{font-size:28px;margin:0 0 8px}
.subtitle{color:#94a3b8;margin:0}
.badge{background:#1e293b;padding:10px 16px;border-radius:30px;font-size:14px}
.camera-card{background:#1e293b;border-radius:18px;padding:16px;border:1px solid #334155}
.camera-screen{position:relative;background:#020617;border-radius:12px;overflow:hidden;min-height:240px;display:flex;align-items:center;justify-content:center}
.camera-screen img{width:100%;height:auto;display:block;object-fit:contain}
.live-label{position:absolute;top:16px;left:16px;background:#dc2626;color:white;padding:8px 14px;border-radius:8px;font-size:13px;font-weight:bold}
.info{margin-top:18px;background:#1e293b;padding:18px;border-radius:12px;color:#cbd5e1}
.status-ok{color:#4ade80}.status-error{color:#f87171}
.footer{margin-top:25px;text-align:center;color:#64748b;font-size:13px}
@media(max-width:600px){body{padding:12px}h1{font-size:22px}.camera-card{padding:8px}}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <div><h1>MomoGuard Live Camera</h1><p class="subtitle">Fire and Smoke Monitoring System</p></div>
    <div class="badge">Camera Mode</div>
  </div>
  <div class="camera-card"><div class="camera-screen">
    <span class="live-label">LIVE</span>
    <img src="/video" alt="MomoGuard Camera">
  </div></div>
  <div class="info">
    <strong>Camera Status:</strong> <span id="cameraStatus">Checking...</span>
    <p>Fire and smoke detection is paused while main.py is stopped.</p>
  </div>
  <div class="footer">MomoGuard - Live Camera System</div>
</div>
<script>
async function checkCameraStatus(){
  const el=document.getElementById('cameraStatus');
  try{
    const response=await fetch('/status',{cache:'no-store'});
    if(!response.ok)throw new Error('Status request failed');
    const data=await response.json();
    if(data.frame_available){el.textContent='Camera Online';el.className='status-ok';}
    else{el.textContent='Waiting for camera frame';el.className='status-error';}
  }catch(error){el.textContent='Camera Offline';el.className='status-error';}
}
checkCameraStatus();setInterval(checkCameraStatus,3000);
</script>
</body></html>'''


@app.route('/video')
def video():
    if not camera_started:
        return Response('Camera is not started', status=503, mimetype='text/plain')
    response = Response(generate(), mimetype='multipart/x-mixed-replace; boundary=frame')
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


if __name__ == '__main__':
    print('=' * 45)
    print('MOMOGUARD LIVE CAMERA')
    print('=' * 45)
    if not initialize_camera():
        print('[STOPPED] Camera is unavailable. Check camera_service.py and /dev/video0.', flush=True)
        raise SystemExit(1)
    print(f'Camera URL: http://{MOMOGUARD_IP}:{CAMERA_PORT}', flush=True)
    try:
        app.run(host='0.0.0.0', port=CAMERA_PORT, debug=False,
                threaded=True, use_reloader=False)
    finally:
        shutdown_camera()
