import asyncio
from typing import Dict, List, Optional

import anyio
import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from dependencies import ALGORITHM, SECRET_KEY

router = APIRouter(tags=["User WebSocket"])


class UserConnectionManager:
    def __init__(self) -> None:
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.setdefault(user_id, []).append(websocket)

    def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        conns = self.active_connections.get(user_id)
        if not conns:
            return
        if websocket in conns:
            conns.remove(websocket)
        if not conns:
            self.active_connections.pop(user_id, None)

    async def send_to_user(self, user_id: str, message: dict) -> None:
        conns = list(self.active_connections.get(user_id, []))
        if not conns:
            return
        disconnected: List[WebSocket] = []
        for connection in conns:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        for conn in disconnected:
            self.disconnect(user_id, conn)


user_ws_manager = UserConnectionManager()


def notify_user(user_id: Optional[str], message: dict) -> None:
    """Best-effort WebSocket push to a user from either sync or async routes."""
    if not user_id:
        return
    uid = str(user_id)
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(user_ws_manager.send_to_user(uid, message))
    except RuntimeError:
        try:
            anyio.from_thread.run(user_ws_manager.send_to_user, uid, message)
        except Exception:
            pass


def _authenticate_user_token(user_id: str, token: Optional[str]) -> bool:
    if not token:
        return False
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        return bool(sub and str(sub) == str(user_id))
    except Exception:
        return False


@router.websocket("/ws/user/{user_id}")
async def user_ws(
    websocket: WebSocket,
    user_id: str,
    token: Optional[str] = Query(default=None),
) -> None:
    if not _authenticate_user_token(user_id, token):
        await websocket.close(code=1008)
        return

    await user_ws_manager.connect(user_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        user_ws_manager.disconnect(user_id, websocket)
    except Exception:
        user_ws_manager.disconnect(user_id, websocket)
