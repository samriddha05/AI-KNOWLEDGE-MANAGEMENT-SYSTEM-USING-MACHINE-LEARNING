from abc import ABC, abstractmethod
from typing import AsyncGenerator
from app.models.dto import ExtractedDocument

class BaseConnector(ABC):
    """Abstract Base Class for all ingestion source connectors."""

    @abstractmethod
    async def validate_config(self) -> bool:
        """Validate connection credentials and target endpoint health."""
        pass

    @abstractmethod
    async def fetch_documents(self) -> AsyncGenerator[ExtractedDocument, None]:
        """Stream documents from the external source."""
        pass
