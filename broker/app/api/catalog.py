"""GET /v2/catalog — list service offerings and plans [transcript L87-L88]."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from ..deps import get_catalog, require_api_version, require_basic_auth

router = APIRouter(
    prefix="/v2",
    dependencies=[Depends(require_api_version), Depends(require_basic_auth)],
)


@router.get("/catalog")
def get_catalog_endpoint(catalog: Annotated[dict, Depends(get_catalog)]) -> dict:
    return catalog
