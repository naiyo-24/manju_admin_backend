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
        ver = get_version("lab_catalog")
        cache_key = f"lab_catalog:v{ver}:list:{type_filter}:{skip}:{limit}" if ver is not None else None
        if not search_term and cache_key:
            cached = get_cache(cache_key)
            if cached is not None:
                return [
                    LabCatalogType(
                        id=UUID(item["id"]),
                        type=item["type"],
                        title=item["title"],
                        price=item["price"],
                        turnaround_time=item.get("turnaround_time"),
                        includes=item.get("includes"),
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
            if not search_term and cache_key:
                set_cache(
                    cache_key,
                    [
                        {
                            "id": str(item.id),
                            "type": item.type,
                            "title": item.title,
                            "price": item.price,
                            "turnaround_time": item.turnaround_time,
                            "includes": item.includes,
                        }
                        for item in db_items
                    ],
                    ttl=86400,
                )
            return db_items

    @strawberry.field
    def get_lab_item_by_id(self, item_id: UUID) -> Optional[LabCatalogType]:
        ver = get_version("lab_catalog")
        cache_key = f"lab_catalog:v{ver}:id:{item_id}" if ver is not None else None
        cached = get_cache(cache_key) if cache_key else None
        if cached is not None:
            return LabCatalogType(
                id=UUID(cached["id"]),
                type=cached["type"],
                title=cached["title"],
                price=cached["price"],
                turnaround_time=cached.get("turnaround_time"),
                includes=cached.get("includes"),
            )
        with SessionLocal() as db:
            db_item = db.query(LabCatalogModel).filter(LabCatalogModel.id == item_id).first()
            if not db_item:
                return None
            if cache_key:
                set_cache(
                    cache_key,
                    {
                        "id": str(db_item.id),
                        "type": db_item.type,
                        "title": db_item.title,
                        "price": db_item.price,
                        "turnaround_time": db_item.turnaround_time,
                        "includes": db_item.includes,
                    },
                    ttl=86400,
                )
            return db_item
