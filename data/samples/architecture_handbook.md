# Engineering Architecture Handbook: Aegis RAG System

## 1. System Overview
The Aegis Knowledge Management Platform is built on an event-driven Retrieval-Augmented Generation (RAG) architecture. It enables distributed teams to query verified internal documentation with deterministic citation tracking.

## 2. Ingestion Pipeline
When documents are uploaded:
1. Files undergo SHA-256 cryptographic hashing to prevent duplicate indexing across the workspace.
2. The Extractor normalizes text across Markdown, PDF, and DOCX formats while preserving headings and line hierarchy.
3. The Recursive Chunker breaks long texts into semantic blocks of 500 to 1000 tokens with a 64-token sliding window overlap.
4. Each chunk inherits the Access Control List (ACL) tags of the parent document.
5. Embeddings are generated and persisted into the vector store.

## 3. Hybrid Search & Reciprocal Rank Fusion (RRF)
Search queries do not rely solely on dense vector similarity or keyword search. Instead, both modalities are computed in parallel:
- Dense Vector Cosine Similarity captures semantic intent.
- Lexical matching guarantees exact acronym and keyword discovery.
- The two result sets are fused using Reciprocal Rank Fusion (RRF) with a smoothing constant of k=60.
- Crucially, ACL permission filtering occurs before ranking to prevent unauthorized knowledge leaks.
