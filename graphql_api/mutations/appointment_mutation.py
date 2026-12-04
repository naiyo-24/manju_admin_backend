import strawberry
from typing import Optional
from uuid import UUID
from datetime import date
from strawberry.scalars import JSON

from graphql_api.types.appointment import AppointmentType
from schemas.appointment import AppointmentCreate
from crud import appointment as crud_appointment
from crud import doctor as crud_doctor
from models.database import get_db

@strawberry.input
class BookAppointmentInput:
    user_id: UUID
    doctor_id: Optional[UUID] = None
    preferred_date: date
    form_details: Optional[JSON] = None

@strawberry.type
class AppointmentMutation:
    
    @strawberry.mutation
    def book_appointment(self, info: strawberry.Info, input_data: BookAppointmentInput) -> AppointmentType:
        """
        Patient/Admin Action: Books a new appointment with a doctor.
        """
        auth_user_id = info.context.get("user_id")
        role = info.context.get("role")
        tenant_id = info.context.get("tenant_id")
        if not auth_user_id:
            raise Exception("Unauthorized access. Authentication required.")

        db = next(get_db())
        target_user_id = input_data.user_id if role == "ADMIN" else UUID(auth_user_id)
        effective_tenant_id = UUID(tenant_id) if tenant_id else None
        doctor_id = input_data.doctor_id
        if doctor_id is None:
            doctor_id = crud_doctor.get_or_create_preferred_doctor(
                db, tenant_id=effective_tenant_id
            ).id
        
        # 1. Map the GraphQL Input directly into your existing Pydantic schema
        appointment_create = AppointmentCreate(
            user_id=target_user_id,
            doctor_id=doctor_id,
            preferred_date=input_data.preferred_date,
            form_details=input_data.form_details,
            # Status defaults to PENDING_CONFIRMATION per your enum
        )
        
        # 2. Call your untouched, production-safe CRUD function
        db_appointment = crud_appointment.create_appointment(
            db=db,
            appointment=appointment_create,
            context_tenant_id=effective_tenant_id,
        )
        
        # 3. Return the SQLAlchemy object, which Strawberry resolves into AppointmentType
        return db_appointment
