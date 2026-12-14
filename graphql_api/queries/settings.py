import strawberry
from typing import Optional
from uuid import UUID

from models.clinic_settings import ClinicSettings as ClinicSettingsModel
from models.database import SessionLocal
from utils.cache import get_cache, set_cache

@strawberry.type
class ClinicSettingsType:
    id: UUID
    primary_phone: str
    whatsapp_number: str
    email: str
    address: str
    support_hours: Optional[str]

@strawberry.type
class SettingsQuery:
    
    @strawberry.field
    def get_clinic_contact_details(self) -> Optional[ClinicSettingsType]:
        """
        Public/App Action: Fetches the clinic's dynamic contact information.
        """
        cached = get_cache("settings:clinic")
        if cached is not None:
            return ClinicSettingsType(
                id=UUID(cached["id"]),
                primary_phone=cached["primary_phone"],
                whatsapp_number=cached["whatsapp_number"],
                email=cached["email"],
                address=cached["address"],
                support_hours=cached.get("support_hours"),
            )
        with SessionLocal() as db:
            # Always fetch the first row
            db_settings = db.query(ClinicSettingsModel).first()
            if db_settings:
                set_cache(
                    "settings:clinic",
                    {
                        "id": str(db_settings.id),
                        "primary_phone": db_settings.primary_phone,
                        "whatsapp_number": db_settings.whatsapp_number,
                        "email": db_settings.email,
                        "address": db_settings.address,
                        "support_hours": db_settings.support_hours,
                    },
                    ttl=86400,
                )
            return db_settings
