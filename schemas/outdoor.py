from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class OutdoorDoctorBase(BaseModel):
    name: str
    specialty: str
    qualifications: List[str] = Field(default_factory=list)
    experience_badge: Optional[str] = Field(None, alias="experienceBadge")
    schedule_day: Optional[str] = Field(None, alias="scheduleDay")
    schedule_time: Optional[str] = Field(None, alias="scheduleTime")
    address: Optional[str] = None

    name_en: str = Field(..., alias="nameEn")
    specialty_en: str = Field(..., alias="specialtyEn")
    qualifications_en: List[str] = Field(default_factory=list, alias="qualificationsEn")
    experience_badge_en: Optional[str] = Field(None, alias="experienceBadgeEn")
    schedule_day_en: Optional[str] = Field(None, alias="scheduleDayEn")
    schedule_time_en: Optional[str] = Field(None, alias="scheduleTimeEn")
    address_en: Optional[str] = Field(None, alias="addressEn")

    image_url: Optional[str] = Field(None, alias="imageUrl")
    disease_image_url: Optional[str] = Field(None, alias="diseaseImageUrl")
    is_active: bool = Field(True, alias="isActive")
    is_waiting: bool = Field(True, alias="isWaiting")
    sort_order: int = Field(0, alias="sortOrder")

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)


class OutdoorDoctorCreate(OutdoorDoctorBase):
    pass


class OutdoorDoctorUpdate(BaseModel):
    name: Optional[str] = None
    specialty: Optional[str] = None
    qualifications: Optional[List[str]] = None
    experience_badge: Optional[str] = Field(None, alias="experienceBadge")
    schedule_day: Optional[str] = Field(None, alias="scheduleDay")
    schedule_time: Optional[str] = Field(None, alias="scheduleTime")
    address: Optional[str] = None

    name_en: Optional[str] = Field(None, alias="nameEn")
    specialty_en: Optional[str] = Field(None, alias="specialtyEn")
    qualifications_en: Optional[List[str]] = Field(None, alias="qualificationsEn")
    experience_badge_en: Optional[str] = Field(None, alias="experienceBadgeEn")
    schedule_day_en: Optional[str] = Field(None, alias="scheduleDayEn")
    schedule_time_en: Optional[str] = Field(None, alias="scheduleTimeEn")
    address_en: Optional[str] = Field(None, alias="addressEn")

    image_url: Optional[str] = Field(None, alias="imageUrl")
    disease_image_url: Optional[str] = Field(None, alias="diseaseImageUrl")
    is_active: Optional[bool] = Field(None, alias="isActive")
    is_waiting: Optional[bool] = Field(None, alias="isWaiting")
    sort_order: Optional[int] = Field(None, alias="sortOrder")

    model_config = ConfigDict(populate_by_name=True)


class OutdoorDoctorResponse(OutdoorDoctorBase):
    id: UUID
    tenant_id: Optional[UUID] = Field(None, alias="tenantId")


class OutdoorLabTestBase(BaseModel):
    name: str
    description: Optional[str] = None
    name_en: str = Field(..., alias="nameEn")
    description_en: Optional[str] = Field(None, alias="descriptionEn")
    image_url: Optional[str] = Field(None, alias="imageUrl")
    video_url: Optional[str] = Field(None, alias="videoUrl")
    is_active: bool = Field(True, alias="isActive")
    is_waiting: bool = Field(True, alias="isWaiting")
    sort_order: int = Field(0, alias="sortOrder")

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)


class OutdoorLabTestCreate(OutdoorLabTestBase):
    pass


class OutdoorLabTestUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    name_en: Optional[str] = Field(None, alias="nameEn")
    description_en: Optional[str] = Field(None, alias="descriptionEn")
    image_url: Optional[str] = Field(None, alias="imageUrl")
    video_url: Optional[str] = Field(None, alias="videoUrl")
    is_active: Optional[bool] = Field(None, alias="isActive")
    is_waiting: Optional[bool] = Field(None, alias="isWaiting")
    sort_order: Optional[int] = Field(None, alias="sortOrder")

    model_config = ConfigDict(populate_by_name=True)


class OutdoorLabTestResponse(OutdoorLabTestBase):
    id: UUID
    tenant_id: Optional[UUID] = Field(None, alias="tenantId")


class OutdoorCategoryBase(BaseModel):
    title: str
    title_en: Optional[str] = Field(None, alias="titleEn")
    image_url: Optional[str] = Field(None, alias="imageUrl")
    video_url: Optional[str] = Field(None, alias="videoUrl")
    is_active: bool = Field(True, alias="isActive")
    is_waiting: bool = Field(True, alias="isWaiting")
    sort_order: int = Field(0, alias="sortOrder")

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)


class OutdoorCategoryCreate(OutdoorCategoryBase):
    pass


class OutdoorCategoryUpdate(BaseModel):
    title: Optional[str] = None
    title_en: Optional[str] = Field(None, alias="titleEn")
    image_url: Optional[str] = Field(None, alias="imageUrl")
    video_url: Optional[str] = Field(None, alias="videoUrl")
    is_active: Optional[bool] = Field(None, alias="isActive")
    is_waiting: Optional[bool] = Field(None, alias="isWaiting")
    sort_order: Optional[int] = Field(None, alias="sortOrder")

    model_config = ConfigDict(populate_by_name=True)


class OutdoorCategoryResponse(OutdoorCategoryBase):
    id: UUID
    tenant_id: Optional[UUID] = Field(None, alias="tenantId")
