import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';

function jsonResponse(data: unknown, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(data), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

function createFetchMock() {
  return vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.includes('/api/dashboard')) {
      return jsonResponse({
        database_connected: true,
        pgvector_enabled: true,
        user_dataset_count: 2,
        active_user_dataset: {
          dataset_id: '1e0123b6880f42f694631401c76dfad5',
          original_filename: 'test_products.json',
          table_name: 'dataset_1e0123b6880f42f694631401c76dfad5',
          schema_name: 'user_datasets',
          row_count: 2,
          column_count: 2,
          imported_at: '2026-12-08T18:00:00+00:00',
          is_active: true,
        },
        arxiv_paper_count: 682,
        semantic_search: {
          ready: true,
          table_exists: true,
          has_embeddings: true,
          embedding_dimension: 384,
          embedding_count: 682,
          model_name: 'paraphrase-multilingual-MiniLM-L12-v2',
        },
        olist_available: true,
        olist_order_count: 99441,
        olist_customer_count: 99441,
        available_modes: ['arxiv', 'olist', 'user'],
        recent_activity: [],
      });
    }
    if (url.includes('/api/arxiv/summary')) {
      return jsonResponse({
        total_papers: 682,
        embedded_papers: 682,
        doi_papers: 118,
        earliest_update: '2019-01-01',
        latest_update: '2026-11-13',
        yearly_counts: [{ year: 2020, count: 114 }],
        top_categories: [{ category: 'cs.LG', count: 387 }],
        manifest: null,
      });
    }
    if (url.includes('/api/datasets/9f7cdc9e222e4c7687f27e6c8cb4664a/select')) {
      return jsonResponse({
        dataset_id: '9f7cdc9e222e4c7687f27e6c8cb4664a',
        original_filename: 'test_customers.csv',
        table_name: 'dataset_9f7cdc9e222e4c7687f27e6c8cb4664a',
        schema_name: 'user_datasets',
        row_count: 2,
        column_count: 3,
        imported_at: '2026-12-08T17:00:00+00:00',
        is_active: true,
      });
    }
    if (url.includes('/api/datasets/import') && init?.method === 'POST') {
      return jsonResponse({
        dataset: {
          dataset_id: 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
          original_filename: 'new_sales.csv',
          table_name: 'dataset_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
          schema_name: 'user_datasets',
          row_count: 3,
          column_count: 2,
          imported_at: '2026-12-08T20:00:00+00:00',
          is_active: true,
        },
        profile: {
          row_count: 3,
          column_count: 2,
          duplicate_rows: 0,
          columns: [
            {
              name: 'item',
              index: 0,
              dtype: 'object',
              missing_count: 0,
              missing_percentage: 0,
              unique_count: 3,
              is_empty: false,
              sample_values: ['A', 'B'],
            },
          ],
          preview: [{ item: 'A', total: 10 }],
          recommendations: [],
        },
      });
    }
    if (url.includes('/api/datasets')) {
      return jsonResponse({
        datasets: [
          {
            dataset_id: '1e0123b6880f42f694631401c76dfad5',
            original_filename: 'test_products.json',
            table_name: 'dataset_1e0123b6880f42f694631401c76dfad5',
            schema_name: 'user_datasets',
            row_count: 2,
            column_count: 2,
            imported_at: '2026-12-08T18:00:00+00:00',
            is_active: true,
          },
          {
            dataset_id: '9f7cdc9e222e4c7687f27e6c8cb4664a',
            original_filename: 'test_customers.csv',
            table_name: 'dataset_9f7cdc9e222e4c7687f27e6c8cb4664a',
            schema_name: 'user_datasets',
            row_count: 2,
            column_count: 3,
            imported_at: '2026-12-08T17:00:00+00:00',
            is_active: false,
          },
        ],
        active_dataset: null,
      });
    }
    if (url.includes('/api/assistant/modes')) {
      return jsonResponse({
        default_mode: 'arxiv',
        modes: [
          {
            mode: 'arxiv',
            label: 'Publications arXiv',
            description: 'Mode arXiv',
            available: true,
            tables: ['arxiv_papers'],
            supports_semantic_search: true,
            active_dataset_id: null,
            active_dataset_name: null,
            example_questions: ['Combien de publications ?'],
          },
          {
            mode: 'olist',
            label: 'Olist E-commerce',
            description: 'Mode Olist',
            available: true,
            tables: ['orders', 'customers'],
            supports_semantic_search: false,
            active_dataset_id: null,
            active_dataset_name: null,
            example_questions: ['Combien de commandes ?'],
          },
        ],
      });
    }
    if (url.includes('/api/assistant/ask')) {
      return jsonResponse({
        question: 'Combien de publications ?',
        mode: 'arxiv',
        status: 'success',
        intent: 'sql',
        answer: 'Il y a 682 publications indexées.',
        explanation: 'Comptage sur arxiv_papers.',
        sql: 'SELECT COUNT(*) AS paper_count FROM public.arxiv_papers LIMIT 100',
        is_valid_sql: true,
        columns: ['paper_count'],
        rows: [{ paper_count: 682 }],
        row_count: 1,
        execution_time_seconds: 0.01,
        llm_duration_seconds: 0.4,
        total_duration_seconds: 0.45,
        schema_linking: null,
        semantic_results: [],
        chart_suggestion: null,
        error_code: null,
        error_message: null,
        provider_status: null,
      });
    }
    if (url.includes('/api/explore/tables')) {
      return jsonResponse({
        tables: [
          {
            mode: 'arxiv',
            schema_name: 'public',
            table_name: 'arxiv_papers',
            label: 'Publications arXiv (public.arxiv_papers)',
            dataset_id: null,
            row_count: 682,
          },
        ],
      });
    }
    if (url.includes('/api/explore/arxiv/arxiv_papers/stats')) {
      return jsonResponse({
        schema_name: 'public',
        table_name: 'arxiv_papers',
        total_rows: 682,
        column_count: 1,
        columns: [
          {
            name: 'id',
            type: 'TEXT',
            numeric: false,
            non_null_count: 682,
            missing_count: 0,
            distinct_count: 682,
            min: null,
            max: null,
            mean: null,
          },
        ],
        categorical_charts: [],
      });
    }
    if (url.includes('/api/explore/arxiv/arxiv_papers')) {
      return jsonResponse({
        schema_name: 'public',
        table_name: 'arxiv_papers',
        total_rows: 682,
        filtered_rows: 682,
        page: 1,
        page_size: 25,
        total_pages: 28,
        columns: [{ name: 'id', type: 'TEXT', nullable: false, numeric: false }],
        rows: [{ id: '1901.00279' }],
      });
    }
    if (url.includes('/api/semantic/status')) {
      return jsonResponse({
        ready: true,
        table_exists: true,
        has_embeddings: true,
        embedding_dimension: 384,
        embedding_count: 682,
        model_name: 'paraphrase-multilingual-MiniLM-L12-v2',
      });
    }
    if (url.includes('/api/arxiv/filters')) {
      return jsonResponse({
        categories: ['cs.AI', 'cs.LG'],
        years: [2024, 2020],
      });
    }
    if (url.includes('/api/semantic/search')) {
      return jsonResponse({
        query: 'transformers',
        total: 1,
        category: null,
        year: null,
        results: [
          {
            arxiv_id: '2005.12345',
            title: 'Attention Is All You Need Again',
            abstract: 'Transformer evaluation.',
            authors: 'Alice Researcher',
            categories: 'cs.CL cs.AI',
            update_date: '2020-06-01',
            doi: null,
            arxiv_url: 'https://arxiv.org/abs/2005.12345',
            similarity: 0.91,
          },
        ],
      });
    }
    if (url.includes('/api/system/status')) {
      return jsonResponse({
        app_name: 'DataSense',
        version: '2.0.0',
        api_status: 'online',
        database_connected: true,
        database_name: 'datasense',
        postgres_version: 'PostgreSQL 16.16',
        pgvector_enabled: true,
        llm_provider: 'gemini',
        llm_configured: true,
        llm_primary_model: 'gemini-3.1-flash-lite',
        llm_fallback_models: ['gemini-3.5-flash-lite'],
        llm_fallback_enabled: true,
        semantic_search: {
          ready: true,
          table_exists: true,
          has_embeddings: true,
          embedding_dimension: 384,
          embedding_count: 682,
          model_name: 'paraphrase-multilingual-MiniLM-L12-v2',
        },
        arxiv_paper_count: 682,
        olist_available: true,
        olist_order_count: 99441,
        user_dataset_count: 2,
        active_user_dataset: null,
      });
    }
    return jsonResponse({});
  });
}

