import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Float, DateTime, ForeignKey, UUID, Enum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from .database import Base
from .enums import MedicineOrderStatus


class MedicineOrder(Base):
    __tablename__ = "medicine_orders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Links to users table: patient (user_id) and handling/creating admin (admin_id)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    admin_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    tenant_id = Column(UUID(as_uuid=True), nullable=True, index=True)

    # Required phone; prescription_url is optional when medicines list is provided
    phone = Column(String, nullable=False, index=True)
    prescription_url = Column(String, nullable=True)
    medicines = Column(JSONB, nullable=False, default=list, server_default="[]")

    # Optional patient and order details
    patient_name = Column(String, nullable=True)
    age = Column(String, nullable=True)
    gender = Column(String, nullable=True)
    delivery_address = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    admin_notes = Column(Text, nullable=True)
    total_amount = Column(Float, nullable=True)

    status = Column(
        Enum(MedicineOrderStatus, name="medicineorderstatus"),
        nullable=False,
        default=MedicineOrderStatus.PENDING_CONFIRMATION,
    )
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", foreign_keys=[user_id])
    admin = relationship("User", foreign_keys=[admin_id])

    @property
    def accepted_by_name(self):
        return self.admin.name if self.admin else None
