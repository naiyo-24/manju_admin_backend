import strawberry
from typing import List, Optional
from uuid import UUID
from datetime import datetime

@strawberry.type
class DoctorDepartmentType:
    id: UUID
    name: str
    key: str
    icon_key: str


@strawberry.type
class DoctorType:
    id: UUID
    name: str
    specialty_key: str
    experience: Optional[str]
    fee: float
    image_url: Optional[str]
    about: Optional[str]
    qualification: Optional[str] = None
    hospitals: Optional[List[str]] = None
    chamber_location: Optional[str] = None
    is_in_chamber: bool = False
    available_at: List[str] = strawberry.field(default_factory=list)
    department_id: Optional[UUID] = None
    department: Optional[DoctorDepartmentType] = None
    created_at: datetime
