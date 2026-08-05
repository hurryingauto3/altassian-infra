"""Service-instance and last_operation endpoints (OSB v2.16 §Provisioning/Updating/Deprovisioning)."""
from __future__ import annotations

import uuid
from typing import Annotated, Any

import redis
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse

from ..db import Database
from ..deps import get_db, get_queue, require_api_version, require_basic_auth
from ..models import (
    AsyncOperation,
    LastOperation,
    ProvisionRequest,
    UpdateRequest,
)
from ..queue import Queue

router = APIRouter(
    prefix="/v2/service_instances",
    dependencies=[Depends(require_api_version), Depends(require_basic_auth)],
)


def _async_required() -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": "AsyncRequired",
            "description": (
                "This service plan requires client support for asynchronous service operations."
            ),
        },
    )


def _enqueue_or_503(queue: Queue, message: dict[str, Any]) -> None:
    try:
        queue.enqueue(message)
    except redis.RedisError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"queue unavailable: {e.__class__.__name__}",
        )


@router.put("/{instance_id}", status_code=status.HTTP_202_ACCEPTED)
async def provision(
    instance_id: str,
    request: Request,
    db: Annotated[Database, Depends(get_db)],
    queue: Annotated[Queue, Depends(get_queue)],
    accepts_incomplete: bool = Query(default=False),
):
    if not accepts_incomplete:
        return _async_required()

    # Parse manually so validation errors surface as 400 (not FastAPI's default 422,
    # which would collide with OSB's 422 AsyncRequired semantics).
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="malformed JSON body")
    try:
        body = ProvisionRequest.model_validate(payload)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"invalid parameters: {e}")

    existing = db.get_instance(instance_id)
    if existing is not None:
        same = (
            existing["service_id"] == body.service_id
            and existing["plan_id"] == body.plan_id
            and existing["parameters"] == body.parameters.model_dump()
        )
        if same:
            return Response(status_code=status.HTTP_200_OK, media_type="application/json", content="{}")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="instance exists with different attributes")

    operation_id = f"op-{uuid.uuid4().hex[:12]}"

    with db.tx() as conn:
        db.insert_instance(
            conn=conn,
            instance_id=instance_id,
            service_id=body.service_id,
            plan_id=body.plan_id,
            organization_guid=body.organization_guid,
            space_guid=body.space_guid,
            parameters=body.parameters.model_dump(),
            state="provisioning",
        )
        db.insert_operation(
            conn=conn,
            operation_id=operation_id,
            instance_id=instance_id,
            kind="provision",
            description="provisioning requested",
        )

    try:
        _enqueue_or_503(queue, {
            "operation_id": operation_id,
            "instance_id": instance_id,
            "kind": "provision",
            "service_id": body.service_id,
            "plan_id": body.plan_id,
            "parameters": body.parameters.model_dump(),
        })
    except HTTPException:
        # Roll back the operation + instance rows so the next attempt can re-PUT.
        with db.tx() as conn:
            conn.execute("DELETE FROM operations WHERE operation_id = ?", (operation_id,))
            conn.execute("DELETE FROM service_instances WHERE instance_id = ?", (instance_id,))
        raise

    return AsyncOperation(operation=operation_id)


