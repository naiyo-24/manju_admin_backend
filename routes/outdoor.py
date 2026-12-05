import os
import shutil
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from dependencies import (
    apply_tenant_filter,
    get_admin_user,
    get_optional_current_user,
    verify_tenant_access,
)
from models.database import get_db
from models.outdoor import OutdoorCategory, OutdoorDoctor, OutdoorLabTest
from models.user import User
from schemas.outdoor import (
    OutdoorCategoryCreate,
    OutdoorCategoryResponse,
    OutdoorCategoryUpdate,
    OutdoorDoctorCreate,
    OutdoorDoctorResponse,
    OutdoorDoctorUpdate,
    OutdoorLabTestCreate,
    OutdoorLabTestResponse,
    OutdoorLabTestUpdate,
)

router = APIRouter(tags=["Manju Outdoor"])


# ---------------------------------------------------------------------------
# Public Endpoints (Manju Outdoor & Waiting Screen Flutter Apps)
# ---------------------------------------------------------------------------

def _list_outdoor_items(
    db: Session,
    model,
    is_waiting: Optional[bool],
    tenant_id: Optional[UUID],
    current_user: Optional[User],
    *order_by,
):
    """Fetch active outdoor items, scoped by tenant when called by an admin or when tenant_id is passed."""
    query = db.query(model).filter(model.is_active == True)
    if current_user and current_user.role == "ADMIN":
        query = apply_tenant_filter(query, model, current_user.tenant_id)
    elif tenant_id is not None:
        query = query.filter(model.tenant_id == tenant_id)
    elif current_user and current_user.tenant_id is not None:
        query = query.filter(model.tenant_id == current_user.tenant_id)
    if is_waiting is not None:
        query = query.filter(model.is_waiting == is_waiting)
    return query.order_by(*order_by).all()


