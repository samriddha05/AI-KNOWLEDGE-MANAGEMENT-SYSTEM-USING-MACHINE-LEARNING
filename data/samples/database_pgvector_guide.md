# Database & Vector Storage Specifications

## 1. Storage Architecture
The production platform utilizes PostgreSQL 16 with the official `pgvector` extension. This provides unified transactional ACID guarantees and high-dimensional vector similarity indexing.

## 2. Vector Indexing Types
Two main indexing strategies are supported for high-dimensional vectors:
1. **HNSW (Hierarchical Navigable Small World)**: Offers sub-millisecond retrieval latency with 98%+ recall at the expense of higher memory usage during index construction.
2. **IVFFlat (Inverted File Flat)**: Clustered inverted lists providing balanced memory footprint suitable for millions of document vectors.

## 3. Local Development Mode
For zero-dependency local development and CI testing environments without Docker or active database servers, the system includes an in-memory NumPy vector index and SQLite database backend. This enables rapid local test cycles with zero external services required.
