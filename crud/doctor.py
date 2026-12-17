from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload
from uuid import UUID
from typing import List, Optional

from models.doctor import Doctor
from models.doctor_department import DoctorDepartment
from schemas.doctor import DoctorCreate, DoctorUpdate

def get_doctor(db: Session, doctor_id: UUID) -> Optional[Doctor]:
    return (
        db.query(Doctor)
        .options(joinedload(Doctor.department))
        .filter(Doctor.id == doctor_id, Doctor.is_deleted.is_(False))
        .first()
    )

def get_doctors(
    db: Session,
    skip: int = 0,
    limit: Optional[int] = None,
    tenant_id: Optional[UUID] = None,
    scope_tenant: bool = False,
    include_preferred: bool = False,
    specialty_key: Optional[str] = None,
    department_id: Optional[UUID] = None,
    location: Optional[str] = None,
    in_chamber: Optional[bool] = None,
    available_at: Optional[str] = None,
    search_term: Optional[str] = None,
) -> List[Doctor]:
    query = db.query(Doctor).options(joinedload(Doctor.department)).filter(Doctor.is_deleted.is_(False))
    if not include_preferred:
        query = query.filter(Doctor.name != "Preferred")
    if scope_tenant or tenant_id is not None:
        query = query.filter(Doctor.tenant_id == tenant_id if tenant_id is not None else Doctor.tenant_id.is_(None))
    if specialty_key:
        query = query.filter(Doctor.specialty_key == specialty_key)
    if department_id is not None:
        query = query.filter(Doctor.department_id == department_id)
    if location:
        query = query.filter(Doctor.chamber_location.ilike(location.strip()))
    if in_chamber is not None:
        query = query.filter(Doctor.is_in_chamber.is_(in_chamber))
    if available_at:
        query = query.filter(Doctor.available_at.contains([available_at.strip().upper()]))
    if search_term:
        search_pattern = f"%{search_term}%"
        query = query.filter(
            or_(
                Doctor.name.ilike(search_pattern),
                Doctor.specialty_key.ilike(search_pattern),
            )
        )
    if skip:
        query = query.offset(skip)
    if limit is not None:
        query = query.limit(limit)
    return query.all()


def get_or_create_preferred_doctor(db: Session, tenant_id: Optional[UUID] = None) -> Doctor:
    """Return the single global 'Preferred' doctor, creating it only if none exists."""
    preferred = db.query(Doctor).filter(Doctor.name == "Preferred").first()
    if preferred:
        return preferred

    preferred = Doctor(
        tenant_id=None,
        name="Preferred",
        specialty_key="General",
        fee=0.0,
        about="Default preferred doctor when no specific doctor is selected.",
    )
    db.add(preferred)
    db.commit()
    db.refresh(preferred)
    return preferred

def _sync_department_specialty(db: Session, department_id: Optional[UUID], current_specialty: Optional[str]) -> Optional[str]:
    """Sync specialty_key from DoctorDepartment.key when a valid department_id is selected."""
    if department_id is not None:
        dept = db.query(DoctorDepartment).filter(DoctorDepartment.id == department_id).first()
        if dept:
            return dept.key
    return current_specialty


def create_doctor(db: Session, doctor: DoctorCreate, context_tenant_id: Optional[UUID] = None) -> Doctor:
    doctor_data = doctor.model_dump()
    if context_tenant_id:
        doctor_data["tenant_id"] = context_tenant_id
    synced_key = _sync_department_specialty(
        db, doctor_data.get("department_id"), doctor_data.get("specialty_key")
    )
    doctor_data["specialty_key"] = synced_key or "GENERAL"
    db_doctor = Doctor(**doctor_data)
    db.add(db_doctor)
    db.commit()
    db.refresh(db_doctor)
    return db_doctor


def update_doctor(db: Session, db_doctor: Doctor, doctor_update: DoctorUpdate) -> Doctor:
    update_data = doctor_update.model_dump(exclude_unset=True)
    if "department_id" in update_data and "specialty_key" not in update_data:
        synced_key = _sync_department_specialty(
            db, update_data.get("department_id"), db_doctor.specialty_key
        )
        if synced_key:
            update_data["specialty_key"] = synced_key
    for key, value in update_data.items():
        setattr(db_doctor, key, value)
    db.commit()
    db.refresh(db_doctor)
    return db_doctor

def delete_doctor(db: Session, db_doctor: Doctor) -> Doctor:
    db_doctor.is_deleted = True
    db.commit()
    db.refresh(db_doctor)
    return db_doctor
