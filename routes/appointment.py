from fastapi import APIRouter, Depends, HTTPException, Query, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
import os
import aiofiles

from fastapi.responses import FileResponse, StreamingResponse
import io
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from datetime import datetime
from schemas.appointment import (
    AdminAppointmentSearchItem,
    AppointmentCreate,
    AppointmentUpdate,
    Appointment as AppointmentSchema,
)
from crud import appointment as crud_appointment
from crud import doctor as crud_doctor
from models.appointment import Appointment as AppointmentModel
from models.database import get_db
from models.enums import BookingStatus
from models.notification import Notification
from routes.ws_medicine_orders import medicine_order_ws_manager

from dependencies import get_current_user, get_admin_user, verify_tenant_access
from routes.ws_user import notify_user
from dependencies import verify_user_or_admin_access
from models.user import User

router = APIRouter(
    prefix="/api",
    tags=["Appointments"]
)

@router.post("/appointments", response_model=AppointmentSchema, status_code=status.HTTP_201_CREATED)
async def create_appointment(
    appointment: AppointmentCreate, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Patient/Admin Action: Submit an appointment booking.
    """
    if current_user.role != "ADMIN":
        appointment.user_id = current_user.id

    if appointment.doctor_id is None:
        preferred_doc = crud_doctor.get_or_create_preferred_doctor(
            db, tenant_id=current_user.tenant_id
        )
        appointment.doctor_id = preferred_doc.id

    appt = crud_appointment.create_appointment(
        db=db, appointment=appointment, context_tenant_id=current_user.tenant_id
    )
    patient_name = (
        (appt.form_details or {}).get("patient_name")
        if isinstance(appt.form_details, dict)
        else None
    ) or current_user.name or current_user.phone or "Patient"
    notif = Notification(
        user_id=appt.user_id,
        tenant_id=appt.tenant_id,
        title="New Appointment",
        message=f"New appointment booked by {patient_name}.",
        type="NEW_APPOINTMENT",
        reference_id=str(appt.id),
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    await medicine_order_ws_manager.broadcast(
        {
            "type": "NEW_APPOINTMENT",
            "notification_id": str(notif.id),
            "appointment_id": str(appt.id),
            "patient_name": patient_name,
            "appointment": AppointmentSchema.model_validate(appt).model_dump(mode="json"),
        }
    )
    return appt

@router.patch("/appointments/{appointment_id}/cancel", response_model=AppointmentSchema)
async def cancel_appointment(
    appointment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Patient Action: Cancel a pending appointment owned by the authenticated user.
    """
    db_appointment = crud_appointment.get_appointment(db, appointment_id=appointment_id)
    if not db_appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found",
        )

    if str(db_appointment.user_id) != str(current_user.id):
        raise HTTPException(status_code=403, detail="Not authorized to cancel this appointment")

    current_status = (
        db_appointment.status.value
        if hasattr(db_appointment.status, "value")
        else str(db_appointment.status)
    )
    if current_status != "PENDING_CONFIRMATION":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only pending appointments can be cancelled",
        )

    appointment_update = AppointmentUpdate(status="CANCELLED")
    updated_appointment = crud_appointment.update_appointment(
        db=db, db_appointment=db_appointment, appointment_update=appointment_update
    )
    event_payload = {
        "type": "appointment_updated",
        "id": str(updated_appointment.id),
        "status": "CANCELLED",
    }
    notify_user(str(updated_appointment.user_id), event_payload)
    await medicine_order_ws_manager.broadcast(event_payload)
    return updated_appointment

