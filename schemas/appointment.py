from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime, date
from models.enums import BookingStatus

class AppointmentBase(BaseModel):
    tenant_id: Optional[UUID] = None
    user_id: UUID
    doctor_id: Optional[UUID] = None
    status: BookingStatus = BookingStatus.PENDING_CONFIRMATION
    preferred_date: date
    form_details: Optional[Any] = None
    prescription_url: Optional[str] = None
    admin_notes: Optional[str] = Field(None, alias="adminNotes")

    model_config = ConfigDict(populate_by_name=True)

class AppointmentCreate(AppointmentBase):
    pass

class AppointmentUpdate(BaseModel):
    user_id: Optional[UUID] = None
    doctor_id: Optional[UUID] = None
    agent_id: Optional[UUID] = None  # ADDED: To assign staff
    admin_notes: Optional[str] = Field(None, alias="adminNotes")
    status: Optional[BookingStatus] = None
    preferred_date: Optional[date] = None
    form_details: Optional[Any] = None
    prescription_url: Optional[str] = None

    model_config = ConfigDict(populate_by_name=True)

class Appointment(AppointmentBase):
    id: UUID
    admin_notes: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminAppointmentSearchItem(BaseModel):
    """CamelCase response model matching GraphQL getAdminAppointments for Flutter Admin search."""

    id: UUID
    user_id: UUID = Field(..., alias="userId")
    doctor_id: UUID = Field(..., alias="doctorId")
    status: BookingStatus
    preferred_date: date = Field(..., alias="preferredDate")
    form_details: Optional[Any] = Field(None, alias="formDetails")
    prescription_url: Optional[str] = Field(None, alias="prescriptionUrl")
    admin_notes: Optional[str] = Field(None, alias="adminNotes")
    created_at: datetime = Field(..., alias="createdAt")

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)
