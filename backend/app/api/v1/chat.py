import uuid
import json
import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, AsyncSessionLocal
from app.models.schema import Conversation, Message, Workspace, Feedback
from app.models.dto import (
    ChatRequest,
    ChatResponse,
    ConversationSummary,
    ConversationDetail,
    MessageResponse,
)
from app.retrieval.hybrid import hybrid_search
from app.llm.rag import rag_orchestrator, SYSTEM_PROMPT
from app.llm import get_llm_provider

router = APIRouter(prefix="/chat", tags=["chat"])
logger = logging.getLogger(__name__)


async def _ensure_workspace(db: AsyncSession, workspace_id: str) -> None:
    ws = await db.get(Workspace, workspace_id)
    if not ws:
        db.add(Workspace(id=workspace_id, name=workspace_id.replace("-", " ").title()))
        await db.commit()


@router.post("", response_model=ChatResponse)
async def chat_endpoint(
    req: ChatRequest,
    stream: bool = False,
    db: AsyncSession = Depends(get_db)
):
    """
    RAG conversational endpoint.
    Performs permission-aware retrieval, context assembly within token budget,
    and LLM answer generation with inline citations [1], [2].
    Supports both JSON and SSE streaming (when stream=True).
    """
    await _ensure_workspace(db, req.workspace_id)

    # 1. Retrieve relevant chunks
    search_results = await hybrid_search.search(
        session=db,
        query=req.message,
        workspace_id=req.workspace_id,
        user_roles=req.user_roles,
        top_k=req.top_k,
        document_ids=req.document_ids
    )

    # 2. Ensure Conversation exists
    conv_id = req.conversation_id or str(uuid.uuid4())
    conv = await db.get(Conversation, conv_id)
    if not conv:
        title = req.message.strip()[:60] or "New Conversation"
        conv = Conversation(
            id=conv_id,
            workspace_id=req.workspace_id,
            title=title
        )
        db.add(conv)
        await db.commit()

    # Save user message
    user_msg_id = str(uuid.uuid4())
    user_msg = Message(
        id=user_msg_id,
        conversation_id=conv_id,
        role="user",
        content=req.message
    )
    db.add(user_msg)
    await db.commit()

    asst_msg_id = str(uuid.uuid4())

    # 3. Handle Streaming vs Synchronous JSON
    if stream:
        async def event_generator():
            meta_payload = json.dumps({
                "conversation_id": conv_id,
                "user_message_id": user_msg_id,
                "assistant_message_id": asst_msg_id,
            })
            yield f"event: meta\ndata: {meta_payload}\n\n"

            full_tokens: List[str] = []
            final_citations = []

            try:
                async for event_chunk in rag_orchestrator.stream_rag(
                    query=req.message,
                    results=search_results,
                    history=req.history
                ):
                    if event_chunk.startswith("event: token"):
                        for line in event_chunk.split("\n"):
                            if line.startswith("data: "):
                                try:
                                    full_tokens.append(json.loads(line[6:]).get("token", ""))
                                except Exception:
                                    pass
                        yield event_chunk
                    elif event_chunk.startswith("event: citations"):
                        for line in event_chunk.split("\n"):
                            if line.startswith("data: "):
                                try:
                                    final_citations = json.loads(line[6:]).get("citations", [])
                                except Exception:
                                    pass
                        yield event_chunk
                    elif event_chunk.startswith("event: done"):
                        # Persist assistant message before emitting done so feedback FK is immediately valid
                        answer_text = "".join(full_tokens)
                        if answer_text.strip():
                            async with AsyncSessionLocal() as save_db:
                                save_db.add(
                                    Message(
                                        id=asst_msg_id,
                                        conversation_id=conv_id,
                                        role="assistant",
                                        content=answer_text,
                                        citations=final_citations,
                                    )
                                )
                                await save_db.commit()
                        done_payload = json.dumps({
                            "conversation_id": conv_id,
                            "message_id": asst_msg_id,
                        })
                        yield f"event: done\ndata: {done_payload}\n\n"
                    else:
                        yield event_chunk
            except Exception as exc:
                logger.error(f"Streaming error: {exc}", exc_info=exc)
                err_payload = json.dumps({"error": str(exc)})
                yield f"event: error\ndata: {err_payload}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            }
        )

    # Synchronous synthesis
    context_str, citations, is_low_confidence = rag_orchestrator.prepare_context(search_results)
    llm = get_llm_provider()
    prompt = rag_orchestrator.build_prompt(req.message, context_str, req.history)
    answer = await llm.generate_response(prompt, system_prompt=SYSTEM_PROMPT)

    # Save assistant message
    asst_msg = Message(
        id=asst_msg_id,
        conversation_id=conv_id,
        role="assistant",
        content=answer,
        citations=[c.model_dump() for c in citations]
    )
    db.add(asst_msg)
    await db.commit()

    return ChatResponse(
        conversation_id=conv_id,
        message_id=asst_msg_id,
        answer=answer,
        citations=citations,
        low_confidence=is_low_confidence
    )


@router.post("/stream")
async def chat_stream_endpoint(
    req: ChatRequest,
    db: AsyncSession = Depends(get_db)
):
    """Convenience dedicated SSE endpoint for streaming responses."""
    return await chat_endpoint(req=req, stream=True, db=db)


@router.get("/conversations", response_model=List[ConversationSummary])
async def list_conversations(
    workspace_id: str = "default",
    limit: int = 30,
    db: AsyncSession = Depends(get_db)
):
    """List saved conversations for a workspace ordered by most recent."""
    stmt = (
        select(Conversation, func.count(Message.id).label("msg_count"))
        .outerjoin(Message, Message.conversation_id == Conversation.id)
        .where(Conversation.workspace_id == workspace_id)
        .group_by(Conversation.id)
        .order_by(Conversation.created_at.desc())
        .limit(max(1, min(limit, 100)))
    )
    rows = (await db.execute(stmt)).all()
    return [
        ConversationSummary(
            id=conv.id,
            workspace_id=conv.workspace_id,
            title=conv.title or "New Conversation",
            message_count=msg_count or 0,
            created_at=conv.created_at,
        )
        for conv, msg_count in rows
    ]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(conversation_id: str, db: AsyncSession = Depends(get_db)):
    """Load a conversation and all of its persisted messages, citations, and feedback ratings."""
    conv = await db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    stmt = (
        select(Message, Feedback.rating)
        .outerjoin(Feedback, Feedback.message_id == Message.id)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()

    return ConversationDetail(
        id=conv.id,
        workspace_id=conv.workspace_id,
        title=conv.title or "New Conversation",
        created_at=conv.created_at,
        messages=[
            MessageResponse(
                id=msg.id,
                conversation_id=msg.conversation_id,
                role=msg.role,
                content=msg.content,
                citations=msg.citations or [],
                rating=rating,
                created_at=msg.created_at,
            )
            for msg, rating in rows
        ],
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(conversation_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a conversation and all of its messages."""
    conv = await db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    await db.delete(conv)
    await db.commit()
    return None
