from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, ConfigDict

# Document DTOs
class DocumentBase(BaseModel):
    title: str
    uri: Optional[str] = None
    mime_type: str
    acls: List[str] = Field(default_factory=lambda: ["general"])
    metadata: Dict[str, Any] = Field(default_factory=dict)

class DocumentCreate(DocumentBase):
    workspace_id: str = "default"

class DocumentResponse(DocumentBase):
    id: str
    workspace_id: str
    checksum: str
    file_size_bytes: int
    status: str
    error_message: Optional[str] = None
    chunk_count: int = 0
    deduplicated: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Chunk DTOs
class ChunkResponse(BaseModel):
    id: str
    document_id: str
    chunk_index: int
    content: str
    token_count: int
    acls: List[str]
    metadata: Dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Extracted Document for Connectors & Ingestion
class ExtractedDocument(BaseModel):
    title: str
    content: str
    uri: Optional[str] = None
    mime_type: str
    checksum: str
    file_size_bytes: int
    acls: List[str] = Field(default_factory=lambda: ["general"])
    metadata: Dict[str, Any] = Field(default_factory=dict)

# Search DTOs
class SearchRequest(BaseModel):
    query: str
    workspace_id: str = "default"
    user_roles: List[str] = Field(default_factory=lambda: ["general", "engineering", "public"])
    top_k: int = 5
    dense_weight: float = 0.5
    document_ids: Optional[List[str]] = None

class Citation(BaseModel):
    index: int
    chunk_id: str
    document_id: str
    document_title: str
    snippet: str
    full_content: Optional[str] = None
    score: float
    uri: Optional[str] = None

class SearchResult(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    content: str
    score: float
    vector_score: Optional[float] = None
    keyword_score: Optional[float] = None
    chunk_index: int
    acls: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any]

class SearchResponse(BaseModel):
    query: str
    total_results: int
    results: List[SearchResult]

# Chat & RAG DTOs
class ChatMessage(BaseModel):
    role: str  # user, assistant
    content: str

class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    workspace_id: str = "default"
    user_roles: List[str] = Field(default_factory=lambda: ["general", "engineering", "public"])
    history: List[ChatMessage] = Field(default_factory=list)
    top_k: int = 5
    document_ids: Optional[List[str]] = None

class ChatResponse(BaseModel):
    conversation_id: str
    message_id: str
    answer: str
    citations: List[Citation]
    low_confidence: bool = False

# Feedback DTOs
class FeedbackCreate(BaseModel):
    message_id: str
    query: str
    rating: int = Field(..., description="1 for positive, -1 for negative")
    comment: Optional[str] = None

class FeedbackResponse(BaseModel):
    id: str
    message_id: str
    rating: int
    comment: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class FeedbackItem(BaseModel):
    id: str
    message_id: str
    query: str
    rating: int
    comment: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class UrlIngestRequest(BaseModel):
    url: str
    workspace_id: str = "default"
    acls: List[str] = Field(default_factory=lambda: ["general"])

class ChunkContextResponse(BaseModel):
    previous: Optional[ChunkResponse] = None
    current: ChunkResponse
    next: Optional[ChunkResponse] = None

# Workspace DTOs
class WorkspaceCreate(BaseModel):
    id: Optional[str] = None
    name: str
    description: Optional[str] = None

class WorkspaceResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    document_count: int = 0
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

# Conversation History DTOs
class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    citations: List[Citation] = Field(default_factory=list)
    rating: Optional[int] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class ConversationSummary(BaseModel):
    id: str
    workspace_id: str
    title: str
    message_count: int = 0
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class ConversationDetail(BaseModel):
    id: str
    workspace_id: str
    title: str
    messages: List[MessageResponse] = Field(default_factory=list)
    created_at: Optional[datetime] = None

# Health and Stats DTOs
class SystemStats(BaseModel):
    total_workspaces: int
    total_documents: int
    total_chunks: int
    total_conversations: int
    total_messages: int
    indexed_documents: int = 0
    failed_documents: int = 0
    feedback_positive: int = 0
    feedback_negative: int = 0
    vector_engine: str
    llm_provider: str
    embedding_provider: str
    uptime_seconds: float
