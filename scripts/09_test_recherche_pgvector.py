from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.services.semantic_search_service import get_semantic_search_service


def main() -> None:
    service = get_semantic_search_service()
    readiness = service.readiness()
    print(f"Semantic table exists: {readiness.table_exists}")
    print(f"Embeddings available: {readiness.has_embeddings}")
    print(f"Embedding dimension: {readiness.embedding_dimension}")

    if not readiness.ready:
        raise RuntimeError(
            "Paper search is not ready. Create papers_semantic and generate "
            "384-dimensional embeddings first."
        )

    question = input("Question sur les publications : ").strip()
    if not question:
        raise ValueError("La question ne peut pas être vide.")

    for rank, paper in enumerate(service.search(question), start=1):
        print(
            f"\n{rank}. {paper['title']} "
            f"(arXiv:{paper['arxiv_id']}, similarité={paper['similarity']:.4f})"
        )
        print(paper["abstract"])


if __name__ == "__main__":
    main()
