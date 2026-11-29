"""
Legal RAG Search API (FastAPI)
==============================
Exposes:
  POST /api/v1/verdicts/search

Handles:
- Hybrid Retrieval (Dense Vector + Sparse BM25 via Reciprocal Rank Fusion)
- Implicit / Layperson Query Expansion
- Granular Metadata & Citation Filtering (year_bs, bench_type, section_type)
- Accurate citations down to specific प्रकरण numbers and relevant facts.

Run with:
    uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BASE_DIR))

from rag.vector_store import LegalVectorStore
from rag.hybrid_search import HybridLegalRetriever

app = FastAPI(
    title="Nepal Supreme Court Legal RAG System API",
    version="1.0.0",
    description="Hybrid semantic search over official Nepal Kanoon Patrika (NKP) judgments."
)

# Initialize vector store and hybrid retriever singleton
vector_store = LegalVectorStore()
retriever = HybridLegalRetriever(vector_store)


# -------------------------------------------------------------
# Request & Response Schemas
# -------------------------------------------------------------
class SearchFilters(BaseModel):
    year_bs: Optional[str] = Field(None, description="4-digit Bikram Sambat year, e.g. '2081' or '2082'")
    bench_type: Optional[str] = Field(None, description="इजलास, e.g. 'संयुक्त इजलास' or 'पूर्ण इजलास'")
    section_type: Optional[str] = Field(None, description="'HOLDING' (ठहर) or 'FACTS' (तथ्य)")


class SearchRequest(BaseModel):
    query: str = Field(..., description="Legal or layperson query, e.g. 'अन्तरिम आदेश जारी हुने आधार र शर्तहरू के के हुन्?'")
    top_k: int = Field(5, ge=1, le=50, description="Number of top results to return")
    filters: Optional[SearchFilters] = Field(None, description="Metadata filters")
    use_hybrid: bool = Field(True, description="Enable BM25 + Dense hybrid retrieval with RRF")


class HitCitationMetadata(BaseModel):
    decision_number: Optional[str] = None
    case_type: Optional[str] = None
    case_number: Optional[str] = None
    decision_date_bs: Optional[str] = None
    bench_type: Optional[str] = None
    judges: List[str] = []
    referenced_statutes: List[str] = []
    referenced_precedents: List[str] = []


class ScoreMetrics(BaseModel):
    similarity_score: float
    fusion_score: float


class SearchHit(BaseModel):
    rank: int
    chunk_id: str
    document_id: str
    source_url: str
    section_type: str
    prakaran_number: Optional[str] = None
    matched_content: str
    scores: ScoreMetrics
    citation_metadata: HitCitationMetadata


class QueryResolution(BaseModel):
    original_query: str
    enriched_query: str
    mapped_legal_concepts: List[str]


class SearchResponse(BaseModel):
    query: str
    resolved_query: QueryResolution
    total_results: int
    hits: List[SearchHit]


# -------------------------------------------------------------
# API Endpoints
# -------------------------------------------------------------
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "total_indexed_chunks": len(vector_store.chunks),
        "embedding_mode": "Gemini (text-embedding-004)" if vector_store.gemini_configured else "sentence-transformers (multilingual-MiniLM)"
    }


@app.post("/api/v1/verdicts/search", response_model=SearchResponse)
def search_verdicts(req: SearchRequest):
    """
    POST /api/v1/verdicts/search
    Executes hybrid semantic search over Supreme Court cases with layperson query resolution.
    """
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    filter_dict = req.filters.model_dump(exclude_none=True) if req.filters else None

    try:
        results = retriever.search(
            query=req.query,
            top_k=req.top_k,
            filters=filter_dict,
            use_hybrid=req.use_hybrid
        )
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search pipeline error: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
