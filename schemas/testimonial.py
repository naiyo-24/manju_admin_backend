from pydantic import BaseModel, ConfigDict
from typing import Optional
from uuid import UUID
from datetime import datetime

class TestimonialBase(BaseModel):
    tenant_id: Optional[UUID] = None
    author_name: str
    role_or_title: Optional[str] = None
    message: str
    rating: int = 5
    image_url: Optional[str] = None
    is_active: bool = True

class TestimonialCreate(TestimonialBase):
    pass

class TestimonialUpdate(BaseModel):
    author_name: Optional[str] = None
    role_or_title: Optional[str] = None
    message: Optional[str] = None
    rating: Optional[int] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None

class Testimonial(TestimonialBase):
    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)