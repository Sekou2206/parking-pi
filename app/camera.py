import os
import threading
import time

import cv2


class Camera:
    def __init__(self, source="auto", width=640, height=480):
        self.source = str(source)
        self.width = width
        self.height = height
        self.kind = None
        self.error = None
        self.frame = None
        self.frame_id = 0
        self.lock = threading.Lock()
        self.running = False
        self.thread = None
        self._picam = None
        self._cap = None
        self._still = None

    def start(self):
        try:
            self._open()
        except Exception as exc:
            self.error = str(exc)
            return
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        if self._picam is not None:
            try:
                self._picam.stop()
            except Exception:
                pass
        if self._cap is not None:
            self._cap.release()

    def get(self):
        with self.lock:
            return self.frame, self.frame_id

    def _open(self):
        src = self.source
        if src == "auto":
            if self._open_picamera() or self._open_capture(0):
                return
            raise RuntimeError("Aucune caméra détectée")
        if src == "picamera":
            if not self._open_picamera():
                raise RuntimeError("Caméra du Pi introuvable")
            return
        if src.isdigit():
            if not self._open_capture(int(src)):
                raise RuntimeError(f"Caméra USB {src} introuvable")
            return
        if not os.path.exists(src):
            raise RuntimeError(f"Fichier {src} introuvable")
        image = cv2.imread(src)
        if image is not None:
            self._still = self._fit(image)
            self.kind = "image"
            return
        if not self._open_capture(src):
            raise RuntimeError(f"Vidéo {src} illisible")
        self.kind = "video"

    def _open_picamera(self):
        try:
            from picamera2 import Picamera2
        except Exception:
            return False
        try:
            cam = Picamera2()
            config = cam.create_video_configuration(
                main={"size": (self.width, self.height), "format": "RGB888"}
            )
            cam.configure(config)
            cam.start()
            time.sleep(1)
        except Exception:
            return False
        self._picam = cam
        self.kind = "picamera"
        return True

    def _open_capture(self, src):
        cap = cv2.VideoCapture(src)
        if not cap.isOpened():
            cap.release()
            return False
        if isinstance(src, int):
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        ok, _ = cap.read()
        if not ok:
            cap.release()
            return False
        self._cap = cap
        self.kind = "usb"
        return True

    def _fit(self, frame):
        h, w = frame.shape[:2]
        if w <= self.width:
            return frame
        scale = self.width / w
        return cv2.resize(frame, (self.width, int(h * scale)), interpolation=cv2.INTER_AREA)

    def _grab(self):
        if self.kind == "picamera":
            return self._picam.capture_array()
        if self.kind == "image":
            return self._still
        ok, frame = self._cap.read()
        if not ok and self.kind == "video":
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self._cap.read()
        return self._fit(frame) if ok else None

    def _loop(self):
        while self.running:
            try:
                frame = self._grab()
            except Exception as exc:
                self.error = str(exc)
                frame = None
            if frame is None:
                time.sleep(0.05)
                continue
            with self.lock:
                self.frame = frame
                self.frame_id += 1
            if self.kind in ("image", "video"):
                time.sleep(1 / 15)