@router.get("/api/outdoor/doctors", response_model=List[OutdoorDoctorResponse], response_model_by_alias=True)
def get_outdoor_doctors(
    is_waiting: Optional[bool] = None,
    tenant_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    return _list_outdoor_items(
        db, OutdoorDoctor, is_waiting, tenant_id, current_user,
        OutdoorDoctor.sort_order.asc(), OutdoorDoctor.created_at.desc(),
    )


@router.get("/api/outdoor/lab-tests", response_model=List[OutdoorLabTestResponse], response_model_by_alias=True)
def get_outdoor_lab_tests(
    is_waiting: Optional[bool] = None,
    tenant_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    return _list_outdoor_items(
        db, OutdoorLabTest, is_waiting, tenant_id, current_user,
        OutdoorLabTest.sort_order.asc(), OutdoorLabTest.created_at.desc(),
    )


@router.get("/api/outdoor/categories", response_model=List[OutdoorCategoryResponse], response_model_by_alias=True)
def get_outdoor_categories(
    is_waiting: Optional[bool] = None,
    tenant_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    return _list_outdoor_items(
        db, OutdoorCategory, is_waiting, tenant_id, current_user,
        OutdoorCategory.sort_order.asc(), OutdoorCategory.created_at.asc(),
    )


# ---------------------------------------------------------------------------
# Admin CRUD Endpoints (Manju Admin Panel)
# ---------------------------------------------------------------------------

@router.get("/api/admin/outdoor/doctors", response_model=List[OutdoorDoctorResponse], response_model_by_alias=True)
def admin_get_outdoor_doctors(
    is_waiting: Optional[bool] = None,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    query = apply_tenant_filter(db.query(OutdoorDoctor), OutdoorDoctor, admin_user.tenant_id)
    if is_waiting is not None:
        query = query.filter(OutdoorDoctor.is_waiting == is_waiting)
    return query.order_by(OutdoorDoctor.sort_order.asc(), OutdoorDoctor.created_at.desc()).all()


@router.post("/api/admin/outdoor/doctors", response_model=OutdoorDoctorResponse, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
def create_outdoor_doctor(
    payload: OutdoorDoctorCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    doc = OutdoorDoctor(**payload.model_dump(), tenant_id=admin_user.tenant_id)
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@router.put("/api/admin/outdoor/doctors/{doctor_id}", response_model=OutdoorDoctorResponse, response_model_by_alias=True)
def update_outdoor_doctor(
    doctor_id: UUID,
    payload: OutdoorDoctorUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    doc = db.query(OutdoorDoctor).filter(OutdoorDoctor.id == doctor_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Outdoor doctor not found")
    verify_tenant_access(doc, admin_user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(doc, k, v)
    db.commit()
    db.refresh(doc)
    return doc


@router.delete("/api/admin/outdoor/doctors/{doctor_id}")
def delete_outdoor_doctor(
    doctor_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    doc = db.query(OutdoorDoctor).filter(OutdoorDoctor.id == doctor_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Outdoor doctor not found")
    verify_tenant_access(doc, admin_user)
    db.delete(doc)
    db.commit()
    return {"status": "success", "message": "Outdoor doctor deleted"}


@router.post("/api/admin/outdoor/doctors/{doctor_id}/upload-image")
async def upload_outdoor_doctor_image(
    doctor_id: UUID,
    field: str = "imageUrl",  # "imageUrl" or "diseaseImageUrl"
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    doc = db.query(OutdoorDoctor).filter(OutdoorDoctor.id == doctor_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Outdoor doctor not found")
    verify_tenant_access(doc, admin_user)
    os.makedirs("uploads/outdoor", exist_ok=True)
    file_path = f"uploads/outdoor/doc_{doctor_id}_{field}_{file.filename}"
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    url = f"/{file_path}"
    if field == "diseaseImageUrl":
        doc.disease_image_url = url
    else:
        doc.image_url = url
    db.commit()
    return {"url": url}


@router.get("/api/admin/outdoor/lab-tests", response_model=List[OutdoorLabTestResponse], response_model_by_alias=True)
def admin_get_outdoor_lab_tests(
    is_waiting: Optional[bool] = None,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    query = apply_tenant_filter(db.query(OutdoorLabTest), OutdoorLabTest, admin_user.tenant_id)
    if is_waiting is not None:
        query = query.filter(OutdoorLabTest.is_waiting == is_waiting)
    return query.order_by(OutdoorLabTest.sort_order.asc(), OutdoorLabTest.created_at.desc()).all()


@router.post("/api/admin/outdoor/lab-tests", response_model=OutdoorLabTestResponse, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
def create_outdoor_lab_test(
    payload: OutdoorLabTestCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    test = OutdoorLabTest(**payload.model_dump(), tenant_id=admin_user.tenant_id)
    db.add(test)
    db.commit()
    db.refresh(test)
    return test


@router.put("/api/admin/outdoor/lab-tests/{test_id}", response_model=OutdoorLabTestResponse, response_model_by_alias=True)
def update_outdoor_lab_test(
    test_id: UUID,
    payload: OutdoorLabTestUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    test = db.query(OutdoorLabTest).filter(OutdoorLabTest.id == test_id).first()
    if not test:
        raise HTTPException(status_code=404, detail="Outdoor lab test not found")
    verify_tenant_access(test, admin_user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(test, k, v)
    db.commit()
    db.refresh(test)
    return test


ALLOWED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
ALLOWED_VIDEO_EXTS = (".mp4", ".mov", ".webm", ".mkv", ".avi")


def _save_outdoor_media(record, prefix: str, record_id: UUID, file: UploadFile, db: Session):
    """Validate, save image/video under uploads/outdoor, and update image_url or video_url."""
    filename = file.filename or ""
    ext = os.path.splitext(filename)[1].lower()
    if ext in ALLOWED_IMAGE_EXTS:
        media_type = "IMAGE"
    elif ext in ALLOWED_VIDEO_EXTS:
        media_type = "VIDEO"
    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid file format. Allowed images: .png, .jpg, .jpeg, .webp; videos: .mp4, .mov, .webm, .mkv, .avi",
        )

    os.makedirs("uploads/outdoor", exist_ok=True)
    safe_name = os.path.basename(filename)
    file_path = f"uploads/outdoor/{prefix}_{record_id}_{safe_name}"
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    url = f"/{file_path}"
    if media_type == "VIDEO":
        record.video_url = url
    else:
        record.image_url = url
    db.commit()
    return {
        "url": url,
        "mediaType": media_type,
        "imageUrl": record.image_url,
        "videoUrl": record.video_url,
    }


@router.delete("/api/admin/outdoor/lab-tests/{test_id}")
def delete_outdoor_lab_test(
    test_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    test = db.query(OutdoorLabTest).filter(OutdoorLabTest.id == test_id).first()
    if not test:
        raise HTTPException(status_code=404, detail="Outdoor lab test not found")
    verify_tenant_access(test, admin_user)
    db.delete(test)
    db.commit()
    return {"status": "success", "message": "Outdoor lab test deleted"}


@router.post("/api/admin/outdoor/lab-tests/{test_id}/upload-media")
async def upload_outdoor_lab_test_media(
    test_id: UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    test = db.query(OutdoorLabTest).filter(OutdoorLabTest.id == test_id).first()
    if not test:
        raise HTTPException(status_code=404, detail="Outdoor lab test not found")
    verify_tenant_access(test, admin_user)
    return _save_outdoor_media(test, "lab_test", test_id, file, db)


@router.get("/api/admin/outdoor/categories", response_model=List[OutdoorCategoryResponse], response_model_by_alias=True)
def admin_get_outdoor_categories(
    is_waiting: Optional[bool] = None,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    query = apply_tenant_filter(db.query(OutdoorCategory), OutdoorCategory, admin_user.tenant_id)
    if is_waiting is not None:
        query = query.filter(OutdoorCategory.is_waiting == is_waiting)
    return query.order_by(OutdoorCategory.sort_order.asc(), OutdoorCategory.created_at.asc()).all()


@router.post("/api/admin/outdoor/categories", response_model=OutdoorCategoryResponse, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
def create_outdoor_category(
    payload: OutdoorCategoryCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = OutdoorCategory(**payload.model_dump(), tenant_id=admin_user.tenant_id)
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.put("/api/admin/outdoor/categories/{category_id}", response_model=OutdoorCategoryResponse, response_model_by_alias=True)
def update_outdoor_category(
    category_id: UUID,
    payload: OutdoorCategoryUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = db.query(OutdoorCategory).filter(OutdoorCategory.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Outdoor category not found")
    verify_tenant_access(cat, admin_user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cat, k, v)
    db.commit()
    db.refresh(cat)
    return cat


@router.delete("/api/admin/outdoor/categories/{category_id}")
def delete_outdoor_category(
    category_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = db.query(OutdoorCategory).filter(OutdoorCategory.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Outdoor category not found")
    verify_tenant_access(cat, admin_user)
    db.delete(cat)
    db.commit()
    return {"status": "success", "message": "Outdoor category deleted"}


@router.post("/api/admin/outdoor/categories/{category_id}/upload-media")
async def upload_outdoor_category_media(
    category_id: UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = db.query(OutdoorCategory).filter(OutdoorCategory.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Outdoor category not found")
    verify_tenant_access(cat, admin_user)
    return _save_outdoor_media(cat, "category", category_id, file, db)
