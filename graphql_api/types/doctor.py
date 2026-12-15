import strawberry
from typing import List, Optional
from uuid import UUID
from datetime import datetime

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
    created_at: datetime
