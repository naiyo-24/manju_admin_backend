import os
import shutil
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import or_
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
from utils.cache import get_cache, set_cache, get_version, bump_version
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

def list_screen_items(
    db: Session,
    model,
    tenant_id: Optional[UUID],
    current_user: Optional[User],
    *order_by,
    category_id: Optional[UUID] = None,
):
    """Fetch active screen items, scoped by tenant when called by an admin or when tenant_id is passed."""
    query = db.query(model).filter(model.is_active == True)
    if current_user and current_user.role == "ADMIN":
        query = apply_tenant_filter(query, model, current_user.tenant_id)
    elif tenant_id is not None:
        query = query.filter(model.tenant_id == tenant_id)
    elif current_user and current_user.tenant_id is not None:
        query = query.filter(model.tenant_id == current_user.tenant_id)
    if category_id is not None and hasattr(model, "category_id"):
        query = query.filter(model.category_id == category_id)
    return query.order_by(*order_by).all()


def validate_category_access(db: Session, category_model, category_id: Optional[UUID], admin_user: User):
    """Validate that a provided department/category exists and belongs to the admin's tenant."""
    if category_id is None:
        return None
    cat = db.query(category_model).filter(category_model.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Department/category not found")
    verify_tenant_access(cat, admin_user)
    return cat


@router.get("/api/outdoor/doctors", response_model=List[OutdoorDoctorResponse], response_model_by_alias=True)
def get_outdoor_doctors(
    tenant_id: Optional[UUID] = None,
    category_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    ver = get_version("outdoor")
    cache_key = f"outdoor:v{ver}:doctors:{tenant_id}:{current_user.tenant_id if current_user else None}:{category_id}" if ver is not None else None
    cached = get_cache(cache_key) if cache_key else None
    if cached is not None:
        return cached
    items = list_screen_items(
        db, OutdoorDoctor, tenant_id, current_user,
        OutdoorDoctor.sort_order.asc(), OutdoorDoctor.created_at.desc(),
        category_id=category_id,
    )
    serialized = [OutdoorDoctorResponse.model_validate(i).model_dump(mode="json", by_alias=True) for i in items]
    if cache_key:
        set_cache(cache_key, serialized, ttl=86400)
    return serialized


@router.get("/api/outdoor/lab-tests", response_model=List[OutdoorLabTestResponse], response_model_by_alias=True)
def get_outdoor_lab_tests(
    tenant_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    ver = get_version("outdoor")
    cache_key = f"outdoor:v{ver}:lab_tests:{tenant_id}:{current_user.tenant_id if current_user else None}" if ver is not None else None
    cached = get_cache(cache_key) if cache_key else None
    if cached is not None:
        return cached
    items = list_screen_items(
        db, OutdoorLabTest, tenant_id, current_user,
        OutdoorLabTest.sort_order.asc(), OutdoorLabTest.created_at.desc(),
    )
    serialized = [OutdoorLabTestResponse.model_validate(i).model_dump(mode="json", by_alias=True) for i in items]
    if cache_key:
        set_cache(cache_key, serialized, ttl=86400)
    return serialized


@router.get("/api/outdoor/categories", response_model=List[OutdoorCategoryResponse], response_model_by_alias=True)
def get_outdoor_categories(
    tenant_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    ver = get_version("outdoor")
    cache_key = f"outdoor:v{ver}:categories:{tenant_id}:{current_user.tenant_id if current_user else None}" if ver is not None else None
    cached = get_cache(cache_key) if cache_key else None
    if cached is not None:
        return cached
    items = list_screen_items(
        db, OutdoorCategory, tenant_id, current_user,
        OutdoorCategory.sort_order.asc(), OutdoorCategory.created_at.asc(),
    )
    serialized = [OutdoorCategoryResponse.model_validate(i).model_dump(mode="json", by_alias=True) for i in items]
    if cache_key:
        set_cache(cache_key, serialized, ttl=86400)
    return serialized


# ---------------------------------------------------------------------------
# Admin CRUD Endpoints (Manju Admin Panel)
# ---------------------------------------------------------------------------

@router.get("/api/admin/outdoor/doctors", response_model=List[OutdoorDoctorResponse], response_model_by_alias=True)
def admin_get_outdoor_doctors(
    category_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    query = apply_tenant_filter(db.query(OutdoorDoctor), OutdoorDoctor, admin_user.tenant_id)
    if category_id is not None:
        query = query.filter(OutdoorDoctor.category_id == category_id)
    return query.order_by(OutdoorDoctor.sort_order.asc(), OutdoorDoctor.created_at.desc()).all()


@router.post("/api/admin/outdoor/doctors", response_model=OutdoorDoctorResponse, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
def create_outdoor_doctor(
    payload: OutdoorDoctorCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = validate_category_access(db, OutdoorCategory, payload.category_id, admin_user)
    data = payload.model_dump()
    if cat:
        data.setdefault("specialty", cat.title)
        if not data.get("specialty"):
            data["specialty"] = cat.title
        if not data.get("specialty_en"):
            data["specialty_en"] = cat.title_en or cat.title
    doc = OutdoorDoctor(**data, tenant_id=admin_user.tenant_id)
    db.add(doc)
    db.commit()
    bump_version("outdoor")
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
    updates = payload.model_dump(exclude_unset=True)
    if "category_id" in updates:
        cat = validate_category_access(db, OutdoorCategory, updates["category_id"], admin_user)
        if cat:
            if not updates.get("specialty"):
                updates["specialty"] = cat.title
            if not updates.get("specialty_en"):
                updates["specialty_en"] = cat.title_en or cat.title
    for k, v in updates.items():
        setattr(doc, k, v)
    db.commit()
    bump_version("outdoor")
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
    bump_version("outdoor")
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
    bump_version("outdoor")
    return {"url": url}


def search_screen_lab_tests(
    db: Session,
    model,
    q: str,
    limit: int,
    offset: int,
    admin_user: User,
):
    """
    Shared tenant-isolated search helper for OutdoorLabTest and IndoorLabTest.
    Filters by admin_user.tenant_id and case-insensitive ILIKE %q% across name/description fields.
    """
    query = apply_tenant_filter(db.query(model), model, admin_user.tenant_id)
    search_term = q.strip()
    if search_term:
        pattern = f"%{search_term}%"
        query = query.filter(
            or_(
                model.name.ilike(pattern),
                model.name_en.ilike(pattern),
                model.description.ilike(pattern),
                model.description_en.ilike(pattern),
            )
        )
    return (
        query.order_by(model.sort_order.asc(), model.name_en.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/api/admin/outdoor/lab-tests/search", response_model=List[OutdoorLabTestResponse], response_model_by_alias=True)
def admin_search_outdoor_lab_tests(
    q: str = "",
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Search: Tenant-scoped server-side search for Outdoor Screen lab tests."""
    return search_screen_lab_tests(db, OutdoorLabTest, q, limit, offset, admin_user)


@router.get("/api/admin/outdoor/lab-tests", response_model=List[OutdoorLabTestResponse], response_model_by_alias=True)
def admin_get_outdoor_lab_tests(
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    query = apply_tenant_filter(db.query(OutdoorLabTest), OutdoorLabTest, admin_user.tenant_id)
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
    bump_version("outdoor")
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
    bump_version("outdoor")
    db.refresh(test)
    return test


ALLOWED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
ALLOWED_VIDEO_EXTS = (".mp4", ".mov", ".webm", ".mkv", ".avi")


def save_screen_media(record, prefix: str, record_id: UUID, file: UploadFile, db: Session, folder: str = "uploads/outdoor"):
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

    os.makedirs(folder, exist_ok=True)
    safe_name = os.path.basename(filename)
    file_path = f"{folder}/{prefix}_{record_id}_{safe_name}"
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    url = f"/{file_path}"
    if media_type == "VIDEO":
        record.video_url = url
    else:
        record.image_url = url
    db.commit()
    bump_version("outdoor")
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
    bump_version("outdoor")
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
    return save_screen_media(test, "lab_test", test_id, file, db)


@router.get("/api/admin/outdoor/categories", response_model=List[OutdoorCategoryResponse], response_model_by_alias=True)
def admin_get_outdoor_categories(
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    query = apply_tenant_filter(db.query(OutdoorCategory), OutdoorCategory, admin_user.tenant_id)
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
    bump_version("outdoor")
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
    bump_version("outdoor")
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
    bump_version("outdoor")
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
    return save_screen_media(cat, "category", category_id, file, db)
