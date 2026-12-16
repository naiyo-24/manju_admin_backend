import re
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from dependencies import get_admin_user
from models.database import get_db
from models.doctor_department import DoctorDepartment as DoctorDepartmentModel
from models.user import User
from schemas.doctor_department import (
    DoctorDepartmentCreate,
    DoctorDepartmentOut,
    DoctorDepartmentUpdate,
)
from utils.cache import bump_version, get_cache, get_version, set_cache

router = APIRouter(tags=["Doctor Departments"])


def _normalize_key(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", name.strip()).strip("_")
    return cleaned.upper() or "GENERAL"


@router.get("/api/departments", response_model=List[DoctorDepartmentOut])
def get_public_departments(db: Session = Depends(get_db)):
    """Mobile App Public: List active doctor departments ordered by sort_order, name."""
    ver = get_version("departments")
    cache_key = f"departments:v{ver}:active" if ver is not None else None
    cached = get_cache(cache_key) if cache_key else None
    if cached is not None:
        return cached

    departments = (
        db.query(DoctorDepartmentModel)
        .filter(DoctorDepartmentModel.is_active.is_(True))
        .order_by(DoctorDepartmentModel.sort_order.asc(), DoctorDepartmentModel.name.asc())
        .all()
    )
    if cache_key:
        serialized = [
            DoctorDepartmentOut.model_validate(d).model_dump(mode="json")
            for d in departments
        ]
        set_cache(cache_key, serialized, ttl=86400)
    return departments


@router.get("/api/admin/departments", response_model=List[DoctorDepartmentOut])
def list_admin_departments(
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Action: List all doctor departments (active and inactive)."""
    return (
        db.query(DoctorDepartmentModel)
        .order_by(DoctorDepartmentModel.sort_order.asc(), DoctorDepartmentModel.name.asc())
        .all()
    )


@router.post(
    "/api/admin/departments",
    response_model=DoctorDepartmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_department(
    payload: DoctorDepartmentCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Action: Create a new doctor department."""
    key = _normalize_key(payload.key or payload.name)
    dept = DoctorDepartmentModel(
        tenant_id=admin_user.tenant_id,
        name=payload.name.strip(),
        key=key,
        icon_key=payload.icon_key or "medical_services",
        is_active=payload.is_active,
        sort_order=payload.sort_order,
    )
    db.add(dept)
    db.commit()
    db.refresh(dept)
    bump_version("departments")
    bump_version("doctors")
    return dept


@router.patch("/api/admin/departments/{department_id}", response_model=DoctorDepartmentOut)
def update_department(
    department_id: UUID,
    payload: DoctorDepartmentUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Action: Update a doctor department."""
    dept = (
        db.query(DoctorDepartmentModel)
        .filter(DoctorDepartmentModel.id == department_id)
        .first()
    )
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")

    if payload.name is not None:
        dept.name = payload.name.strip()
    if payload.key is not None:
        dept.key = _normalize_key(payload.key)
    if payload.icon_key is not None:
        dept.icon_key = payload.icon_key
    if payload.is_active is not None:
        dept.is_active = payload.is_active
    if payload.sort_order is not None:
        dept.sort_order = payload.sort_order

    db.commit()
    db.refresh(dept)
    bump_version("departments")
    bump_version("doctors")
    return dept


@router.delete(
    "/api/admin/departments/{department_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_department(
    department_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Action: Delete a doctor department."""
    dept = (
        db.query(DoctorDepartmentModel)
        .filter(DoctorDepartmentModel.id == department_id)
        .first()
    )
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")

    db.delete(dept)
    db.commit()
    bump_version("departments")
    bump_version("doctors")
    return None
