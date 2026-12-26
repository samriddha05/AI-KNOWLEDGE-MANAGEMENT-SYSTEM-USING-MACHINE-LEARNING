from abc import ABC, abstractmethod
from typing import List, AsyncGenerator, Dict, Any

class BaseEmbeddingProvider(ABC):
    """Abstract interface for text embedding generation."""

    @abstractmethod
    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generates embedding vectors for a list of strings."""
        pass

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Returns the dimensionality of vectors produced."""
        pass


class BaseLLMProvider(ABC):
    """Abstract interface for LLM synthesis and streaming."""

    @abstractmethod
    async def generate_response(
        self,
        prompt: str,
        system_prompt: str = ""
    ) -> str:
        """Generates a complete textual response."""
        pass

    @abstractmethod
    async def stream_response(
        self,
        prompt: str,
        system_prompt: str = ""
    ) -> AsyncGenerator[str, None]:
        """Streams response tokens asynchronously."""
        pass
