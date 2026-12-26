import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.schema import Feedback
from app.models.dto import FeedbackCreate, FeedbackResponse, FeedbackItem

router = APIRouter(prefix="/feedback", tags=["feedback"])

@router.post("", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
async def submit_feedback(
    payload: FeedbackCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Submits or updates user feedback (thumbs up / thumbs down) for a specific assistant response.
    Used for retrieval evaluation and continuous RAG performance tracking.
    """
    if payload.rating not in (-1, 1):
        raise HTTPException(status_code=400, detail="Rating must be 1 or -1.")

    existing = (
        await db.execute(select(Feedback).where(Feedback.message_id == payload.message_id))
    ).scalars().first()

    if existing:
        existing.rating = payload.rating
        existing.query = payload.query or existing.query
        if payload.comment is not None:
            existing.comment = payload.comment
        await db.commit()
        await db.refresh(existing)
        feedback = existing
    else:
        feedback = Feedback(
            id=str(uuid.uuid4()),
            message_id=payload.message_id,
            query=payload.query,
            rating=payload.rating,
            comment=payload.comment
        )
        db.add(feedback)
        await db.commit()
        await db.refresh(feedback)

    return FeedbackResponse(
        id=feedback.id,
        message_id=feedback.message_id,
        rating=feedback.rating,
        comment=feedback.comment,
        created_at=feedback.created_at
    )


@router.get("/recent", response_model=List[FeedbackItem])
async def list_recent_feedback(
    rating: Optional[int] = None,
    limit: int = 15,
    db: AsyncSession = Depends(get_db)
):
    """List recent user feedback entries, optionally filtered by rating (-1 or 1)."""
    stmt = select(Feedback).order_by(Feedback.created_at.desc()).limit(max(1, min(limit, 50)))
    if rating in (-1, 1):
        stmt = stmt.where(Feedback.rating == rating)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        FeedbackItem(
            id=fb.id,
            message_id=fb.message_id,
            query=fb.query,
            rating=fb.rating,
            comment=fb.comment,
            created_at=fb.created_at,
        )
        for fb in rows
    ]
