"""Local, hardware-free browser demo for face and posture analysis."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_PYTHON = ROOT / ".venv" / "bin" / "python"
if sys.prefix == sys.base_prefix and VENV_PYTHON.exists():
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), __file__, *sys.argv[1:]])

sys.path.insert(0, str(ROOT))

import json
import re
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import cv2
import numpy as np

from face_module import FaceRecognizer
from face_module.vision.detector import detect_faces
from face_module.config import MIN_FACE_SIZE
from pose_module.pose_module import PoseModule
from pose_module.action_cues import ActionCueAnalyzer
from threat_scorer.threat_module import ThreatModule

HOST = "127.0.0.1"
PORT = int(os.environ.get("TIDE_PORT", "8765"))
MAX_IMAGE_BYTES = 5_000_000
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
}


class VisionEngine:
    def __init__(self):
        self.lock = threading.Lock()
        self.face = FaceRecognizer(str(ROOT / "database"))
        self.pose = PoseModule(str(ROOT / "pose_module/model/movenet_thunder.tflite"))
        self.action_cues = ActionCueAnalyzer()
        self.threat = ThreatModule()

    @staticmethod
    def decode(image_bytes):
        if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
            raise ValueError("Image is empty or too large. Keep the camera resolution below 5 MB per frame.")
        frame = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("Could not read the camera image. Reopen the camera and try again.")
        return frame

    def counts(self):
        return {"friend": len(self.face.friend_db), "foe": len(self.face.foe_db)}

    def analyze(self, image_bytes):
        frame = self.decode(image_bytes)
        with self.lock:
            faces = self.face.process_frame(frame)
            pose = self.pose.process_frame(frame, time.time(), person_id=0)
            threat = self.threat.update(faces, pose)
            keypoints = pose["keypoints"][0][0]
            person_visible = bool(keypoints[5][2] > 0.35 and keypoints[6][2] > 0.35)
            cue = self.action_cues.analyze(pose["keypoints"], time.time())
            selected = max(faces, key=lambda item: item["risk"]) if faces else None
            return {
                "face": selected["label"] if selected else "NONE",
                "face_count": len(faces),
                "name": selected["name"] if selected else None,
                "bbox": [int(value) for value in selected["bbox"]] if selected else None,
                "person_visible": person_visible,
                "pose_risk": round(float(pose["pose_risk"]), 2) if person_visible else None,
                "pose_features": pose["pose_features"] if person_visible else {},
                "action_cue": cue,
                "threat_score": round(float(threat["threat_score"]), 2) if person_visible or faces else None,
                "keypoints": keypoints.tolist() if person_visible else None,
                "image_width": frame.shape[1],
                "image_height": frame.shape[0],
                "counts": self.counts(),
            }

    def enroll(self, image_bytes, role, name):
        if role not in {"friend", "foe"}:
            raise ValueError("Choose Friend or Foe before saving.")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", name):
            raise ValueError("Enter a name using letters, numbers, _ or - (up to 40 characters).")
        frame = self.decode(image_bytes)
        with self.lock:
            faces = [box for box in detect_faces(frame) if box[2] >= MIN_FACE_SIZE]
            if len(faces) != 1:
                raise ValueError("Show exactly one clear, front-facing face, then save again.")

            folder = ROOT / "database" / role / name
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{uuid4().hex}.jpg"
            if not cv2.imwrite(str(path), frame):
                raise RuntimeError("Could not write the image to the database folder.")
            try:
                self.face.reload()
            except Exception:
                path.unlink(missing_ok=True)
                raise RuntimeError("The image could not be loaded for recognition. Try another clear view.")
            return {
                "message": f"Saved {role.title()} image for {name} to {path.relative_to(ROOT)}. Capture 3–5 views for a better demo.",
                "path": str(path.relative_to(ROOT)),
                "counts": self.counts(),
            }


class Handler(BaseHTTPRequestHandler):
    engine = None

    def send_json(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/status":
            with self.engine.lock:
                self.send_json(200, {"ready": True, "counts": self.engine.counts()})
            return
        if path not in ASSETS:
            self.send_error(404)
            return
        filename, content_type = ASSETS[path]
        body = (ROOT / "ui" / filename).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        path = urlsplit(self.path)
        if path.path not in {"/api/analyze", "/api/enroll"}:
            self.send_error(404)
            return
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{HOST}:{PORT}":
            self.send_json(403, {"error": "Requests must come from this local demo page."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > MAX_IMAGE_BYTES:
                raise ValueError("Camera image is empty or too large.")
            image_bytes = self.rfile.read(length)
            if path.path == "/api/analyze":
                result = self.engine.analyze(image_bytes)
            else:
                query = parse_qs(path.query)
                result = self.engine.enroll(image_bytes, query.get("role", [""])[0],
                                            query.get("name", [""])[0])
            self.send_json(200, result)
        except ValueError as error:
            self.send_json(400, {"error": str(error)})
        except Exception as error:
            print(f"Demo request failed: {type(error).__name__}: {error}", flush=True)
            self.send_json(500, {"error": "Analysis failed. Check the Terminal for details and retry."})


def main():
    print("Loading face and pose models...", flush=True)
    Handler.engine = VisionEngine()
    try:
        server = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as error:
        raise SystemExit(f"Could not start the demo on port {PORT}: {error}. Stop the earlier demo with Ctrl+C, then run this command again.")
    url = f"http://{HOST}:{PORT}"
    print(f"Vision demo ready: {url}", flush=True)
    print("Choose a camera in the browser. Press Ctrl+C here to stop.", flush=True)
    if os.environ.get("TIDE_NO_BROWSER") != "1":
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
