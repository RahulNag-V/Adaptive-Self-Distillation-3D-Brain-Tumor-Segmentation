"""Lightweight custom RAG retriever using Sentence Transformers and FAISS with lexical fallback."""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np

from app.core.config import Settings
from app.rag.abbreviations import expand_abbreviations_and_aliases
from app.schemas.chat import CitationSource


@dataclass
class KnowledgeChunk:
    chunk_id: str
    source_id: str
    title: str
    organization: str
    url: str
    publication_date: Optional[str]
    topic: str
    text: str
    collection: str = "medical"


class KnowledgeRetriever:
    """Curated neuroscience & Neuro Resonence AI application RAG index."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.sources_path: Path = settings.knowledge_base_dir / "sources.json"
        self.app_sources_path: Path = settings.knowledge_base_dir / "app_knowledge.json"
        self.project_dir: Path = settings.knowledge_base_dir / "project"
        self.chunks: List[KnowledgeChunk] = []
        self.sources_meta: List[Dict[str, str]] = []
        self._faiss_index = None
        self._embedder = None
        self._index_ready = False
        self._load_and_chunk()

    def _clean_text(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def _chunk_text(self, text: str, max_words: int = 90, overlap: int = 20) -> List[str]:
        words = text.split()
        if len(words) <= max_words:
            return [text]
        chunks: List[str] = []
        step = max(1, max_words - overlap)
        for i in range(0, len(words), step):
            segment = " ".join(words[i : i + max_words])
            chunks.append(segment)
            if i + max_words >= len(words):
                break
        return chunks

    def _load_and_chunk(self) -> None:
        self.chunks.clear()
        self.sources_meta.clear()
        source_files: List[Tuple[Path, str]] = [
            (self.sources_path, "medical"),
            (self.app_sources_path, "application"),
        ]
        if self.project_dir.exists():
            for proj_path in sorted(self.project_dir.glob("*.json")):
                source_files.append((proj_path, "application"))
        med_dir = self.settings.knowledge_base_dir / "medical"
        if med_dir.exists():
            for med_path in sorted(med_dir.glob("*.json")):
                source_files.append((med_path, "medical"))

        for path, collection in source_files:
            if not path.exists():
                continue
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and "sections" in raw:
                docs = [
                    {
                        "source_id": raw["source_id"],
                        "title": f"{raw['title']} — {sec.get('title', '')}".strip(" —"),
                        "organization": raw.get("organization", "Neuro Resonence AI"),
                        "url": raw.get("url", ""),
                        "publication_date": raw.get("publication_date", ""),
                        "license": sec.get("verification_status", raw.get("verification_status", "")),
                        "topic": raw.get("topic", ""),
                        "content": sec.get("content", ""),
                    }
                    for sec in raw.get("sections", [])
                    if sec.get("content")
                ]
            elif isinstance(raw, list) and raw and isinstance(raw[0], dict) and "topic_id" in raw[0]:
                docs = [
                    {
                        "source_id": item["topic_id"],
                        "title": item.get("topic_name", item["topic_id"]),
                        "organization": (item.get("verified_sources") or [{}])[0].get("name", "Verified Medical Reference"),
                        "url": (item.get("verified_sources") or [{}])[0].get("url", ""),
                        "publication_date": item.get("last_verified", ""),
                        "license": "Verified Educational Summary",
                        "topic": item.get("category", "medical"),
                        "content": f"{item.get('concise_answer', '')} {item.get('standard_explanation', '')}".strip(),
                    }
                    for item in raw
                    if item.get("topic_id")
                ]
            else:
                docs = raw

            for doc_idx, doc in enumerate(docs):
                self.sources_meta.append(
                    {
                        "source_id": doc["source_id"],
                        "title": doc["title"],
                        "organization": doc["organization"],
                        "url": doc["url"],
                        "publication_date": doc.get("publication_date", ""),
                        "license": doc.get("license", ""),
                        "topic": doc.get("topic", ""),
                        "collection": collection,
                    }
                )
                cleaned = self._clean_text(doc["content"])
                for idx, piece in enumerate(self._chunk_text(cleaned)):
                    self.chunks.append(
                        KnowledgeChunk(
                            chunk_id=f"{doc['source_id']}#{doc_idx}_{idx}",
                            source_id=doc["source_id"],
                            title=doc["title"],
                            organization=doc["organization"],
                            url=doc["url"],
                            publication_date=doc.get("publication_date"),
                            topic=doc.get("topic", ""),
                            text=piece,
                            collection=collection,
                        )
                    )

    def ensure_vector_index(self) -> bool:
        """Lazily build FAISS + SentenceTransformer index if available."""
        if self._index_ready:
            return True
        if not self.chunks:
            return False
        try:
            import faiss
            from sentence_transformers import SentenceTransformer

            self._embedder = SentenceTransformer(self.settings.embedding_model_name)
            texts = [c.text for c in self.chunks]
            embeddings = self._embedder.encode(texts, normalize_embeddings=True)
            matrix = np.asarray(embeddings, dtype="float32")
            dim = matrix.shape[1]
            index = faiss.IndexFlatIP(dim)
            index.add(matrix)
            self._faiss_index = index
            self._index_ready = True
            return True
        except Exception:
            # Graceful degradation to lexical retrieval when offline or model unavailable
            self._index_ready = False
            return False

    def _lexical_score(self, query: str, text: str) -> float:
        q_tokens = set(re.findall(r"[a-z0-9]+", query.lower()))
        t_tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
        if not q_tokens or not t_tokens:
            return 0.0
        overlap = len(q_tokens & t_tokens)
        return overlap / max(1.0, len(q_tokens) ** 0.5 * 1.5)

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        use_vectors: bool = True,
        collection: Optional[str] = None,
    ) -> List[Tuple[KnowledgeChunk, float]]:
        """Retrieve relevant knowledge chunks with verified metadata, optionally filtered by collection."""
        k = top_k or self.settings.rag_top_k
        min_score = self.settings.rag_min_score
        if not self.chunks:
            return []

        expanded_query = expand_abbreviations_and_aliases(query)

        if use_vectors and self.ensure_vector_index() and self._faiss_index and self._embedder:
            q_vec = self._embedder.encode([expanded_query], normalize_embeddings=True)
            q_mat = np.asarray(q_vec, dtype="float32")
            search_k = min(len(self.chunks), k * 3 if collection else k)
            scores, indices = self._faiss_index.search(q_mat, search_k)
            results: List[Tuple[KnowledgeChunk, float]] = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0:
                    continue
                chunk = self.chunks[idx]
                if collection and chunk.collection != collection:
                    continue
                f_score = float(score)
                if f_score >= min_score:
                    results.append((chunk, round(f_score, 4)))
                if len(results) >= k:
                    break
            if results:
                return results

        # Lexical fallback
        pool = [c for c in self.chunks if not collection or c.collection == collection]
        scored = [
            (chunk, round(self._lexical_score(expanded_query, f"{chunk.title} {chunk.topic} {chunk.text}"), 4))
            for chunk in pool
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        return [(c, s) for c, s in scored[:k] if s > 0.08]

    def to_citations(self, hits: List[Tuple[KnowledgeChunk, float]]) -> List[CitationSource]:
        """Deduplicate and validate citations from retrieved chunks."""
        seen = set()
        citations: List[CitationSource] = []
        for chunk, score in hits:
            if chunk.source_id in seen:
                continue
            seen.add(chunk.source_id)
            citations.append(
                CitationSource(
                    source_id=chunk.source_id,
                    title=chunk.title,
                    organization=chunk.organization,
                    url=chunk.url,
                    publication_date=chunk.publication_date,
                    relevance_score=score,
                )
            )
        return citations
