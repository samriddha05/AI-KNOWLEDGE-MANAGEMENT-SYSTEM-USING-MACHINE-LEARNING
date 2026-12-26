import re
import math
from typing import List, Dict, Any, Tuple
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.schema import Chunk, Document
from app.models.dto import SearchResult
from app.retrieval.vector_store import vector_store
from app.retrieval.acl_filter import acl_filter
from app.llm import get_embedding_provider

_TOKEN_RE = re.compile(r'\b[a-zA-Z0-9_-]{2,}\b')


class HybridSearchEngine:
    """
    Hybrid Retrieval Engine combining:
    - Pre-ranking permission-aware ACL filtering
    - Dense vector similarity
    - Sparse keyword scoring (BM25 token-match approximation)
    - Weighted Reciprocal Rank Fusion (RRF)
    """

    @staticmethod
    def tokenize(text: str) -> List[str]:
        return _TOKEN_RE.findall(text.lower())

    def score_lexical(self, query_tokens: List[str], chunk_text: str) -> float:
        """Computes BM25-inspired TF + length-normalized lexical score in [0, 1]."""
        if not query_tokens or not chunk_text:
            return 0.0
        doc_tokens = self.tokenize(chunk_text)
        if not doc_tokens:
            return 0.0

        tf: Dict[str, int] = {}
        for tok in doc_tokens:
            tf[tok] = tf.get(tok, 0) + 1

        unique_query = list(dict.fromkeys(query_tokens))
        k1 = 1.2
        b = 0.5
        avg_len = 160.0
        len_norm = 1.0 - b + b * (len(doc_tokens) / avg_len)

        score_sum = 0.0
        max_per_term = (k1 + 1.0) / (1.0 + k1 * (1.0 - b + b * (1.0 / avg_len)))
        for qt in unique_query:
            freq = tf.get(qt, 0)
            if freq > 0:
                term_score = (freq * (k1 + 1.0)) / (freq + k1 * len_norm)
                score_sum += min(1.0, term_score / max_per_term)

        return min(1.0, score_sum / len(unique_query))

    async def search(
        self,
        session: AsyncSession,
        query: str,
        workspace_id: str = "default",
        user_roles: List[str] = None,
        top_k: int = 5,
        rrf_k: int = 60,
        dense_weight: float = 0.5,
        document_ids: List[str] = None
    ) -> List[SearchResult]:
        if user_roles is None:
            user_roles = ["general", "public"]

        w_dense = max(0.0, min(1.0, float(dense_weight)))
        w_lex = 1.0 - w_dense

        # 1. Fetch chunks belonging to indexed documents in the workspace
        stmt = (
            select(Chunk)
            .join(Document, Chunk.document_id == Document.id)
            .where(
                Document.workspace_id == workspace_id,
                Document.status == "INDEXED"
            )
            .options(selectinload(Chunk.document))
        )
        if document_ids:
            stmt = stmt.where(Document.id.in_(document_ids))
        result = await session.execute(stmt)
        all_chunks = list(result.scalars().all())

        if not all_chunks:
            return []

        # 2. Permission-aware pre-filtering by ACL
        allowed_chunks = acl_filter.filter_chunks(all_chunks, user_roles)
        if not allowed_chunks:
            return []

        # 3. Dense Vector Ranking
        embedding_provider = get_embedding_provider()
        query_embeddings = await embedding_provider.get_embeddings([query])
        query_vector = query_embeddings[0]

        dense_ranked = await vector_store.search_dense(
            session=session,
            query_embedding=query_vector,
            candidate_chunks=allowed_chunks,
            top_k=len(allowed_chunks)
        )

        dense_rank_map: Dict[str, Tuple[int, float]] = {}
        for rank, (chunk, sim_score) in enumerate(dense_ranked, start=1):
            dense_rank_map[chunk.id] = (rank, sim_score)

        # 4. Sparse Lexical Ranking
        query_tokens = self.tokenize(query)
        lexical_scores: List[Tuple[Chunk, float]] = []
        for chunk in allowed_chunks:
            lex_score = self.score_lexical(query_tokens, chunk.content)
            lexical_scores.append((chunk, lex_score))

        lexical_scores.sort(key=lambda x: x[1], reverse=True)
        lexical_rank_map: Dict[str, Tuple[int, float]] = {}
        for rank, (chunk, lex_score) in enumerate(lexical_scores, start=1):
            lexical_rank_map[chunk.id] = (rank, lex_score)

        # 5. Weighted Reciprocal Rank Fusion (RRF)
        fused_scores: List[Tuple[Chunk, float, float, float]] = []
        fallback_rank = len(allowed_chunks) + 1
        for chunk in allowed_chunks:
            cid = chunk.id
            dense_rank, dense_score = dense_rank_map.get(cid, (fallback_rank, 0.0))
            lex_rank, lex_score = lexical_rank_map.get(cid, (fallback_rank, 0.0))

            rrf_score = (w_dense / (rrf_k + dense_rank)) + (w_lex / (rrf_k + lex_rank))
            fused_scores.append((chunk, rrf_score, dense_score, lex_score))

        fused_scores.sort(key=lambda x: x[1], reverse=True)

        # Max possible weighted RRF score when rank is 1
        max_possible_rrf = (w_dense / (rrf_k + 1.0)) + (w_lex / (rrf_k + 1.0)) or 1.0

        # 6. Format top_k SearchResults
        search_results: List[SearchResult] = []
        for chunk, rrf_score, dense_score, lex_score in fused_scores[:top_k]:
            doc_title = chunk.document.title if chunk.document else "Untitled Document"
            doc_meta = chunk.document.metadata_json if chunk.document else {}
            norm_score = min(1.0, rrf_score / max_possible_rrf)

            search_results.append(
                SearchResult(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    document_title=doc_title,
                    content=chunk.content,
                    score=round(norm_score, 4),
                    vector_score=round(dense_score, 4),
                    keyword_score=round(lex_score, 4),
                    chunk_index=chunk.chunk_index,
                    acls=chunk.acls or [],
                    metadata=doc_meta or {}
                )
            )

        return search_results

hybrid_search = HybridSearchEngine()
