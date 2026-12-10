import jwt
from typing import List, Optional
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from dependencies import ALGORITHM, SECRET_KEY
from models.database import SessionLocal
from models.user import User

router = APIRouter(tags=["Medicine Orders WebSocket"])


class MedicineOrderConnectionManager:
    def __init__(self) -> None:
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict) -> None:
        disconnected: List[WebSocket] = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        for conn in disconnected:
            self.disconnect(conn)


medicine_order_ws_manager = MedicineOrderConnectionManager()


def _authenticate_admin_token(token: Optional[str]) -> bool:
    if not token:
        return False
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            return False
    except jwt.PyJWTError:
        return False

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        return bool(user and user.role == "ADMIN")
    finally:
        db.close()


@router.websocket("/ws/admin/medicine-orders")
async def admin_medicine_orders_ws(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
):
    if not _authenticate_admin_token(token):
        await websocket.close(code=1008)
        return

    await medicine_order_ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        medicine_order_ws_manager.disconnect(websocket)
