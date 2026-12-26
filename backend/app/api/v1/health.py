import time
from fastapi import APIRouter, Depends
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.config import settings
from app.models.schema import Workspace, Document, Chunk, Conversation, Message, Feedback
from app.models.dto import SystemStats

router = APIRouter(tags=["health"])
START_TIME = time.time()

@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    """Health check endpoint for liveness and readiness probes."""
    db_status = "connected"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "database": db_status,
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "timestamp": time.time()
    }

@router.get("/stats", response_model=SystemStats)
async def get_system_stats(db: AsyncSession = Depends(get_db)):
    """Aggregated knowledge repository and infrastructure metrics."""
    ws_count = await db.scalar(select(func.count(Workspace.id))) or 0
    doc_count = await db.scalar(select(func.count(Document.id))) or 0
    indexed_count = await db.scalar(
        select(func.count(Document.id)).where(Document.status == "INDEXED")
    ) or 0
    failed_count = await db.scalar(
        select(func.count(Document.id)).where(Document.status == "FAILED")
    ) or 0
    chunk_count = await db.scalar(select(func.count(Chunk.id))) or 0
    conv_count = await db.scalar(select(func.count(Conversation.id))) or 0
    msg_count = await db.scalar(select(func.count(Message.id))) or 0
    fb_pos = await db.scalar(
        select(func.count(Feedback.id)).where(Feedback.rating == 1)
    ) or 0
    fb_neg = await db.scalar(
        select(func.count(Feedback.id)).where(Feedback.rating == -1)
    ) or 0

    return SystemStats(
        total_workspaces=ws_count,
        total_documents=doc_count,
        indexed_documents=indexed_count,
        failed_documents=failed_count,
        total_chunks=chunk_count,
        total_conversations=conv_count,
        total_messages=msg_count,
        feedback_positive=fb_pos,
        feedback_negative=fb_neg,
        vector_engine=settings.VECTOR_STORE_ENGINE,
        llm_provider=settings.LLM_PROVIDER,
        embedding_provider=settings.EMBEDDING_PROVIDER,
        uptime_seconds=round(time.time() - START_TIME, 2)
    )
