import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Project Information
    PROJECT_NAME: str = "AI Knowledge Management System"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # API Configuration
    API_V1_PREFIX: str = "/api/v1"
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000"
    ]

    # Database & Storage
    # Default is SQLite for instant local dev without Docker; can be overridden by env
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/kms.db"
    DATA_UPLOAD_DIR: str = "./data/uploads"

    # Vector Storage Engine ('local_numpy' or 'pgvector')
    VECTOR_STORE_ENGINE: str = "local_numpy"
    VECTOR_DIMENSION: int = 384

    # Queue & Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    USE_IN_PROCESS_QUEUE: bool = True

    # AI Model Providers ('mock', 'openai', 'anthropic', 'ollama')
    LLM_PROVIDER: str = "mock"
    EMBEDDING_PROVIDER: str = "mock"

    # External API Keys (Optional)
    OPENAI_API_KEY: str = Field(default="")
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    ANTHROPIC_API_KEY: str = Field(default="")
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # Chunking & Ingestion Defaults
    DEFAULT_CHUNK_SIZE: int = 512
    DEFAULT_CHUNK_OVERLAP: int = 64
    MAX_FILE_SIZE_MB: int = 25

    # RAG Retrieval Settings
    SIMILARITY_THRESHOLD: float = 0.35
    TOP_K_RETRIEVAL: int = 5
    RRF_K: int = 60
    MAX_CONTEXT_TOKENS: int = 3500

    # Default Tenancy
    DEFAULT_WORKSPACE: str = "default"
    DEFAULT_USER_ROLES: List[str] = ["engineering", "general", "public"]

settings = Settings()
