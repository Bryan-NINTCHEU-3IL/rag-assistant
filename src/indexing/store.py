import logging
from dataclasses import dataclass, field
from pathlib import Path

import chromadb

from src.chunking import Chunk, format_citation
from src.config import settings

from .embedder import Embedder

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """Un chunk retrouvé, avec sa distance cosinus à la question (0 = identique)."""

    text: str
    metadata: dict = field(default_factory=dict)
    distance: float = 0.0

    @property
    def score(self) -> float:
        """Similarité cosinus, entre -1 et 1 (plus c'est haut, plus c'est proche)."""
        return 1.0 - self.distance

    @property
    def citation(self) -> str:
        return format_citation(self.metadata)


class EmbeddingModelMismatch(RuntimeError):
    """L'index a été construit avec un autre modèle d'embeddings."""


class VectorStore:
    """Base vectorielle ChromaDB persistante sur disque."""

    def __init__(
        self,
        embedder: Embedder,
        persist_dir: Path | None = None,
        collection_name: str | None = None,
    ) -> None:
        self.embedder = embedder
        self.persist_dir = Path(persist_dir or settings.chroma_dir)
        self.collection_name = collection_name or settings.collection_name
        self._client = chromadb.PersistentClient(path=str(self.persist_dir))
        self._collection = self._open_collection()

    def _open_collection(self):
        collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"embedding_model": self.embedder.model_name},
            configuration={"hnsw": {"space": "cosine"}},
        )
        indexed_with = (collection.metadata or {}).get("embedding_model")
        if indexed_with and indexed_with != self.embedder.model_name:
            raise EmbeddingModelMismatch(
                f"L'index '{self.collection_name}' a été construit avec {indexed_with}, "
                f"pas avec {self.embedder.model_name}. Relancez l'indexation avec --reset."
            )
        return collection

    def reset(self) -> None:
        """Vide complètement l'index."""
        self._client.delete_collection(self.collection_name)
        self._collection = self._open_collection()

    def count(self) -> int:
        return self._collection.count()

    def add_chunks(self, chunks: list[Chunk], batch_size: int = 256) -> int:
        """Indexe les chunks. Un chunk déjà présent (même chunk_id) est remplacé."""
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            self._collection.upsert(
                ids=[c.metadata["chunk_id"] for c in batch],
                documents=[c.text for c in batch],
                metadatas=[c.metadata for c in batch],
                embeddings=self.embedder.embed_passages([c.text for c in batch]),
            )
            logger.info("%d/%d chunks indexés", min(i + batch_size, len(chunks)), len(chunks))
        return len(chunks)

    def delete_source(self, source: str) -> None:
        """Retire tous les chunks d'un fichier (avant de le réindexer, par exemple)."""
        self._collection.delete(where={"source": source})

    def sources(self) -> dict[str, int]:
        """Nombre de chunks indexés par fichier."""
        metadatas = self._collection.get(include=["metadatas"])["metadatas"] or []
        counts: dict[str, int] = {}
        for meta in metadatas:
            counts[meta["source"]] = counts.get(meta["source"], 0) + 1
        return counts

    def get_all(self) -> list[Chunk]:
        """Tous les chunks indexés (texte et métadonnées), pour construire l'index BM25."""
        data = self._collection.get(include=["documents", "metadatas"])
        return [
            Chunk(text=text, metadata=meta)
            for text, meta in zip(data["documents"] or [], data["metadatas"] or [], strict=True)
        ]

    def search(self, query: str, k: int = 5, subject: str | None = None) -> list[SearchResult]:
        """Renvoie les k chunks les plus proches de la question (filtre de matière optionnel)."""
        if self.count() == 0:
            return []
        result = self._collection.query(
            query_embeddings=[self.embedder.embed_query(query)],
            n_results=k,
            where={"subject": subject} if subject else None,
            include=["documents", "metadatas", "distances"],
        )
        return [
            SearchResult(text=text, metadata=meta, distance=dist)
            for text, meta, dist in zip(
                result["documents"][0],
                result["metadatas"][0],
                result["distances"][0],
                strict=True,
            )
        ]