@router.patch("/{instance_id}", status_code=status.HTTP_202_ACCEPTED)
async def update_instance(
    instance_id: str,
    request: Request,
    db: Annotated[Database, Depends(get_db)],
    queue: Annotated[Queue, Depends(get_queue)],
    accepts_incomplete: bool = Query(default=False),
):
    if not accepts_incomplete:
        return _async_required()

    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="malformed JSON body")
    try:
        body = UpdateRequest.model_validate(payload)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"invalid parameters: {e}")

    existing = db.get_instance(instance_id)
    if existing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="instance not found")
    if existing["state"] in {"deprovisioning", "deleted"}:
        raise HTTPException(status_code=422, detail="instance is being or has been deleted")

    merged = dict(existing["parameters"])
    if body.parameters is not None:
        patch = body.parameters.model_dump(exclude_none=True)
        merged.update(patch)

    operation_id = f"op-{uuid.uuid4().hex[:12]}"
    with db.tx() as conn:
        db.update_instance(
            conn=conn,
            instance_id=instance_id,
            plan_id=body.plan_id,
            parameters=merged,
            state="updating",
        )
        db.insert_operation(
            conn=conn,
            operation_id=operation_id,
            instance_id=instance_id,
            kind="update",
            description="update requested",
        )

    try:
        _enqueue_or_503(queue, {
            "operation_id": operation_id,
            "instance_id": instance_id,
            "kind": "update",
            "service_id": body.service_id,
            "plan_id": body.plan_id or existing["plan_id"],
            "parameters": merged,
        })
    except HTTPException:
        with db.tx() as conn:
            conn.execute("DELETE FROM operations WHERE operation_id = ?", (operation_id,))
            db.update_instance(conn=conn, instance_id=instance_id, state="active")
        raise

    return AsyncOperation(operation=operation_id)


@router.delete("/{instance_id}", status_code=status.HTTP_202_ACCEPTED)
async def deprovision(
    instance_id: str,
    db: Annotated[Database, Depends(get_db)],
    queue: Annotated[Queue, Depends(get_queue)],
    service_id: str = Query(...),
    plan_id: str = Query(...),
    accepts_incomplete: bool = Query(default=False),
):
    if not accepts_incomplete:
        return _async_required()

    existing = db.get_instance(instance_id)
    if existing is None or existing["state"] == "deleted":
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="instance does not exist")

    operation_id = f"op-{uuid.uuid4().hex[:12]}"
    with db.tx() as conn:
        db.update_instance(conn=conn, instance_id=instance_id, state="deprovisioning")
        db.insert_operation(
            conn=conn,
            operation_id=operation_id,
            instance_id=instance_id,
            kind="deprovision",
            description="deprovisioning requested",
        )

    try:
        _enqueue_or_503(queue, {
            "operation_id": operation_id,
            "instance_id": instance_id,
            "kind": "deprovision",
            "service_id": service_id,
            "plan_id": plan_id,
            "parameters": {},
        })
    except HTTPException:
        with db.tx() as conn:
            conn.execute("DELETE FROM operations WHERE operation_id = ?", (operation_id,))
            db.update_instance(conn=conn, instance_id=instance_id, state=existing["state"])
        raise

    return AsyncOperation(operation=operation_id)


@router.get("/{instance_id}/last_operation")
def last_operation(
    instance_id: str,
    db: Annotated[Database, Depends(get_db)],
    operation: str | None = Query(default=None),
    service_id: str | None = Query(default=None),
    plan_id: str | None = Query(default=None),
) -> LastOperation:
    if operation:
        op = db.get_operation(operation)
        if op is None:
            raise HTTPException(status_code=404, detail="operation not found")
        if op["instance_id"] != instance_id:
            raise HTTPException(status_code=404, detail="operation does not belong to instance")
    else:
        op = db.latest_operation_for(instance_id)
        if op is None:
            raise HTTPException(status_code=404, detail="no operation for instance")

    instance = db.get_instance(instance_id)
    if (
        op["state"] == "succeeded"
        and op["kind"] == "deprovision"
        and instance is not None
        and instance["state"] == "deleted"
    ):
        # OSB v2.16 §Polling Last Operation: after deprovision succeeds, brokers
        # should respond 410 GONE so the platform forgets the instance.
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="instance deleted")

    return LastOperation(state=op["state"], description=op["description"] or "")


@router.get("/{instance_id}")
def get_instance(
    instance_id: str,
    db: Annotated[Database, Depends(get_db)],
):
    inst = db.get_instance(instance_id)
    if inst is None or inst["state"] == "deleted":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="instance not found")
    return {
        "service_id": inst["service_id"],
        "plan_id": inst["plan_id"],
        "parameters": inst["parameters"],
    }
