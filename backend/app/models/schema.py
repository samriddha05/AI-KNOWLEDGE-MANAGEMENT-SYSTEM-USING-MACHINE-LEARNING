import uuid
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    Float,
    DateTime,
    ForeignKey,
    JSON,
    Enum as SQLEnum,
    func
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class Workspace(Base):
    __tablename__ = "workspaces"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(128), nullable=False)
    description = Column(String(256), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    documents = relationship("Document", back_populates="workspace", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="workspace", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(64), ForeignKey("workspaces.id"), nullable=False, default="default")
    title = Column(String(256), nullable=False)
    uri = Column(String(512), nullable=True)
    mime_type = Column(String(64), nullable=False)
    checksum = Column(String(64), nullable=False, index=True)
    file_size_bytes = Column(Integer, default=0)
    status = Column(String(32), default="QUEUED")  # QUEUED, PROCESSING, INDEXED, FAILED
    error_message = Column(Text, nullable=True)
    metadata_json = Column(JSON, default=dict)
    acls = Column(JSON, default=list)  # e.g. ["engineering", "public"]
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    workspace = relationship("Workspace", back_populates="documents")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")


class Chunk(Base):
    __tablename__ = "chunks"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id = Column(String(64), ForeignKey("documents.id"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    token_count = Column(Integer, nullable=False)
    embedding = Column(JSON, nullable=True)  # List[float] serialized
    acls = Column(JSON, default=list)
    metadata_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    document = relationship("Document", back_populates="chunks")


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(64), ForeignKey("workspaces.id"), nullable=False, default="default")
    title = Column(String(256), default="New Conversation")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    workspace = relationship("Workspace", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String(64), ForeignKey("conversations.id"), nullable=False, index=True)
    role = Column(String(32), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    citations = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    conversation = relationship("Conversation", back_populates="messages")
    feedback = relationship("Feedback", back_populates="message", cascade="all, delete-orphan", uselist=False)


class Feedback(Base):
    __tablename__ = "feedback"

    id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    message_id = Column(String(64), ForeignKey("messages.id"), nullable=False, index=True)
    query = Column(Text, nullable=False)
    rating = Column(Integer, nullable=False)  # 1 for positive, -1 for negative
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    message = relationship("Message", back_populates="feedback")
