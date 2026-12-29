"""Documented Copernicus Data Space Ecosystem (CDSE) Sentinel-2 client interface.

Uses official public CDSE endpoints:
- OAuth2 Token: https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token
- OData Catalogue Search: https://catalogue.dataspace.copernicus.eu/odata/v1/Products
- Product Download: https://zipper.dataspace.copernicus.eu/odata/v1/Products({id})/$value

HONESTY GUARANTEE:
When `CDSE_CLIENT_ID` / `CDSE_CLIENT_SECRET` are NOT configured in environment variables,
this client returns `status = "credentials_required"` and NEVER fabricates satellite scenes,
acquisition dates, or cloud-cover values.
"""

import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings

CDSE_TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
CDSE_CATALOGUE_URL = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
CDSE_DOWNLOAD_BASE = "https://zipper.dataspace.copernicus.eu/odata/v1/Products"
MAX_DOWNLOAD_BYTES = 1024 * 1024 * 1024  # 1 GB hard safety cap

_TOKEN_CACHE: Dict[str, Any] = {"access_token": None, "expires_at": 0.0}


def get_cdse_status() -> Dict[str, Any]:
    configured = bool(settings.CDSE_CLIENT_ID.strip() and settings.CDSE_CLIENT_SECRET.strip())
    return {
        "provider": "Copernicus Data Space Ecosystem (CDSE)",
        "configured": configured,
        "status": "ready" if configured else "credentials_required",
        "token_endpoint": CDSE_TOKEN_URL,
        "catalogue_endpoint": CDSE_CATALOGUE_URL,
        "download_endpoint_template": f"{CDSE_DOWNLOAD_BASE}({{product_id}})/$value",
        "required_env_vars": ["CDSE_CLIENT_ID", "CDSE_CLIENT_SECRET"],
        "registration_url": "https://dataspace.copernicus.eu/",
        "note": (
            "Credentials detected; live Sentinel-2 L2A catalogue search and OAuth2 download enabled."
            if configured
            else "Live Sentinel-2 ingestion is NOT active because CDSE_CLIENT_ID and CDSE_CLIENT_SECRET are not set in .env. Register a free account at dataspace.copernicus.eu to enable live searches."
        ),
    }


def _get_oauth_token() -> str:
    """Acquire or reuse cached OAuth2 access token via client_credentials grant."""
    now = time.time()
    if _TOKEN_CACHE["access_token"] and now < float(_TOKEN_CACHE["expires_at"]) - 30.0:
        return str(_TOKEN_CACHE["access_token"])

    resp = httpx.post(
        CDSE_TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": settings.CDSE_CLIENT_ID.strip(),
            "client_secret": settings.CDSE_CLIENT_SECRET.strip(),
        },
        timeout=20.0,
    )
    resp.raise_for_status()
    payload = resp.json()
    token = payload["access_token"]
    expires_in = float(payload.get("expires_in", 600))
    _TOKEN_CACHE["access_token"] = token
    _TOKEN_CACHE["expires_at"] = now + expires_in
    return str(token)


def search_sentinel2_products(
    lat: float,
    lon: float,
    start_date: str,
    end_date: str,
    max_cloud_pct: float = 30.0,
    top: int = 10,
    polygon_wkt: Optional[str] = None,
) -> Dict[str, Any]:
    """Query the official CDSE OData catalogue for Sentinel-2 MSI L2A products."""
    status = get_cdse_status()
    if not status["configured"]:
        return {
            **status,
            "products": [],
            "message": "Search skipped: CDSE credentials are not configured. No synthetic scenes fabricated.",
        }

    area_wkt = polygon_wkt if polygon_wkt else f"SRID=4326;POINT({lon:.6f} {lat:.6f})"
    odata_filter = (
        f"Collection/Name eq 'SENTINEL-2' "
        f"and Attributes/OData.CSC.StringAttribute/any(att:att/Name eq 'productType' and att/OData.CSC.StringAttribute/Value eq 'S2MSI2A') "
        f"and OData.CSC.Intersects(area=geography'{area_wkt}') "
        f"and ContentDate/Start gt {start_date}T00:00:00.000Z "
        f"and ContentDate/Start lt {end_date}T23:59:59.999Z "
        f"and Attributes/OData.CSC.DoubleAttribute/any(att:att/Name eq 'cloudCover' and att/OData.CSC.DoubleAttribute/Value le {max_cloud_pct})"
    )

    try:
        resp = httpx.get(
            CDSE_CATALOGUE_URL,
            params={"$filter": odata_filter, "$top": min(max(top, 1), 25), "$orderby": "ContentDate/Start desc"},
            timeout=20.0,
        )
        resp.raise_for_status()
        raw_items = resp.json().get("value", [])
        products: List[Dict[str, Any]] = [
            {
                "id": item.get("Id"),
                "name": item.get("Name"),
                "acquisition_date": (item.get("ContentDate") or {}).get("Start"),
                "online": item.get("Online"),
                "source": "copernicus_cdse_odata",
            }
            for item in raw_items
        ]
        return {
            "provider": "Copernicus Data Space Ecosystem (CDSE)",
            "configured": True,
            "status": "ok",
            "count": len(products),
            "products": products,
        }
    except Exception as exc:
        return {
            "provider": "Copernicus Data Space Ecosystem (CDSE)",
            "configured": True,
            "status": "upstream_error",
            "products": [],
            "error": str(exc),
        }


def download_product_bounded(product_id: str, dest_path: Path, max_bytes: int = MAX_DOWNLOAD_BYTES) -> Dict[str, Any]:
    """Safely stream-download a CDSE product archive with a strict maximum byte cap."""
    status = get_cdse_status()
    if not status["configured"]:
        return {**status, "downloaded": False}

    token = _get_oauth_token()
    url = f"{CDSE_DOWNLOAD_BASE}({product_id})/$value"
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    bytes_written = 0
    with httpx.stream("GET", url, headers={"Authorization": f"Bearer {token}"}, timeout=120.0, follow_redirects=True) as resp:
        resp.raise_for_status()
        with dest_path.open("wb") as fh:
            for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                bytes_written += len(chunk)
                if bytes_written > max_bytes:
                    dest_path.unlink(missing_ok=True)
                    raise ValueError(f"Download exceeded safety limit of {max_bytes} bytes.")
                fh.write(chunk)
    return {"downloaded": True, "product_id": product_id, "path": str(dest_path), "bytes": bytes_written}
