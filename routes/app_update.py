import os
import time
from typing import Dict, Tuple

import httpx
from fastapi import APIRouter, HTTPException, Query, Response

from schemas.app_update import AppVersionResponse
from utils.cache import get_cache, set_cache

router = APIRouter(prefix="/api/app", tags=["App Updates"])

GITHUB_RELEASES_URL = "https://api.github.com/repos/naiyo-24/Manju_Admin/releases/latest"
CACHE_TTL_SECONDS = 300.0
SUPPORTED_PLATFORMS = {
    "windows-x64": "ManjuAdminSetup.exe",
    "android": "app-release.apk",
}

_version_cache: Dict[str, Tuple[float, AppVersionResponse]] = {}


def _build_env_fallback(platform: str) -> AppVersionResponse:
    platform_env_key = f"APP_PACKAGE_URL_{platform.upper().replace('-', '_')}"
    package_url = os.getenv(platform_env_key) or os.getenv("APP_PACKAGE_URL", "")
    mandatory = os.getenv("APP_UPDATE_MANDATORY", "false").strip().lower() in ("1", "true", "yes")
    return AppVersionResponse(
        product_id="ManjuAdmin",
        platform=platform,
        channel="stable",
        version=os.getenv("APP_LATEST_VERSION", "1.0.0"),
        mandatory=mandatory,
        package_url=package_url,
        sha256=os.getenv("APP_PACKAGE_SHA256") or None,
        release_notes=os.getenv("APP_RELEASE_NOTES", ""),
    )


async def _fetch_github_release(platform: str) -> AppVersionResponse:
    target_asset_name = SUPPORTED_PLATFORMS[platform]
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(
            GITHUB_RELEASES_URL,
            headers={
                "User-Agent": "ManjuAdminBackend/1.0",
                "Accept": "application/vnd.github+json",
            },
        )
        resp.raise_for_status()
        data = resp.json()

    tag_name = (data.get("tag_name") or "").lstrip("v")
    release_notes = data.get("body") or ""
    assets = data.get("assets") or []

    matched_asset = next(
        (asset for asset in assets if asset.get("name") == target_asset_name),
        None,
    )
    if not matched_asset or not tag_name:
        raise ValueError(f"Asset {target_asset_name} not found in latest release")

    digest = matched_asset.get("digest")
    sha256 = digest.split("sha256:", 1)[-1] if isinstance(digest, str) and digest else None

    return AppVersionResponse(
        product_id="ManjuAdmin",
        platform=platform,
        channel="stable",
        version=tag_name,
        mandatory=False,
        package_url=matched_asset["browser_download_url"],
        sha256=sha256,
        release_notes=release_notes,
    )


@router.get("/version", response_model=AppVersionResponse)
@router.get("/latest-version", response_model=AppVersionResponse)
async def get_app_version(
    response: Response,
    platform: str = Query("windows-x64", description="Target platform: windows-x64 or android"),
):
    if platform not in SUPPORTED_PLATFORMS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported platform '{platform}'. Supported: {', '.join(SUPPORTED_PLATFORMS)}",
        )

    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"

    now = time.monotonic()
    cached = _version_cache.get(platform)
    if cached and now < cached[0]:
        return cached[1]

    redis_key = f"app_update:{platform}"
    redis_cached = get_cache(redis_key)
    if redis_cached:
        result = AppVersionResponse(**redis_cached)
        _version_cache[platform] = (now + CACHE_TTL_SECONDS, result)
        return result

    try:
        result = await _fetch_github_release(platform)
        _version_cache[platform] = (now + CACHE_TTL_SECONDS, result)
        set_cache(redis_key, result.model_dump(mode="json"), ttl=int(CACHE_TTL_SECONDS))
        return result
    except Exception:
        return _build_env_fallback(platform)
