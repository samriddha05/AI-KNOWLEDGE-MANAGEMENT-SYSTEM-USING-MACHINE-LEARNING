# Connector Development Guide

## Overview

All ingestion sources implement the `BaseConnector` abstract base class located at `backend/app/connectors/base.py`. This standardizes document discovery, extraction, change detection, and ACL propagation across all enterprise sources.

## BaseConnector Interface

```python
from abc import ABC, abstractmethod
from typing import List, Dict, Any, AsyncGenerator
from app.models.dto import ExtractedDocument

class BaseConnector(ABC):
    @abstractmethod
    async def validate_config(self) -> bool:
        """Validate connection parameters, credentials, and API access."""
        pass

    @abstractmethod
    async def fetch_documents(self) -> AsyncGenerator[ExtractedDocument, None]:
        """Stream raw documents from the target source."""
        pass
```

## Adding a New Connector (e.g. GitLab Wiki / Issues)

1. Inherit from `BaseConnector`.
2. Implement credential validation and paging logic.
3. Map source metadata to `ExtractedDocument` fields:
   - `title`: Page or issue title.
   - `content`: Markdown / text payload.
   - `uri`: Permanent web URL to the source.
   - `mime_type`: `text/markdown`.
   - `acls`: Target project visibility or group membership strings.
4. Register the connector in `backend/app/connectors/__init__.py`.
