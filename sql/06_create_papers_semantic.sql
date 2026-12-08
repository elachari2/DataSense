CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS public.papers_semantic (
    arxiv_id TEXT PRIMARY KEY
        REFERENCES public.arxiv_papers (id) ON DELETE CASCADE,
    embedding vector(384) NOT NULL
);

CREATE INDEX IF NOT EXISTS papers_semantic_embedding_cosine_idx
    ON public.papers_semantic
    USING hnsw (embedding vector_cosine_ops);
