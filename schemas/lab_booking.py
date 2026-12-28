from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, Any, List
from uuid import UUID
from datetime import datetime, date
from models.enums import BookingStatus

class LabBookingCreate(BaseModel):
    tenant_id: Optional[UUID] = None
    user_id: UUID
    item_ids: List[UUID]  # Frontend sends a list of cart item IDs!
    payment_method: str = "COD" # Can be "COD" or "ONLINE"
    preferred_date: date
    form_details: Optional[Any] = None
    admin_notes: Optional[str] = Field(None, alias="adminNotes")

    model_config = ConfigDict(populate_by_name=True)

class LabBookingUpdate(BaseModel):
    status: Optional[BookingStatus] = None
    payment_method: Optional[str] = None
    report_url: Optional[str] = None
    agent_id: Optional[UUID] = None  # ADDED: To assign lab tech
    admin_notes: Optional[str] = Field(None, alias="adminNotes")
    preferred_date: Optional[date] = None
    form_details: Optional[Any] = None
    item_ids: Optional[List[UUID]] = None

    model_config = ConfigDict(populate_by_name=True)

class LabBooking(BaseModel):
    id: UUID
    tenant_id: Optional[UUID] = None
    user_id: UUID
    payment_method: str
    booked_items: Any
    status: BookingStatus
    total_amount: float
    preferred_date: date
    form_details: Optional[Any] = None
    report_url: Optional[str] = None
    admin_notes: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminLabBookingSearchItem(BaseModel):
    """CamelCase response model matching GraphQL getAdminLabBookings for Flutter Admin search."""

    id: UUID
    user_id: UUID = Field(..., alias="userId")
    payment_method: str = Field(..., alias="paymentMethod")
    booked_items: Any = Field(..., alias="bookedItems")
    status: BookingStatus
    total_amount: float = Field(..., alias="totalAmount")
    preferred_date: date = Field(..., alias="preferredDate")
    form_details: Optional[Any] = Field(None, alias="formDetails")
    report_url: Optional[str] = Field(None, alias="reportUrl")
    admin_notes: Optional[str] = Field(None, alias="adminNotes")
    created_at: datetime = Field(..., alias="createdAt")

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)
