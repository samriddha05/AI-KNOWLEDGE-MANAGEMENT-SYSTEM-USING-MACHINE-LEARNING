import os
from typing import AsyncGenerator, Dict, Any, List
from app.connectors.base import BaseConnector
from app.models.dto import ExtractedDocument
from app.ingestion.extractor import extractor
from app.ingestion.deduplicator import deduplicator

class FileUploadConnector(BaseConnector):
    """Handles raw file bytes uploaded directly via REST API multipart forms."""

    async def validate_config(self) -> bool:
        return True

    async def fetch_documents(self) -> AsyncGenerator[ExtractedDocument, None]:
        # Generator placeholder for scheduled sync; file uploads are pushed via ingest_file
        if False:
            yield

    @staticmethod
    def process_file(
        file_bytes: bytes,
        filename: str,
        mime_type: str = "text/plain",
        acls: List[str] = None
    ) -> ExtractedDocument:
        if acls is None:
            acls = ["general"]

        checksum = deduplicator.compute_sha256(file_bytes)
        text, metadata = extractor.extract(file_bytes, filename, mime_type)

        return ExtractedDocument(
            title=filename,
            content=text,
            uri=f"file://{filename}",
            mime_type=mime_type,
            checksum=checksum,
            file_size_bytes=len(file_bytes),
            acls=acls,
            metadata=metadata
        )

file_connector = FileUploadConnector()
