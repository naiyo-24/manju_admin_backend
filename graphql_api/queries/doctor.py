import strawberry
from typing import Optional, List
from uuid import UUID

from graphql_api.types.doctor import DoctorType 
from models.doctor import Doctor as DoctorModel
from models.database import SessionLocal
from crud import doctor as crud_doctor

@strawberry.type
class DoctorQuery:
    
    @strawberry.field
    def get_doctors(
        self, 
        info: strawberry.Info,
        specialty_key: Optional[str] = None, 
        search_term: Optional[str] = None,
        limit: Optional[int] = None, 
        skip: int = 0
    ) -> List[DoctorType]:
        """
        Discovery Query: Fetches a list of doctors with optional filtering and search.
        Admins only see doctors belonging to their tenant; app users see all doctors.
        """
        with SessionLocal() as db:
            is_admin = info.context.get("role") == "ADMIN"
            return crud_doctor.get_doctors(
                db,
                skip=skip,
                limit=limit,
                tenant_id=info.context.get("tenant_id") if is_admin else None,
                scope_tenant=is_admin,
                include_preferred=False,
                specialty_key=specialty_key,
                search_term=search_term,
            )

    @strawberry.field
    def get_doctor_by_id(self, doctor_id: UUID) -> Optional[DoctorType]:
        with SessionLocal() as db:
            db_doctor = db.query(DoctorModel).filter(DoctorModel.id == doctor_id, DoctorModel.is_deleted.is_(False)).first()
            if not db_doctor:
                return None
            return db_doctor
