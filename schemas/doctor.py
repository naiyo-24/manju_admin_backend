from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from schemas.doctor_department import DoctorDepartmentOut

class DoctorBase(BaseModel):
    tenant_id: Optional[UUID] = None
    name: str
    specialty_key: str
    experience: Optional[str] = None
    fee: float
    image_url: Optional[str] = None
    about: Optional[str] = None
    qualification: Optional[str] = None
    hospitals: Optional[List[str]] = None
    chamber_location: Optional[str] = None
    is_in_chamber: bool = False
    available_at: List[str] = Field(default_factory=list)
    department_id: Optional[UUID] = None

    @field_validator("available_at", mode="before")
    @classmethod
    def normalize_available_at(cls, v):
        if v is None:
            return []
        seen = []
        for item in v:
            cleaned = str(item).strip().upper()
            if cleaned and cleaned not in seen:
                seen.append(cleaned)
        return seen

class DoctorCreate(DoctorBase):
    specialty_key: Optional[str] = None


class DoctorChamberUpdate(BaseModel):
    chamber_location: Optional[str] = None
    is_in_chamber: Optional[bool] = None

    @field_validator("chamber_location", mode="before")
    @classmethod
    def normalize_chamber_location(cls, v):
        if v is None:
            return None
        cleaned = str(v).strip().upper()
        if not cleaned:
            return None
        if cleaned not in ("BERABERI", "RATANPUR"):
            raise ValueError("chamber_location must be 'BERABERI', 'RATANPUR', or null")
        return cleaned

class DoctorUpdate(BaseModel):
    name: Optional[str] = None
    specialty_key: Optional[str] = None
    experience: Optional[str] = None
    fee: Optional[float] = None
    image_url: Optional[str] = None
    about: Optional[str] = None
    qualification: Optional[str] = None
    hospitals: Optional[List[str]] = None
    chamber_location: Optional[str] = None
    is_in_chamber: Optional[bool] = None
    available_at: Optional[List[str]] = None
    department_id: Optional[UUID] = None

    @field_validator("available_at", mode="before")
    @classmethod
    def normalize_available_at_update(cls, v):
        if v is None:
            return None
        seen = []
        for item in v:
            cleaned = str(item).strip().upper()
            if cleaned and cleaned not in seen:
                seen.append(cleaned)
        return seen

class Doctor(DoctorBase):
    id: UUID
    department: Optional[DoctorDepartmentOut] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
