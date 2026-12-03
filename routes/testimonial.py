from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from uuid import UUID
from typing import Optional
import os
import time
import aiofiles

from schemas.testimonial import (
    TestimonialCreate,
    TestimonialUpdate,
    Testimonial as TestimonialSchema,
)
from crud import testimonial as crud_testimonial
from models.database import get_db
from dependencies import get_admin_user, verify_tenant_access
from models.user import User

router = APIRouter(tags=["Testimonials"])


# --- PUBLIC / APP ENDPOINT ---
@router.get("/api/testimonials", response_model=list[TestimonialSchema])
def list_public_testimonials(
    skip: int = 0,
    limit: int = 100,
    tenant_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
):
    """
    Application endpoint: Fetch active testimonials for display.
    """
    return crud_testimonial.get_testimonials(
        db, skip=skip, limit=limit, active_only=True, tenant_id=tenant_id
    )


# --- ADMIN ENDPOINTS ---
@router.post(
    "/api/admin/testimonials/",
    response_model=TestimonialSchema,
    status_code=status.HTTP_201_CREATED,
)
def create_testimonial(
    testimonial: TestimonialCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """
    Admin only: Create a new testimonial.
    """
    return crud_testimonial.create_testimonial(
        db=db,
        testimonial=testimonial,
        context_tenant_id=admin_user.tenant_id,
    )


@router.get("/api/admin/testimonials/", response_model=list[TestimonialSchema])
def list_admin_testimonials(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """
    Admin only: List all testimonials (including inactive).
    """
    return crud_testimonial.get_testimonials(
        db, skip=skip, limit=limit, active_only=False, tenant_id=admin_user.tenant_id
    )


@router.post(
    "/api/admin/testimonials/{testimonial_id}/upload-image",
    response_model=TestimonialSchema,
)
async def upload_testimonial_image(
    testimonial_id: UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """
    Admin only: Upload an image for a testimonial.
    """
    db_testimonial = crud_testimonial.get_testimonial(
        db, testimonial_id=testimonial_id
    )
    if not db_testimonial:
        raise HTTPException(status_code=404, detail="Testimonial not found")
    verify_tenant_access(db_testimonial, admin_user)

    if not file.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
        raise HTTPException(status_code=400, detail="Invalid image format.")

    upload_dir = "./uploads/testimonials"
    os.makedirs(upload_dir, exist_ok=True)

    file_extension = file.filename.split(".")[-1]
    file_path = f"{upload_dir}/testimonial_{testimonial_id}.{file_extension}"

    async with aiofiles.open(file_path, "wb") as out_file:
        content = await file.read()
        await out_file.write(content)

    public_url = f"/uploads/testimonials/testimonial_{testimonial_id}.{file_extension}?v={int(time.time())}"
    return crud_testimonial.update_testimonial(
        db=db,
        db_testimonial=db_testimonial,
        testimonial_update=TestimonialUpdate(image_url=public_url),
    )


@router.patch(
    "/api/admin/testimonials/{testimonial_id}",
    response_model=TestimonialSchema,
)
def update_testimonial(
    testimonial_id: UUID,
    testimonial_update: TestimonialUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    db_testimonial = crud_testimonial.get_testimonial(
        db, testimonial_id=testimonial_id
    )
    if not db_testimonial:
        raise HTTPException(status_code=404, detail="Testimonial not found")
    verify_tenant_access(db_testimonial, admin_user)
    return crud_testimonial.update_testimonial(
        db=db,
        db_testimonial=db_testimonial,
        testimonial_update=testimonial_update,
    )


@router.delete(
    "/api/admin/testimonials/{testimonial_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_testimonial(
    testimonial_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    db_testimonial = crud_testimonial.get_testimonial(
        db, testimonial_id=testimonial_id
    )
    if not db_testimonial:
        raise HTTPException(status_code=404, detail="Testimonial not found")
    verify_tenant_access(db_testimonial, admin_user)
    crud_testimonial.delete_testimonial(db=db, db_testimonial=db_testimonial)