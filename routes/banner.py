from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
from datetime import datetime
import os
import aiofiles

from models.database import get_db
from dependencies import get_admin_user
from models.user import User
from models.banner import Banner
from utils.cache import delete_cache

router = APIRouter(
    prefix="/api/admin/banners",
    tags=["Admin - Banners"]
)


class BannerOut(BaseModel):
    id: UUID
    title: Optional[str] = None
    image_url: str
    is_active: bool = True
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class BannerUpdate(BaseModel):
    title: Optional[str] = None
    is_active: Optional[bool] = None


@router.get("/", response_model=List[BannerOut])
def list_banners(
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Action: List all advertisement banners (active and inactive)."""
    return db.query(Banner).order_by(Banner.created_at.desc()).all()

@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_banner(
    title: Optional[str] = Form(None),
    is_active: bool = Form(True),
    file: UploadFile = File(...), 
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user) # 🛡️ SECURED
):
    """
    Admin Action: Upload a new advertisement banner for the app home screen.
    """
    if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.webp')):
        raise HTTPException(status_code=400, detail="Invalid image format.")

    upload_dir = "./uploads/banners"
    os.makedirs(upload_dir, exist_ok=True)

    import uuid
    temp_id = uuid.uuid4()
    file_extension = file.filename.split(".")[-1]
    file_path = f"{upload_dir}/banner_{temp_id}.{file_extension}"
    
    async with aiofiles.open(file_path, 'wb') as out_file:
        content = await file.read()
        await out_file.write(content)

    public_url = f"/uploads/banners/banner_{temp_id}.{file_extension}"
    
    new_banner = Banner(
        title=title,
        image_url=public_url,
        is_active=is_active
    )
    db.add(new_banner)
    db.commit()
    db.refresh(new_banner)
    delete_cache("banners:active")
    
    return {"message": "Banner uploaded successfully", "banner_id": new_banner.id, "image_url": public_url}

@router.delete("/{banner_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_banner(
    banner_id: UUID, 
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user) # 🛡️ SECURED
):
    """
    Admin Action: Remove an advertisement banner.
    """
    db_banner = db.query(Banner).filter(Banner.id == banner_id).first()
    if not db_banner:
        raise HTTPException(status_code=404, detail="Banner not found")
        
    db.delete(db_banner)
    db.commit()
    delete_cache("banners:active")
    return None


@router.patch("/{banner_id}", response_model=BannerOut)
def update_banner(
    banner_id: UUID,
    payload: BannerUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Admin Action: Update a banner's title or active status."""
    db_banner = db.query(Banner).filter(Banner.id == banner_id).first()
    if not db_banner:
        raise HTTPException(status_code=404, detail="Banner not found")

    if payload.title is not None:
        db_banner.title = payload.title
    if payload.is_active is not None:
        db_banner.is_active = payload.is_active

    db.commit()
    db.refresh(db_banner)
    delete_cache("banners:active")
    return db_banner
