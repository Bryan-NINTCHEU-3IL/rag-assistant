from typing import Protocol

from src.config import settings


class Embedder(Protocol):
    """Interface commune : le vrai modèle et le faux modèle des tests."""

    model_name: str

    def embed_passages(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class E5Embedder:
    """Encodeur pour la famille de modèles e5 (intfloat/multilingual-e5-*).

    Les modèles e5 ont été entraînés avec un préfixe : « passage: » pour les
    textes indexés, « query: » pour les questions. Sans ces préfixes, la
    qualité de la recherche baisse nettement.
    """

    def __init__(self, model_name: str | None = None, batch_size: int = 32) -> None:
        # Import tardif : sentence-transformers charge torch, ce qui est lent.
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name or settings.embedding_model
        self.batch_size = batch_size
        self._model = SentenceTransformer(self.model_name)

    def _encode(self, texts: list[str], show_progress: bool = False) -> list[list[float]]:
        vectors = self._model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=True,  # vecteurs unitaires : cosinus = produit scalaire
            show_progress_bar=show_progress,
        )
        return vectors.tolist()

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return self._encode([f"passage: {t}" for t in texts], show_progress=len(texts) > 100)

    def embed_query(self, text: str) -> list[float]:
        return self._encode([f"query: {text}"])[0]
