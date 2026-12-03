import strawberry
from typing import Optional, List
from uuid import UUID

from graphql_api.types.appointment import AppointmentType 
from models.appointment import Appointment as AppointmentModel
from models.database import get_db
from models.enums import BookingStatus

@strawberry.type
class AppointmentQuery:
    
    @strawberry.field
    def get_appointment(self, info: strawberry.Info, appointment_id: UUID) -> Optional[AppointmentType]:
        """
        Fetches the specific details of a single appointment.
        """
        user_id = info.context.get("user_id")
        role = info.context.get("role")
        tenant_id = info.context.get("tenant_id")
        if not user_id:
            raise Exception("Unauthorized access. Authentication required.")

        db = next(get_db())
        db_appointment = db.query(AppointmentModel).filter(AppointmentModel.id == appointment_id).first()
        if not db_appointment:
            return None

        if role == "ADMIN":
            if tenant_id and str(db_appointment.tenant_id) != str(tenant_id):
                raise Exception("Unauthorized access. Record belongs to a different tenant.")
        elif str(db_appointment.user_id) != str(user_id):
            raise Exception("Unauthorized access. You can only view your own appointment.")

        return db_appointment

    @strawberry.field
    def get_admin_pending_appointments(self, info: strawberry.Info, limit: int = 50) -> List[AppointmentType]:
        """
        Admin View: Fetches a list of pending appointments that need to be confirmed.
        (Can also be used with the Delta Polling strategy in REST, but provided here for flexibility)
        """
        # 🛡️ SECURE: Check the context injected by FastAPI
        if info.context.get("role") != "ADMIN":
            raise Exception("Unauthorized access. Admin privileges required.")
            
        db = next(get_db())
        query = db.query(AppointmentModel).filter(AppointmentModel.status == BookingStatus.PENDING_CONFIRMATION)
        tenant_id = info.context.get("tenant_id")
        if tenant_id:
            query = query.filter(AppointmentModel.tenant_id == tenant_id)
        
        db_appointments = (
            query
            .order_by(AppointmentModel.created_at.desc())
            .limit(limit)
            .all()
        )
        
        return db_appointments

    @strawberry.field
    def get_admin_appointments(self, info: strawberry.Info, status: Optional[str] = None, limit: int = 100) -> List[AppointmentType]:
        """
        Admin View: Fetches a list of all appointments, optionally filtered by status.
        Status should match the exact uppercase values (e.g. "CONFIRMED", "COMPLETED").
        """
        # 🛡️ SECURE: Check the context injected by FastAPI
        if info.context.get("role") != "ADMIN":
            raise Exception("Unauthorized access. Admin privileges required.")
            
        db = next(get_db())
        
        query = db.query(AppointmentModel)
        tenant_id = info.context.get("tenant_id")
        if tenant_id:
            query = query.filter(AppointmentModel.tenant_id == tenant_id)
        
        if status:
            query = query.filter(AppointmentModel.status == status)
            
        db_appointments = (
            query.order_by(AppointmentModel.created_at.desc())
            .limit(limit)
            .all()
        )
        
        return db_appointments
