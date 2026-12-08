CREATE TABLE IF NOT EXISTS public.arxiv_papers (
    id TEXT PRIMARY KEY,
    submitter TEXT,
    authors TEXT NOT NULL,
    title TEXT NOT NULL,
    comments TEXT,
    journal_ref TEXT,
    doi TEXT,
    report_no TEXT,
    categories TEXT NOT NULL,
    license TEXT,
    abstract TEXT NOT NULL,
    versions JSONB,
    update_date DATE NOT NULL,
    authors_parsed JSONB
);

CREATE INDEX IF NOT EXISTS idx_arxiv_papers_update_date
    ON public.arxiv_papers(update_date);

CREATE INDEX IF NOT EXISTS idx_arxiv_papers_categories
    ON public.arxiv_papers(categories);

CREATE INDEX IF NOT EXISTS idx_arxiv_papers_full_text
    ON public.arxiv_papers
    USING GIN (to_tsvector('english', coalesce(title, '') || ' ' || coalesce(abstract, '')));
