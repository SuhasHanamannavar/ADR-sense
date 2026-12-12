"""Local web surface: defender dashboard, LAN attacker fallback, /attack API,
dashboard WebSocket. Vercel never imports this module."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.staticfiles import StaticFiles

from .attacks.tracks import list_tracks

ROOT = Path(__file__).resolve().parent.parent


def create_app(hub) -> FastAPI:
    app = FastAPI(title="ADR Sense defender hub")

    @app.get("/api/status")
    def status():
        return hub.status_dict()

    @app.get("/api/tracks")
    def tracks():
        return {"tracks": list_tracks(hub.settings.replay_repo)}

    @app.post("/attack")
    async def lan_attack(request: Request):
        envelope = await request.json()
        return hub.handle_lan_command(envelope)

    @app.websocket("/ws")
    async def ws(websocket: WebSocket):
        await websocket.accept()
        q = hub.broker.add()
        try:
            await websocket.send_json({
                "type": "hello",
                "status": hub.status_dict(),
                "frame": hub.last_frame,
                "events": hub.log.recent(),
            })
            while True:
                data = await q.get()
                await websocket.send_json(json.loads(data))
        except WebSocketDisconnect:
            pass
        finally:
            hub.broker.remove(q)

    app.mount("/attacker", StaticFiles(directory=ROOT / "attacker", html=True), name="attacker")
    app.mount("/", StaticFiles(directory=ROOT / "defender", html=True), name="defender")
    return app
