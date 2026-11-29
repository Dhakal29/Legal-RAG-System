"""
Vector Store and Embedding Engine
===================================
Embeds legal chunks into dense vectors using either:
1. Google Gemini Embeddings (models/text-embedding-004) if API key is present.
2. Lightweight local Multilingual MiniLM / sentence-transformers fallback.

Persists embeddings and metadata into local disk-backed index (data/vector_store/).
"""

import os
import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import numpy as np

import google.generativeai as genai
from sentence_transformers import SentenceTransformer

from rag.chunk_models import LegalChunk

VECTOR_DIR = Path(__file__).parent.parent / "data" / "vector_store"


class LegalVectorStore:
    """
    Manages vector embeddings and metadata index for Nepali legal chunks.
    """

    def __init__(self, storage_dir: Path = VECTOR_DIR):
        self.storage_dir = storage_dir
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.chunks_path = self.storage_dir / "legal_chunks.json"
        self.vectors_path = self.storage_dir / "embeddings.npy"

        self.api_key = os.environ.get("GEMINI_API_KEY")
        self.gemini_configured = False
        if self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.gemini_configured = True
            except Exception as e:
                print(f"[vector-store] Gemini configure failed: {e}")

        # Local fallback model (paraphrase-multilingual-MiniLM-L12-v2 or similar)
        self._local_model = None
        self.chunks: List[LegalChunk] = []
        self.embeddings: Optional[np.ndarray] = None
        self.load_index()

    def get_embedding(self, text: str) -> List[float]:
        """Generates embedding for a single query or text snippet."""
        clean_text = text[:2000].replace("\n", " ").strip()
        if self.gemini_configured:
            try:
                result = genai.embed_content(
                    model="models/text-embedding-004",
                    content=clean_text,
                    task_type="retrieval_query"
                )
                return result["embedding"]
            except Exception as e:
                # Quota or rate limit fallback
                pass

        # Local sentence-transformers fallback
        if self._local_model is None:
            self._local_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
        vec = self._local_model.encode(clean_text)
        return vec.tolist()

    def embed_and_index_chunks(self, chunks: List[LegalChunk]):
        """Embeds all chunks and saves index to disk."""
        print(f"[vector-store] Indexing {len(chunks)} legal chunks...")
        vectors = []
        for idx, chunk in enumerate(chunks, 1):
            embed = self.get_embedding(chunk.content)
            chunk.embedding = embed
            vectors.append(embed)
            if idx % 10 == 0:
                print(f"  -> Embedded {idx}/{len(chunks)} chunks...")

        self.chunks = chunks
        self.embeddings = np.array(vectors, dtype=np.float32)

        # Normalize for cosine similarity
        norms = np.linalg.norm(self.embeddings, axis=1, keepdims=True)
        norms[norms == 0] = 1e-10
        self.embeddings = self.embeddings / norms

        self.save_index()
        print(f"[vector-store] Index saved successfully with {len(self.chunks)} chunks.")

    def save_index(self):
        with open(self.chunks_path, "w", encoding="utf-8") as f:
            json.dump([c.model_dump(exclude={"embedding"}) for c in self.chunks], f, ensure_ascii=False, indent=2)
        if self.embeddings is not None:
            np.save(self.vectors_path, self.embeddings)

    def load_index(self):
        if self.chunks_path.exists() and self.vectors_path.exists():
            with open(self.chunks_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.chunks = [LegalChunk(**item) for item in data]
            self.embeddings = np.load(self.vectors_path)
            print(f"[vector-store] Loaded existing index with {len(self.chunks)} chunks.")

    def dense_search(self, query: str, top_k: int = 10, filters: Optional[Dict[str, Any]] = None) -> List[Tuple[LegalChunk, float]]:
        """Performs dense vector similarity search with optional metadata filtering."""
        if not self.chunks or self.embeddings is None:
            return []

        query_vec = np.array(self.get_embedding(query), dtype=np.float32)
        q_norm = np.linalg.norm(query_vec)
        if q_norm > 0:
            query_vec = query_vec / q_norm

        scores = np.dot(self.embeddings, query_vec)

        # Apply metadata filters
        ranked_indices = np.argsort(-scores)
        results = []
        for idx in ranked_indices:
            chunk = self.chunks[idx]
            score = float(scores[idx])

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
