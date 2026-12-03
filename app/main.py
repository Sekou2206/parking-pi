import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

import cv2
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .camera import Camera
from .engine import Engine

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"

camera = Camera(
    os.environ.get("PARKING_SOURCE", "auto"),
    int(os.environ.get("PARKING_WIDTH", 640)),
    int(os.environ.get("PARKING_HEIGHT", 480)),
)
engine = Engine(camera, ROOT / "data" / "config.json")


@asynccontextmanager
async def lifespan(app):
    camera.start()
    engine.start()
    yield
    engine.stop()
    camera.stop()


app = FastAPI(title="Parking Live", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

NO_CACHE = {"Cache-Control": "no-store, no-cache, must-revalidate"}


class Spot(BaseModel):
    name: Optional[str] = None
    points: List[List[float]] = Field(min_length=3, max_length=12)


class SpotsIn(BaseModel):
    spots: List[Spot]


class SettingsIn(BaseModel):
    threshold: float = Field(ge=0.01, le=0.9)
    smoothing: int = Field(ge=1, le=30)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", headers=NO_CACHE)


@app.get("/stream.mjpg")
async def stream(view: str = "live"):
    kind = "mask" if view == "mask" else "live"
    if kind == "mask":
        engine.mask_viewers += 1

    async def frames():
        last = -1
        try:
            while True:
                version, data = engine.latest(kind)
                if data is not None and version != last:
                    last = version
                    yield (
                        b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                        + str(len(data)).encode()
                        + b"\r\n\r\n"
                        + data
                        + b"\r\n"
                    )
                await asyncio.sleep(0.03)
        finally:
            if kind == "mask":
                engine.mask_viewers = max(0, engine.mask_viewers - 1)

    return StreamingResponse(
        frames(), media_type="multipart/x-mixed-replace; boundary=frame", headers=NO_CACHE
    )


@app.get("/api/snapshot.jpg")
def snapshot():
    frame, _ = camera.get()
    if frame is None:
        raise HTTPException(503, camera.error or "Caméra pas encore prête")
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise HTTPException(500, "Encodage impossible")
    return Response(buf.tobytes(), media_type="image/jpeg", headers=NO_CACHE)


@app.get("/api/status")
def status():
    return engine.get_status()


@app.get("/api/events")
async def events(request: Request):
    async def feed():
        while True:
            if await request.is_disconnected():
                break
            yield f"data: {json.dumps(engine.get_status())}\n\n"
            await asyncio.sleep(0.4)

    return StreamingResponse(feed(), media_type="text/event-stream", headers=NO_CACHE)


@app.get("/api/spots")
def get_spots():
    return {"spots": engine.config["spots"]}


@app.put("/api/spots")
def put_spots(body: SpotsIn):
    for spot in body.spots:
        for point in spot.points:
            if len(point) != 2 or not all(0 <= v <= 1 for v in point):
                raise HTTPException(422, "Chaque point doit être [x, y] entre 0 et 1")
    spots = engine.set_spots([s.model_dump() for s in body.spots])
    return {"spots": spots}


@app.get("/api/settings")
def get_settings():
    return {"threshold": engine.config["threshold"], "smoothing": engine.config["smoothing"]}


@app.put("/api/settings")
def put_settings(body: SettingsIn):
    engine.set_settings(body.threshold, body.smoothing)
    return get_settings()
