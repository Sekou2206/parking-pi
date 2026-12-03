from collections import deque

import cv2
import numpy as np

FREE = (94, 204, 62)
TAKEN = (77, 77, 239)
FONT = cv2.FONT_HERSHEY_SIMPLEX


class Detector:
    def __init__(self, spots, threshold=0.15, smoothing=5):
        self.spots = spots
        self.threshold = float(threshold)
        self.smoothing = max(1, int(smoothing))
        self._regions = None
        self._shape = None
        self._history = {}

    def configure(self, spots=None, threshold=None, smoothing=None):
        if spots is not None:
            self.spots = spots
            self._regions = None
            self._history = {}
        if threshold is not None:
            self.threshold = float(threshold)
        if smoothing is not None:
            self.smoothing = max(1, int(smoothing))
            self._history = {}

    def _build(self, shape):
        h, w = shape[:2]
        regions = []
        for spot in self.spots:
            pts = np.array(
                [[min(max(int(x * w), 0), w - 1), min(max(int(y * h), 0), h - 1)] for x, y in spot["points"]],
                dtype=np.int32,
            )
            x, y, bw, bh = cv2.boundingRect(pts)
            mask = np.zeros((bh, bw), dtype=np.uint8)
            cv2.fillPoly(mask, [pts - [x, y]], 255)
            area = max(int(cv2.countNonZero(mask)), 1)
            regions.append((spot, pts, mask, area, (x, y, bw, bh)))
        self._regions = regions
        self._shape = shape[:2]

    @staticmethod
    def binarize(frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (3, 3), 1)
        binary = cv2.adaptiveThreshold(
            blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 10
        )
        binary = cv2.medianBlur(binary, 5)
        return cv2.dilate(binary, np.ones((3, 3), np.uint8), iterations=1)

    def process(self, frame):
        if self._regions is None or self._shape != frame.shape[:2]:
            self._build(frame.shape)
        binary = self.binarize(frame)
        results = []
        for spot, pts, mask, area, (x, y, bw, bh) in self._regions:
            roi = binary[y:y + bh, x:x + bw]
            ratio = cv2.countNonZero(cv2.bitwise_and(roi, mask)) / area
            history = self._history.get(spot["id"])
            if history is None:
                history = deque(maxlen=self.smoothing)
                self._history[spot["id"]] = history
            history.append(ratio > self.threshold)
            results.append({
                "id": spot["id"],
                "name": spot.get("name") or str(spot["id"]),
                "occupied": sum(history) * 2 > len(history),
                "ratio": round(ratio, 3),
                "pts": pts,
            })
        return results, binary


def draw(frame, results):
    if not results:
        return frame
    overlay = frame.copy()
    for r in results:
        cv2.fillPoly(overlay, [r["pts"]], TAKEN if r["occupied"] else FREE)
    out = cv2.addWeighted(overlay, 0.32, frame, 0.68, 0)
    for r in results:
        color = TAKEN if r["occupied"] else FREE
        cv2.polylines(out, [r["pts"]], True, color, 2, cv2.LINE_AA)
        cx, cy = r["pts"].mean(axis=0).astype(int)
        label = r["name"]
        (tw, th), _ = cv2.getTextSize(label, FONT, 0.5, 1)
        cv2.rectangle(out, (cx - tw // 2 - 5, cy - th // 2 - 5), (cx + tw // 2 + 5, cy + th // 2 + 5), (24, 22, 20), -1)
        cv2.putText(out, label, (cx - tw // 2, cy + th // 2), FONT, 0.5, (240, 240, 240), 1, cv2.LINE_AA)
    return out
