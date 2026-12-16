from fastapi import APIRouter, Depends, HTTPException, Query, status, UploadFile, File, BackgroundTasks
from sqlalchemy.orm import Session
from uuid import UUID
import os
import aiofiles

from schemas.lab_booking import (
    AdminLabBookingSearchItem,
    LabBookingCreate,
    LabBookingUpdate,
    LabBooking as LabBookingSchema,
)
from crud import lab_booking as crud_lab_booking
from models.lab_catalog import LabCatalog as LabCatalogModel
from models.lab_booking import LabBooking as LabBookingModel
from models.database import get_db
from models.enums import BookingStatus
from routes.ws_user import notify_user

# 🛡️ IMPORT YOUR SECURITY DEPENDENCIES
from typing import Optional
from dependencies import get_current_user, get_admin_user, get_optional_current_user, verify_tenant_access, verify_user_or_admin_access
from models.user import User
from models.notification import Notification
from routes.ws_medicine_orders import medicine_order_ws_manager

router = APIRouter(
    prefix="/api",
    tags=["Lab Bookings"]
)

def notify_patient_report_ready(booking_id: UUID, user_id: UUID):
    # Logic to push an FCM notification or APITXT SMS to the user
    pass

# ==========================================
# 📱 CUSTOMER APP ROUTES
# ==========================================

@router.get("/lab-bookings", response_model=list[LabBookingSchema])
def get_user_lab_bookings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Patient Action: Fetch all lab bookings for the logged-in user.
    """
    return crud_lab_booking.get_lab_bookings_by_user(db=db, user_id=current_user.id)

@router.post("/lab-bookings", response_model=LabBookingSchema, status_code=status.HTTP_201_CREATED)
async def create_lab_booking(
    booking: LabBookingCreate, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user) # 🛡️ Must be logged in!
):
    """
    Patient/Admin Action: Submit a cart of lab tests.
    """
    if current_user.role == "ADMIN":
        target_user_id = booking.user_id
    else:
        target_user_id = current_user.id

    items = db.query(LabCatalogModel).filter(LabCatalogModel.id.in_(booking.item_ids)).all()
    if not items:
        raise HTTPException(status_code=400, detail="No valid items found in cart.")

    total_amount = sum(item.price for item in items)
    
    booked_items_snapshot = [
        {"id": str(item.id), "title": item.title, "price": item.price, "type": item.type}
        for item in items
    ]

    new_booking = LabBookingModel(
        tenant_id=current_user.tenant_id,
        user_id=target_user_id,
        payment_method=booking.payment_method,
        booked_items=booked_items_snapshot,
        status="PENDING_CONFIRMATION",
        total_amount=total_amount,
        preferred_date=booking.preferred_date,
        form_details=booking.form_details
    )
    
    db.add(new_booking)
    db.commit()
    db.refresh(new_booking)

    patient_name = (
        (new_booking.form_details or {}).get("patient_name")
        if isinstance(new_booking.form_details, dict)
        else None
    ) or current_user.name or current_user.phone or "Patient"
    notif = Notification(
        user_id=new_booking.user_id,
        tenant_id=new_booking.tenant_id,
        title="New Lab Booking",
        message=f"New lab booking from {patient_name}.",
        type="NEW_LAB_BOOKING",
        reference_id=str(new_booking.id),
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    await medicine_order_ws_manager.broadcast(
        {
            "type": "NEW_LAB_BOOKING",
            "notification_id": str(notif.id),
            "booking_id": str(new_booking.id),
            "patient_name": patient_name,
            "booking": LabBookingSchema.model_validate(new_booking).model_dump(mode="json"),
        }
    )
    return new_booking




@router.patch("/lab-bookings/{booking_id}/cancel", response_model=LabBookingSchema)
def cancel_lab_booking(
    booking_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Patient Action: Cancel a lab booking.
    """
    db_booking = crud_lab_booking.get_lab_booking(db, booking_id=booking_id)
    if not db_booking:
        raise HTTPException(status_code=404, detail="Lab booking not found")
    
    if str(db_booking.user_id) != str(current_user.id) and current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Not authorized to cancel this booking")

    booking_update = LabBookingUpdate(status="CANCELLED")
    updated_booking = crud_lab_booking.update_lab_booking(db=db, db_booking=db_booking, booking_update=booking_update)
    notify_user(
        str(updated_booking.user_id),
        {"type": "lab_booking_updated", "id": str(updated_booking.id), "status": updated_booking.status},
    )
    return updated_booking


