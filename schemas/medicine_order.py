from datetime import datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator

from models.enums import MedicineOrderStatus


class MedicineItem(BaseModel):
    name: str
    quantity: Optional[str] = None


class MedicineOrderUpdate(BaseModel):
    user_id: Optional[UUID] = Field(None, alias="userId")
    phone: Optional[str] = None
    medicines: Optional[List[MedicineItem]] = None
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
    prescription_url: Optional[str] = Field(None, alias="prescriptionUrl")
    medicines: List[MedicineItem] = Field(default_factory=list)
    patient_name: Optional[str] = Field(None, alias="patientName")
    age: Optional[str] = None
    gender: Optional[str] = None
    delivery_address: Optional[str] = Field(None, alias="deliveryAddress")
    notes: Optional[str] = None
    admin_notes: Optional[str] = Field(None, alias="adminNotes")
    total_amount: Optional[float] = Field(None, alias="totalAmount")
    status: MedicineOrderStatus
    created_at: datetime = Field(..., alias="createdAt")

    @field_validator("medicines", mode="before")
    @classmethod
    def default_medicines_list(cls, v):
        return v if v is not None else []

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)
