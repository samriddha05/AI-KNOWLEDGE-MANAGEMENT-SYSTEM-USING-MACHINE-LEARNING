from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.dto import SearchRequest, SearchResponse
from app.retrieval.hybrid import hybrid_search

router = APIRouter(prefix="/search", tags=["search"])

@router.post("", response_model=SearchResponse)
async def perform_search(
    req: SearchRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Permission-aware hybrid search endpoint.
    Retrieves and ranks candidate chunks using dense semantic vectors and sparse lexical matching,
    fused with Reciprocal Rank Fusion (RRF). Filters by user_roles before ranking.
    """
    if not req.query.strip():
        return SearchResponse(query=req.query, total_results=0, results=[])

    results = await hybrid_search.search(
        session=db,
        query=req.query,
        workspace_id=req.workspace_id,
        user_roles=req.user_roles,
        top_k=req.top_k,
        dense_weight=req.dense_weight,
        document_ids=req.document_ids
    )

    return SearchResponse(
        query=req.query,
        total_results=len(results),
        results=results
    )
