import os
import uuid
import logging
from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.schema import Document, Chunk
from app.models.dto import ExtractedDocument
from app.ingestion.chunker import chunker
from app.ingestion.deduplicator import deduplicator
from app.llm import get_embedding_provider

logger = logging.getLogger(__name__)

class IngestionPipeline:
    """End-to-end ingestion pipeline: Deduplication -> Chunking -> Embedding -> Storage."""

    @staticmethod
    async def ingest_document(
        session: AsyncSession,
        doc_data: ExtractedDocument,
        workspace_id: str = "default",
        raw_file_bytes: Optional[bytes] = None
    ) -> Document:
        # 1. Deduplication check by SHA-256 within the workspace
        stmt = select(Document).where(
            Document.workspace_id == workspace_id,
            Document.checksum == doc_data.checksum
        )
        existing = (await session.execute(stmt)).scalars().first()
        if existing and existing.status == "INDEXED":
            logger.info(f"Duplicate document detected (checksum: {doc_data.checksum}). Skipping re-indexing.")
            return existing

        # 2. Persist raw file if provided
        saved_uri = doc_data.uri
        if raw_file_bytes:
            safe_filename = f"{uuid.uuid4()}_{doc_data.title}"
            filepath = os.path.join(settings.DATA_UPLOAD_DIR, safe_filename)
            with open(filepath, "wb") as f:
                f.write(raw_file_bytes)
            saved_uri = filepath

        # 3. Create or update Document record
        doc_id = str(uuid.uuid4())
        document = Document(
            id=doc_id,
            workspace_id=workspace_id,
            title=doc_data.title,
            uri=saved_uri,
            mime_type=doc_data.mime_type,
            checksum=doc_data.checksum,
            file_size_bytes=doc_data.file_size_bytes,
            status="PROCESSING",
            metadata_json=doc_data.metadata,
            acls=doc_data.acls
        )
        session.add(document)
        await session.commit()

        try:
            # 4. Semantic Chunking
            chunks_data = chunker.split_text(doc_data.content)
            if not chunks_data:
                # Document has no readable text (e.g. empty file)
                document.status = "INDEXED"
                await session.commit()
                return document

            # 5. Embedding Generation in batches
            texts = [c["content"] for c in chunks_data]
            embedding_provider = get_embedding_provider()
            embeddings = await embedding_provider.get_embeddings(texts)

            # 6. Bulk Create Chunks
            for chunk_dict, emb in zip(chunks_data, embeddings):
                chunk = Chunk(
                    id=str(uuid.uuid4()),
                    document_id=doc_id,
                    chunk_index=chunk_dict["chunk_index"],
                    content=chunk_dict["content"],
                    token_count=chunk_dict["token_count"],
                    embedding=emb,
                    acls=doc_data.acls,
                    metadata_json={
                        "title": doc_data.title,
                        "uri": saved_uri,
                        "chunk_index": chunk_dict["chunk_index"]
                    }
                )
                session.add(chunk)

            # 7. Update Document status to INDEXED
            document.status = "INDEXED"
            await session.commit()
            await session.refresh(document)
            logger.info(f"Successfully indexed document '{document.title}' ({len(chunks_data)} chunks).")
            return document

        except Exception as e:
            logger.error(f"Ingestion failed for document '{doc_data.title}': {e}", exc_info=e)
            document.status = "FAILED"
            document.error_message = str(e)
            await session.commit()
            raise e

pipeline = IngestionPipeline()