@router.get(
    "/admin/appointments/search",
    response_model=List[AdminAppointmentSearchItem],
    response_model_by_alias=True,
)
def search_admin_appointments(
    q: str = "",
    doctor_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """
    Admin Search: Server-side search over ALL booked appointments (no tenant_id filter).
    Filters by patient name in form_details->>'patient_name' using ILIKE (backed by pg_trgm GIN index),
    plus optional doctor_id and status filters, ordered newest-first.
    """
    query = db.query(AppointmentModel)

    # Trim search query; when empty, return all appointments ordered by created_at DESC
    search_term = q.strip()
    if search_term:
        # Use JSONB ->> 'patient_name' so PostgreSQL can utilize the GIN trigram index
        query = query.filter(
            AppointmentModel.form_details["patient_name"].astext.ilike(f"%{search_term}%")
        )

    if doctor_id:
        try:
            parsed_doctor_id = UUID(doctor_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid doctor_id UUID")
        query = query.filter(AppointmentModel.doctor_id == parsed_doctor_id)

    if status:
        try:
            parsed_status = BookingStatus(status.strip().upper())
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}")
        query = query.filter(AppointmentModel.status == parsed_status)

    return (
        query.order_by(AppointmentModel.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.patch("/admin/appointments/{appointment_id}", response_model=AppointmentSchema)
def update_appointment(
    appointment_id: UUID, 
    appointment_update: AppointmentUpdate, 
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user)
):
    """
    Admin Action: Update the status of an appointment (e.g., PENDING -> CONFIRMED).
    """
    db_appointment = crud_appointment.get_appointment(db, appointment_id=appointment_id)
    if not db_appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Appointment not found"
        )
    
    updated_appointment = crud_appointment.update_appointment(db=db, db_appointment=db_appointment, appointment_update=appointment_update)
    notify_user(
        str(updated_appointment.user_id),
        {"type": "appointment_updated", "id": str(updated_appointment.id), "status": updated_appointment.status},
    )
    return updated_appointment

@router.post("/admin/appointments/{appointment_id}/upload-prescription", response_model=AppointmentSchema)
async def upload_prescription(
    appointment_id: UUID, 
    file: UploadFile = File(...), 
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user)
):
    """
    Admin Action: Upload a PDF/Image prescription after the clinic visit.
    Saves locally and updates the database URL.
    """
    db_appointment = crud_appointment.get_appointment(db, appointment_id=appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")

    # Validate file type case-insensitively (mobile cameras often send .JPG / .PNG)
    filename = file.filename or ""
    if not filename.lower().endswith(('.pdf', '.jpg', '.jpeg', '.png', '.webp')):
        raise HTTPException(status_code=400, detail="Invalid file format. Use PDF or Images.")

    # Create the upload directory if it doesn't exist
    upload_dir = "./uploads/prescriptions"
    os.makedirs(upload_dir, exist_ok=True)

    # Securely save the file asynchronously
    file_extension = filename.rsplit(".", 1)[-1].lower()
    file_path = f"{upload_dir}/app_{appointment_id}.{file_extension}"
    
    async with aiofiles.open(file_path, 'wb') as out_file:
        content = await file.read()
        await out_file.write(content)

    # Update database record: Set URL and mark as completed
    public_url = f"/uploads/prescriptions/app_{appointment_id}.{file_extension}"
    
    appointment_update = AppointmentUpdate(
        prescription_url=public_url,
        status="COMPLETED"
    )
    
    updated_appointment = crud_appointment.update_appointment(db=db, db_appointment=db_appointment, appointment_update=appointment_update)
    notify_user(
        str(updated_appointment.user_id),
        {"type": "appointment_updated", "id": str(updated_appointment.id), "status": updated_appointment.status},
    )
    return updated_appointment

@router.delete("/admin/appointments/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_appointment(
    appointment_id: UUID, 
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user)
):
    """
    Admin Action: Remove a canceled or invalid appointment inquiry.
    """
    db_appointment = crud_appointment.get_appointment(db, appointment_id=appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    
    user_id = str(db_appointment.user_id)
    crud_appointment.delete_appointment(db=db, db_appointment=db_appointment)
    notify_user(
        user_id,
        {"type": "appointment_updated", "id": str(appointment_id), "status": "DELETED"},
    )
    return None

@router.get("/appointments/{appointment_id}/download-prescription")
def download_custom_prescription(
    appointment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Patient/Admin Action: Downloads a custom PDF stamped with Patient & Doctor details
    using 'F Dr Pad.pdf' as the base template.
    """
    # 1. Fetch Appointment and Doctor details from DB
    db_appointment = crud_appointment.get_appointment(db, appointment_id=appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")

    if str(db_appointment.user_id) != str(current_user.id) and current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Not authorized to access this prescription")

    # Serve the original uploaded file (image or PDF) if present on disk
    if db_appointment.prescription_url:
        rel_path = db_appointment.prescription_url.split("?", 1)[0].lstrip("/")
        if os.path.isfile(rel_path):
            ext = os.path.splitext(rel_path)[1].lower()
            mime_map = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
                ".pdf": "application/pdf",
            }
            media_type = mime_map.get(ext, "application/octet-stream")
            filename = os.path.basename(rel_path)
            return FileResponse(
                path=rel_path,
                media_type=media_type,
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )

    form_details = db_appointment.form_details or {}
    patient_name = form_details.get("patient_name", "Unknown Patient")
    age = form_details.get("age", "--")
    gender = form_details.get("gender", "--")
    
    # Get Doctor Name via the relationship (assuming db_appointment.doctor is loaded)
    doctor_name = db_appointment.doctor.name if db_appointment.doctor else "Assigned Doctor"
    
    # Format the date (Use preferred_date or created_at)
    date_str = db_appointment.preferred_date.strftime("%d/%m/%Y") if db_appointment.preferred_date else datetime.now().strftime("%d/%m/%Y")

    # 2. Create a virtual transparent PDF layer using ReportLab
    packet = io.BytesIO()
    
    # A4 size is roughly 595 x 842 points. Origin (0,0) is bottom-left.
    # Note: You may need to tweak these X, Y coordinates to perfectly align with your F Dr Pad.pdf
    can = canvas.Canvas(packet, pagesize=A4)
    can.setFont("Helvetica-Bold", 11)
    
    # Injecting the dynamic values onto the PDF
    # Format: can.drawString(X_Coordinate, Y_Coordinate, "Text")
    
    # Date at the top middle as requested
    can.drawString(260, 800, f"Date: {date_str}")
    
    # Line 1: Patient's Name, Age, Sex (Aligned to Y=708)
    can.drawString(150, 716, patient_name) # Next to "Patient's Name:"
    can.drawString(437, 716, str(age))     # Next to "Age:"
    can.drawString(529, 716, gender)       # Next to "Sex:"
    
    # Add the Doctor's name prominently at the top or in the designated area
    can.setFont("Helvetica-Bold", 14)
    can.drawString(50, 750, f"Consulting Doctor: {doctor_name}")
    
    can.save()
    packet.seek(0)
    
    # 3. Merge the transparent layer over your existing template if present, else return standalone PDF
    file_name = f"Prescription_{patient_name.replace(' ', '_')}.pdf"
    if os.path.exists("assets/F Dr Pad.pdf"):
        with open("assets/F Dr Pad.pdf", "rb") as template_file:
            existing_pdf = PdfReader(template_file)
            new_pdf = PdfReader(packet)
            output = PdfWriter()

            # Merge the first page
            page = existing_pdf.pages[0]
            page.merge_page(new_pdf.pages[0])
            output.add_page(page)

            # If the template has more than 1 page, append them as well
            for i in range(1, len(existing_pdf.pages)):
                output.add_page(existing_pdf.pages[i])

            output_stream = io.BytesIO()
            output.write(output_stream)
            output_stream.seek(0)
    else:
        output_stream = packet

    return StreamingResponse(
        output_stream,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )
