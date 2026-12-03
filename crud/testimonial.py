from sqlalchemy.orm import Session
from uuid import UUID
from typing import List, Optional

from models.testimonial import Testimonial
from schemas.testimonial import TestimonialCreate, TestimonialUpdate


def get_testimonial(db: Session, testimonial_id: UUID) -> Optional[Testimonial]:
    return db.query(Testimonial).filter(Testimonial.id == testimonial_id).first()


def get_testimonials(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    active_only: bool = True,
    tenant_id: Optional[UUID] = None,
) -> List[Testimonial]:
    query = db.query(Testimonial)
    if tenant_id:
        query = query.filter(Testimonial.tenant_id == tenant_id)
    if active_only:
        query = query.filter(Testimonial.is_active == True)
    return query.order_by(Testimonial.created_at.desc()).offset(skip).limit(limit).all()


def create_testimonial(
    db: Session,
    testimonial: TestimonialCreate,
    context_tenant_id: Optional[UUID] = None,
) -> Testimonial:
    testimonial_data = testimonial.model_dump()
    if context_tenant_id:
        testimonial_data["tenant_id"] = context_tenant_id
    db_testimonial = Testimonial(**testimonial_data)
    db.add(db_testimonial)
    db.commit()
    db.refresh(db_testimonial)
    return db_testimonial


def update_testimonial(
    db: Session,
    db_testimonial: Testimonial,
    testimonial_update: TestimonialUpdate,
) -> Testimonial:
    update_data = testimonial_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_testimonial, key, value)
    db.commit()
    db.refresh(db_testimonial)
    return db_testimonial


def delete_testimonial(db: Session, db_testimonial: Testimonial) -> Testimonial:
    db.delete(db_testimonial)
    db.commit()
    return db_testimonial