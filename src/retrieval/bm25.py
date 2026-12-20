from rank_bm25 import BM25Okapi

from src.chunking import Chunk

from .text import tokenize


class BM25Index:
    """Recherche par mots-clés (BM25) sur les chunks, en mémoire.

    Complète la recherche vectorielle : elle retrouve bien les termes précis
    (DHCP, article 5, sigles) que les embeddings rapprochent parfois mal.
    """

    def __init__(self, chunks: list[Chunk]) -> None:
        self.chunks = chunks
        tokenized = [tokenize(c.text) for c in chunks]
        # BM25Okapi refuse un corpus vide : on garde l'objet à None dans ce cas.
        self._bm25 = BM25Okapi(tokenized) if chunks else None

    def search(
        self, query: str, k: int = 5, subject: str | None = None
    ) -> list[tuple[Chunk, float]]:
        """Renvoie jusqu'à k couples (chunk, score BM25), du plus pertinent au moins pertinent.

        Les chunks sans aucun mot commun avec la question (score nul) sont écartés.
        """
        terms = tokenize(query)
        if self._bm25 is None or not terms:
            return []
        scores = self._bm25.get_scores(terms)
        ranked = sorted(
            (
                (chunk, float(score))
                for chunk, score in zip(self.chunks, scores, strict=True)
                if score > 0 and (subject is None or chunk.metadata.get("subject") == subject)
            ),
            key=lambda pair: pair[1],
            reverse=True,
        )
        return ranked[:k]
