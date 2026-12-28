from sqlalchemy.orm import Session
from uuid import UUID
from typing import List, Optional
from fastapi import HTTPException

from models.lab_booking import LabBooking
from models.lab_catalog import LabCatalog
from models.enums import BookingStatus
from schemas.lab_booking import LabBookingCreate, LabBookingUpdate

def get_lab_booking(db: Session, booking_id: UUID) -> Optional[LabBooking]:
    return db.query(LabBooking).filter(LabBooking.id == booking_id).first()

def get_lab_bookings_by_user(db: Session, user_id: UUID, skip: int = 0, limit: int = 100) -> List[LabBooking]:
    return db.query(LabBooking).filter(LabBooking.user_id == user_id).offset(skip).limit(limit).all()

def get_lab_bookings(
    db: Session, skip: int = 0, limit: int = 100, tenant_id: Optional[UUID] = None
) -> List[LabBooking]:
    query = db.query(LabBooking)
    if tenant_id:
        query = query.filter(LabBooking.tenant_id == tenant_id)
    return query.offset(skip).limit(limit).all()

def _build_booked_items(
    db: Session,
    item_ids: List[UUID],
    existing_items: Optional[list] = None,
) -> tuple[float, list[dict]]:
    """Fetch catalog items, preserve existing snapshots if removed from catalog, and compute total."""
    unique_ids = list(dict.fromkeys(item_ids))
    catalog_items = db.query(LabCatalog).filter(LabCatalog.id.in_(unique_ids)).all()
    catalog_map = {str(item.id): item for item in catalog_items}
    existing_map = {
        str(entry["id"]): entry
        for entry in (existing_items or [])
        if isinstance(entry, dict) and "id" in entry
    }

    booked_items_json = []
    for item_id in unique_ids:
        key = str(item_id)
        if key in catalog_map:
            item = catalog_map[key]
            booked_items_json.append(
                {"id": key, "title": item.title, "type": item.type, "price": item.price}
            )
        elif key in existing_map:
            booked_items_json.append(existing_map[key])
        else:
            raise HTTPException(status_code=400, detail="One or more items in the cart are invalid")

    total_amount = sum(float(entry.get("price", 0)) for entry in booked_items_json)
    return total_amount, booked_items_json


def create_lab_booking(db: Session, booking: LabBookingCreate, context_tenant_id: Optional[UUID] = None) -> LabBooking:
    total_amount, booked_items_json = _build_booked_items(db, booking.item_ids)

    # Save to DB
    tenant_id_to_use = context_tenant_id if context_tenant_id else booking.tenant_id
    db_booking = LabBooking(
        tenant_id=tenant_id_to_use,
        user_id=booking.user_id,
        payment_method=booking.payment_method,
        status=BookingStatus.PENDING_CONFIRMATION,
        total_amount=total_amount,
        preferred_date=booking.preferred_date,
        form_details=booking.form_details,
        admin_notes=booking.admin_notes,
        booked_items=booked_items_json
    )
    db.add(db_booking)
    db.commit()
    db.refresh(db_booking)
    return db_booking

def update_lab_booking(db: Session, db_booking: LabBooking, booking_update: LabBookingUpdate) -> LabBooking:
    update_data = booking_update.model_dump(exclude_unset=True)
    if "item_ids" in update_data:
        item_ids = update_data.pop("item_ids")
        if item_ids is not None:
            total_amount, booked_items_json = _build_booked_items(
                db, item_ids, existing_items=db_booking.booked_items
            )
            db_booking.total_amount = total_amount
            db_booking.booked_items = booked_items_json

    for key, value in update_data.items():
        setattr(db_booking, key, value)
    db.commit()
    db.refresh(db_booking)
    return db_booking

def delete_lab_booking(db: Session, db_booking: LabBooking) -> LabBooking:
    db.delete(db_booking)
    db.commit()
    return db_booking

def assign_agent_to_booking(
    db: Session, 
    booking_id: UUID, 
    agent_id: UUID, 
    admin_notes: Optional[str] = None
) -> Optional[LabBooking]:
    db_booking = get_lab_booking(db, booking_id)
    if not db_booking:
        return None
        
    db_booking.agent_id = agent_id
    db_booking.status = BookingStatus.AGENT_ASSIGNED
    
    if admin_notes:
        db_booking.admin_notes = admin_notes
        
    db.commit()
    db.refresh(db_booking)
    return db_booking

def get_admin_lab_bookings(
    db: Session, 
    tenant_id: Optional[UUID] = None, 
    status: Optional[BookingStatus] = None,
    skip: int = 0, 
    limit: int = 100
) -> List[LabBooking]:
    """Admin dashboard query with dynamic filtering."""
    query = db.query(LabBooking)
    
    # Filter by tenant if applicable
    if tenant_id:
        query = query.filter(LabBooking.tenant_id == tenant_id)
        
    # Filter by status (e.g., viewing only PENDING_CONFIRMATION)
    if status:
        query = query.filter(LabBooking.status == status)
        
    return query.order_by(LabBooking.created_at.desc()).offset(skip).limit(limit).all()
