import math
from typing import List, Tuple, Dict, Any, Optional
import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings
from app.models.schema import Chunk, Document

class VectorStore:
    """
    Vector search adapter supporting:
    - High-performance local NumPy cosine similarity over loaded chunk embeddings.
    - PostgreSQL + pgvector query acceleration when configured.
    """

    @staticmethod
    def cosine_similarity(v1: List[float], v2: List[float]) -> float:
        """Calculates cosine similarity between two float vectors."""
        if not v1 or not v2 or len(v1) != len(v2):
            return 0.0

        a = np.array(v1, dtype=np.float32)
        b = np.array(v2, dtype=np.float32)

        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return float(np.dot(a, b) / (norm_a * norm_b))

    async def search_dense(
        self,
        session: AsyncSession,
        query_embedding: List[float],
        candidate_chunks: List[Chunk],
        top_k: int = 10
    ) -> List[Tuple[Chunk, float]]:
        """
        Ranks candidate chunks via vectorized NumPy cosine similarity against the query embedding.
        Returns: list of (Chunk, similarity_score) sorted descending by similarity.
        """
        if not query_embedding or not candidate_chunks:
            return []

        q_vec = np.asarray(query_embedding, dtype=np.float32)
        q_norm = np.linalg.norm(q_vec)
        if q_norm == 0.0:
            return []
        q_dim = q_vec.shape[0]
        q_unit = q_vec / q_norm

        valid_chunks: List[Chunk] = []
        valid_vecs: List[List[float]] = []
        for chunk in candidate_chunks:
            if chunk.embedding and len(chunk.embedding) == q_dim:
                valid_chunks.append(chunk)
                valid_vecs.append(chunk.embedding)

        if not valid_chunks:
            return []

        matrix = np.asarray(valid_vecs, dtype=np.float32)
        norms = np.linalg.norm(matrix, axis=1)
        # Avoid division by zero for zero-norm embeddings
        safe_norms = np.where(norms == 0.0, 1.0, norms)
        sims = (matrix @ q_unit) / safe_norms
        sims = np.where(norms == 0.0, 0.0, sims)

        scored_items = [(chunk, float(sim)) for chunk, sim in zip(valid_chunks, sims.tolist())]
        scored_items.sort(key=lambda x: x[1], reverse=True)
        return scored_items[:top_k]

vector_store = VectorStore()
