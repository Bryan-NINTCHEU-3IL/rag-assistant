"""Doublures de test partagées."""

import hashlib
import math
import re

from src.chunking import Chunk

DIM = 64


class FakeEmbedder:
    """Sac de mots haché : déterministe, rapide, sans téléchargement de modèle.

    Deux textes qui partagent des mots ont des vecteurs proches, ce qui suffit
    à tester la logique de l'index sans dépendre du vrai modèle.
    """

    def __init__(self, model_name: str = "fake-model") -> None:
        self.model_name = model_name
        self.passage_calls = 0

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * DIM
        for word in re.findall(r"\w+", text.lower()):
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % DIM] += 1.0
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        self.passage_calls += 1
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


def make_chunk(index, text, source="reseau_cours.pdf", subject="Réseaux", pages=(1, 1)):
    stem = source.removesuffix(".pdf")
    return Chunk(
        text=text,
        metadata={
            "source": source,
            "subject": subject,
            "page_start": pages[0],
            "page_end": pages[1],
            "total_pages": 10,
            "chunk_index": index,
            "chunk_id": f"{stem}:c{index:04d}",
        },
    )
