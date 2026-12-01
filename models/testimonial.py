import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Integer, Boolean, DateTime, UUID
from .database import Base

class Testimonial(Base):
    __tablename__ = "testimonials"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=True, index=True)

    author_name = Column(String, nullable=False)
    role_or_title = Column(String, nullable=True)  # e.g. "Patient"
    message = Column(Text, nullable=False)
    rating = Column(Integer, default=5)            # 1-5 stars
    image_url = Column(String, nullable=True)      # optional photo/avatar
    is_active = Column(Boolean, default=True)      # allows admin to hide/show
    created_at = Column(DateTime, default=datetime.utcnow)