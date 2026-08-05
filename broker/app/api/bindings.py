"""Service-binding endpoints. The LB offering treats binds as synchronous no-ops
that return a stub `credentials` object (see broker README §Decisions)."""
from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..db import Database
from ..deps import get_db, require_api_version, require_basic_auth
from ..models import BindRequest, BindingResponse

router = APIRouter(
    prefix="/v2/service_instances",
    dependencies=[Depends(require_api_version), Depends(require_basic_auth)],
)


def _credentials_for(instance: dict[str, Any]) -> dict[str, Any]:
    domains = instance["parameters"].get("domains") or []
    primary = domains[0] if domains else "unknown.local"
    return {"uri": f"http://{primary}/", "instance_id": instance["instance_id"]}


@router.put(
    "/{instance_id}/service_bindings/{binding_id}",
    status_code=status.HTTP_201_CREATED,
)
async def bind(
    instance_id: str,
    binding_id: str,
    request: Request,
    db: Annotated[Database, Depends(get_db)],
):
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="malformed JSON body")
    try:
        body = BindRequest.model_validate(payload)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"invalid binding body: {e}")

    instance = db.get_instance(instance_id)
    if instance is None or instance["state"] in {"deleted", "deprovisioning"}:
        raise HTTPException(status_code=404, detail="instance not found")

    existing = db.get_binding(binding_id)
    creds = _credentials_for({**instance, "instance_id": instance_id})
    if existing is not None:
        same = existing["instance_id"] == instance_id
        if same:
            # OSB: existing identical binding → 200 with same body.
            return BindingResponse(credentials=existing["credentials"])
        raise HTTPException(status_code=409, detail="binding exists with different attributes")

    db.insert_binding(
        binding_id=binding_id,
        instance_id=instance_id,
        parameters=body.parameters or {},
        credentials=creds,
    )
    # Ignore body.service_id / plan_id — speaker's broker has one offering.
    return BindingResponse(credentials=creds)


@router.delete(
    "/{instance_id}/service_bindings/{binding_id}",
    status_code=status.HTTP_200_OK,
)
def unbind(
    instance_id: str,
    binding_id: str,
    db: Annotated[Database, Depends(get_db)],
    service_id: str | None = None,
    plan_id: str | None = None,
):
    removed = db.delete_binding(binding_id)
    if not removed:
        raise HTTPException(status_code=410, detail="binding does not exist")
    return {}
