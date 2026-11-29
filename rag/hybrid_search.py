"""
Hybrid Retrieval Engine (BM25 + Dense Vector Search via RRF)
=============================================================
Combines:
1. Sparse BM25 Keyword Search (exact statutory sections, names, and registry numbers).
2. Dense Semantic Vector Search (conceptual and semantic matching).
3. Reciprocal Rank Fusion (RRF) for fair rank-based aggregation:
   RRF_Score(d) = sum( w / (60 + rank(d)) )
"""

from typing import List, Dict, Any, Optional, Tuple
from rank_bm25 import BM25Okapi

from rag.chunk_models import LegalChunk
from rag.vector_store import LegalVectorStore
from rag.query_expander import ImplicitQueryResolver


class HybridLegalRetriever:
    """
    Hybrid Search Engine executing dense + sparse retrieval with Reciprocal Rank Fusion.
    """

    def __init__(self, vector_store: LegalVectorStore):
        self.vector_store = vector_store
        self.query_resolver = ImplicitQueryResolver()
        self.bm25: Optional[BM25Okapi] = None
        self.corpus_chunks: List[LegalChunk] = []
        self._init_bm25()

    def _init_bm25(self):
        """Initializes BM25 index over the chunks in the vector store."""
        if not self.vector_store.chunks:
            return
        self.corpus_chunks = self.vector_store.chunks
        tokenized_corpus = [self._tokenize(c.content) for c in self.corpus_chunks]
        self.bm25 = BM25Okapi(tokenized_corpus)
        print(f"[hybrid-retriever] Initialized BM25 over {len(self.corpus_chunks)} chunks.")

    def _tokenize(self, text: str) -> List[str]:
        """Simple whitespace & punctuation tokenizer for Nepali legal texts."""
        clean = text.lower()
        tokens = [t for t in clean.split() if len(t) > 1]
        return tokens

    def bm25_search(self, query: str, top_k: int = 15, filters: Optional[Dict[str, Any]] = None) -> List[Tuple[LegalChunk, float]]:
        """Executes BM25 sparse keyword search."""
        if not self.bm25 or not self.corpus_chunks:
            return []

        q_tokens = self._tokenize(query)
        scores = self.bm25.get_scores(q_tokens)
        ranked_indices = (-scores).argsort()

        results = []
        for idx in ranked_indices:
            chunk = self.corpus_chunks[idx]
            score = float(scores[idx])
            if score <= 0.0:
                continue

            if filters:
                if "year_bs" in filters and chunk.year_bs and str(filters["year_bs"]) != str(chunk.year_bs):
                    continue
                if "bench_type" in filters and chunk.bench_type and filters["bench_type"] not in chunk.bench_type:
                    continue
                if "section_type" in filters and filters["section_type"].upper() != chunk.section_type.upper():
                    continue

            results.append((chunk, score))
            if len(results) >= top_k:
                break

        return results

    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        use_hybrid: bool = True,
        dense_weight: float = 0.6,
        bm25_weight: float = 0.4,
        rrf_k: int = 60
    ) -> Dict[str, Any]:
        """
        Executes hybrid retrieval:
        1. Resolves implicit layperson queries to legal concepts.
        2. Retrieves top candidates from Dense Vector Search.
        3. Retrieves top candidates from BM25 Keyword Search.
        4. Fuses rankings via Reciprocal Rank Fusion (RRF).
        """
        # Step 1: Expand layperson queries
        resolved = self.query_resolver.resolve_query(query)
        search_query = resolved["enriched_query"]

        # Step 2: Dense retrieval
        dense_results = self.vector_store.dense_search(search_query, top_k=top_k * 3, filters=filters)

        if not use_hybrid or not self.bm25:
            # Dense only fallback
            formatted_hits = []
            for rank, (chunk, score) in enumerate(dense_results[:top_k], 1):
                formatted_hits.append(self._format_hit(chunk, score, score, rank))
            return {
                "query": query,
                "resolved_query": resolved,
                "total_results": len(formatted_hits),
                "hits": formatted_hits
            }

        # Step 3: BM25 retrieval
        bm25_results = self.bm25_search(search_query, top_k=top_k * 3, filters=filters)

        # Step 4: Reciprocal Rank Fusion (RRF)
        rrf_scores: Dict[str, float] = {}
        chunk_map: Dict[str, LegalChunk] = {}
        dense_score_map: Dict[str, float] = {}
        bm25_score_map: Dict[str, float] = {}

        for rank, (chunk, score) in enumerate(dense_results, 1):
            cid = chunk.chunk_id
            chunk_map[cid] = chunk
            dense_score_map[cid] = score
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (dense_weight / (rrf_k + rank))

        for rank, (chunk, score) in enumerate(bm25_results, 1):
            cid = chunk.chunk_id
            chunk_map[cid] = chunk
            bm25_score_map[cid] = score
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (bm25_weight / (rrf_k + rank))

        # Sort by final RRF score
        sorted_cids = sorted(rrf_scores.keys(), key=lambda c: rrf_scores[c], reverse=True)[:top_k]

        formatted_hits = []
        for rank, cid in enumerate(sorted_cids, 1):
            chunk = chunk_map[cid]
            d_score = dense_score_map.get(cid, 0.0)
            final_rrf = rrf_scores[cid]
            formatted_hits.append(self._format_hit(chunk, d_score, final_rrf, rank))

        return {
            "query": query,
            "resolved_query": resolved,
            "total_results": len(formatted_hits),
            "hits": formatted_hits
        }

    def _format_hit(self, chunk: LegalChunk, similarity_score: float, rank_score: float, rank: int) -> Dict[str, Any]:
        """Formats output response with granular citations and metadata."""
        return {
            "rank": rank,
            "chunk_id": chunk.chunk_id,
            "document_id": chunk.document_id,
            "source_url": chunk.source_url,
            "section_type": chunk.section_type,
            "prakaran_number": chunk.prakaran_number,
            "matched_content": chunk.content,
            "scores": {
                "similarity_score": round(similarity_score, 4),
                "fusion_score": round(rank_score, 4)
            },
            "citation_metadata": {
                "decision_number": chunk.decision_number,
                "case_type": chunk.case_type,
                "case_number": chunk.case_number,
                "decision_date_bs": chunk.decision_date_bs,
                "bench_type": chunk.bench_type,
                "judges": chunk.judges,
                "referenced_statutes": chunk.referenced_statutes,
                "referenced_precedents": chunk.referenced_precedents
            }
        }
