# API Reference

The AI Knowledge Management System provides a clean RESTful and SSE API rooted at `/api/v1`.

## Endpoints Summary

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/documents/upload` | Upload and ingest a document file (PDF, DOCX, MD, TXT) |
| `GET` | `/api/v1/documents` | List indexed documents with metadata, size, and chunk counts |
| `GET` | `/api/v1/documents/{doc_id}` | Get details of a single document |
| `GET` | `/api/v1/documents/{doc_id}/chunks` | Inspect raw extracted chunks and vector stats |
| `DELETE` | `/api/v1/documents/{doc_id}` | Delete a document and purge its associated chunks and embeddings |
| `POST` | `/api/v1/search` | Permission-aware hybrid search (vector + keyword RRF) |
| `POST` | `/api/v1/chat` | Server-Sent Events (SSE) streaming RAG Q&A with inline citations |
| `POST` | `/api/v1/feedback` | Record user feedback (thumbs up/down) for evaluation |
| `GET` | `/api/v1/health` | Service health and component connectivity status |
| `GET` | `/api/v1/stats` | Aggregated system metrics (documents, chunks, tokens, queries) |
