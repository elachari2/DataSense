-- Publication count by update year
SELECT EXTRACT(YEAR FROM update_date) AS update_year, COUNT(*) AS papers
FROM arxiv_papers
GROUP BY update_year
ORDER BY update_year;

-- Most frequent arXiv category codes
SELECT category, COUNT(*) AS papers
FROM arxiv_papers
CROSS JOIN LATERAL unnest(string_to_array(categories, ' ')) AS category
GROUP BY category
ORDER BY papers DESC
LIMIT 10;

-- Papers with a DOI
SELECT id, title, doi, update_date
FROM arxiv_papers
WHERE NULLIF(BTRIM(doi), '') IS NOT NULL
ORDER BY update_date DESC
LIMIT 10;

-- Full-text search across titles and abstracts
SELECT id, title, update_date
FROM arxiv_papers
WHERE to_tsvector('english', coalesce(title, '') || ' ' || coalesce(abstract, ''))
      @@ plainto_tsquery('english', 'neural networks')
ORDER BY update_date DESC
LIMIT 10;
