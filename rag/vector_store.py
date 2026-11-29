"""
Vector Store and Embedding Engine
===================================
Embeds legal chunks into dense vectors using Google Gemini Embeddings
(models/gemini-embedding-001) directly.

Persists embeddings and metadata into local disk-backed index (data/vector_store/).
"""

import os
import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import numpy as np

import google.generativeai as genai
from rag.chunk_models import LegalChunk

VECTOR_DIR = Path(__file__).parent.parent / "data" / "vector_store"
PRIMARY_EMBEDDING_MODEL = "models/gemini-embedding-001"


class LegalVectorStore:
    """
    Manages vector embeddings and metadata index for Nepali legal chunks
    using Google Gemini gemini-embedding-001.
    """

    def __init__(self, storage_dir: Path = VECTOR_DIR):
        self.storage_dir = storage_dir
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.chunks_path = self.storage_dir / "legal_chunks.json"
        self.vectors_path = self.storage_dir / "embeddings.npy"

        self.api_key = self._resolve_api_key()
        if self.api_key:
            genai.configure(api_key=self.api_key)
            self.gemini_configured = True
        else:
            self.gemini_configured = False

        self.chunks: List[LegalChunk] = []
        self.embeddings: Optional[np.ndarray] = None
        self.load_index()

    def _resolve_api_key(self) -> Optional[str]:
        """Resolves Gemini API key from environment or local .env file."""
        key = os.environ.get("GEMINI_API_KEY")
        if key:
            return key
        env_path = Path(__file__).parent.parent / ".env"
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                if line.startswith("GEMINI_API_KEY="):
                    return line.split("=", 1)[1].strip("\"'")
        return None

    def get_embedding(self, text: str, task_type: str = "retrieval_query", max_retries: int = 5) -> List[float]:
        """Generates embedding for text using Gemini gemini-embedding-001 with exponential backoff."""
        clean_text = text[:1500].replace("\n", " ").strip()
        if not clean_text:
            return [0.0] * 3072

        if not self.gemini_configured:
            api_key = self._resolve_api_key()
            if api_key:
                genai.configure(api_key=api_key)
                self.gemini_configured = True
                self.api_key = api_key
            else:
                raise ValueError(
                    "GEMINI_API_KEY is not set. Please set GEMINI_API_KEY to generate embeddings."
                )

        wait_seconds = 5.0
        for attempt in range(max_retries):
            try:
                result = genai.embed_content(
                    model=PRIMARY_EMBEDDING_MODEL,
                    content=clean_text,
                    task_type=task_type
                )
                return result["embedding"]
            except Exception as e:
                err_str = str(e)
                if ("429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "ResourceExhausted" in err_str) and attempt < max_retries - 1:
                    # Parse retry delay or use exponential backoff
                    print(f"  [gemini-rate-limit] 429 quota pause on attempt {attempt+1}/{max_retries}. Waiting {wait_seconds:.1f}s...")
                    time.sleep(wait_seconds)
                    wait_seconds = min(wait_seconds * 2.0, 45.0)
                else:
                    raise e

    def embed_and_index_chunks(self, chunks: List[LegalChunk]):
        """Embeds all chunks using Gemini and saves index to disk."""
        print(f"[vector-store] Indexing {len(chunks)} legal chunks via Gemini {PRIMARY_EMBEDDING_MODEL}...")
        vectors = []
        for idx, chunk in enumerate(chunks, 1):
            embed = self.get_embedding(chunk.content, task_type="retrieval_document")
            chunk.embedding = embed
            vectors.append(embed)
            print(f"  -> Embedded {idx}/{len(chunks)} chunks...")
            time.sleep(1.2)  # Respect free tier 30k tokens/min rate limits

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

        query_vec = np.array(self.get_embedding(query, task_type="retrieval_query"), dtype=np.float32)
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
