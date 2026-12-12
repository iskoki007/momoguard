# -*- coding: utf-8 -*-
"""MomoGuard history dashboard, port 5001. Read-only database and image access."""
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
import re
from flask import Flask, abort, render_template, send_from_directory, url_for
from database import get_all_history

try:
    from config import MOMOGUARD_IP
except ImportError:
    MOMOGUARD_IP = 'localhost'

BASE_DIR = Path(__file__).resolve().parent
DETECTION_DIR = BASE_DIR / 'detection'
IMAGE_PATTERN = re.compile(r'detect_\d{8}_\d{6}\.jpg', re.IGNORECASE)
MAX_SECONDS = 60
AMBIGUITY_GAP_SECONDS = 3
app = Flask(__name__, template_folder=str(BASE_DIR / 'templates'))


def format_confidence(value):
    try:
        number = float(str(value).strip().replace('%', ''))
        if not 0 <= number <= 100:
            return 'N/A', 0
        if number <= 1 and '%' not in str(value):
            number *= 100
        return f'{number:.2f}%', min(100, max(0, number))
    except (ValueError, TypeError, OverflowError):
        return 'N/A', 0


def parse_event_time(value):
    try:
        return datetime.strptime(str(value).strip(), '%d/%m/%Y %H:%M:%S')
    except (ValueError, TypeError):
        return None


def cloud_url(value):
    if not value:
        return None
    url = str(value).strip()
    parsed = urlparse(url)
    if parsed.scheme in ('http', 'https') and parsed.netloc:
        return url
    return None


def find_image_matches(events):
    """Match local JPGs to events without modifying files or database."""
    images = []
    if DETECTION_DIR.is_dir():
        for path in DETECTION_DIR.iterdir():
            if not path.is_file() or not IMAGE_PATTERN.fullmatch(path.name):
                continue
            try:
                dt = datetime.strptime(path.stem, 'detect_%Y%m%d_%H%M%S')
                images.append((path.name, dt))
            except ValueError:
                pass
    image_times = dict(images)
    matches, used, remaining = {}, set(), []
    for event in events:
        event_id, timestamp, image_value = event[0], event[1], event[4]
        if cloud_url(image_value):
            continue
        dt = parse_event_time(timestamp)
        if dt is None:
            continue
        name = 'detect_' + dt.strftime('%Y%m%d_%H%M%S') + '.jpg'
        if name in image_times and name not in used:
            matches[event_id] = name
            used.add(name)
        else:
            remaining.append((event_id, dt))

    event_candidates, image_candidates = {}, {}
    for event_id, dt in remaining:
        candidates = sorted(
            (abs((image_dt - dt).total_seconds()), name)
            for name, image_dt in images
            if name not in used and abs((image_dt - dt).total_seconds()) <= MAX_SECONDS
        )
        event_candidates[event_id] = candidates
        for distance, name in candidates:
            image_candidates.setdefault(name, []).append((distance, event_id))
    for candidates in image_candidates.values():
        candidates.sort()
    proposals = []
    for event_id, candidates in event_candidates.items():
        if not candidates:
            continue
        distance, name = candidates[0]
        if len(candidates) > 1 and candidates[1][0] - distance < AMBIGUITY_GAP_SECONDS:
            continue
        competitors = image_candidates[name]
        if competitors[0][1] != event_id:
            continue
        if len(competitors) > 1 and competitors[1][0] - distance < AMBIGUITY_GAP_SECONDS:
            continue
        proposals.append((distance, event_id, name))
    for _, event_id, name in sorted(proposals):
        if name not in used:
            matches[event_id] = name
            used.add(name)
    return matches


@app.route('/detection/<path:filename>')
def detection_image(filename):
    if not IMAGE_PATTERN.fullmatch(filename):
        abort(404)
    return send_from_directory(str(DETECTION_DIR), filename)


@app.route('/')
def index():
    try:
        events = get_all_history()
        matches = find_image_matches(events)
        data = []
        fire_count = smoke_count = unknown_count = 0
        for event in events:
            event_id, timestamp, raw_type, raw_confidence, raw_image, raw_status = event[:6]
            detection = str(raw_type or 'UNKNOWN').upper()
            if detection == 'FIRE':
                fire_count += 1
                css_class = 'fire'
            elif detection == 'SMOKE':
                smoke_count += 1
                css_class = 'smoke'
            else:
                unknown_count += 1
                css_class = 'unknown'
            confidence, width = format_confidence(raw_confidence)
            image_url = cloud_url(raw_image)
            if not image_url and event_id in matches:
                image_url = url_for('detection_image', filename=matches[event_id])
            data.append({
                'id': event_id, 'timestamp': str(timestamp or 'N/A'),
                'detection': detection, 'css_class': css_class,
                'confidence': confidence, 'confidence_width': width,
                'status': str(raw_status or 'N/A'), 'image_url': image_url,
            })
        return render_template('history.html', events=data,
                               total_events=len(data), fire_count=fire_count,
                               smoke_count=smoke_count, unknown_count=unknown_count)
    except Exception:
        app.logger.exception('DASHBOARD ERROR')
        return 'Dashboard error: see history.py terminal traceback.', 500


if __name__ == '__main__':
    print(f'MomoGuard Dashboard: http://{MOMOGUARD_IP}:5001')
    app.run(host='0.0.0.0', port=5001, debug=False)
