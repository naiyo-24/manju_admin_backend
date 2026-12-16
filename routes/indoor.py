import os
import shutil
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from dependencies import (
    apply_tenant_filter,
    get_admin_user,
    get_optional_current_user,
    verify_tenant_access,
)
from models.database import get_db
from models.indoor import IndoorCategory, IndoorDoctor, IndoorLabTest
from models.user import User
from routes.outdoor import list_screen_items, save_screen_media, search_screen_lab_tests, validate_category_access
from utils.cache import get_cache, set_cache, get_version, bump_version
from schemas.indoor import (
    IndoorCategoryCreate,
    IndoorCategoryResponse,
    IndoorCategoryUpdate,
    IndoorDoctorCreate,
    IndoorDoctorResponse,
    IndoorDoctorUpdate,
    IndoorLabTestCreate,
    IndoorLabTestResponse,
    IndoorLabTestUpdate,
)

router = APIRouter(tags=["Manju Indoor"])


# ---------------------------------------------------------------------------
# Public Endpoints (Indoor Screen App)
# ---------------------------------------------------------------------------

@router.get("/api/indoor/doctors", response_model=List[IndoorDoctorResponse], response_model_by_alias=True)
def get_indoor_doctors(
    tenant_id: Optional[UUID] = None,
    category_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    ver = get_version("indoor")
    cache_key = f"indoor:v{ver}:doctors:{tenant_id}:{current_user.tenant_id if current_user else None}:{category_id}" if ver is not None else None
    cached = get_cache(cache_key) if cache_key else None
    if cached is not None:
        return cached
    items = list_screen_items(
        db, IndoorDoctor, tenant_id, current_user,
        IndoorDoctor.sort_order.asc(), IndoorDoctor.created_at.desc(),
        category_id=category_id,
    )
    serialized = [IndoorDoctorResponse.model_validate(i).model_dump(mode="json", by_alias=True) for i in items]
    if cache_key:
        set_cache(cache_key, serialized, ttl=86400)
    return serialized


@router.get("/api/indoor/lab-tests", response_model=List[IndoorLabTestResponse], response_model_by_alias=True)
def get_indoor_lab_tests(
    tenant_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    ver = get_version("indoor")
    cache_key = f"indoor:v{ver}:lab_tests:{tenant_id}:{current_user.tenant_id if current_user else None}" if ver is not None else None
    cached = get_cache(cache_key) if cache_key else None
    if cached is not None:
        return cached
    items = list_screen_items(
        db, IndoorLabTest, tenant_id, current_user,
        IndoorLabTest.sort_order.asc(), IndoorLabTest.created_at.desc(),
    )
    serialized = [IndoorLabTestResponse.model_validate(i).model_dump(mode="json", by_alias=True) for i in items]
    if cache_key:
        set_cache(cache_key, serialized, ttl=86400)
    return serialized


@router.get("/api/indoor/categories", response_model=List[IndoorCategoryResponse], response_model_by_alias=True)
def get_indoor_categories(
    tenant_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    ver = get_version("indoor")
    cache_key = f"indoor:v{ver}:categories:{tenant_id}:{current_user.tenant_id if current_user else None}" if ver is not None else None
    cached = get_cache(cache_key) if cache_key else None
    if cached is not None:
        return cached
    items = list_screen_items(
        db, IndoorCategory, tenant_id, current_user,
        IndoorCategory.sort_order.asc(), IndoorCategory.created_at.asc(),
    )
    serialized = [IndoorCategoryResponse.model_validate(i).model_dump(mode="json", by_alias=True) for i in items]
    if cache_key:
        set_cache(cache_key, serialized, ttl=86400)
    return serialized


# ---------------------------------------------------------------------------
# Admin CRUD Endpoints (Indoor Screen Management)
# ---------------------------------------------------------------------------

@router.get("/api/admin/indoor/doctors", response_model=List[IndoorDoctorResponse], response_model_by_alias=True)
def admin_get_indoor_doctors(
    category_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    query = apply_tenant_filter(db.query(IndoorDoctor), IndoorDoctor, admin_user.tenant_id)
    if category_id is not None:
        query = query.filter(IndoorDoctor.category_id == category_id)
    return query.order_by(IndoorDoctor.sort_order.asc(), IndoorDoctor.created_at.desc()).all()


@router.post("/api/admin/indoor/doctors", response_model=IndoorDoctorResponse, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
def create_indoor_doctor(
    payload: IndoorDoctorCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = validate_category_access(db, IndoorCategory, payload.category_id, admin_user)
    data = payload.model_dump()
    if cat:
        if not data.get("specialty"):
            data["specialty"] = cat.title
        if not data.get("specialty_en"):
            data["specialty_en"] = cat.title_en or cat.title
    doc = IndoorDoctor(**data, tenant_id=admin_user.tenant_id)
    db.add(doc)
    db.commit()
    bump_version("indoor")
    db.refresh(doc)
    return doc


@router.put("/api/admin/indoor/doctors/{doctor_id}", response_model=IndoorDoctorResponse, response_model_by_alias=True)
def update_indoor_doctor(
    doctor_id: UUID,
    payload: IndoorDoctorUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    doc = db.query(IndoorDoctor).filter(IndoorDoctor.id == doctor_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Indoor doctor not found")
    verify_tenant_access(doc, admin_user)
    updates = payload.model_dump(exclude_unset=True)
    if "category_id" in updates:
        cat = validate_category_access(db, IndoorCategory, updates["category_id"], admin_user)
        if cat:
            if not updates.get("specialty"):
                updates["specialty"] = cat.title
            if not updates.get("specialty_en"):
                updates["specialty_en"] = cat.title_en or cat.title
    for k, v in updates.items():
        setattr(doc, k, v)
    db.commit()
    bump_version("indoor")
    db.refresh(doc)
    return doc


@router.delete("/api/admin/indoor/doctors/{doctor_id}")
def delete_indoor_doctor(
    doctor_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    doc = db.query(IndoorDoctor).filter(IndoorDoctor.id == doctor_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Indoor doctor not found")
    verify_tenant_access(doc, admin_user)
    db.delete(doc)
    db.commit()
    bump_version("indoor")
    return {"status": "success", "message": "Indoor doctor deleted"}


@router.post("/api/admin/indoor/doctors/{doctor_id}/upload-image")
async def upload_indoor_doctor_image(
    doctor_id: UUID,
    field: str = "imageUrl",
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    doc = db.query(IndoorDoctor).filter(IndoorDoctor.id == doctor_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Indoor doctor not found")
    verify_tenant_access(doc, admin_user)
    os.makedirs("uploads/indoor", exist_ok=True)
    safe_name = os.path.basename(file.filename or "image.jpg")
    file_path = f"uploads/indoor/doc_{doctor_id}_{field}_{safe_name}"
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    url = f"/{file_path}"
    if field == "diseaseImageUrl":
        doc.disease_image_url = url
    else:
        doc.image_url = url
    db.commit()
    bump_version("indoor")
    return {"url": url}


@router.get("/api/admin/indoor/lab-tests/search", response_model=List[IndoorLabTestResponse], response_model_by_alias=True)
def admin_search_indoor_lab_tests(
    q: str = "",
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Search: Tenant-scoped server-side search for Indoor Screen lab tests."""
    return search_screen_lab_tests(db, IndoorLabTest, q, limit, offset, admin_user)


@router.get("/api/admin/indoor/lab-tests", response_model=List[IndoorLabTestResponse], response_model_by_alias=True)
def admin_get_indoor_lab_tests(
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    query = apply_tenant_filter(db.query(IndoorLabTest), IndoorLabTest, admin_user.tenant_id)
    return query.order_by(IndoorLabTest.sort_order.asc(), IndoorLabTest.created_at.desc()).all()


@router.post("/api/admin/indoor/lab-tests", response_model=IndoorLabTestResponse, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
def create_indoor_lab_test(
    payload: IndoorLabTestCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    test = IndoorLabTest(**payload.model_dump(), tenant_id=admin_user.tenant_id)
    db.add(test)
    db.commit()
    bump_version("indoor")
    db.refresh(test)
    return test


@router.put("/api/admin/indoor/lab-tests/{test_id}", response_model=IndoorLabTestResponse, response_model_by_alias=True)
def update_indoor_lab_test(
    test_id: UUID,
    payload: IndoorLabTestUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    test = db.query(IndoorLabTest).filter(IndoorLabTest.id == test_id).first()
    if not test:
        raise HTTPException(status_code=404, detail="Indoor lab test not found")
    verify_tenant_access(test, admin_user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(test, k, v)
    db.commit()
    bump_version("indoor")
    db.refresh(test)
    return test


@router.delete("/api/admin/indoor/lab-tests/{test_id}")
def delete_indoor_lab_test(
    test_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    test = db.query(IndoorLabTest).filter(IndoorLabTest.id == test_id).first()
    if not test:
        raise HTTPException(status_code=404, detail="Indoor lab test not found")
    verify_tenant_access(test, admin_user)
    db.delete(test)
    db.commit()
    bump_version("indoor")
    return {"status": "success", "message": "Indoor lab test deleted"}


@router.post("/api/admin/indoor/lab-tests/{test_id}/upload-media")
async def upload_indoor_lab_test_media(
    test_id: UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    test = db.query(IndoorLabTest).filter(IndoorLabTest.id == test_id).first()
    if not test:
        raise HTTPException(status_code=404, detail="Indoor lab test not found")
    verify_tenant_access(test, admin_user)
    return save_screen_media(test, "lab_test", test_id, file, db, folder="uploads/indoor")


@router.get("/api/admin/indoor/categories", response_model=List[IndoorCategoryResponse], response_model_by_alias=True)
def admin_get_indoor_categories(
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    query = apply_tenant_filter(db.query(IndoorCategory), IndoorCategory, admin_user.tenant_id)
    return query.order_by(IndoorCategory.sort_order.asc(), IndoorCategory.created_at.asc()).all()


@router.post("/api/admin/indoor/categories", response_model=IndoorCategoryResponse, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
def create_indoor_category(
    payload: IndoorCategoryCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = IndoorCategory(**payload.model_dump(), tenant_id=admin_user.tenant_id)
    db.add(cat)
    db.commit()
    bump_version("indoor")
    db.refresh(cat)
    return cat


@router.put("/api/admin/indoor/categories/{category_id}", response_model=IndoorCategoryResponse, response_model_by_alias=True)
def update_indoor_category(
    category_id: UUID,
    payload: IndoorCategoryUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = db.query(IndoorCategory).filter(IndoorCategory.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Indoor category not found")
    verify_tenant_access(cat, admin_user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cat, k, v)
    db.commit()
    bump_version("indoor")
    db.refresh(cat)
    return cat


@router.delete("/api/admin/indoor/categories/{category_id}")
def delete_indoor_category(
    category_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = db.query(IndoorCategory).filter(IndoorCategory.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Indoor category not found")
    verify_tenant_access(cat, admin_user)
    db.delete(cat)
    db.commit()
    bump_version("indoor")
    return {"status": "success", "message": "Indoor category deleted"}


@router.post("/api/admin/indoor/categories/{category_id}/upload-media")
async def upload_indoor_category_media(
    category_id: UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = db.query(IndoorCategory).filter(IndoorCategory.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Indoor category not found")
    verify_tenant_access(cat, admin_user)
    return save_screen_media(cat, "category", category_id, file, db, folder="uploads/indoor")
