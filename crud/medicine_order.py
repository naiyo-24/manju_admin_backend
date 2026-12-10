from typing import List, Optional
from uuid import UUID
from sqlalchemy import or_
from sqlalchemy.orm import Session

from models.enums import MedicineOrderStatus
from models.medicine_order import MedicineOrder
from schemas.medicine_order import MedicineOrderUpdate


def get_medicine_order(db: Session, order_id: UUID) -> Optional[MedicineOrder]:
    return db.query(MedicineOrder).filter(MedicineOrder.id == order_id).first()


def get_medicine_orders_by_user(
    db: Session, user_id: UUID, skip: int = 0, limit: int = 100
) -> List[MedicineOrder]:
    return (
        db.query(MedicineOrder)
        .filter(MedicineOrder.user_id == user_id)
        .order_by(MedicineOrder.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def search_admin_medicine_orders(
    db: Session,
    q: str = "",
    status: Optional[MedicineOrderStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[MedicineOrder]:
    """
    Global admin listing/search over all medicine orders (no tenant_id filter).
    Matches phone, patient_name, delivery_address (ILIKE), or exact UUID id when q is a UUID.
    """
    query = db.query(MedicineOrder)
    search_term = q.strip()
    if search_term:
        pattern = f"%{search_term}%"
        filters = [
            MedicineOrder.phone.ilike(pattern),
            MedicineOrder.patient_name.ilike(pattern),
            MedicineOrder.delivery_address.ilike(pattern),
        ]
        try:
            filters.append(MedicineOrder.id == UUID(search_term))
        except ValueError:
            pass
        query = query.filter(or_(*filters))
    if status is not None:
        query = query.filter(MedicineOrder.status == status)
    return (
        query.order_by(MedicineOrder.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def create_medicine_order(db: Session, **fields) -> MedicineOrder:
    order = MedicineOrder(**fields)
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def update_medicine_order(
    db: Session,
    db_order: MedicineOrder,
    order_update: MedicineOrderUpdate,
    admin_id: Optional[UUID] = None,
) -> MedicineOrder:
    update_data = order_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_order, key, value)
    if admin_id is not None:
        db_order.admin_id = admin_id
    db.commit()
    db.refresh(db_order)
    return db_order


def delete_medicine_order(db: Session, db_order: MedicineOrder) -> None:
    db.delete(db_order)
    db.commit()
