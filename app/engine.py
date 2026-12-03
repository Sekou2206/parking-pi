import json
import threading
import time
from pathlib import Path

import cv2

from .detector import Detector, draw

DEFAULTS = {"spots": [], "threshold": 0.15, "smoothing": 5}


class Engine:
    def __init__(self, camera, config_path):
        self.camera = camera
        self.config_path = Path(config_path)
        self.config = self._load()
        self.detector = Detector(self.config["spots"], self.config["threshold"], self.config["smoothing"])
        self.lock = threading.Lock()
        self.running = False
        self.thread = None
        self.version = 0
        self.jpeg = None
        self.mask_jpeg = None
        self.mask_viewers = 0
        self.fps = 0.0
        self.status = self._empty_status()

    def _load(self):
        if self.config_path.exists():
            try:
                data = json.loads(self.config_path.read_text())
                return {**DEFAULTS, **data}
            except Exception:
                pass
        return dict(DEFAULTS)

    def _save(self):
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(json.dumps(self.config, indent=2))

    def _empty_status(self):
        return {
            "total": len(self.config["spots"]),
            "free": 0,
            "occupied": 0,
            "fps": 0,
            "spots": [],
            "source": self.camera.kind,
            "error": self.camera.error,
            "updated": None,
        }

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)

    def set_spots(self, spots):
        clean = []
        for i, spot in enumerate(spots, start=1):
            points = [[round(float(x), 4), round(float(y), 4)] for x, y in spot["points"]]
            clean.append({"id": i, "name": spot.get("name") or str(i), "points": points})
        with self.lock:
            self.config["spots"] = clean
            self.detector.configure(spots=clean)
            self._save()
        return clean

    def set_settings(self, threshold, smoothing):
        with self.lock:
            self.config["threshold"] = threshold
            self.config["smoothing"] = smoothing
            self.detector.configure(threshold=threshold, smoothing=smoothing)
            self._save()

    def latest(self, view):
        return self.version, self.mask_jpeg if view == "mask" else self.jpeg

    def get_status(self):
        status = dict(self.status)
        status["error"] = self.camera.error
        status["source"] = self.camera.kind
        return status

    def _loop(self):
        last_id = -1
        last_time = time.time()
        while self.running:
            frame, frame_id = self.camera.get()
            if frame is None or frame_id == last_id:
                time.sleep(0.01)
                continue
            last_id = frame_id
            with self.lock:
                results, binary = self.detector.process(frame)
            annotated = draw(frame, results)
            ok, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if not ok:
                continue
            mask = None
            if self.mask_viewers > 0:
                ok_mask, mbuf = cv2.imencode(".jpg", binary, [cv2.IMWRITE_JPEG_QUALITY, 70])
                if ok_mask:
                    mask = mbuf.tobytes()
            now = time.time()
            delta = now - last_time
            last_time = now
            if delta > 0:
                current = 1 / delta
                self.fps = current if self.fps == 0 else self.fps * 0.9 + current * 0.1
            spots = [{k: r[k] for k in ("id", "name", "occupied", "ratio")} for r in results]
            occupied = sum(1 for s in spots if s["occupied"])
            self.jpeg = buf.tobytes()
            if mask is not None:
                self.mask_jpeg = mask
            self.status = {
                "total": len(spots),
                "free": len(spots) - occupied,
                "occupied": occupied,
                "fps": round(self.fps, 1),
                "spots": spots,
                "threshold": self.detector.threshold,
                "updated": now,
            }
            self.version += 1
