from dataclasses import dataclass, field
from typing import Literal

from src.chunking import format_citation
from src.indexing import VectorStore

from .bm25 import BM25Index

Mode = Literal["vector", "bm25", "hybrid"]
MODES: tuple[Mode, ...] = ("vector", "bm25", "hybrid")

RRF_K = 60  # constante habituelle de la Reciprocal Rank Fusion


@dataclass
class RetrievedChunk:
    """Un chunk retrouvé, avec le détail des deux recherches."""

    text: str
    metadata: dict = field(default_factory=dict)
    score: float = 0.0  # score final (RRF en mode hybride)
    vector_score: float | None = None  # similarité cosinus, None si absent du top vectoriel
    vector_rank: int | None = None
    bm25_score: float | None = None
    bm25_rank: int | None = None

    @property
    def chunk_id(self) -> str:
        return self.metadata["chunk_id"]

    @property
    def citation(self) -> str:
        return format_citation(self.metadata)


class Retriever:
    """Recherche hybride : vecteurs (sens) + BM25 (mots-clés), fusionnés par RRF.

    La Reciprocal Rank Fusion additionne 1 / (60 + rang) pour chaque liste où
    le chunk apparaît. Elle ne compare que des rangs, ce qui évite de mélanger
    des scores d'échelles différentes (cosinus entre 0 et 1, BM25 sans borne).
    Un chunk bien classé dans les deux listes passe devant un chunk présent
    dans une seule.
    """

    def __init__(self, store: VectorStore, candidates: int = 20) -> None:
        self.store = store
        self.candidates = candidates
        self.bm25 = BM25Index(store.get_all())

    def refresh(self) -> None:
        """Reconstruit l'index BM25 après une réindexation."""
        self.bm25 = BM25Index(self.store.get_all())

    def search(
        self, query: str, k: int = 5, subject: str | None = None, mode: Mode = "hybrid"
    ) -> list[RetrievedChunk]:
        if mode not in MODES:
            raise ValueError(f"mode inconnu : {mode!r} (attendu : {', '.join(MODES)})")
        depth = k if mode != "hybrid" else max(k, self.candidates)

        results: dict[str, RetrievedChunk] = {}

        if mode in ("vector", "hybrid"):
            for rank, hit in enumerate(self.store.search(query, depth, subject), 1):
                item = results.setdefault(
                    hit.metadata["chunk_id"], RetrievedChunk(hit.text, hit.metadata)
                )
                item.vector_score, item.vector_rank = hit.score, rank

        if mode in ("bm25", "hybrid"):
            for rank, (chunk, score) in enumerate(self.bm25.search(query, depth, subject), 1):
                item = results.setdefault(
                    chunk.metadata["chunk_id"], RetrievedChunk(chunk.text, chunk.metadata)
                )
                item.bm25_score, item.bm25_rank = score, rank

        for item in results.values():
            if mode == "vector":
                item.score = item.vector_score or 0.0
            elif mode == "bm25":
                item.score = item.bm25_score or 0.0
            else:
                item.score = sum(
                    1 / (RRF_K + rank)
                    for rank in (item.vector_rank, item.bm25_rank)
                    if rank is not None
                )

        return sorted(results.values(), key=lambda r: r.score, reverse=True)[:k]
