import os
import shutil
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from dependencies import get_admin_user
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

@router.get("/api/outdoor/doctors", response_model=List[OutdoorDoctorResponse], response_model_by_alias=True)
def get_outdoor_doctors(db: Session = Depends(get_db)):
    return (
        db.query(OutdoorDoctor)
        .filter(OutdoorDoctor.is_active == True)
        .order_by(OutdoorDoctor.sort_order.asc(), OutdoorDoctor.created_at.desc())
        .all()
    )


@router.get("/api/outdoor/lab-tests", response_model=List[OutdoorLabTestResponse], response_model_by_alias=True)
def get_outdoor_lab_tests(db: Session = Depends(get_db)):
    return (
        db.query(OutdoorLabTest)
        .filter(OutdoorLabTest.is_active == True)
        .order_by(OutdoorLabTest.sort_order.asc(), OutdoorLabTest.created_at.desc())
        .all()
    )


@router.get("/api/outdoor/categories", response_model=List[OutdoorCategoryResponse], response_model_by_alias=True)
def get_outdoor_categories(db: Session = Depends(get_db)):
    return (
        db.query(OutdoorCategory)
        .filter(OutdoorCategory.is_active == True)
        .order_by(OutdoorCategory.sort_order.asc(), OutdoorCategory.created_at.asc())
        .all()
    )


# ---------------------------------------------------------------------------
# Admin CRUD Endpoints (Manju Admin Panel)
# ---------------------------------------------------------------------------

@router.post("/api/admin/outdoor/doctors", response_model=OutdoorDoctorResponse, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
def create_outdoor_doctor(
    payload: OutdoorDoctorCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    doc = OutdoorDoctor(**payload.model_dump())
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


@router.post("/api/admin/outdoor/lab-tests", response_model=OutdoorLabTestResponse, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
def create_outdoor_lab_test(
    payload: OutdoorLabTestCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    test = OutdoorLabTest(**payload.model_dump())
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
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(test, k, v)
    db.commit()
    db.refresh(test)
    return test


@router.delete("/api/admin/outdoor/lab-tests/{test_id}")
def delete_outdoor_lab_test(
    test_id: UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    test = db.query(OutdoorLabTest).filter(OutdoorLabTest.id == test_id).first()
    if not test:
        raise HTTPException(status_code=404, detail="Outdoor lab test not found")
    db.delete(test)
    db.commit()
    return {"status": "success", "message": "Outdoor lab test deleted"}


@router.post("/api/admin/outdoor/categories", response_model=OutdoorCategoryResponse, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
def create_outdoor_category(
    payload: OutdoorCategoryCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    cat = OutdoorCategory(**payload.model_dump())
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
    db.delete(cat)
    db.commit()
    return {"status": "success", "message": "Outdoor category deleted"}
