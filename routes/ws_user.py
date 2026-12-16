import asyncio
import json
from typing import Dict, List, Optional

import anyio
import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from dependencies import ALGORITHM, SECRET_KEY

router = APIRouter(tags=["User WebSocket"])


class UserConnectionManager:
    """
    Manages active WebSocket connections keyed by user_id.

    A single user may have multiple concurrent connections (e.g., phone + tablet,
    or a reconnect overlapping briefly with an old socket), so each user_id maps
    to a list of WebSocket instances.
    """

    def __init__(self) -> None:
        # Map: user_id (str) -> list of active WebSocket connections
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        """Accept the WebSocket handshake and register the socket under user_id."""
        await websocket.accept()
        self.active_connections.setdefault(user_id, []).append(websocket)

    def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        """Remove a closed/errored socket and clean up empty user buckets."""
        conns = self.active_connections.get(user_id)
        if not conns:
            return
        if websocket in conns:
            conns.remove(websocket)
        if not conns:
            self.active_connections.pop(user_id, None)

    async def send_to_user(self, user_id: str, message: dict) -> None:
        """
        Push a JSON event payload to all active sockets belonging to user_id.
        Any stale/broken sockets discovered during send are pruned automatically.
        """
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


# Singleton manager shared across the FastAPI process
user_ws_manager = UserConnectionManager()


def notify_user(user_id: Optional[str], message: dict) -> None:
    """
    Best-effort WebSocket push to a user from either sync or async route handlers.

    - When called from an async route, schedules `send_to_user` on the running loop.
    - When called from a sync (`def`) route running in AnyIO's worker threadpool,
      bridges back to the main event loop via `anyio.from_thread.run`.
    - Failures are swallowed so a dropped socket never breaks an HTTP status update.
    """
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
    """
    Validate the JWT query parameter and ensure its `sub` claim matches the
    requested `{user_id}` path parameter so users can only subscribe to their own events.
    """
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
    """
    Authenticated user WebSocket endpoint: `/ws/user/{user_id}?token={access_token}`.

    Keeps the connection open to push real-time status updates
    (`medicine_order_updated`, `lab_booking_updated`, `appointment_updated`)
    and responds to client heartbeat pings (`"ping"` or `{"type": "ping"}`)
    with `{"type": "pong"}`.
    """
    # Reject unauthenticated or mismatched user connections with WS policy violation (1008)
    if not _authenticate_user_token(user_id, token):
        await websocket.close(code=1008)
        return

    await user_ws_manager.connect(user_id, websocket)
    try:
        while True:
            raw_msg = await websocket.receive_text()
            # Handle client heartbeat pings (supports both plain "ping" and JSON {"type": "ping"})
            trimmed = raw_msg.strip()
            if trimmed == "ping":
                await websocket.send_json({"type": "pong"})
                continue
            try:
                parsed = json.loads(trimmed)
                if isinstance(parsed, dict) and parsed.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
            except ValueError:
                pass
    except WebSocketDisconnect:
        user_ws_manager.disconnect(user_id, websocket)
    except Exception:
        user_ws_manager.disconnect(user_id, websocket)
