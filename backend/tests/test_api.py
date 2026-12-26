import json
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from app.main import app
from app.core.database import get_db
from app.models.schema import Base, Workspace, Message
from app.api.v1 import chat as chat_module


@pytest_asyncio.fixture
async def api_client(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        session.add_all([
            Workspace(id="default", name="Default Workspace"),
            Workspace(id="engineering", name="Engineering"),
        ])
        await session.commit()

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(chat_module, "AsyncSessionLocal", session_factory)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, session_factory

    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_workspaces_crud(api_client):
    client, _ = api_client
    resp = await client.get("/api/v1/workspaces")
    assert resp.status_code == 200
    ids = {w["id"] for w in resp.json()}
    assert {"default", "engineering"}.issubset(ids)

    create_resp = await client.post("/api/v1/workspaces", json={"name": "Security Ops"})
    assert create_resp.status_code == 201
    assert create_resp.json()["id"] == "security-ops"

    dup_resp = await client.post("/api/v1/workspaces", json={"name": "Security Ops"})
    assert dup_resp.status_code == 409


@pytest.mark.asyncio
async def test_document_upload_dedup_list_search_delete(api_client):
    client, _ = api_client
    content = b"# Vector Search\nPgvector enables cosine similarity search in PostgreSQL."

    # Upload first time
    r1 = await client.post(
        "/api/v1/documents/upload",
        data={"workspace_id": "engineering", "acls": json.dumps(["engineering"])},
        files={"file": ("vector_guide.md", content, "text/markdown")},
    )
    assert r1.status_code == 201
    d1 = r1.json()
    assert d1["deduplicated"] is False
    assert d1["chunk_count"] >= 1
    assert d1["acls"] == ["engineering"]

    # Upload duplicate in same workspace
    r2 = await client.post(
        "/api/v1/documents/upload",
        data={"workspace_id": "engineering", "acls": json.dumps(["engineering"])},
        files={"file": ("vector_guide.md", content, "text/markdown")},
    )
    assert r2.status_code == 201
    assert r2.json()["deduplicated"] is True

    # List documents
    list_resp = await client.get("/api/v1/documents?workspace_id=engineering")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # Search as marketing (should NOT see engineering-only doc)
    mkt_search = await client.post(
        "/api/v1/search",
        json={
            "query": "pgvector cosine similarity",
            "workspace_id": "engineering",
            "user_roles": ["marketing", "public"],
            "top_k": 5,
            "dense_weight": 0.7,
        },
    )
    assert mkt_search.status_code == 200
    assert mkt_search.json()["total_results"] == 0

    # Search as engineering (should see doc)
    eng_search = await client.post(
        "/api/v1/search",
        json={
            "query": "pgvector cosine similarity",
            "workspace_id": "engineering",
            "user_roles": ["engineering"],
            "top_k": 5,
            "dense_weight": 0.7,
        },
    )
    assert eng_search.status_code == 200
    assert eng_search.json()["total_results"] == 1

    # Delete document
    del_resp = await client.delete(f"/api/v1/documents/{d1['id']}")
    assert del_resp.status_code == 204


@pytest.mark.asyncio
async def test_stream_chat_persists_conversation_and_feedback_upsert(api_client):
    client, _ = api_client

    # Upload a doc to default workspace
    await client.post(
        "/api/v1/documents/upload",
        data={"workspace_id": "default", "acls": json.dumps(["public"])},
        files={"file": ("arch.md", b"Aegis uses hybrid search with dense vectors and lexical RRF.", "text/markdown")},
    )

    stream_resp = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "How does Aegis search work?",
            "workspace_id": "default",
            "user_roles": ["public"],
        },
    )
    assert stream_resp.status_code == 200
    body = stream_resp.text
    assert "event: meta" in body
    assert "event: token" in body
    assert "event: citations" in body
    assert "event: done" in body

    # Extract conversation_id and message_id from done event
    done_line = [l for l in body.split("\n\n") if l.startswith("event: done")][0]
    done_data = json.loads([l for l in done_line.split("\n") if l.startswith("data: ")][0][6:])
    conv_id = done_data["conversation_id"]
    msg_id = done_data["message_id"]

    # Verify conversation history persisted both user and assistant messages
    convs = (await client.get("/api/v1/chat/conversations?workspace_id=default")).json()
    assert len(convs) == 1
    assert convs[0]["message_count"] == 2

    detail = (await client.get(f"/api/v1/chat/conversations/{conv_id}")).json()
    assert len(detail["messages"]) == 2
    assert detail["messages"][1]["role"] == "assistant"
    assert len(detail["messages"][1]["citations"]) >= 1
    assert detail["messages"][1]["citations"][0]["full_content"]

    # Upsert feedback
    fb1 = await client.post("/api/v1/feedback", json={"message_id": msg_id, "query": "test", "rating": 1})
    assert fb1.status_code == 201
    fb2 = await client.post("/api/v1/feedback", json={"message_id": msg_id, "query": "test", "rating": -1})
    assert fb2.status_code == 201
    assert fb2.json()["id"] == fb1.json()["id"]
    assert fb2.json()["rating"] == -1

    # Stats & health
    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["database"] == "connected"

    stats = await client.get("/api/v1/stats")
    assert stats.status_code == 200
    assert stats.json()["feedback_negative"] == 1
    assert stats.json()["feedback_positive"] == 0

    # Feedback with comment and recent endpoint
    fb3 = await client.post(
        "/api/v1/feedback",
        json={"message_id": msg_id, "query": "How does Aegis search work?", "rating": -1, "comment": "Need more detail"},
    )
    assert fb3.status_code == 201
    assert fb3.json()["comment"] == "Need more detail"

    recent_fb = await client.get("/api/v1/feedback/recent?rating=-1")
    assert recent_fb.status_code == 200
    assert len(recent_fb.json()) == 1
    assert recent_fb.json()[0]["comment"] == "Need more detail"


