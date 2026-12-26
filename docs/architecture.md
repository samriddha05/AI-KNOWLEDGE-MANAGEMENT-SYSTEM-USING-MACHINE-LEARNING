# AI Knowledge Management System - Architecture Guide

## Overview

The AI Knowledge Management System is an enterprise-grade Retrieval-Augmented Generation (RAG) platform designed to ingest, normalize, index, and query heterogeneous enterprise knowledge sources with strict permission awareness (ACLs) and verifiable inline citations.

```
                           +------------------------+
                           |  React + Vite Frontend |
                           +-----------+------------+
                                       | HTTP / SSE
                                       v
                           +------------------------+
                           |   FastAPI Application  |
                           +-----------+------------+
                                       |
        +------------------------------+------------------------------+
        |                              |                              |
        v                              v                              v
+---------------+              +---------------+              +---------------+
| Ingestion     |              | Hybrid Search |              | RAG Engine    |
| Pipeline      |              | & ACL Filter  |              | & Streaming   |
+-------+-------+              +-------+-------+              +-------+-------+
        |                              |                              |
        v                              v                              v
+---------------+              +---------------+              +---------------+
| Extractor &   |              | pgvector /    |              | LLM Provider  |
| Chunker       |              | SQLite Vector |              | (OpenAI/Mock) |
+---------------+              +---------------+              +---------------+
```

## Core Subsystems

### 1. Ingestion Pipeline
- **Extraction**: Normalized text extraction across PDF, DOCX, Markdown, and plain text.
- **Deduplication**: SHA-256 content hashing at document upload time prevents redundant processing and storage costs.
- **Chunking**: Recursive boundary chunker with target token constraints (512 tokens with 64 overlap).
- **Metadata & ACLs**: Chunk records inherit parent document access control lists (e.g., `["engineering", "confidential"]`).

### 2. Storage & Vector Indexing
- **PostgreSQL with pgvector**: Production storage supporting HNSW or IVFFlat vector indexing and full relational integrity.
- **Local Fallback Adapter**: Self-contained NumPy cosine similarity and SQLite metadata store for rapid zero-dependency local execution.

### 3. Permission-Aware Hybrid Search
- **Pre-Ranking Filtering**: Candidate chunks are filtered strictly by requesting user ACLs *before* similarity ranking to prevent any cross-tenant or unauthorized data leaks.
- **Reciprocal Rank Fusion (RRF)**: Merges dense vector similarity scores with lexical/keyword matches:
  $$RRF(d) = \sum_{m} \frac{1}{60 + \text{rank}_m(d)}$$

### 4. RAG Orchestration & Guardrails
- **Token Budget Packing**: Chunks are assembled within a strict token window (up to 3,500 tokens).
- **Inline Citations**: Every claim is annotated with `[1]`, `[2]` linking directly to source document chunks.
- **Low-Confidence Guardrail**: If top-ranked chunk similarity falls below threshold ($0.35$), the system returns an honest "insufficient documentation" response rather than hallucinating.
