import strawberry
from typing import Optional, List
from uuid import UUID

from datetime import datetime
from graphql_api.types.story import StoryType 
from models.story import Story as StoryModel
from models.database import SessionLocal
from utils.cache import get_cache, set_cache, get_version

@strawberry.type
class StoryQuery:
    
    @strawberry.field
    def get_stories(self, limit: int = 20, skip: int = 0) -> List[StoryType]:
        """
        Discovery Query: Fetches the WhatsApp-style story feed.
        The mobile app uses this on the home screen to show active testimonials.
        Orders them by newest first.
        """
        ver = get_version("stories")
        cache_key = f"stories:v{ver}:list:{skip}:{limit}" if ver is not None else None
        cached = get_cache(cache_key) if cache_key else None
        if cached is not None:
            return [
                StoryType(
                    id=UUID(s["id"]),
                    media_type=s["media_type"],
                    media_url=s["media_url"],
                    caption=s.get("caption"),
                    view_count=s["view_count"],
                    created_at=datetime.fromisoformat(s["created_at"]),
                )
                for s in cached
            ]
        with SessionLocal() as db:
            db_stories = (
                db.query(StoryModel)
                .order_by(StoryModel.created_at.desc())
                .offset(skip)
                .limit(limit)
                .all()
            )
            if cache_key:
                set_cache(
                    cache_key,
                    [
                        {
                            "id": str(s.id),
                            "media_type": s.media_type,
                            "media_url": s.media_url,
                            "caption": s.caption,
                            "view_count": s.view_count,
                            "created_at": s.created_at.isoformat(),
                        }
                        for s in db_stories
                    ],
                    ttl=86400,
                )
            return db_stories

    @strawberry.field
    def get_story_by_id(self, story_id: UUID) -> Optional[StoryType]:
        """
        Detail Query: Fetches a specific story if opened directly via a link.
        """
        ver = get_version("stories")
        cache_key = f"stories:v{ver}:id:{story_id}" if ver is not None else None
        cached = get_cache(cache_key) if cache_key else None
        if cached is not None:
            return StoryType(
                id=UUID(cached["id"]),
                media_type=cached["media_type"],
                media_url=cached["media_url"],
                caption=cached.get("caption"),
                view_count=cached["view_count"],
                created_at=datetime.fromisoformat(cached["created_at"]),
            )
        with SessionLocal() as db:
            db_story = db.query(StoryModel).filter(StoryModel.id == story_id).first()
            if not db_story:
                return None
            if cache_key:
                set_cache(
                    cache_key,
                    {
                        "id": str(db_story.id),
                        "media_type": db_story.media_type,
                        "media_url": db_story.media_url,
                        "caption": db_story.caption,
                        "view_count": db_story.view_count,
                        "created_at": db_story.created_at.isoformat(),
                    },
                    ttl=86400,
                )
            return db_story
