import json
import pytest
from app.llm.rag import RAGOrchestrator
from app.models.dto import SearchResult

def test_rag_prepare_context_with_high_confidence():
    results = [
        SearchResult(
            chunk_id="c1",
            document_id="d1",
            document_title="FastAPI Guide",
            content="FastAPI is a high performance web framework for building APIs with Python 3.8+ based on standard Python type hints.",
            score=0.85,
            vector_score=0.85,
            keyword_score=0.9,
            chunk_index=0,
            metadata={"uri": "docs/fastapi.md"}
        )
    ]

    context_str, citations, is_low_conf = RAGOrchestrator.prepare_context(results)
    assert not is_low_conf
    assert len(citations) == 1
    assert citations[0].index == 1
    assert citations[0].document_title == "FastAPI Guide"
    assert "[Citation 1]: (Source: FastAPI Guide)" in context_str

def test_rag_low_confidence_guardrail():
    # Empty results
    ctx, cites, is_low = RAGOrchestrator.prepare_context([])
    assert is_low
    assert ctx == "NO_VERIFIED_CONTEXT"
    assert cites == []

    # Score below SIMILARITY_THRESHOLD (0.35)
    low_results = [
        SearchResult(
            chunk_id="c2",
            document_id="d2",
            document_title="Irrelevant Doc",
            content="Completely unrelated topic with zero overlap.",
            score=0.10,
            chunk_index=0,
            metadata={}
        )
    ]
    ctx, cites, is_low = RAGOrchestrator.prepare_context(low_results)
    assert is_low
    assert ctx == "NO_VERIFIED_CONTEXT"

@pytest.mark.asyncio
async def test_rag_stream():
    results = [
        SearchResult(
            chunk_id="c1",
            document_id="d1",
            document_title="FastAPI Guide",
            content="FastAPI is very fast and easy to learn.",
            score=0.9,
            chunk_index=0,
            metadata={}
        )
    ]

    events = []
    async for event_line in RAGOrchestrator.stream_rag(query="What is FastAPI?", results=results):
        events.append(event_line)

    joined = "".join(events)
    assert "event: token" in joined
    assert "event: citations" in joined
    assert "event: done" in joined
