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

    if (url.includes('/api/system/privacy')) {
      return jsonResponse({
        local_only: false,
        active_provider_local: false,
        mode_label: 'Assistant cloud sécurisé',
        mode_description: 'Analyse sécurisée sans stockage externe.',
      });
    }

    if (url.includes('/api/datasets/11111111111111111111111111111111/profile')) {
      return jsonResponse({
        dataset: {
          dataset_id: '11111111111111111111111111111111',
          original_filename: 'ventes_2025.csv',
          display_name: 'Ventes 2025',
          table_name: 'dataset_11111111111111111111111111111111',
          schema_name: 'user_datasets',
          row_count: 120,
          column_count: 4,
          imported_at: '2026-12-16T10:00:00+00:00',
          is_active: true,
        },
        profile: {
          version: 1,
          dataset_name: 'Ventes 2025',
          description: '« Ventes 2025 » contient 120 lignes et 4 colonnes.',
          domain: { key: 'sales', label: 'Ventes / commerce', confidence: 0.85, alternatives: [] },
          row_count: 120,
          column_count: 4,
          sampled: false,
          columns: [
            {
              name: 'amount',
              label: 'Montant',
              role: 'numeric',
              dtype: 'float64',
              meaning: 'amount',
              meaning_label: 'Montant',
              confidence: 0.5,
              generic_meaning: true,
              confirmed: false,
              user_description: null,
              sensitive: false,
              missing_count: 0,
              missing_pct: 0,
              unique_count: 95,
              unique_ratio: 0.79,
              stats: {},
              top_values: [],
            },
          ],
          relationships: [],
          metrics: [],
          quality: {
            score: 94,
            label: 'Bonne',
            duplicate_rows: 0,
            avg_missing_pct: 0.5,
            empty_columns: 0,
          },
          anomalies: [],
          ambiguities: [
            {
              id: 'meaning:amount',
              kind: 'column_meaning',
              columns: ['amount'],
              question: 'Que représente la colonne « amount » ?',
              options: [
                { value: 'revenue', label: "Chiffre d'affaires" },
                { value: 'cost', label: 'Coût' },
              ],
              resolved: false,
            },
          ],
          suggested_questions: ["Quel est le total de « Chiffre d'affaires » ?"],
          generated_at: '2026-12-16T10:00:00+00:00',
        },
      });
    }

    if (url.includes('/api/datasets/11111111111111111111111111111111/confirm')) {
      return jsonResponse({
        profile: {
          version: 1,
          dataset_name: 'Ventes 2025',
          description: '« Ventes 2025 » contient 120 lignes et 4 colonnes.',
          domain: { key: 'sales', label: 'Ventes / commerce', confidence: 0.9, alternatives: [] },
          row_count: 120,
          column_count: 4,
          sampled: false,
          columns: [
            {
              name: 'amount',
              label: "Chiffre d'affaires",
              role: 'numeric',
              dtype: 'float64',
              meaning: 'revenue',
              meaning_label: "Chiffre d'affaires",
              confidence: 1,
              generic_meaning: false,
              confirmed: true,
              user_description: null,
              sensitive: false,
              missing_count: 0,
              missing_pct: 0,
              unique_count: 95,
              unique_ratio: 0.79,
              stats: {},
              top_values: [],
            },
          ],
          relationships: [],
          metrics: [],
          quality: { score: 94, label: 'Bonne', duplicate_rows: 0, avg_missing_pct: 0.5, empty_columns: 0 },
          anomalies: [],
          ambiguities: [],
          suggested_questions: ["Quel est le total de « Chiffre d'affaires » ?"],
          generated_at: '2026-12-16T10:00:00+00:00',
        },
      });
    }

    if (url.includes('/api/datasets/11111111111111111111111111111111') && init?.method === 'PATCH') {
      return jsonResponse({
        dataset_id: '11111111111111111111111111111111',
        original_filename: 'ventes_2025.csv',
        display_name: 'Ventes France',
        table_name: 'dataset_11111111111111111111111111111111',
        schema_name: 'user_datasets',
        row_count: 120,
        column_count: 4,
        imported_at: '2026-12-16T10:00:00+00:00',
        is_active: true,
      });
    }

    if (url.includes('/api/datasets') && !url.includes('/explore')) {
      return jsonResponse({
        datasets: [
          {
            dataset_id: '11111111111111111111111111111111',
            original_filename: 'ventes_2025.csv',
            display_name: 'Ventes 2025',
            table_name: 'dataset_11111111111111111111111111111111',
            schema_name: 'user_datasets',
            row_count: 120,
            column_count: 4,
            imported_at: '2026-12-16T10:00:00+00:00',
            is_active: true,
          },
        ],
        active_dataset: {
          dataset_id: '11111111111111111111111111111111',
          original_filename: 'ventes_2025.csv',
          display_name: 'Ventes 2025',
          table_name: 'dataset_11111111111111111111111111111111',
          schema_name: 'user_datasets',
          row_count: 120,
          column_count: 4,
          imported_at: '2026-12-16T10:00:00+00:00',
          is_active: true,
        },
      });
    }

    if (url.includes('/api/conversations')) {
      return jsonResponse([]);
    }

    if (url.includes('/api/analyze')) {
      return jsonResponse({
        conversation_id: 'c'.repeat(32),
        status: 'success',
        analysis_type: 'hybrid',
        answer: 'Vos deux produits phares génèrent 18 400 EUR mais comptent plusieurs retours négatifs.',
        verified_numbers: {
          columns: ['Produit', 'Montant'],
          rows: [{ Produit: 'Casque Pro', Montant: 18400 }],
          row_count: 1,
        },
        textual_evidence: [
          {
            entity: 'Casque Pro',
            entity_label: 'Produit',
            excerpt: 'Produit arrivé en retard et emballage abîmé.',
            relevance: 92,
            metadata: {},
          },
        ],
        interpretation: 'La priorité est de corriger les délais logistiques sur Casque Pro.',
        visualization: {
          type: 'kpi',
          title: 'Montant',
          description: 'Calcul direct',
          x_column: null,
          y_columns: ['Montant'],
          kpis: [{ column: 'Montant', label: 'Montant', value: 18400 }],
          data: [{ Produit: 'Casque Pro', Montant: 18400 }],
          data_columns: ['Produit', 'Montant'],
          column_labels: { Produit: 'Produit', Montant: 'Montant' },
        },
        clarification_options: [],
        follow_up_questions: ['Et sur la période précédente ?'],
        dataset_name: 'Ventes 2025',
        notice: null,
        duration_seconds: 0.3,
      });
    }

    if (url.includes('/api/auth/login')) {
      return jsonResponse({
        access_token: 'tok-demo',
        token_type: 'bearer',
        user: {
          user_id: 'u'.repeat(32),
          email: 'sarah@example.com',
          display_name: 'Sarah',
          role: 'user',
        },
      });
    }

    return jsonResponse({});
  });
}

