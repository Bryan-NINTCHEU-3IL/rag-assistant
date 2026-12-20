import argparse
import time
from pathlib import Path

from src.chunking import chunk_documents
from src.config import settings
from src.ingestion import load_directory
from src.logging_setup import setup_logging

from .embedder import E5Embedder
from .store import VectorStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Indexation des cours dans ChromaDB")
    parser.add_argument("--path", type=Path, default=settings.data_dir)
    parser.add_argument("--reset", action="store_true", help="Vide l'index avant d'indexer")
    parser.add_argument("--query", help="Teste une question après l'indexation")
    parser.add_argument("--subject", help="Filtre la question de test par matière")
    parser.add_argument("-k", type=int, default=5)
    parser.add_argument("-v", "--verbose", action="store_true", help="Logs détaillés")
    args = parser.parse_args()

    setup_logging(args.verbose)

    print(f"Chargement du modèle {settings.embedding_model}...")
    store = VectorStore(E5Embedder())

    if args.reset:
        store.reset()
        print("Index vidé.")

    if not args.query or args.reset:
        chunks = chunk_documents(load_directory(args.path))
        if not chunks:
            print("Aucun chunk à indexer.")
            return
        start = time.perf_counter()
        store.add_chunks(chunks)
        print(f"\n{len(chunks)} chunks indexés en {time.perf_counter() - start:.1f} s")

    print(f"\n{'Fichier':<45}{'Chunks':>8}")
    for source, count in sorted(store.sources().items()):
        print(f"{source:<45}{count:>8}")
    print(f"\nTotal dans l'index : {store.count()} chunks ({store.persist_dir})")

    if args.query and store.count() == 0:
        print("\nL'index est vide : lancez d'abord `python -m src.indexing --reset`.")
        return

    if args.query:
        scope = f" (matière : {args.subject})" if args.subject else ""
        print(f"\nQuestion : {args.query}{scope}")
        for rank, hit in enumerate(store.search(args.query, args.k, args.subject), 1):
            extract = " ".join(hit.text.split())[:150]
            print(f"\n{rank}. {hit.citation}  score {hit.score:.3f}\n   {extract}...")


if __name__ == "__main__":
    main()
