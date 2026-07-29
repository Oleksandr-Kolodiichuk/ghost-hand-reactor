"""
FastAPI surface for the Ghost Hand control room.

REST for lifecycle and disturbance injection, a WebSocket for the live
telemetry and reasoning stream, and a trace export endpoint so a run can be
replayed after the fact.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .agent.orchestrator import Orchestrator, RunConfig
from .config import settings
from .simulation.reactor import T_CRITICAL, T_MELTDOWN, T_WARNING

app = FastAPI(
    title="The Ghost Hand",
    description=(
        "An autonomous agent supervising an exothermic CSTR via tool calling. "
        "AMS 2026, BTU Cottbus-Senftenberg."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")] or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = Orchestrator(
    backend_kind=settings.effective_backend,
    model=settings.model,
    api_key=settings.api_key,
    config=RunConfig(
        dt=settings.dt,
        tick=settings.tick,
        agent_period=settings.agent_period,
    ),
)


# ------------------------------------------------------------------ models
class StartRequest(BaseModel):
    mode: str = Field(default="supervised", pattern="^(supervised|unsupervised)$")


class ValveRequest(BaseModel):
    position: float = Field(ge=0.0, le=1.0)


class FoulingRequest(BaseModel):
    level: float = Field(ge=0.0, le=0.95)


class FeedRequest(BaseModel):
    temperature: float = Field(ge=250.0, le=420.0)


class LanguageRequest(BaseModel):
    lang: str = Field(pattern="^(en|de)$")


# ------------------------------------------------------------------ routes
@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "effective_backend": settings.effective_backend,
        "model": settings.model,
        "api_key_present": bool(settings.api_key),
    }


@app.get("/api/state")
async def state() -> dict:
    return orchestrator.snapshot()


@app.get("/api/limits")
async def limits() -> dict:
    return {
        "warning": T_WARNING,
        "critical": T_CRITICAL,
        "meltdown": T_MELTDOWN,
    }


@app.post("/api/run/start")
async def start_run(req: StartRequest) -> dict:
    await orchestrator.start(mode=req.mode)  # type: ignore[arg-type]
    return {"status": "started", "mode": req.mode}


@app.post("/api/run/stop")
async def stop_run() -> dict:
    await orchestrator.stop()
    return {"status": "stopped"}


@app.post("/api/valve")
async def set_valve(req: ValveRequest) -> dict:
    return orchestrator.manual_valve(req.position)


@app.post("/api/disturbance/fouling")
async def set_fouling(req: FoulingRequest) -> dict:
    return orchestrator.inject_fouling(req.level)


@app.post("/api/disturbance/feed")
async def set_feed(req: FeedRequest) -> dict:
    return orchestrator.inject_feed_temperature(req.temperature)


@app.post("/api/language")
async def set_language(req: LanguageRequest) -> dict:
    return orchestrator.set_language(req.lang)


@app.get("/api/trace")
async def get_trace() -> dict:
    return {"events": orchestrator.tracer.replay()}


@app.get("/api/skill")
async def get_skill() -> JSONResponse:
    path = Path(__file__).parent / "skills" / "reactor_safety_supervisor.json"
    return JSONResponse(json.loads(path.read_text(encoding="utf-8")))


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    queue = orchestrator.subscribe()
    try:
        await ws.send_json({"kind": "snapshot", **orchestrator.snapshot()})
        while True:
            message = await queue.get()
            await ws.send_json(message)
    except (WebSocketDisconnect, asyncio.CancelledError):
        pass
    except RuntimeError:
        pass
    finally:
        orchestrator.unsubscribe(queue)


@app.on_event("shutdown")
async def on_shutdown() -> None:
    with contextlib.suppress(Exception):
        await orchestrator.stop()
