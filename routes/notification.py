from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from dependencies import get_current_user
from models.database import get_db
from models.notification import Notification
from models.user import User
from schemas.notification import NotificationResponse

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("", response_model=List[NotificationResponse])
@router.get("/", response_model=List[NotificationResponse])
def get_notifications(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Notification)
    if current_user.role == "ADMIN":
        if current_user.tenant_id is not None:
            query = query.filter(Notification.tenant_id == current_user.tenant_id)
        else:
            query = query.filter(Notification.tenant_id.is_(None))
    else:
        query = query.filter(Notification.user_id == current_user.id)

    return query.order_by(Notification.created_at.desc()).offset(skip).limit(limit).all()


@router.patch("/read-all")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Notification).filter(Notification.is_read.is_(False))
    if current_user.role == "ADMIN":
        if current_user.tenant_id is not None:
            query = query.filter(Notification.tenant_id == current_user.tenant_id)
        else:
            query = query.filter(Notification.tenant_id.is_(None))
    else:
        query = query.filter(Notification.user_id == current_user.id)

    updated = query.update({Notification.is_read: True}, synchronize_session=False)
    db.commit()
    return {"updated": updated}


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")

    if current_user.role != "ADMIN" and str(notif.user_id) != str(current_user.id):
        raise HTTPException(status_code=403, detail="Not authorized")

    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return notif
