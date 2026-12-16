import uuid
from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import UUID

from models.database import Base


class DoctorDepartment(Base):
    """Stores dynamic doctor departments with icon_key for Admin & Mobile App."""

    __tablename__ = "doctor_departments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    name = Column(String, nullable=False)
    key = Column(String, nullable=False, index=True)
    icon_key = Column(String, nullable=False, default="medical_services")
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
