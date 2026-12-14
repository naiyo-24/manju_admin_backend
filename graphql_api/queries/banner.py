import strawberry
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from models.banner import Banner as BannerModel
from models.database import SessionLocal
from utils.cache import get_cache, set_cache

@strawberry.type
class BannerType:
    id: UUID
    image_url: str
    action_url: Optional[str]
    is_active: bool
    created_at: datetime

@strawberry.type
class BannerQuery:
    
    @strawberry.field
    def get_active_banners(self) -> List[BannerType]:
        """
        Fetches all active advertisement banners for the Flutter Home Screen Carousel.
        """
        cached = get_cache("banners:active")
        if cached is not None:
            return [
                BannerType(
                    id=UUID(b["id"]),
                    image_url=b["image_url"],
                    action_url=b.get("action_url"),
                    is_active=b["is_active"],
                    created_at=datetime.fromisoformat(b["created_at"]),
                )
                for b in cached
            ]
        with SessionLocal() as db:
            # Only fetch banners where is_active is True
            banners = db.query(BannerModel).filter(BannerModel.is_active == True).all()
            set_cache(
                "banners:active",
                [
                    {
                        "id": str(b.id),
                        "image_url": b.image_url,
                        "action_url": b.action_url,
                        "is_active": b.is_active,
                        "created_at": b.created_at.isoformat(),
                    }
                    for b in banners
                ],
                ttl=86400,
            )
            return banners