describe('DataSense Non-Technical UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
  });

  it('renders Home without technical jargon and hides Admin tab for normal users', async () => {
    vi.stubGlobal('fetch', createFetchMock());

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/Importez vos données, posez vos questions naturellement/i)).toBeInTheDocument();
    });

    // Ensure no technical terms appear to normal users
    const bodyText = document.body.textContent || '';
    expect(bodyText).not.toMatch(/SQLGlot|NL2SQL|pgvector|gemini-|user_datasets\.dataset_/i);
    expect(screen.queryByText(/Administration/i)).not.toBeInTheDocument();
  });

  it('supports Overview ambiguity confirmation, Conversational Assistant hybrid answer, and Demo Space', async () => {
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);

    // Overview
    fireEvent.click(screen.getByRole('button', { name: /Aperçu des données/i }));
    await waitFor(() => {
      expect(screen.getByText(/Que représente la colonne « amount » \?/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /^Chiffre d'affaires$/i }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('/api/datasets/11111111111111111111111111111111/confirm'),
        expect.objectContaining({ method: 'POST' }),
      );
    });

    // Conversational Assistant
    fireEvent.click(screen.getByRole('button', { name: /Assistant Questions & graphiques/i }));
    const input = await screen.findByPlaceholderText(/Posez votre question en français ou en anglais/i);
    fireEvent.change(input, { target: { value: 'Quels produits ont le plus de ventes et des avis négatifs ?' } });
    fireEvent.click(screen.getByRole('button', { name: /Envoyer/i }));

    await waitFor(() => {
      expect(screen.getByText(/Vos deux produits phares génèrent 18 400 EUR/i)).toBeInTheDocument();
    });
    expect(screen.getAllByText(/Casque Pro/i).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/Produit arrivé en retard et emballage abîmé/i)).toBeInTheDocument();
    expect(screen.getByText(/Synthèse et interprétation/i)).toBeInTheDocument();

    // Demo Space is positioned clearly as optional examples
    fireEvent.click(screen.getByRole('button', { name: /Démonstrations/i }));
    expect(await screen.findByText(/Environnements optionnels/i)).toBeInTheDocument();
  });

  it('supports Data Management rename and User Auth login', async () => {
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);

    // Open Auth Modal and sign in
    fireEvent.click(screen.getByRole('button', { name: /^Connexion$/i }));
    fireEvent.change(screen.getByPlaceholderText('sarah@example.com'.replace('example', 'entreprise')), {
      target: { value: 'sarah@example.com' },
    });
    fireEvent.change(screen.getByPlaceholderText('••••••••'), {
      target: { value: 'Password123!' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Accéder à mon espace/i }));

    await waitFor(() => {
      expect(screen.getByText('Sarah')).toBeInTheDocument();
    });

    // Navigate to Mes données and rename dataset
    fireEvent.click(screen.getByRole('button', { name: /Mes données/i }));
    await waitFor(() => {
      expect(screen.getByLabelText(/Renommer Ventes 2025/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByLabelText(/Renommer Ventes 2025/i));
    fireEvent.click(screen.getByRole('button', { name: /^Valider$/i }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('/api/datasets/11111111111111111111111111111111'),
        expect.objectContaining({ method: 'PATCH' }),
      );
    });
  });
});
