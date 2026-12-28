import json
import mimetypes
import os
import shutil
import uuid
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from crud import medicine_order as crud_medicine_order
from dependencies import get_admin_user, get_current_user
from models.database import get_db
from models.enums import MedicineOrderStatus
from models.notification import Notification
from models.user import User
from routes.ws_medicine_orders import medicine_order_ws_manager
from routes.ws_user import notify_user
from schemas.medicine_order import MedicineOrderResponse, MedicineOrderUpdate

router = APIRouter(prefix="/api", tags=["Medicine Orders"])


def _save_medicine_prescription(order_id: UUID, file: UploadFile) -> str:
    """Save uploaded prescription file in any format under uploads/medicine_orders/."""
    upload_dir = "uploads/medicine_orders"
    os.makedirs(upload_dir, exist_ok=True)
    safe_name = os.path.basename(file.filename or "prescription")
    file_path = f"{upload_dir}/med_{order_id}_{safe_name}"
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return f"/{file_path}"


def _parse_medicines(medicines_raw: Optional[str]) -> List[dict]:
    """Parse JSON-encoded medicines list into validated {name, quantity} dicts."""
    if not medicines_raw or not medicines_raw.strip():
        return []
    try:
        parsed = json.loads(medicines_raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid medicines JSON format")
    if not isinstance(parsed, list):
        raise HTTPException(status_code=400, detail="medicines must be a JSON array")

    cleaned_items: List[dict] = []
    for item in parsed:
        if not isinstance(item, dict):
            raise HTTPException(status_code=400, detail="Each medicine item must be an object")
        name = str(item.get("name") or "").strip()
        if not name:
            raise HTTPException(status_code=400, detail="Each medicine item must include a non-empty name")
        qty_raw = item.get("quantity")
        quantity = str(qty_raw).strip() if qty_raw is not None and str(qty_raw).strip() else None
        cleaned_items.append({"name": name, "quantity": quantity})
    return cleaned_items


def _parse_status(status_str: Optional[str]) -> Optional[MedicineOrderStatus]:
    if not status_str:
        return None
    try:
        return MedicineOrderStatus(status_str.strip().upper())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status: {status_str}")


# ---------------------------------------------------------------------------
# Mobile App (Patient) Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/medicine-orders",
    response_model=MedicineOrderResponse,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
)
async def create_user_medicine_order(
    file: Optional[UploadFile] = File(None),
    phone: str = Form(...),
    medicines: Optional[str] = Form(None),
    patient_name: Optional[str] = Form(None),
    age: Optional[str] = Form(None),
    gender: Optional[str] = Form(None),
    delivery_address: Optional[str] = Form(None),
    notes: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Patient Action: Order medicine via prescription file and/or text-based medicines list."""
    clean_phone = phone.strip()
    if not clean_phone:
        raise HTTPException(status_code=400, detail="Phone number is required")

    parsed_medicines = _parse_medicines(medicines)
    has_file = file is not None and bool(file.filename)
    if not has_file and not parsed_medicines:
        raise HTTPException(
            status_code=400,
            detail="Please upload a prescription or provide at least one medicine",
        )

    order_id = uuid.uuid4()
    prescription_url = _save_medicine_prescription(order_id, file) if has_file else None

    order = crud_medicine_order.create_medicine_order(
        db,
        id=order_id,
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        phone=clean_phone,
        prescription_url=prescription_url,
        medicines=parsed_medicines,
        patient_name=patient_name,
        age=age,
        gender=gender,
        delivery_address=delivery_address,
        notes=notes,
    )
    notif = Notification(
        user_id=order.user_id,
        tenant_id=order.tenant_id,
        title="New Medicine Order",
        message=f"New medicine order from {order.patient_name or order.phone}.",
        type="NEW_MEDICINE_ORDER",
        reference_id=str(order.id),
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    await medicine_order_ws_manager.broadcast(
        {
            "type": "NEW_MEDICINE_ORDER",
            "notification_id": str(notif.id),
            "order_id": str(order.id),
            "patient_name": order.patient_name,
            "order": MedicineOrderResponse.model_validate(order).model_dump(mode="json", by_alias=True),
        }
    )
    return order


@router.get(
    "/medicine-orders",
    response_model=List[MedicineOrderResponse],
    response_model_by_alias=True,
)
def get_my_medicine_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Patient Action: Fetch medicine orders belonging to the logged-in user."""
    return crud_medicine_order.get_medicine_orders_by_user(
        db, user_id=current_user.id, skip=skip, limit=limit
    )


@router.patch(
    "/medicine-orders/{order_id}/cancel",
    response_model=MedicineOrderResponse,
    response_model_by_alias=True,
)
def cancel_medicine_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Patient/Admin Action: Cancel a medicine order."""
    db_order = crud_medicine_order.get_medicine_order(db, order_id=order_id)
    if not db_order:
        raise HTTPException(status_code=404, detail="Medicine order not found")

    if str(db_order.user_id) != str(current_user.id) and current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Not authorized to cancel this order")

    return crud_medicine_order.update_medicine_order(
        db,
        db_order=db_order,
        order_update=MedicineOrderUpdate(status=MedicineOrderStatus.CANCELLED),
        admin_id=current_user.id if current_user.role == "ADMIN" else None,
    )


@router.get("/medicine-orders/{order_id}/prescription")
def download_medicine_prescription(
    order_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Patient/Admin Action: Download/view the original uploaded prescription file."""
    db_order = crud_medicine_order.get_medicine_order(db, order_id=order_id)
    if not db_order:
        raise HTTPException(status_code=404, detail="Medicine order not found")

    if str(db_order.user_id) != str(current_user.id) and current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Not authorized to access this prescription")

    if not db_order.prescription_url:
        raise HTTPException(status_code=404, detail="No prescription uploaded for this order")

    rel_path = db_order.prescription_url.split("?", 1)[0].lstrip("/")
    if not os.path.isfile(rel_path):
        raise HTTPException(status_code=404, detail="Prescription file not found on server")

    media_type, _ = mimetypes.guess_type(rel_path)
    filename = os.path.basename(rel_path)
    return FileResponse(
        path=rel_path,
        media_type=media_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# Admin Panel Endpoints (Global Admin Access)
# ---------------------------------------------------------------------------

@router.get(
    "/admin/medicine-orders/search",
    response_model=List[MedicineOrderResponse],
    response_model_by_alias=True,
)
def admin_search_medicine_orders(
    q: str = "",
    status: Optional[MedicineOrderStatus] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """
    Admin Search: Paginated server-side search over ALL medicine orders (no tenant_id filter).
    Filters by patient_name, phone, delivery_address (ILIKE), or exact UUID id, plus optional status.
    """
    return crud_medicine_order.search_admin_medicine_orders(
        db, q=q, status=status, limit=limit, offset=offset
    )


@router.get(
    "/admin/medicine-orders",
    response_model=List[MedicineOrderResponse],
    response_model_by_alias=True,
)
def admin_list_medicine_orders(
    q: str = "",
    status: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Action: List and search all medicine orders (by phone or patient_name)."""
    parsed_status = _parse_status(status)
    return crud_medicine_order.search_admin_medicine_orders(
        db, q=q, status=parsed_status, limit=limit, offset=offset
    )


@router.post(
    "/admin/medicine-orders",
    response_model=MedicineOrderResponse,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
)
async def admin_create_medicine_order(
    file: Optional[UploadFile] = File(None),
    phone: str = Form(...),
    medicines: Optional[str] = Form(None),
    user_id: Optional[UUID] = Form(None),
    patient_name: Optional[str] = Form(None),
    age: Optional[str] = Form(None),
    gender: Optional[str] = Form(None),
    delivery_address: Optional[str] = Form(None),
    notes: Optional[str] = Form(None),
    admin_notes: Optional[str] = Form(None),
    total_amount: Optional[float] = Form(None),
    order_status: Optional[str] = Form(None, alias="status"),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Action: Create a medicine order directly, linking admin_id (and optional user_id)."""
    clean_phone = phone.strip()
    if not clean_phone:
        raise HTTPException(status_code=400, detail="Phone number is required")

    parsed_medicines = _parse_medicines(medicines)
    has_file = file is not None and bool(file.filename)
    if not has_file and not parsed_medicines:
        raise HTTPException(
            status_code=400,
            detail="Please upload a prescription or provide at least one medicine",
        )

    parsed_status = _parse_status(order_status) or MedicineOrderStatus.PENDING_CONFIRMATION
    order_id = uuid.uuid4()
    prescription_url = _save_medicine_prescription(order_id, file) if has_file else None

    order = crud_medicine_order.create_medicine_order(
        db,
        id=order_id,
        user_id=user_id,
        admin_id=admin_user.id,
        tenant_id=admin_user.tenant_id,
        phone=clean_phone,
        prescription_url=prescription_url,
        medicines=parsed_medicines,
        patient_name=patient_name,
        age=age,
        gender=gender,
        delivery_address=delivery_address,
        notes=notes,
        admin_notes=admin_notes,
        total_amount=total_amount,
        status=parsed_status,
    )
    notif = Notification(
        user_id=order.user_id,
        tenant_id=order.tenant_id,
        title="New Medicine Order",
        message=f"New medicine order from {order.patient_name or order.phone}.",
        type="NEW_MEDICINE_ORDER",
        reference_id=str(order.id),
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    await medicine_order_ws_manager.broadcast(
        {
            "type": "NEW_MEDICINE_ORDER",
            "notification_id": str(notif.id),
            "order_id": str(order.id),
            "patient_name": order.patient_name,
            "order": MedicineOrderResponse.model_validate(order).model_dump(mode="json", by_alias=True),
        }
    )
    return order


@router.post(
    "/admin/medicine-orders/{order_id}/accept",
    response_model=MedicineOrderResponse,
    response_model_by_alias=True,
)
def admin_accept_medicine_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """
    Admin Action: Accept/claim a medicine order.
    Once accepted by one admin, other admins cannot accept or modify it.
    """
    db_order = crud_medicine_order.get_medicine_order(db, order_id=order_id)
    if not db_order:
        raise HTTPException(status_code=404, detail="Medicine order not found")

    if db_order.admin_id is not None and str(db_order.admin_id) != str(admin_user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This order has already been accepted by another admin.",
        )

    if db_order.status == MedicineOrderStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="Cannot accept a cancelled order.")

    next_status = (
        MedicineOrderStatus.CONFIRMED
        if db_order.status == MedicineOrderStatus.PENDING_CONFIRMATION
        else db_order.status
    )
    updated_order = crud_medicine_order.update_medicine_order(
        db,
        db_order=db_order,
        order_update=MedicineOrderUpdate(status=next_status),
        admin_id=admin_user.id,
    )
    notify_user(
        str(updated_order.user_id),
        {"type": "medicine_order_updated", "id": str(updated_order.id), "status": updated_order.status},
    )
    return updated_order


@router.patch(
    "/admin/medicine-orders/{order_id}",
    response_model=MedicineOrderResponse,
    response_model_by_alias=True,
)
def admin_update_medicine_order(
    order_id: UUID,
    order_update: MedicineOrderUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Action: Update status, pricing, notes, or patient details on a medicine order."""
    db_order = crud_medicine_order.get_medicine_order(db, order_id=order_id)
    if not db_order:
        raise HTTPException(status_code=404, detail="Medicine order not found")
    if db_order.admin_id is not None and str(db_order.admin_id) != str(admin_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the admin who accepted this order can update its status or details.",
        )
    updated_order = crud_medicine_order.update_medicine_order(
        db, db_order=db_order, order_update=order_update, admin_id=admin_user.id
    )
    notify_user(
        str(updated_order.user_id),
        {"type": "medicine_order_updated", "id": str(updated_order.id), "status": updated_order.status},
    )
    return updated_order


@router.delete("/admin/medicine-orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_medicine_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Action: Permanently delete a medicine order."""
    db_order = crud_medicine_order.get_medicine_order(db, order_id=order_id)
    if not db_order:
        raise HTTPException(status_code=404, detail="Medicine order not found")
    if db_order.admin_id is not None and str(db_order.admin_id) != str(admin_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the admin who accepted this order can delete it.",
        )
    user_id = str(db_order.user_id)
    crud_medicine_order.delete_medicine_order(db, db_order=db_order)
    notify_user(
        user_id,
        {"type": "medicine_order_updated", "id": str(order_id), "status": "DELETED"},
    )
    return None
