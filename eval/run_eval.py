"""Évaluation du retrieval sur le jeu de questions du cadrage.

Usage :
    python -m eval.run_eval                 # compare les 3 modes, k = 5
    python -m eval.run_eval --mode hybrid --details
    python -m eval.run_eval --out eval/results/retrieval.json
"""

import argparse
import json
import time
from pathlib import Path
from statistics import mean, median

from src.retrieval import MODES, Retriever

QUESTIONS_FILE = Path(__file__).with_name("question.json")


def load_questions(path: Path = QUESTIONS_FILE) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["questions"]


def evaluate_question(retriever: Retriever, q: dict, k: int, mode: str) -> dict:
    """Résultat d'une question : rang du premier bon document, sources retrouvées."""
    start = time.perf_counter()
    hits = retriever.search(q["question"], k=k, mode=mode)
    elapsed = time.perf_counter() - start

    sources = [h.metadata["source"] for h in hits]
    expected = set(q["expected_sources"])
    first_rank = next((i for i, s in enumerate(sources, 1) if s in expected), None)
    # Meilleure similarité cosinus parmi les résultats : sert à calibrer le seuil de refus.
    vector_scores = [h.vector_score for h in hits if h.vector_score is not None]
    return {
        "id": q["id"],
        "question": q["question"],
        "in_scope": q["in_scope"],
        "expected": sorted(expected),
        "retrieved": [h.citation for h in hits],
        "first_relevant_rank": first_rank,
        "all_expected_found": expected <= set(sources) if expected else None,
        "top_vector_score": max(vector_scores) if vector_scores else None,
        "seconds": round(elapsed, 3),
    }


def summarize(results: list[dict]) -> dict:
    in_scope = [r for r in results if r["in_scope"]]
    multi = [r for r in in_scope if len(r["expected"]) > 1 and r["all_expected_found"] is not None]
    ranks = [r["first_relevant_rank"] for r in in_scope]
    return {
        "recall_at_k": mean(r is not None for r in ranks) if ranks else 0.0,
        "mrr": mean(1 / r if r else 0.0 for r in ranks) if ranks else 0.0,
        "multi_doc_full": mean(r["all_expected_found"] for r in multi) if multi else None,
        "median_seconds": median(r["seconds"] for r in results) if results else 0.0,
    }


def score_gap(results: list[dict]) -> tuple[list[float], list[float]]:
    """Meilleurs scores vectoriels des questions dans / hors périmètre."""
    ins = [r["top_vector_score"] for r in results if r["in_scope"] and r["top_vector_score"]]
    outs = [r["top_vector_score"] for r in results if not r["in_scope"] and r["top_vector_score"]]
    return ins, outs


def print_details(results: list[dict], k: int) -> None:
    for r in results:
        if r["in_scope"]:
            rank = r["first_relevant_rank"]
            status = f"OK rang {rank}" if rank else f"ÉCHEC (absent du top {k})"
        else:
            status = "hors périmètre"
        score = f"{r['top_vector_score']:.3f}" if r["top_vector_score"] is not None else "  -  "
        print(f"  #{r['id']:<3}{status:<26}cos max {score}  {r['question'][:60]}")
        if r["in_scope"] and not r["first_relevant_rank"]:
            print(f"       attendu : {', '.join(r['expected'])}")
            print(f"       obtenu  : {', '.join(r['retrieved'][:3])}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Évaluation du retrieval (recall@k)")
    parser.add_argument("-k", type=int, default=5)
    parser.add_argument("--mode", choices=MODES, help="Un seul mode (par défaut : les trois)")
    parser.add_argument("--details", action="store_true", help="Détail question par question")
    parser.add_argument("--out", type=Path, help="Enregistre les résultats en JSON")
    args = parser.parse_args()

    from src.indexing import E5Embedder, VectorStore
    from src.logging_setup import setup_logging

    setup_logging()
    store = VectorStore(E5Embedder())
    if store.count() == 0:
        print("L'index est vide : lancez d'abord `python -m src.indexing --reset`.")
        return
    retriever = Retriever(store)
    questions = load_questions()
    modes = [args.mode] if args.mode else list(MODES)

    report: dict[str, dict] = {}
    for mode in modes:
        results = [evaluate_question(retriever, q, args.k, mode) for q in questions]
        report[mode] = {"summary": summarize(results), "results": results}

    print(f"\nRetrieval sur {store.count()} chunks, {len(questions)} questions, k = {args.k}")
    print(
        f"\n{'Mode':<10}{'Recall@' + str(args.k):>10}{'MRR':>8}{'Multi-doc':>11}{'Temps méd.':>12}"
    )
    for mode, data in report.items():
        s = data["summary"]
        multi = f"{s['multi_doc_full']:.0%}" if s["multi_doc_full"] is not None else "-"
        print(
            f"{mode:<10}{s['recall_at_k']:>10.0%}{s['mrr']:>8.2f}{multi:>11}"
            f"{s['median_seconds']:>11.2f}s"
        )
    print("Cible du cadrage : recall@5 ≥ 85 %")

    reference = report.get("hybrid") or report.get("vector")
    if reference:
        ins, outs = score_gap(reference["results"])
        if ins and outs:
            print(
                "\nSimilarité cosinus max (pour le futur seuil de refus) :"
                f"\n  dans le périmètre : min {min(ins):.3f}, médiane {median(ins):.3f}"
                f"\n  hors périmètre    : médiane {median(outs):.3f}, max {max(outs):.3f}"
            )

    if args.details:
        for mode, data in report.items():
            print(f"\n--- Détail, mode {mode} ---")
            print_details(data["results"], args.k)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nRésultats enregistrés dans {args.out}")


if __name__ == "__main__":
    main()
