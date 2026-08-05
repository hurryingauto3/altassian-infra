"""Shared FastAPI dependencies: API-version header check, HTTP basic auth, accessors."""
from __future__ import annotations

import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from .config import Settings
from .db import Database
from .queue import Queue

_basic = HTTPBasic(auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Database:
    return request.app.state.db


def get_queue(request: Request) -> Queue:
    return request.app.state.queue


def get_catalog(request: Request) -> dict:
    return request.app.state.catalog


def require_api_version(
    settings: Annotated[Settings, Depends(get_settings)],
    x_broker_api_version: str | None = Header(default=None, alias="X-Broker-API-Version"),
) -> str:
    """OSB v2.16 §Headers: 412 if missing or incompatible major."""
    if not x_broker_api_version:
        raise HTTPException(
            status_code=status.HTTP_412_PRECONDITION_FAILED,
            detail="missing X-Broker-API-Version header",
        )
    try:
        major_s, minor_s = x_broker_api_version.split(".", 1)
        major, _minor = int(major_s), int(minor_s.split(".")[0])
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_412_PRECONDITION_FAILED,
            detail=f"invalid X-Broker-API-Version: {x_broker_api_version!r}",
        )
    advertised_major = int(settings.api_version.split(".", 1)[0])
    if major != advertised_major:
        raise HTTPException(
            status_code=status.HTTP_412_PRECONDITION_FAILED,
            detail=(
                f"unsupported X-Broker-API-Version {x_broker_api_version!r}; "
                f"broker advertises {settings.api_version}"
            ),
        )
    return x_broker_api_version


def require_basic_auth(
    settings: Annotated[Settings, Depends(get_settings)],
    creds: Annotated[HTTPBasicCredentials | None, Depends(_basic)] = None,
) -> str:
    """OSB requires HTTP Basic auth on every endpoint."""
    if creds is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="basic auth required",
            headers={"WWW-Authenticate": "Basic"},
        )
    user_ok = secrets.compare_digest(creds.username.encode(), settings.auth_user.encode())
    pass_ok = secrets.compare_digest(creds.password.encode(), settings.auth_pass.encode())
    if not (user_ok and pass_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return creds.username
