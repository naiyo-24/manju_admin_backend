import strawberry
from typing import Optional, List
from uuid import UUID
from sqlalchemy import or_

from datetime import datetime
from graphql_api.types.lab_catalog import LabCatalogType 
from models.lab_catalog import LabCatalog as LabCatalogModel
from models.database import SessionLocal
from utils.cache import get_cache, set_cache, get_version

@strawberry.type
class LabCatalogQuery:
    
    @strawberry.field
    def get_lab_catalog(
        self, 
        info: strawberry.Info,
        type_filter: Optional[str] = None, 
        search_term: Optional[str] = None,
        limit: int = 20, 
        skip: int = 0
    ) -> List[LabCatalogType]:
        """
        Discovery Query: Fetches the catalog with optional type filtering and search.
        """
        cache_key = f"lab_catalog:v{get_version('lab_catalog')}:list:{type_filter}:{skip}:{limit}"
        if not search_term:
            cached = get_cache(cache_key)
            if cached is not None:
                return [
                    LabCatalogType(
                        id=UUID(item["id"]),
                        type=item["type"],
                        title=item["title"],
                        description=item.get("description"),
                        price=item["price"],
                        preparation_notes=item.get("preparation_notes"),
                        is_home_collection_available=item["is_home_collection_available"],
                        created_at=datetime.fromisoformat(item["created_at"]),
                    )
                    for item in cached
                ]

        with SessionLocal() as db:
            query = db.query(LabCatalogModel)
            
            if type_filter:
                query = query.filter(LabCatalogModel.type == type_filter)
                
            if search_term:
                # ILIKE makes it case-insensitive. Search by title.
                search_pattern = f"%{search_term}%"
                query = query.filter(LabCatalogModel.title.ilike(search_pattern))
                
            db_items = query.offset(skip).limit(limit).all()
            if not search_term:
                set_cache(
                    cache_key,
                    [
                        {
                            "id": str(item.id),
                            "type": item.type,
                            "title": item.title,
                            "description": item.description,
                            "price": item.price,
                            "preparation_notes": item.preparation_notes,
                            "is_home_collection_available": item.is_home_collection_available,
                            "created_at": item.created_at.isoformat(),
                        }
                        for item in db_items
                    ],
                    ttl=300,
                )
            return db_items

    @strawberry.field
    def get_lab_item_by_id(self, item_id: UUID) -> Optional[LabCatalogType]:
        cache_key = f"lab_catalog:v{get_version('lab_catalog')}:id:{item_id}"
        cached = get_cache(cache_key)
        if cached is not None:
            return LabCatalogType(
                id=UUID(cached["id"]),
                type=cached["type"],
                title=cached["title"],
                description=cached.get("description"),
                price=cached["price"],
                preparation_notes=cached.get("preparation_notes"),
                is_home_collection_available=cached["is_home_collection_available"],
                created_at=datetime.fromisoformat(cached["created_at"]),
            )
        with SessionLocal() as db:
            db_item = db.query(LabCatalogModel).filter(LabCatalogModel.id == item_id).first()
            if not db_item:
                return None
            set_cache(
                cache_key,
                {
                    "id": str(db_item.id),
                    "type": db_item.type,
                    "title": db_item.title,
                    "description": db_item.description,
                    "price": db_item.price,
                    "preparation_notes": db_item.preparation_notes,
                    "is_home_collection_available": db_item.is_home_collection_available,
                    "created_at": db_item.created_at.isoformat(),
                },
                ttl=300,
            )
            return db_item
