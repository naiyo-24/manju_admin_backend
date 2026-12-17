import strawberry
from typing import Optional, List
from uuid import UUID

from datetime import datetime
from graphql_api.types.doctor import DoctorDepartmentType, DoctorType 
from models.doctor import Doctor as DoctorModel
from models.database import SessionLocal
from crud import doctor as crud_doctor
from utils.cache import get_cache, set_cache, get_version

@strawberry.type
class DoctorQuery:
    
    @strawberry.field
    def get_doctors(
        self, 
        info: strawberry.Info,
        specialty_key: Optional[str] = None, 
        department_id: Optional[UUID] = None,
        location: Optional[str] = None,
        in_chamber: Optional[bool] = None,
        available_at: Optional[str] = None,
        search_term: Optional[str] = None,
        limit: Optional[int] = None, 
        skip: int = 0
    ) -> List[DoctorType]:
        """
        Discovery Query: Fetches a list of doctors with optional filtering and search.
        Admins only see doctors belonging to their tenant; app users see all doctors.
        """
        is_admin = info.context.get("role") == "ADMIN"
        tenant_id = info.context.get("tenant_id") if is_admin else None
        ver = get_version("doctors")
        cache_key = (
            f"doctors:v{ver}:list:{tenant_id}:{is_admin}:{specialty_key}:{department_id}:{location}:{in_chamber}:{available_at}:{skip}:{limit}"
            if ver is not None
            else None
        )
        if not search_term and cache_key:
            cached = get_cache(cache_key)
            if cached is not None:
                return [
                    DoctorType(
                        id=UUID(d["id"]),
                        name=d["name"],
                        specialty_key=d["specialty_key"],
                        experience=d.get("experience"),
                        fee=d["fee"],
                        image_url=d.get("image_url"),
                        about=d.get("about"),
                        qualification=d.get("qualification"),
                        hospitals=d.get("hospitals") or [],
                        chamber_location=d.get("chamber_location"),
                        is_in_chamber=bool(d.get("is_in_chamber", False)),
                        available_at=d.get("available_at") or [],
                        department_id=UUID(d["department_id"]) if d.get("department_id") else None,
                        department=(
                            DoctorDepartmentType(
                                id=UUID(d["department"]["id"]),
                                name=d["department"]["name"],
                                key=d["department"]["key"],
                                icon_key=d["department"]["icon_key"],
                            )
                            if d.get("department")
                            else None
                        ),
                        created_at=datetime.fromisoformat(d["created_at"]),
                    )
                    for d in cached
                ]

        with SessionLocal() as db:
            doctors = crud_doctor.get_doctors(
                db,
                skip=skip,
                limit=limit,
                tenant_id=tenant_id,
                scope_tenant=is_admin,
                include_preferred=False,
                specialty_key=specialty_key,
                department_id=department_id,
                location=location,
                in_chamber=in_chamber,
                available_at=available_at,
                search_term=search_term,
            )
            if not search_term and cache_key:
                set_cache(
                    cache_key,
                    [
                        {
                            "id": str(d.id),
                            "name": d.name,
                            "specialty_key": d.specialty_key,
                            "experience": d.experience,
                            "fee": d.fee,
                            "image_url": d.image_url,
                            "about": d.about,
                            "qualification": d.qualification,
                            "hospitals": d.hospitals or [],
                            "chamber_location": d.chamber_location,
                            "is_in_chamber": bool(d.is_in_chamber),
                            "available_at": d.available_at or [],
                            "department_id": str(d.department_id) if d.department_id else None,
                            "department": (
                                {
                                    "id": str(d.department.id),
                                    "name": d.department.name,
                                    "key": d.department.key,
                                    "icon_key": d.department.icon_key,
                                }
                                if d.department
                                else None
                            ),
                            "created_at": d.created_at.isoformat(),
                        }
                        for d in doctors
                    ],
                    ttl=86400,
                )
            return doctors

    @strawberry.field
    def get_doctor_by_id(self, doctor_id: UUID) -> Optional[DoctorType]:
        ver = get_version("doctors")
        cache_key = f"doctors:v{ver}:id:{doctor_id}" if ver is not None else None
        cached = get_cache(cache_key) if cache_key else None
        if cached is not None:
            return DoctorType(
                id=UUID(cached["id"]),
                name=cached["name"],
                specialty_key=cached["specialty_key"],
                experience=cached.get("experience"),
                fee=cached["fee"],
                image_url=cached.get("image_url"),
                about=cached.get("about"),
                qualification=cached.get("qualification"),
                hospitals=cached.get("hospitals") or [],
                chamber_location=cached.get("chamber_location"),
                is_in_chamber=bool(cached.get("is_in_chamber", False)),
                available_at=cached.get("available_at") or [],
                department_id=UUID(cached["department_id"]) if cached.get("department_id") else None,
                department=(
                    DoctorDepartmentType(
                        id=UUID(cached["department"]["id"]),
                        name=cached["department"]["name"],
                        key=cached["department"]["key"],
                        icon_key=cached["department"]["icon_key"],
                    )
                    if cached.get("department")
                    else None
                ),
                created_at=datetime.fromisoformat(cached["created_at"]),
            )
        with SessionLocal() as db:
            db_doctor = db.query(DoctorModel).filter(DoctorModel.id == doctor_id, DoctorModel.is_deleted.is_(False)).first()
            if not db_doctor:
                return None
            if cache_key:
                set_cache(
                    cache_key,
                    {
                        "id": str(db_doctor.id),
                        "name": db_doctor.name,
                        "specialty_key": db_doctor.specialty_key,
                        "experience": db_doctor.experience,
                        "fee": db_doctor.fee,
                        "image_url": db_doctor.image_url,
                        "about": db_doctor.about,
                        "qualification": db_doctor.qualification,
                        "hospitals": db_doctor.hospitals or [],
                        "chamber_location": db_doctor.chamber_location,
                        "is_in_chamber": bool(db_doctor.is_in_chamber),
                        "available_at": db_doctor.available_at or [],
                        "department_id": str(db_doctor.department_id) if db_doctor.department_id else None,
                        "department": (
                            {
                                "id": str(db_doctor.department.id),
                                "name": db_doctor.department.name,
                                "key": db_doctor.department.key,
                                "icon_key": db_doctor.department.icon_key,
                            }
                            if db_doctor.department
                            else None
                        ),
                        "created_at": db_doctor.created_at.isoformat(),
                    },
                    ttl=86400,
                )
            return db_doctor
