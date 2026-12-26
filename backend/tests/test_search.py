import pytest
from app.retrieval.vector_store import VectorStore
from app.retrieval.acl_filter import ACLFilter
from app.retrieval.hybrid import HybridSearchEngine
from app.models.schema import Document, Chunk
from app.ingestion.pipeline import IngestionPipeline
from app.models.dto import ExtractedDocument

def test_cosine_similarity():
    v1 = [1.0, 0.0, 0.0]
    v2 = [1.0, 0.0, 0.0]
    v3 = [0.0, 1.0, 0.0]
    assert VectorStore.cosine_similarity(v1, v2) == pytest.approx(1.0, rel=1e-3)
    assert VectorStore.cosine_similarity(v1, v3) == pytest.approx(0.0, abs=1e-3)

def test_acl_filtering():
    chunk_public = Chunk(id="1", document_id="d1", chunk_index=0, content="pub", token_count=1, acls=["public"])
    chunk_eng = Chunk(id="2", document_id="d1", chunk_index=1, content="eng", token_count=1, acls=["engineering"])
    chunk_exec = Chunk(id="3", document_id="d1", chunk_index=2, content="exec", token_count=1, acls=["executive"])

    all_chunks = [chunk_public, chunk_eng, chunk_exec]

    # Engineering user sees public + engineering
    eng_res = ACLFilter.filter_chunks(all_chunks, ["engineering"])
    assert len(eng_res) == 2
    assert {c.id for c in eng_res} == {"1", "2"}

    # Marketing user sees only public
    mkt_res = ACLFilter.filter_chunks(all_chunks, ["marketing"])
    assert len(mkt_res) == 1
    assert mkt_res[0].id == "1"

    # Admin sees everything
    admin_res = ACLFilter.filter_chunks(all_chunks, ["admin"])
    assert len(admin_res) == 3

@pytest.mark.asyncio
async def test_hybrid_search_end_to_end(test_session):
    # Ingest a document into the test session
    doc_data = ExtractedDocument(
        title="PostgreSQL Architecture Guide",
        content="PostgreSQL is an open source relational database. It supports the pgvector extension for dense vector embeddings.",
        mime_type="text/markdown",
        checksum="test_checksum_123",
        file_size_bytes=100,
        acls=["engineering"]
    )

    doc = await IngestionPipeline.ingest_document(test_session, doc_data, workspace_id="default")
    assert doc.status == "INDEXED"

    engine = HybridSearchEngine()
    results = await engine.search(
        session=test_session,
        query="pgvector extension in PostgreSQL",
        workspace_id="default",
        user_roles=["engineering"],
        top_k=5
    )

    assert len(results) > 0
    assert "PostgreSQL" in results[0].content
    assert results[0].score > 0
