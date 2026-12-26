# AI Knowledge Management System (Enterprise RAG Platform)

An enterprise-grade, permission-aware Retrieval-Augmented Generation (RAG) platform built for indexing, synthesizing, and querying diverse organizational knowledge sources (PDFs, Markdown, Office documents, code repositories, wikis, and issue trackers) with verifiable inline citations and zero hallucinations.

---

## Key Features

- **End-to-End Ingestion Pipeline**: Ingest PDF, DOCX, Markdown, and plain text files with automatic metadata extraction, SHA-256 deduplication, and recursive token chunking.
- **Permission-Aware Hybrid Search**: Dual dense vector retrieval combined with sparse keyword search via Reciprocal Rank Fusion (RRF), strictly filtered by user Access Control Lists (ACLs) before ranking.
- **RAG Orchestration with Verifiable Citations**: Real-time Server-Sent Events (SSE) streaming with inline citation annotations (`[1]`, `[2]`) linked directly to exact source chunks.
- **Vendor-Neutral AI Layer**: Pluggable provider abstraction supporting OpenAI (`gpt-4o`, `text-embedding-3`), Anthropic (`claude-3-5-sonnet`), Ollama local LLMs, and an offline built-in engine for zero-configuration testing.
- **Multi-Tenant Workspaces**: Complete workspace isolation for team-level security and document segmentation.
- **Modern High-Aesthetic Web Client**: Responsive dark glassmorphic dashboard with live streaming chat, interactive source preview drawer, document catalog, and search score inspection.
- **Dual-Mode Persistence**: Seamlessly switches between PostgreSQL + `pgvector` + Redis for production, and SQLite + in-memory vector storage for zero-dependency local development.
- **DevSecOps Ready**: GitLab CI/CD with SAST, Secret Detection, Dependency Scanning, Ruff linting, Pytest, and automated container builds.

---

## Project Structure

```
.
├── backend/                 # Python 3.12+ FastAPI backend service
│   ├── app/
│   │   ├── api/v1/          # REST & SSE API endpoints (documents, search, chat, feedback)
│   │   ├── connectors/      # Source connector interfaces and file upload handlers
│   │   ├── core/            # Database engine, security, and queue management
│   │   ├── ingestion/       # Extractor, semantic chunker, deduplicator, pipeline
│   │   ├── llm/             # LLM & Embedding providers, RAG orchestrator
│   │   ├── models/          # SQLAlchemy schemas & Pydantic DTOs
│   │   └── retrieval/       # Vector stores, hybrid RRF search, and ACL filter
│   ├── tests/               # Unit and integration test suite
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/                # Vite + React modern web application
│   ├── src/
│   │   ├── components/      # ChatView, DocumentManager, SearchExplorer, StatusDashboard
│   │   ├── services/        # API client and SSE streaming listener
│   │   ├── index.css        # Curated dark-mode design system & animations
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── Dockerfile
│   └── package.json
├── infra/                   # Docker Compose & PostgreSQL + pgvector init scripts
├── docs/                    # Architecture, connectors guide, API reference
├── .gitlab-ci.yml           # Complete GitLab CI/CD pipeline
├── .env.example             # Environment configuration template
└── docker-compose.yml       # Production/staging orchestration
```

---

## Quickstart

### 1. Local Development (No Docker Required)

#### Backend Setup
```bash
# Navigate to backend
cd backend

# Create and activate virtual environment
python -m venv venv
# Windows:
.\venv\Scripts\Activate.ps1
# Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the API server (defaults to local SQLite + in-memory vector engine)
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
API Documentation will be live at: `http://localhost:8000/docs`

#### Frontend Setup
```bash
# Navigate to frontend in a new terminal
cd frontend

# Install dependencies
npm install

# Start Vite dev server
npm run dev
```
Web Application will be live at: `http://localhost:5173`

---

### 2. Docker Compose (Full Production Stack)

To run the complete stack including PostgreSQL with `pgvector`, Redis, FastAPI, and React:

```bash
# From the project root
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API & OpenAPI Docs: `http://localhost:8000/docs`
- PostgreSQL: `localhost:5432`
- Redis: `localhost:6379`

---

## Roadmap & Milestones

- [x] **Milestone 1**: Foundation & Core RAG Deliverables
  - Monorepo skeleton with backend, frontend, Docker Compose, and green CI.
  - File upload → extraction → chunk → embed → store pipeline working end to end.
  - Permission-aware `/search` endpoint returning ranked chunks with citations.
  - Minimal modern chat UI answering questions over uploaded documents.
- [ ] **Milestone 2**: Connectors Expansion (GitLab Wiki/MRs, Confluence, Google Drive).
- [ ] **Milestone 3**: Enterprise SSO (OIDC/SAML) & RBAC permission synchronization.
- [ ] **Milestone 4**: OpenTelemetry tracing, Prometheus metrics, and automated RAGAS eval suite.
- [ ] **Milestone 5**: Multi-modal ingestion (images/diagrams) and knowledge graph synthesis.

---

## License
Proprietary & Confidential - All Rights Reserved.
