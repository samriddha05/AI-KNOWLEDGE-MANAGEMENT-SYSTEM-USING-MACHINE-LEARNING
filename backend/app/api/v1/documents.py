import os
import json
import logging
from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.database import get_db
from app.models.schema import Document, Chunk, Workspace
from app.models.dto import DocumentResponse, ChunkResponse, UrlIngestRequest, ChunkContextResponse
from app.connectors.file_upload import file_connector
from app.connectors.url_connector import url_connector
from app.ingestion.pipeline import pipeline

router = APIRouter(prefix="/documents", tags=["documents"])
logger = logging.getLogger(__name__)


def _to_document_response(doc: Document, chunk_count: int, deduplicated: bool = False) -> DocumentResponse:
    return DocumentResponse(
        id=doc.id,
        workspace_id=doc.workspace_id,
        title=doc.title,
        uri=doc.uri,
        mime_type=doc.mime_type,
        checksum=doc.checksum,
        file_size_bytes=doc.file_size_bytes,
        status=doc.status,
        error_message=doc.error_message,
        chunk_count=chunk_count or 0,
        deduplicated=deduplicated,
        acls=doc.acls or [],
        metadata=doc.metadata_json or {},
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    workspace_id: str = Form("default"),
    acls: str = Form('["general"]'),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload and index a document file (PDF, DOCX, Markdown, TXT).
    Processes extraction, semantic chunking, and embedding generation end-to-end.
    """
    try:
        acl_list = json.loads(acls) if acls else ["general"]
        if not isinstance(acl_list, list) or not acl_list:
            acl_list = ["general"]
    except Exception:
        acl_list = ["general"]

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum size limit of {settings.MAX_FILE_SIZE_MB} MB."
        )

    # Ensure workspace exists so FK constraints always hold
    ws = await db.get(Workspace, workspace_id)
    if not ws:
        db.add(Workspace(id=workspace_id, name=workspace_id.replace("-", " ").title()))
        await db.commit()

    try:
        extracted_doc = file_connector.process_file(
            file_bytes=file_bytes,
            filename=file.filename or "uploaded_file",
            mime_type=file.content_type or "text/plain",
            acls=acl_list
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    existing_doc = (
        await db.execute(
            select(Document).where(
                Document.workspace_id == workspace_id,
                Document.checksum == extracted_doc.checksum,
                Document.status == "INDEXED"
            )
        )
    ).scalars().first()
    is_deduplicated = existing_doc is not None

    doc = await pipeline.ingest_document(
        session=db,
        doc_data=extracted_doc,
        workspace_id=workspace_id,
        raw_file_bytes=file_bytes
    )

    chunk_count = await db.scalar(
        select(func.count(Chunk.id)).where(Chunk.document_id == doc.id)
    )

    return _to_document_response(doc, chunk_count or 0, deduplicated=is_deduplicated)


@router.post("/ingest-url", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def ingest_url(
    payload: UrlIngestRequest,
    db: AsyncSession = Depends(get_db)
):
    """Fetch, extract, chunk, and index a public web page or text/markdown URL."""
    ws = await db.get(Workspace, payload.workspace_id)
    if not ws:
        db.add(Workspace(id=payload.workspace_id, name=payload.workspace_id.replace("-", " ").title()))
        await db.commit()

    acl_list = payload.acls if payload.acls else ["general"]
    try:
        extracted_doc = await url_connector.fetch_url(payload.url, acls=acl_list)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch URL: {exc}")

    existing_doc = (
        await db.execute(
            select(Document).where(
                Document.workspace_id == payload.workspace_id,
                Document.checksum == extracted_doc.checksum,
                Document.status == "INDEXED"
            )
        )
    ).scalars().first()
    is_deduplicated = existing_doc is not None

    doc = await pipeline.ingest_document(
        session=db,
        doc_data=extracted_doc,
        workspace_id=payload.workspace_id,
    )

    chunk_count = await db.scalar(
        select(func.count(Chunk.id)).where(Chunk.document_id == doc.id)
    )
    return _to_document_response(doc, chunk_count or 0, deduplicated=is_deduplicated)


@router.get("", response_model=List[DocumentResponse])
async def list_documents(
    workspace_id: str = "default",
    db: AsyncSession = Depends(get_db)
):
    """List all indexed documents in the given workspace using a single aggregated query."""
    stmt = (
        select(Document, func.count(Chunk.id).label("chunk_count"))
        .outerjoin(Chunk, Chunk.document_id == Document.id)
        .where(Document.workspace_id == workspace_id)
        .group_by(Document.id)
        .order_by(Document.created_at.desc())
    )
    rows = (await db.execute(stmt)).all()
    return [_to_document_response(doc, chunk_count) for doc, chunk_count in rows]


@router.get("/{doc_id}", response_model=DocumentResponse)
async def get_document(doc_id: str, db: AsyncSession = Depends(get_db)):
    """Fetch details of a specific document."""
    doc = await db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    chunk_count = await db.scalar(
        select(func.count(Chunk.id)).where(Chunk.document_id == doc.id)
    )

    return _to_document_response(doc, chunk_count or 0)


@router.get("/{doc_id}/chunks", response_model=List[ChunkResponse])
async def list_document_chunks(doc_id: str, db: AsyncSession = Depends(get_db)):
    """Inspect extracted chunks and metadata for a specific document."""
    doc = await db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    stmt = select(Chunk).where(Chunk.document_id == doc_id).order_by(Chunk.chunk_index.asc())
    chunks = (await db.execute(stmt)).scalars().all()

    return [
        ChunkResponse(
            id=c.id,
            document_id=c.document_id,
            chunk_index=c.chunk_index,
            content=c.content,
            token_count=c.token_count,
            acls=c.acls or [],
            metadata=c.metadata_json or {},
            created_at=c.created_at
        )
        for c in chunks
    ]


@router.get("/{doc_id}/chunks/{chunk_id}/context", response_model=ChunkContextResponse)
async def get_chunk_context(doc_id: str, chunk_id: str, db: AsyncSession = Depends(get_db)):
    """Fetch a chunk along with its immediately preceding and succeeding chunks for expanded reading."""
    current = await db.get(Chunk, chunk_id)
    if not current or current.document_id != doc_id:
        raise HTTPException(status_code=404, detail="Chunk not found for this document.")

    stmt = (
        select(Chunk)
        .where(
            Chunk.document_id == doc_id,
            Chunk.chunk_index.in_([current.chunk_index - 1, current.chunk_index, current.chunk_index + 1]),
        )
        .order_by(Chunk.chunk_index.asc())
    )
    neighbors = (await db.execute(stmt)).scalars().all()

    def _to_chunk_resp(c: Chunk) -> ChunkResponse:
        return ChunkResponse(
            id=c.id,
            document_id=c.document_id,
            chunk_index=c.chunk_index,
            content=c.content,
            token_count=c.token_count,
            acls=c.acls or [],
            metadata=c.metadata_json or {},
            created_at=c.created_at,
        )

    prev_chunk = next((_to_chunk_resp(c) for c in neighbors if c.chunk_index == current.chunk_index - 1), None)
    next_chunk = next((_to_chunk_resp(c) for c in neighbors if c.chunk_index == current.chunk_index + 1), None)
    return ChunkContextResponse(previous=prev_chunk, current=_to_chunk_resp(current), next=next_chunk)


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(doc_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a document, purge its chunks/embeddings, and remove stored upload file if present."""
    doc = await db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    upload_path = doc.uri
    await db.delete(doc)
    await db.commit()

    # Clean up uploaded raw file safely inside DATA_UPLOAD_DIR
    if upload_path:
        try:
            abs_upload_dir = os.path.abspath(settings.DATA_UPLOAD_DIR)
            abs_file = os.path.abspath(upload_path)
            if abs_file.startswith(abs_upload_dir + os.sep) and os.path.isfile(abs_file):
                os.remove(abs_file)
        except Exception as exc:
            logger.warning(f"Could not delete uploaded file '{upload_path}': {exc}")

    return None