describe('DataSense React App', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders Dashboard and navigates to Semantic Search and System Status', async () => {
    vi.stubGlobal('fetch', createFetchMock());

    render(<App />);

    await waitFor(() => {
      expect(screen.getAllByText('682').length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getAllByText(/Actif : test_products\.json/).length).toBeGreaterThanOrEqual(1);

    fireEvent.click(screen.getByRole('button', { name: /Recherche sémantique/i }));
    const searchInput = await screen.findByPlaceholderText(/architectures transformeurs/i);
    fireEvent.change(searchInput, { target: { value: 'transformers' } });
    fireEvent.click(screen.getByRole('button', { name: /^Rechercher$/i }));

    await waitFor(() => {
      expect(screen.getByText('Attention Is All You Need Again')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /État du système/i }));
    await waitFor(() => {
      expect(screen.getByText('gemini-3.1-flash-lite')).toBeInTheDocument();
    });
  });

  it('supports Data Management upload, active dataset selection, Assistant ask, and Explorer pagination', async () => {
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);

    // Data Management
    fireEvent.click(screen.getByRole('button', { name: /Gestion des données/i }));
    await waitFor(() => {
      expect(screen.getByText('test_customers.csv')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /^Activer$/i }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('/api/datasets/9f7cdc9e222e4c7687f27e6c8cb4664a/select'),
        expect.objectContaining({ method: 'POST' }),
      );
    });

    // AI Assistant
    fireEvent.click(screen.getByRole('button', { name: /Assistant IA/i }));
    const qInput = await screen.findByPlaceholderText(/Posez votre question analytique/i);
    fireEvent.change(qInput, { target: { value: 'Combien de publications ?' } });
    fireEvent.click(screen.getByRole('button', { name: /^Envoyer$/i }));

    await waitFor(() => {
      expect(screen.getByText('Il y a 682 publications indexées.')).toBeInTheDocument();
    });

    // Dataset Explorer
    fireEvent.click(screen.getByRole('button', { name: /Explorateur de données/i }));
    await waitFor(() => {
      expect(screen.getByText('1901.00279')).toBeInTheDocument();
    });
    expect(screen.getByText(/Page 1 sur 28/)).toBeInTheDocument();
  });
});
