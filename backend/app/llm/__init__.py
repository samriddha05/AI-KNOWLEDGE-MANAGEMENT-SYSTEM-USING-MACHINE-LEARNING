from app.config import settings
from app.llm.base import BaseEmbeddingProvider, BaseLLMProvider
from app.llm.local_mock import DeterministicMockEmbeddingProvider, DeterministicMockLLMProvider
from app.llm.openai import OpenAIEmbeddingProvider, OpenAILLMProvider

def get_embedding_provider() -> BaseEmbeddingProvider:
    if settings.EMBEDDING_PROVIDER == "openai" and settings.OPENAI_API_KEY:
        return OpenAIEmbeddingProvider()
    return DeterministicMockEmbeddingProvider(dim=settings.VECTOR_DIMENSION)

def get_llm_provider() -> BaseLLMProvider:
    if settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY:
        return OpenAILLMProvider()
    return DeterministicMockLLMProvider()
