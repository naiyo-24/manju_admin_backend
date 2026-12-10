from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

from models.enums import MedicineOrderStatus


class MedicineOrderUpdate(BaseModel):
    user_id: Optional[UUID] = Field(None, alias="userId")
    phone: Optional[str] = None
    patient_name: Optional[str] = Field(None, alias="patientName")
    age: Optional[str] = None
    gender: Optional[str] = None
    delivery_address: Optional[str] = Field(None, alias="deliveryAddress")
    notes: Optional[str] = None
    admin_notes: Optional[str] = Field(None, alias="adminNotes")
    total_amount: Optional[float] = Field(None, alias="totalAmount")
    status: Optional[MedicineOrderStatus] = None

    model_config = ConfigDict(populate_by_name=True)


class MedicineOrderResponse(BaseModel):
    id: UUID
    user_id: Optional[UUID] = Field(None, alias="userId")
    admin_id: Optional[UUID] = Field(None, alias="adminId")
    accepted_by_name: Optional[str] = Field(None, alias="acceptedByName")
    tenant_id: Optional[UUID] = Field(None, alias="tenantId")
    phone: str
    prescription_url: str = Field(..., alias="prescriptionUrl")
    patient_name: Optional[str] = Field(None, alias="patientName")
    age: Optional[str] = None
    gender: Optional[str] = None
    delivery_address: Optional[str] = Field(None, alias="deliveryAddress")
    notes: Optional[str] = None
    admin_notes: Optional[str] = Field(None, alias="adminNotes")
    total_amount: Optional[float] = Field(None, alias="totalAmount")
    status: MedicineOrderStatus
    created_at: datetime = Field(..., alias="createdAt")

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)
