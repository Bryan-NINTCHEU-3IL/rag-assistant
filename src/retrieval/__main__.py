import argparse

from src.config import settings
from src.indexing import E5Embedder, VectorStore
from src.logging_setup import setup_logging

from .retriever import MODES, Retriever


def main() -> None:
    parser = argparse.ArgumentParser(description="Recherche dans les cours indexés")
    parser.add_argument("question")
    parser.add_argument("--subject", help="Ne chercher que dans une matière (ex. Droit)")
    parser.add_argument("--mode", choices=MODES, default="hybrid")
    parser.add_argument("-k", type=int, default=5)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    setup_logging(args.verbose)
    print(f"Chargement du modèle {settings.embedding_model}...")
    store = VectorStore(E5Embedder())
    if store.count() == 0:
        print("L'index est vide : lancez d'abord `python -m src.indexing --reset`.")
        return

    retriever = Retriever(store)
    scope = f", matière : {args.subject}" if args.subject else ""
    print(f"\nQuestion : {args.question}  (mode {args.mode}{scope})")

    hits = retriever.search(args.question, args.k, args.subject, args.mode)
    if not hits:
        print("Aucun résultat.")
    for rank, hit in enumerate(hits, 1):
        vec = f"{hit.vector_score:.3f} (#{hit.vector_rank})" if hit.vector_rank else "-"
        bm25 = f"{hit.bm25_score:.1f} (#{hit.bm25_rank})" if hit.bm25_rank else "-"
        extract = " ".join(hit.text.split())[:160]
        print(f"\n{rank}. {hit.citation}  [{hit.metadata['subject']}]")
        print(f"   vecteur {vec} | bm25 {bm25}")
        print(f"   {extract}...")


if __name__ == "__main__":
    main()
