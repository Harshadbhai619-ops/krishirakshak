"""KrishiRakshak - AI Crop Protection & Animal Intrusion Alert System.

Run:  python app.py
Open: http://localhost:5000
"""

import os
import secrets
import threading
import time
from collections import deque
from datetime import datetime

import cv2
import yaml
from flask import Flask, Response, jsonify, render_template, request

from alarm import AlarmPlayer
from detector import AnimalDetector, draw
from storage import EventStore

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(BASE_DIR, "config.yaml"), "r", encoding="utf-8") as f:
    CFG = yaml.safe_load(f)

JPEG_QUALITY = int(CFG["camera"].get("jpeg_quality", 80))

SNAPSHOT_DIR = os.path.join(BASE_DIR, CFG["alert"]["snapshot_dir"])
os.makedirs(SNAPSHOT_DIR, exist_ok=True)

app = Flask(__name__)
store = EventStore(
    db_path=os.path.join(BASE_DIR, "events.db"),
    snapshot_dir=SNAPSHOT_DIR,
    max_snapshots=CFG["alert"]["max_snapshots"],
)
alarm = AlarmPlayer(CFG, base_dir=BASE_DIR)
detector = AnimalDetector(CFG)


# ---------------------------------------------------------------- access control
# Basic auth guard. Leave server.auth.username blank in config.yaml to disable.
_AUTH = (CFG.get("server") or {}).get("auth") or {}
AUTH_USER = str(_AUTH.get("username") or "")
AUTH_PASS = str(_AUTH.get("password") or "")


@app.before_request
def _require_auth():
    if not AUTH_USER:
        return None
    a = request.authorization
    if (
        a
        and a.type == "basic"
        and secrets.compare_digest(a.username or "", AUTH_USER)
        and secrets.compare_digest(a.password or "", AUTH_PASS)
    ):
        return None
    return Response(
        "KrishiRakshak - authentication required.",
        401,
        {"WWW-Authenticate": 'Basic realm="KrishiRakshak"'},
    )


