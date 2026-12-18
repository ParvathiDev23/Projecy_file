import asyncio
import logging
from typing import Any, Dict, List, Optional
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Thread-safe WebSocket manager for live Command Centre & Field App broadcasts."""

    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def set_event_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)
        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            pass

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: Dict[str, Any]) -> None:
        stale: List[WebSocket] = []
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                stale.append(connection)
        for conn in stale:
            self.disconnect(conn)

    def broadcast_sync(self, event_type: str, payload: Optional[Dict[str, Any]] = None) -> None:
        """Dispatches a WebSocket broadcast safely from synchronous route handlers."""
        if not self.active_connections or self._loop is None or self._loop.is_closed():
            return
        msg = {"type": event_type, "payload": payload or {}}
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(msg), self._loop)
        except Exception as exc:
            logger.debug("WebSocket broadcast skipped: %s", exc)


manager = ConnectionManager()
