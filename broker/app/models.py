"""Pydantic models for OSB v2.16 request/response bodies and the LB parameters schema."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, conint, constr


# ---------- LB-specific parameters (spec 001 §Public Interface) ----------


class Upstream(BaseModel):
    model_config = {"extra": "forbid"}
    host: constr(min_length=1)
    port: conint(ge=1, le=65535)


class Route(BaseModel):
    model_config = {"extra": "forbid"}
    match_prefix: constr(min_length=1)
    cluster: constr(min_length=1)


class LbParameters(BaseModel):
    """Provision-time parameters. extra=forbid catches typos in dev-facing JSON."""
    model_config = {"extra": "forbid"}
    domains: list[constr(min_length=1)] = Field(min_length=1)
    upstream: Upstream
    routes: list[Route] = Field(min_length=1)


class LbParametersPatch(BaseModel):
    """Update-time parameters — all fields optional."""
    model_config = {"extra": "forbid"}
    domains: list[constr(min_length=1)] | None = None
    upstream: Upstream | None = None
    routes: list[Route] | None = None


# ---------- OSB request bodies ----------


class ProvisionRequest(BaseModel):
    model_config = {"extra": "allow"}
    service_id: str
    plan_id: str
    organization_guid: str | None = None
    space_guid: str | None = None
    parameters: LbParameters
    context: dict | None = None


class UpdateRequest(BaseModel):
    model_config = {"extra": "allow"}
    service_id: str
    plan_id: str | None = None
    parameters: LbParametersPatch | None = None
    previous_values: dict | None = None
    context: dict | None = None


class BindRequest(BaseModel):
    model_config = {"extra": "allow"}
    service_id: str
    plan_id: str
    bind_resource: dict | None = None
    parameters: dict | None = None


# ---------- OSB response bodies ----------


class AsyncOperation(BaseModel):
    operation: str


class LastOperation(BaseModel):
    state: Literal["in progress", "succeeded", "failed"]
    description: str = ""


class BindingResponse(BaseModel):
    credentials: dict


class ErrorBody(BaseModel):
    error: str
    description: str | None = None
