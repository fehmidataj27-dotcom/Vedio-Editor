import asyncio
import json
import logging
from typing import List, Dict, Set
from fastapi import WebSocket

logger = logging.getLogger("autocut.ws")

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, project_id: str, websocket: WebSocket):
        await websocket.accept()
        if project_id not in self.active_connections:
            self.active_connections[project_id] = set()
        self.active_connections[project_id].add(websocket)
        logger.info(f"WebSocket client connected to project {project_id}")

    def disconnect(self, project_id: str, websocket: WebSocket):
        if project_id in self.active_connections:
            self.active_connections[project_id].discard(websocket)
            if not self.active_connections[project_id]:
                del self.active_connections[project_id]
        logger.info(f"WebSocket client disconnected from project {project_id}")

    async def broadcast_progress(self, project_id: str, step: str, progress: float, message: str, payload: dict = None):
        data = {
            "project_id": project_id,
            "step": step,
            "progress": round(progress, 2),
            "message": message,
            "payload": payload or {}
        }
        if project_id in self.active_connections:
            dead_sockets = set()
            for ws in self.active_connections[project_id]:
                try:
                    await ws.send_json(data)
                except Exception:
                    dead_sockets.add(ws)
            for ws in dead_sockets:
                self.active_connections[project_id].discard(ws)

manager = ConnectionManager()
