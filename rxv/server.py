"""HTTP API and web UI for the receiver.

Run: RXV_PORT=/dev/cu.usbserial-XXXX python -m rxv.server
"""

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from . import protocol as p
from .receiver import Receiver

STATIC = Path(__file__).parent / "static"

receiver = Receiver(os.environ.get("RXV_PORT", "/dev/ttyUSB0"))


@asynccontextmanager
async def lifespan(app):
    receiver.start()
    yield
    receiver.stop()


app = FastAPI(title="RX-V2700", lifespan=lifespan)


class Power(BaseModel):
    on: bool


class Volume(BaseModel):
    db: float | None = None
    step: int | None = None  # +1 / -1 = one 0.5 dB step


class Mute(BaseModel):
    on: bool


class Name(BaseModel):
    name: str


def _send(fn, *args):
    try:
        fn(*args)
    except ConnectionError as e:
        raise HTTPException(503, str(e))
    except KeyError as e:
        raise HTTPException(400, "unknown value: %s" % e)
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return receiver.snapshot()[1]


@app.get("/api/options")
def options():
    return {
        "inputs": list(p.INPUT_COMMANDS),
        "programs": list(p.PROGRAM_COMMANDS),
        "volume_min": p.VOLUME_MIN,
        "volume_max": p.VOLUME_MAX,
        "subwoofer_level_min": p.SUBWOOFER_LEVEL_MIN,
        "subwoofer_level_max": p.SUBWOOFER_LEVEL_MAX,
    }


@app.get("/api/events")
async def events():
    """Server-sent events: one `data:` line with the full state per change."""
    async def stream():
        loop = asyncio.get_running_loop()
        version, snap = receiver.snapshot()
        yield "data: %s\n\n" % json.dumps(snap)
        while True:
            new_version, snap = await loop.run_in_executor(
                None, receiver.wait_for_change, version, 15)
            if new_version == version:
                yield ": keepalive\n\n"
            else:
                version = new_version
                yield "data: %s\n\n" % json.dumps(snap)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache"})


@app.post("/api/power")
def power(body: Power):
    return _send(receiver.set_power, body.on)


@app.post("/api/volume")
def volume(body: Volume):
    if body.step:
        return _send(receiver.volume_step, body.step > 0)
    if body.db is None:
        raise HTTPException(400, "db or step required")
    return _send(receiver.set_volume, body.db)


class Level(BaseModel):
    db: float


@app.post("/api/subwoofer")
def subwoofer(body: Level):
    return _send(receiver.set_subwoofer_level, body.db)


@app.post("/api/mute")
def mute(body: Mute):
    return _send(receiver.set_mute, body.on)


@app.post("/api/input")
def set_input(body: Name):
    return _send(receiver.set_input, body.name)


@app.post("/api/program")
def set_program(body: Name):
    return _send(receiver.set_program, body.name)


class Speaker(BaseModel):
    setting: str  # center, front, surround, surround_back, bass_out, crossover_hz
    value: str | int


@app.post("/api/speakers")
def set_speaker(body: Speaker):
    return _send(receiver.set_speaker, body.setting, body.value)


@app.post("/api/refresh")
def refresh():
    return _send(receiver.refresh)


def main():
    import uvicorn
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(app, host=os.environ.get("RXV_HOST", "0.0.0.0"),
                port=int(os.environ.get("RXV_HTTP_PORT", "8270")),
                timeout_graceful_shutdown=2)  # SSE clients never close on their own


if __name__ == "__main__":
    main()