class Pipeline:
    """Owns the camera, runs detection in a background thread, exposes latest frame."""

    def __init__(self):
        self.lock = threading.Lock()
        self.frame = None                 # latest annotated JPEG bytes
        self.running = False
        self.camera_ok = False
        self.fps = 0.0
        self.current = []                 # detections in the latest processed frame
        self.new_events = deque(maxlen=50)
        self.armed = True                 # master arm/disarm switch
        self._streak = {}                 # label -> consecutive hit count
        self._last_alert = {}             # label -> timestamp
        self._thread = None

    def start(self):
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False

    def _open_camera(self):
        src = CFG["camera"]["source"]
        cap = cv2.VideoCapture(src)
        if isinstance(src, int):
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, CFG["camera"]["width"])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CFG["camera"]["height"])
        return cap

    def _loop(self):
        cap = self._open_camera()
        self.camera_ok = cap.isOpened()
        if not self.camera_ok:
            print(f"[camera] FAILED to open source {CFG['camera']['source']!r}")
            self.running = False
            return
        print("[camera] opened")

        skip = max(1, int(CFG["detection"]["frame_skip"]))
        need = max(1, int(CFG["detection"]["consecutive_frames"]))
        i = 0
        t0 = time.time()
        frames = 0
        dets = []

        while self.running:
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.2)
                cap.release()
                cap = self._open_camera()
                continue

            i += 1
            if i % skip == 0:
                dets = detector.detect(frame)
                self.current = [d.as_dict() for d in dets]
                if self.armed:
                    self._handle(frame, dets, need)

            annotated = draw(frame, dets)
            self._overlay(annotated)

            ok, buf = cv2.imencode(".jpg", annotated,
                                   [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
            if ok:
                with self.lock:
                    self.frame = buf.tobytes()

            frames += 1
            if time.time() - t0 >= 1.0:
                self.fps = frames / (time.time() - t0)
                frames, t0 = 0, time.time()

        cap.release()

    def _overlay(self, frame):
        h = frame.shape[0]
        status = "ARMED" if self.armed else "DISARMED"
        color = (0, 220, 120) if self.armed else (120, 120, 120)
        cv2.putText(frame, f"KrishiRakshak | {status} | {self.fps:.0f} FPS",
                    (12, h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        cv2.putText(frame, datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
                    (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (240, 240, 240), 2)

    def _handle(self, frame, dets, need):
        seen = {d.label for d in dets}
        for label in list(self._streak):
            if label not in seen:
                self._streak[label] = 0

        cooldown = CFG["alert"]["cooldown_seconds"]
        now = time.time()

        for d in dets:
            self._streak[d.label] = self._streak.get(d.label, 0) + 1
            if self._streak[d.label] < need:
                continue
            if now - self._last_alert.get(d.label, 0) < cooldown:
                continue

            self._last_alert[d.label] = now
            snap = draw(frame.copy(), dets)
            # stamp the evidence photo with date/time so it holds up as a record
            stamp = datetime.now().strftime("%d-%m-%Y  %H:%M:%S")
            cv2.putText(snap, stamp, (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
            cv2.putText(snap, stamp, (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            cv2.putText(snap, "KrishiRakshak", (12, snap.shape[0] - 14),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 220, 120), 2)
            fname = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{d.label.replace(' ', '-')}.jpg"
            cv2.imwrite(os.path.join(SNAPSHOT_DIR, fname), snap)

            fired = alarm.trigger(d.label)
            rel = f"{CFG['alert']['snapshot_dir']}/{fname}"
            event = store.add_event(d.label, d.confidence, rel, fired)
            self.new_events.append(event)
            store.prune_snapshots()
            print(f"[ALERT] {d.label} {d.confidence:.2f} -> {fname} alarm={fired}")


pipeline = Pipeline()


# ---------------------------------------------------------------- routes

@app.route("/")
def index():
    return render_template("index.html")


def mjpeg():
    boundary = b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
    while True:
        with pipeline.lock:
            buf = pipeline.frame
        if buf is None:
            time.sleep(0.05)
            continue
        yield boundary + buf + b"\r\n"
        time.sleep(1 / CFG["camera"]["fps_limit"])


@app.route("/video_feed")
def video_feed():
    return Response(mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/status")
def api_status():
    return jsonify({
        "running": pipeline.running,
        "camera_ok": pipeline.camera_ok,
        "armed": pipeline.armed,
        "alarm_enabled": alarm.enabled,
        "alarm_playing": alarm.is_playing,
        "fps": round(pipeline.fps, 1),
        "mode": detector.mode,
        "watching": detector.classes,
        "live_detections": pipeline.current,
        "stats": store.stats(),
    })


@app.route("/api/events")
def api_events():
    return jsonify(store.recent(limit=int(request.args.get("limit", 30))))


@app.route("/api/arm", methods=["POST"])
def api_arm():
    pipeline.armed = bool(request.json.get("armed", True))
    return jsonify({"armed": pipeline.armed})


@app.route("/api/alarm", methods=["POST"])
def api_alarm():
    body = request.json or {}
    if "enabled" in body:
        alarm.enabled = bool(body["enabled"])
        if not alarm.enabled:
            alarm.stop()
    return jsonify({"alarm_enabled": alarm.enabled})


@app.route("/api/alarm/test", methods=["POST"])
def api_alarm_test():
    label = (request.json or {}).get("label", "default")
    return jsonify({"fired": alarm.trigger(label)})


@app.route("/api/alarm/stop", methods=["POST"])
def api_alarm_stop():
    alarm.stop()
    return jsonify({"stopped": True})


@app.route("/api/clear", methods=["POST"])
def api_clear():
    store.clear()
    pipeline.new_events.clear()
    return jsonify({"cleared": True})


if __name__ == "__main__":
    pipeline.start()
    print(f"\n  KrishiRakshak running -> http://localhost:{CFG['server']['port']}\n")
    app.run(
        host=CFG["server"]["host"],
        port=CFG["server"]["port"],
        debug=CFG["server"]["debug"],
        threaded=True,
        use_reloader=False,
    )
