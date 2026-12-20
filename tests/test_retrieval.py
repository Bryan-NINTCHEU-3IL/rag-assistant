import pytest

from eval.run_eval import evaluate_question, load_questions, summarize
from src.indexing import VectorStore
from src.retrieval import BM25Index, Retriever, tokenize
from tests.fakes import FakeEmbedder, make_chunk

CHUNKS = [
    make_chunk(0, "Le protocole TCP garantit la livraison ordonnée des paquets.", pages=(3, 3)),
    make_chunk(1, "Le serveur DHCP attribue automatiquement une adresse IP aux postes."),
    make_chunk(2, "Le masque de sous-réseau sépare la partie réseau de l'hôte.", pages=(7, 8)),
    make_chunk(
        0,
        "Une donnée à caractère personnel identifie une personne physique.",
        source="rgpd_notes.pdf",
        subject="RGPD",
        pages=(2, 2),
    ),
    make_chunk(
        0,
        "Le droit informatique encadre les usages du numérique.",
        source="droit_intro.pdf",
        subject="Droit",
    ),
]


@pytest.fixture
def retriever(tmp_path):
    store = VectorStore(FakeEmbedder(), persist_dir=tmp_path / "chroma", collection_name="test")
    store.add_chunks(CHUNKS)
    return Retriever(store)


# --- tokenisation -------------------------------------------------------------


def test_tokenize_removes_accents_and_stopwords():
    assert tokenize("Qu'est-ce qu'une donnée à caractère personnel ?") == [
        "donnee",
        "caractere",
        "personnel",
    ]


def test_tokenize_keeps_acronyms_and_numbers():
    assert tokenize("Le rôle de DHCP, article 5") == ["role", "dhcp", "article", "5"]


# --- BM25 ---------------------------------------------------------------------


def test_bm25_finds_exact_term():
    index = BM25Index(CHUNKS)
    chunk, score = index.search("DHCP", k=1)[0]
    assert "DHCP" in chunk.text
    assert score > 0


def test_bm25_ignores_chunks_without_common_words():
    assert BM25Index(CHUNKS).search("ratatouille provençale") == []


def test_bm25_subject_filter():
    hits = BM25Index(CHUNKS).search("donnée personnelle protocole", k=5, subject="RGPD")
    assert [c.metadata["subject"] for c, _ in hits] == ["RGPD"]


def test_bm25_empty_corpus():
    assert BM25Index([]).search("TCP") == []


# --- retriever hybride ----------------------------------------------------------


@pytest.mark.parametrize("mode", ["vector", "bm25", "hybrid"])
def test_each_mode_finds_relevant_chunk(retriever, mode):
    hits = retriever.search("À quoi sert le serveur DHCP ?", k=3, mode=mode)
    assert hits[0].chunk_id == "reseau_cours:c0001"


def test_hybrid_combines_both_rankings(retriever):
    hit = retriever.search("masque de sous-réseau", k=1, mode="hybrid")[0]
    assert hit.vector_rank == 1 and hit.bm25_rank == 1
    assert hit.score == pytest.approx(2 / 61)
    assert hit.citation == "[reseau_cours.pdf, p.7-8]"


def test_hybrid_results_are_unique_and_sorted(retriever):
    hits = retriever.search("protocole réseau données", k=5)
    ids = [h.chunk_id for h in hits]
    assert len(ids) == len(set(ids))
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)


def test_subject_filter_applies_to_hybrid(retriever):
    hits = retriever.search("protocole TCP", k=5, subject="Droit")
    assert hits and all(h.metadata["subject"] == "Droit" for h in hits)


def test_unknown_mode_raises(retriever):
    with pytest.raises(ValueError):
        retriever.search("TCP", mode="magique")


def test_refresh_picks_up_new_chunks(retriever):
    retriever.store.add_chunks([make_chunk(9, "Kerberos authentifie les utilisateurs.")])
    assert retriever.search("Kerberos", mode="bm25") == []
    retriever.refresh()
    assert retriever.search("Kerberos", mode="bm25")[0].chunk_id == "reseau_cours:c0009"


# --- évaluation -------------------------------------------------------------------


def test_question_file_is_consistent():
    questions = load_questions()
    assert len(questions) == 23
    assert len({q["id"] for q in questions}) == 23
    for q in questions:
        assert bool(q["expected_sources"]) == q["in_scope"]


def test_evaluate_and_summarize(retriever):
    questions = [
        {
            "id": 1,
            "question": "Rôle du DHCP",
            "expected_sources": ["reseau_cours.pdf"],
            "in_scope": True,
        },
        {
            "id": 2,
            "question": "Donnée personnelle",
            "expected_sources": ["absent.pdf"],
            "in_scope": True,
        },
        {"id": 3, "question": "Ratatouille", "expected_sources": [], "in_scope": False},
    ]
    results = [evaluate_question(retriever, q, 3, "hybrid") for q in questions]
    assert results[0]["first_relevant_rank"] == 1
    assert results[1]["first_relevant_rank"] is None
    summary = summarize(results)
    assert summary["recall_at_k"] == 0.5
    assert summary["mrr"] == 0.5
