import re
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.schema import Workspace, Document
from app.models.dto import WorkspaceCreate, WorkspaceResponse

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:64] or "workspace"


@router.get("", response_model=List[WorkspaceResponse])
async def list_workspaces(db: AsyncSession = Depends(get_db)):
    """List all workspaces with their document counts."""
    stmt = (
        select(Workspace, func.count(Document.id).label("doc_count"))
        .outerjoin(Document, Document.workspace_id == Workspace.id)
        .group_by(Workspace.id)
        .order_by(Workspace.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        WorkspaceResponse(
            id=ws.id,
            name=ws.name,
            description=ws.description,
            document_count=doc_count or 0,
            created_at=ws.created_at,
        )
        for ws, doc_count in rows
    ]


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
async def create_workspace(payload: WorkspaceCreate, db: AsyncSession = Depends(get_db)):
    """Create a new isolated knowledge workspace."""
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Workspace name cannot be empty.")

    ws_id = _slugify(payload.id or name)
    existing = await db.get(Workspace, ws_id)
    if existing:
        raise HTTPException(status_code=409, detail=f"Workspace '{ws_id}' already exists.")

    ws = Workspace(
        id=ws_id,
        name=name,
        description=(payload.description or "").strip() or None,
    )
    db.add(ws)
    await db.commit()
    await db.refresh(ws)

    return WorkspaceResponse(
        id=ws.id,
        name=ws.name,
        description=ws.description,
        document_count=0,
        created_at=ws.created_at,
    )
