from typing import Optional
from pydantic import BaseModel


class AppVersionResponse(BaseModel):
    product_id: str = "ManjuAdmin"
    platform: str
    channel: str = "stable"
    version: str
    mandatory: bool = False
    package_url: str
    sha256: Optional[str] = None
    release_notes: str = ""
