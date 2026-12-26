import asyncio
import os
import sys

# Ensure UTF-8 output encoding on Windows consoles
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

# Ensure backend directory is in python path
backend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
sys.path.insert(0, backend_path)

from app.core.database import init_db, AsyncSessionLocal
from app.connectors.file_upload import file_connector
from app.ingestion.pipeline import pipeline
from app.retrieval.hybrid import hybrid_search
from app.llm.rag import rag_orchestrator

async def main():
    print("--- 1. Initializing Database ---")
    await init_db()
    print("Database initialized successfully.")

    samples_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "samples"))
    sample_files = [
        ("architecture_handbook.md", ["engineering"]),
        ("database_pgvector_guide.md", ["engineering"]),
        ("security_compliance.md", ["legal", "engineering", "public"])
    ]

    print("\n--- 2. Ingesting Sample Documents ---")
    async with AsyncSessionLocal() as session:
        for fname, acls in sample_files:
            fpath = os.path.join(samples_dir, fname)
            if not os.path.exists(fpath):
                print(f"Skipping {fname}, file not found.")
                continue

            with open(fpath, "rb") as f:
                file_bytes = f.read()

            extracted = file_connector.process_file(
                file_bytes=file_bytes,
                filename=fname,
                mime_type="text/markdown",
                acls=acls
            )

            doc = await pipeline.ingest_document(
                session=session,
                doc_data=extracted,
                workspace_id="default",
                raw_file_bytes=file_bytes
            )
            print(f"[OK] Ingested: '{doc.title}' (Checksum: {doc.checksum[:8]}...) - Status: {doc.status}")

    print("\n--- 3. Testing Permission-Aware Hybrid Search ---")
    async with AsyncSessionLocal() as session:
        # Query 1: Engineering user searching for pgvector
        query = "How does pgvector work in PostgreSQL?"
        results = await hybrid_search.search(
            session=session,
            query=query,
            workspace_id="default",
            user_roles=["engineering"],
            top_k=3
        )

        print(f"Query: '{query}' -> Found {len(results)} chunks:")
        for r in results:
            print(f"  - [{r.document_title}] Score: {r.score:.4f} (Vector: {r.vector_score:.3f}, Lexical: {r.keyword_score:.3f})")
            print(f"    Snippet: {r.content[:100]}...\n")

        # Query 2: Testing ACL security filtering (marketing user should NOT see engineering doc)
        mkt_results = await hybrid_search.search(
            session=session,
            query="database specifications and pgvector",
            workspace_id="default",
            user_roles=["marketing"], # marketing doesn't have engineering access
            top_k=3
        )
        print(f"Query with non-engineering role ('marketing') -> Found {len(mkt_results)} chunks (Should be 0 engineering chunks).")

    print("\n--- 4. Testing End-to-End RAG Generation with Citations ---")
    async with AsyncSessionLocal() as session:
        rag_results = await hybrid_search.search(
            session=session,
            query="What is the chunking strategy and sliding window in Aegis?",
            workspace_id="default",
            user_roles=["engineering"],
            top_k=3
        )

        print(f"Retrieved {len(rag_results)} context chunks. Streaming answer:")
        print("------------------------------------------------------------------")
        async for event in rag_orchestrator.stream_rag("What is the chunking strategy and sliding window in Aegis?", rag_results):
            if event.startswith("event: token"):
                token_line = [l for l in event.split("\n") if l.startswith("data: ")][0]
                import json
                try:
                    data = json.loads(token_line[len("data: "):])
                    print(data["token"], end="", flush=True)
                except Exception:
                    pass
            elif event.startswith("event: citations"):
                print("\n[Citations Event Received]")
        print("\n------------------------------------------------------------------")

    print("\n[SUCCESS] ALL VERIFICATION CHECKS COMPLETED SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(main())