@router.get("/lab-bookings/{booking_id}/receipt")
def download_lab_receipt(
    booking_id: UUID,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Patient/Admin Action: Download a PDF receipt for the lab booking.
    """
    from fastapi.responses import Response
    from utils.pdf_generator import generate_lab_receipt_pdf
    
    db_booking = crud_lab_booking.get_lab_booking(db, booking_id=booking_id)
    if not db_booking:
        raise HTTPException(status_code=404, detail="Lab booking not found")

    if current_user and str(db_booking.user_id) != str(current_user.id) and current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Not authorized to access this receipt")
        
    # Optional authorization check
    # if str(db_booking.user_id) != str(current_user.id):
    #     raise HTTPException(status_code=403, detail="Not authorized to view this receipt")
        
    pdf_buffer = generate_lab_receipt_pdf(db_booking)
    
    headers = {
        "Content-Disposition": f'attachment; filename="receipt_{booking_id}.pdf"'
    }
    
    return Response(content=pdf_buffer.getvalue(), media_type="application/pdf", headers=headers)

# ==========================================
# 💻 ADMIN PANEL ROUTES (Highly Secured)
# ==========================================


@router.get(
    "/admin/lab-bookings/search",
    response_model=list[AdminLabBookingSearchItem],
    response_model_by_alias=True,
)
def search_admin_lab_bookings(
    q: str = "",
    status: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """
    Admin Search: Server-side search over ALL lab bookings (no tenant_id filter).
    Filters by patient name in form_details->>'patient_name' using ILIKE (backed by pg_trgm GIN index),
    plus optional status filter, ordered newest-first.
    """
    query = db.query(LabBookingModel)

    # Trim search query; when empty, return all lab bookings ordered by created_at DESC
    search_term = q.strip()
    if search_term:
        # Use JSONB ->> 'patient_name' so PostgreSQL can utilize the GIN trigram index
        query = query.filter(
            LabBookingModel.form_details["patient_name"].astext.ilike(f"%{search_term}%")
        )

    if status:
        try:
            parsed_status = BookingStatus(status.strip().upper())
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}")
        query = query.filter(LabBookingModel.status == parsed_status)

    return (
        query.order_by(LabBookingModel.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.post("/admin/lab-bookings/{booking_id}/upload-report", response_model=LabBookingSchema)
async def upload_lab_report(
    booking_id: UUID, 
    file: UploadFile = File(...), 
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user) # 🛡️ SECURED: Only Admins can do this!
):
    """
    Admin Action: Upload a PDF lab report once the results are ready.
    """
    db_booking = crud_lab_booking.get_lab_booking(db, booking_id=booking_id)
    if not db_booking:
        raise HTTPException(status_code=404, detail="Lab booking not found")

    if not file.filename.endswith(('.pdf', '.jpg', '.jpeg', '.png')):
        raise HTTPException(status_code=400, detail="Invalid file format.")

    upload_dir = "./uploads/reports"
    os.makedirs(upload_dir, exist_ok=True)

    file_extension = file.filename.split(".")[-1]
    file_path = f"{upload_dir}/lab_{booking_id}.{file_extension}"
    
    async with aiofiles.open(file_path, 'wb') as out_file:
        content = await file.read()
        await out_file.write(content)

    public_url = f"/uploads/reports/lab_{booking_id}.{file_extension}"
    
    booking_update = LabBookingUpdate(
        report_url=public_url,
        status="REPORT_READY"
    )
    
    updated_booking = crud_lab_booking.update_lab_booking(db=db, db_booking=db_booking, booking_update=booking_update)
    
    # Dispatch the notification instantly
    background_tasks.add_task(notify_patient_report_ready, booking_id, updated_booking.user_id)
    notify_user(
        str(updated_booking.user_id),
        {"type": "lab_booking_updated", "id": str(updated_booking.id), "status": updated_booking.status},
    )

    return updated_booking

@router.patch("/admin/lab-bookings/{booking_id}", response_model=LabBookingSchema)
def update_lab_booking_status(
    booking_id: UUID, 
    booking_update: LabBookingUpdate, 
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user) # 🛡️ SECURED
):
    """
    Admin Action: Update the status manually (e.g., PENDING -> SAMPLE_COLLECTED).
    """
    db_booking = crud_lab_booking.get_lab_booking(db, booking_id=booking_id)
    if not db_booking:
        raise HTTPException(status_code=404, detail="Lab booking not found")
    
    updated_booking = crud_lab_booking.update_lab_booking(db=db, db_booking=db_booking, booking_update=booking_update)
    notify_user(
        str(updated_booking.user_id),
        {"type": "lab_booking_updated", "id": str(updated_booking.id), "status": updated_booking.status},
    )
    return updated_booking


@router.delete("/admin/lab-bookings/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lab_booking(
    booking_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user) # 🛡️ SECURED
):
    """
    Admin Action: Permanently delete a lab booking.
    """
    db_booking = crud_lab_booking.get_lab_booking(db, booking_id=booking_id)
    if not db_booking:
        raise HTTPException(status_code=404, detail="Lab booking not found")

    user_id = str(db_booking.user_id)
    crud_lab_booking.delete_lab_booking(db=db, db_booking=db_booking)
    notify_user(
        user_id,
        {"type": "lab_booking_updated", "id": str(booking_id), "status": "DELETED"},
    )
    return None