@pytest.mark.asyncio
async def test_document_scoped_search_chunk_context_and_url_ssrf(api_client):
    client, _ = api_client

    long_text = (
        "Alpha chunk one about Kubernetes clusters and ingress.\n\n"
        + ("Filler words to force multiple chunks. " * 75)
        + "\n\nBeta chunk two about PostgreSQL pgvector indexing."
    ).encode("utf-8")

    r_doc1 = await client.post(
        "/api/v1/documents/upload",
        data={"workspace_id": "default", "acls": json.dumps(["engineering"])},
        files={"file": ("doc1.md", long_text, "text/markdown")},
    )
    r_doc2 = await client.post(
        "/api/v1/documents/upload",
        data={"workspace_id": "default", "acls": json.dumps(["engineering"])},
        files={"file": ("doc2.md", b"PostgreSQL pgvector indexing guide for search.", "text/markdown")},
    )
    doc1 = r_doc1.json()
    doc2 = r_doc2.json()
    assert doc1["chunk_count"] >= 2

    # Scoped search to doc2 only
    scoped = await client.post(
        "/api/v1/search",
        json={
            "query": "PostgreSQL pgvector",
            "workspace_id": "default",
            "user_roles": ["engineering"],
            "document_ids": [doc2["id"]],
        },
    )
    assert scoped.status_code == 200
    assert scoped.json()["total_results"] == 1
    assert scoped.json()["results"][0]["document_id"] == doc2["id"]
    assert scoped.json()["results"][0]["acls"] == ["engineering"]

    # Chunk surrounding context
    chunks = (await client.get(f"/api/v1/documents/{doc1['id']}/chunks")).json()
    ctx = (await client.get(f"/api/v1/documents/{doc1['id']}/chunks/{chunks[0]['id']}/context")).json()
    assert ctx["previous"] is None
    assert ctx["current"]["id"] == chunks[0]["id"]
    assert ctx["next"]["id"] == chunks[1]["id"]

    # URL ingestion SSRF blocks localhost/private IPs
    ssrf_resp = await client.post(
        "/api/v1/documents/ingest-url",
        json={"url": "http://127.0.0.1:8000/api/v1/health", "workspace_id": "default", "acls": ["public"]},
    )
    assert ssrf_resp.status_code == 400
