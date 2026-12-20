import hashlib
import math
import re

import pytest

from src.chunking import Chunk
from src.indexing import EmbeddingModelMismatch, VectorStore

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


CHUNKS = [
    make_chunk(0, "Le protocole TCP garantit la livraison ordonnée des paquets.", pages=(3, 3)),
    make_chunk(1, "Le masque de sous-réseau sépare la partie réseau de l'hôte.", pages=(7, 8)),
    make_chunk(
        0,
        "Une donnée à caractère personnel identifie une personne physique.",
        source="rgpd_notes.pdf",
        subject="RGPD",
        pages=(2, 2),
    ),
]


@pytest.fixture
def store(tmp_path):
    s = VectorStore(FakeEmbedder(), persist_dir=tmp_path / "chroma", collection_name="test")
    s.add_chunks(CHUNKS)
    return s


def test_add_chunks_counts(store):
    assert store.count() == 3
    assert store.sources() == {"reseau_cours.pdf": 2, "rgpd_notes.pdf": 1}


def test_reindexing_does_not_duplicate(store):
    store.add_chunks(CHUNKS)
    assert store.count() == 3


def test_search_finds_relevant_chunk(store):
    hits = store.search("Que garantit le protocole TCP ?", k=1)
    assert hits[0].metadata["chunk_id"] == "reseau_cours:c0000"
    assert hits[0].citation == "[reseau_cours.pdf, p.3]"


def test_search_returns_sorted_scores(store):
    hits = store.search("masque de sous-réseau", k=3)
    scores = [h.score for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert hits[0].citation == "[reseau_cours.pdf, p.7-8]"


def test_subject_filter(store):
    hits = store.search("protocole TCP", k=5, subject="RGPD")
    assert len(hits) == 1
    assert hits[0].metadata["subject"] == "RGPD"


def test_metadata_roundtrip(store):
    hit = store.search("donnée à caractère personnel", k=1)[0]
    assert hit.metadata == CHUNKS[2].metadata
    assert hit.text == CHUNKS[2].text


def test_index_persists_on_disk(tmp_path):
    path = tmp_path / "chroma"
    VectorStore(FakeEmbedder(), persist_dir=path, collection_name="test").add_chunks(CHUNKS)
    reopened = VectorStore(FakeEmbedder(), persist_dir=path, collection_name="test")
    assert reopened.count() == 3


def test_model_mismatch_is_detected(tmp_path):
    path = tmp_path / "chroma"
    VectorStore(FakeEmbedder("modele-a"), persist_dir=path, collection_name="test")
    with pytest.raises(EmbeddingModelMismatch):
        VectorStore(FakeEmbedder("modele-b"), persist_dir=path, collection_name="test")


def test_reset_and_delete_source(store):
    store.delete_source("rgpd_notes.pdf")
    assert store.sources() == {"reseau_cours.pdf": 2}
    store.reset()
    assert store.count() == 0
    assert store.search("TCP") == []


def test_batches(tmp_path):
    embedder = FakeEmbedder()
    s = VectorStore(embedder, persist_dir=tmp_path / "chroma", collection_name="test")
    chunks = [make_chunk(i, f"Texte numéro {i}") for i in range(10)]
    s.add_chunks(chunks, batch_size=4)
    assert s.count() == 10
    assert embedder.passage_calls == 3
