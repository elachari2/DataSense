import sys
import time
from pathlib import Path

from sqlalchemy import bindparam, text
from pgvector.sqlalchemy import Vector


BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.db import get_engine


MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
BATCH_SIZE = 64


def main() -> None:
    from sentence_transformers import SentenceTransformer

    engine = get_engine()
    model = SentenceTransformer(MODEL_NAME)
    if model.get_embedding_dimension() != 384:
        raise ValueError("The configured embedding model must return 384 dimensions.")

    select_query = text(
        """
        SELECT paper.id, paper.abstract
        FROM public.arxiv_papers AS paper
        LEFT JOIN public.papers_semantic AS semantic
            ON semantic.arxiv_id = paper.id
        WHERE semantic.arxiv_id IS NULL
          AND NULLIF(BTRIM(paper.abstract), '') IS NOT NULL
        ORDER BY paper.id
        LIMIT :batch_size
        """
    )
    insert_query = text(
        """
        INSERT INTO public.papers_semantic
            (arxiv_id, embedding)
        VALUES
            (:arxiv_id, :embedding)
        ON CONFLICT (arxiv_id) DO NOTHING
        """
    ).bindparams(bindparam("embedding", type_=Vector(384)))

    processed = 0
    started = time.monotonic()
    try:
        while True:
            with engine.connect() as connection:
                batch = connection.execute(
                    select_query,
                    {"batch_size": BATCH_SIZE},
                ).mappings().all()
            if not batch:
                break

            abstracts = [row["abstract"] for row in batch]
            embeddings = model.encode(
                abstracts,
                batch_size=BATCH_SIZE,
                show_progress_bar=False,
                normalize_embeddings=True,
            )
            if len(embeddings) != len(batch):
                raise RuntimeError(
                    "The embedding model returned a different number of vectors "
                    "than source abstracts."
                )
            records = [
                {
                    "arxiv_id": row["id"],
                    "embedding": embedding.tolist(),
                }
                for row, embedding in zip(batch, embeddings)
            ]
            with engine.begin() as connection:
                connection.execute(insert_query, records)

            processed += len(records)
            print(
                f"Embedded: {processed:,}; "
                f"elapsed: {time.monotonic() - started:.1f}s"
            )
    finally:
        engine.dispose()

    print(f"Embedding generation finished. Papers processed: {processed:,}.")


if __name__ == "__main__":
    main()
