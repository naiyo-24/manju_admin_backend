import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, Integer, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from .database import Base


class OutdoorDoctor(Base):
    __tablename__ = "outdoor_doctors"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    category_id = Column(UUID(as_uuid=True), ForeignKey("outdoor_categories.id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String, nullable=False)
    specialty = Column(String, nullable=True)
    qualifications = Column(JSONB, default=list)
    experience_badge = Column(String, nullable=True)
    schedule_day = Column(String, nullable=True)
    schedule_time = Column(String, nullable=True)
    address = Column(String, nullable=True)

    name_en = Column(String, nullable=False)
    specialty_en = Column(String, nullable=True)
    qualifications_en = Column(JSONB, default=list)
    experience_badge_en = Column(String, nullable=True)
    schedule_day_en = Column(String, nullable=True)
    schedule_time_en = Column(String, nullable=True)
    address_en = Column(String, nullable=True)

    image_url = Column(String, nullable=True)
    disease_image_url = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    category = relationship("OutdoorCategory")


class OutdoorLabTest(Base):
    __tablename__ = "outdoor_lab_tests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    name_en = Column(String, nullable=False)
    description_en = Column(String, nullable=True)
    image_url = Column(String, nullable=True)
    video_url = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class OutdoorCategory(Base):
    __tablename__ = "outdoor_categories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    title = Column(String, nullable=False)
    title_en = Column(String, nullable=True)
    image_url = Column(String, nullable=True)
    video_url = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
