from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict


class DoctorDepartmentBase(BaseModel):
    name: str
    key: Optional[str] = None
    icon_key: str = "medical_services"
    is_active: bool = True
    sort_order: int = 0


class DoctorDepartmentCreate(DoctorDepartmentBase):
    pass


class DoctorDepartmentUpdate(BaseModel):
    name: Optional[str] = None
    key: Optional[str] = None
    icon_key: Optional[str] = None
    is_active: Optional[bool] = None
    sort_order: Optional[int] = None


class DoctorDepartmentOut(BaseModel):
    id: UUID
    tenant_id: Optional[UUID] = None
    name: str
    key: str
    icon_key: str
    is_active: bool
    sort_order: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
