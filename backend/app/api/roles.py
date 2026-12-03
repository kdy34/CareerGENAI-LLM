from __future__ import annotations

from fastapi import APIRouter, Response

from app.domain.roles import load_roles
from app.schemas.api import RoleOut

router = APIRouter(tags=["roles"])


@router.get("/roles", response_model=list[RoleOut])
def list_roles(response: Response) -> list[RoleOut]:
    response.headers["Cache-Control"] = "public, max-age=3600"
    return [RoleOut(id=r.id, name=r.name, description=r.description) for r in load_roles()]
