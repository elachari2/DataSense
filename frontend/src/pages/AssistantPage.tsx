import {
  AlertCircle,
  BookOpen,
  Bot,
  ChevronDown,
  ChevronUp,
  Code2,
  ExternalLink,
  RotateCcw,
  Send,
  ShieldCheck,
  User,
} from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiClient, ApiError } from '../api/client';
import type {
  AssistantAskResponse,
  AssistantModeInfo,
  DatasetMode,
} from '../types/api';

interface ChatTurn {
  id: number;
  question: string;
  mode: DatasetMode;
  response?: AssistantAskResponse;
  error?: string;
}

function ResultChart({ response }: { response: AssistantAskResponse }) {
  const suggestion = response.chart_suggestion;
  const [chartType, setChartType] = useState<'none' | 'bar' | 'line' | 'scatter'>(
    suggestion?.recommended_type || 'none',
  );
  const [xCol, setXCol] = useState<string>(suggestion?.x_column || '');
  const [yCol, setYCol] = useState<string>(suggestion?.y_column || '');

  if (!suggestion?.supported || response.rows.length < 2) {
    return null;
  }

  const xOptions =
    chartType === 'bar'
      ? suggestion.categorical_columns
      : chartType === 'line'
        ? suggestion.date_columns
        : suggestion.numeric_columns;
  const activeX = xOptions.includes(xCol) ? xCol : xOptions[0] || '';
  const activeY = suggestion.numeric_columns.includes(yCol)
    ? yCol
    : suggestion.numeric_columns[0] || '';

  return (
    <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50/60 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-600">
          Visualisation des résultats
        </span>
        <div className="flex flex-wrap gap-2">
          <select
            value={chartType}
            onChange={(e) =>
              setChartType(e.target.value as 'none' | 'bar' | 'line' | 'scatter')
            }
            aria-label="Type de graphique"
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-700"
          >
            <option value="none">Masquer le graphique</option>
            {suggestion.chart_types.includes('bar') && <option value="bar">Barres</option>}
            {suggestion.chart_types.includes('line') && <option value="line">Courbe</option>}
            {suggestion.chart_types.includes('scatter') && (
              <option value="scatter">Nuage de points</option>
            )}
          </select>
          {chartType !== 'none' && activeX && (
            <select
              value={activeX}
              onChange={(e) => setXCol(e.target.value)}
              aria-label="Axe X"
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-700"
            >
              {xOptions.map((col) => (
                <option key={col} value={col}>
                  X : {col}
                </option>
              ))}
            </select>
          )}
          {chartType !== 'none' && activeY && (
            <select
              value={activeY}
              onChange={(e) => setYCol(e.target.value)}
              aria-label="Axe Y"
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-700"
            >
              {suggestion.numeric_columns.map((col) => (
                <option key={col} value={col}>
                  Y : {col}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {chartType !== 'none' && activeX && activeY && (
        <div className="h-64 w-full rounded-lg bg-white p-2">
          <ResponsiveContainer width="100%" height="100%" minWidth={1} minHeight={200}>
            {chartType === 'bar' ? (
              <BarChart data={response.rows}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey={activeX} tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey={activeY} fill="#4f46e5" radius={[4, 4, 0, 0]} />
              </BarChart>
            ) : chartType === 'line' ? (
              <LineChart data={response.rows}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey={activeX} tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey={activeY} stroke="#4f46e5" strokeWidth={2} />
              </LineChart>
            ) : (
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" dataKey={activeX} name={activeX} tick={{ fontSize: 11 }} />
                <YAxis type="number" dataKey={activeY} name={activeY} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Scatter data={response.rows} fill="#4f46e5" />
              </ScatterChart>
            )}
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}

function AssistantTurnCard({ turn }: { turn: ChatTurn }) {
  const [showSql, setShowSql] = useState(false);
  const [showPapers, setShowPapers] = useState(true);
  const res = turn.response;

  return (
    <div className="space-y-3">
      <div className="flex justify-end">
        <div className="flex max-w-2xl items-start gap-2.5 rounded-2xl rounded-tr-sm bg-indigo-600 px-4 py-3 text-sm text-white shadow-xs">
          <div className="flex-1">{turn.question}</div>
          <User className="mt-0.5 h-4 w-4 shrink-0 opacity-80" />
        </div>
      </div>

      <div className="flex items-start gap-3">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-white">
          <Bot className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1 rounded-2xl rounded-tl-sm border border-slate-200 bg-white p-5 shadow-xs">
          {turn.error ? (
            <div className="flex items-start gap-2 text-sm text-rose-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{turn.error}</span>
            </div>
          ) : !res ? (
            <div className="text-sm text-slate-500">Analyse en cours via Gemini et PostgreSQL...</div>
          ) : (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
                    Mode : {res.mode}
                  </span>
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 font-medium text-indigo-700">
                    Intention : {res.intent}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 font-medium ${
                      res.status === 'success'
                        ? 'bg-emerald-50 text-emerald-700'
                        : res.status === 'clarification_required' || res.status === 'partial'
                          ? 'bg-amber-50 text-amber-700'
                          : 'bg-rose-50 text-rose-700'
                    }`}
                  >
                    {res.status}
                  </span>
                </div>
                <span className="tabular-nums text-slate-400">
                  {res.total_duration_seconds.toFixed(2)}s
                </span>
              </div>

              {(res.answer || res.explanation) && (
                <p className="text-sm leading-relaxed text-slate-800">
                  {res.answer || res.explanation}
                </p>
              )}

              {res.error_message && res.status !== 'success' && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
                  <strong>{res.error_code || 'Avertissement'} :</strong> {res.error_message}
                </div>
              )}

              {res.sql && (
                <div className="rounded-xl border border-slate-200 bg-slate-50">
                  <button
                    type="button"
                    onClick={() => setShowSql((prev) => !prev)}
                    className="flex w-full items-center justify-between px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    <span className="inline-flex items-center gap-1.5">
                      <Code2 className="h-3.5 w-3.5 text-indigo-600" />
                      Requête SQL {res.is_valid_sql ? 'validée (SQLGlot · Read-Only)' : 'rejetée'}
                    </span>
                    {showSql ? (
                      <ChevronUp className="h-4 w-4" />
                    ) : (
                      <ChevronDown className="h-4 w-4" />
                    )}
                  </button>
                  {showSql && (
                    <div className="border-t border-slate-200 bg-slate-950 p-3.5 text-xs text-slate-100">
                      <pre className="overflow-x-auto whitespace-pre-wrap">{res.sql}</pre>
                      {res.schema_linking && (
                        <div className="mt-2 border-t border-slate-800 pt-2 text-[11px] text-slate-400">
                          Tables : {res.schema_linking.relevant_tables.join(', ') || '—'} · Opérations :{' '}
                          {res.schema_linking.detected_operations.join(', ') || '—'}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

              {res.rows.length > 0 && (
                <div className="space-y-1">
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span>
                      {res.row_count} ligne(s) retournée(s) · {res.execution_time_seconds.toFixed(3)}s SQL
                    </span>
                  </div>
                  <div className="overflow-x-auto rounded-xl border border-slate-200">
                    <table className="min-w-full divide-y divide-slate-200 text-xs">
                      <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                        <tr>
                          {res.columns.map((col) => (
                            <th key={col} className="px-3 py-2">
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 bg-white">
                        {res.rows.map((row, rIdx) => (
                          <tr key={rIdx}>
                            {res.columns.map((col) => (
                              <td key={col} className="max-w-xs truncate px-3 py-2 text-slate-700">
                                {row[col] === null || row[col] === undefined
                                  ? 'NULL'
                                  : String(row[col])}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              <ResultChart response={res} />

              {res.semantic_results.length > 0 && (
                <div className="rounded-xl border border-slate-200 bg-slate-50/70">
                  <button
                    type="button"
                    onClick={() => setShowPapers((prev) => !prev)}
                    className="flex w-full items-center justify-between px-3.5 py-2 text-xs font-medium text-slate-700"
                  >
                    <span className="inline-flex items-center gap-1.5">
                      <BookOpen className="h-3.5 w-3.5 text-emerald-600" />
                      Sources sémantiques arXiv ({res.semantic_results.length})
                    </span>
                    {showPapers ? (
                      <ChevronUp className="h-4 w-4" />
                    ) : (
                      <ChevronDown className="h-4 w-4" />
                    )}
                  </button>
                  {showPapers && (
                    <div className="space-y-2.5 border-t border-slate-200 p-3.5">
                      {res.semantic_results.map((paper) => (
                        <div
                          key={paper.arxiv_id}
                          className="rounded-lg border border-slate-200 bg-white p-3 text-xs"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div className="font-semibold text-slate-900">{paper.title}</div>
                            <span className="shrink-0 rounded-full bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
                              {(paper.similarity * 100).toFixed(1)}%
                            </span>
                          </div>
                          <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                            <span>arXiv:{paper.arxiv_id}</span>
                            {paper.update_date && <span>· {paper.update_date}</span>}
                            {paper.categories && <span>· {paper.categories}</span>}
                            {paper.arxiv_url && (
                              <a
                                href={paper.arxiv_url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
                              >
                                Voir sur arXiv <ExternalLink className="h-3 w-3" />
                              </a>
                            )}
                          </div>
                          <p className="mt-1.5 line-clamp-3 text-slate-600">{paper.abstract}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export function AssistantPage() {
  const [modes, setModes] = useState<AssistantModeInfo[]>([]);
  const [selectedMode, setSelectedMode] = useState<DatasetMode>('arxiv');
  const [question, setQuestion] = useState('');
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    async function loadModes() {
      try {
        const res = await apiClient.getAssistantModes();
        if (!active) return;
        setModes(res.modes);
        const preferred =
          res.modes.find((m) => m.mode === res.default_mode && m.available) ??
          res.modes.find((m) => m.available);
        if (preferred) setSelectedMode(preferred.mode);
      } catch {
        // Fallback handled in UI
      }
    }
    void loadModes();
    return () => {
      active = false;
    };
  }, []);

  const currentModeInfo = modes.find((m) => m.mode === selectedMode);

  const sendQuestion = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || submitting) return;

    const turnId = Date.now();
    setTurns((prev) => [...prev, { id: turnId, question: trimmed, mode: selectedMode }]);
    setQuestion('');
    setSubmitting(true);

    try {
      const response = await apiClient.askAssistant({
        question: trimmed,
        mode: selectedMode,
        dataset_id:
          selectedMode === 'user' ? currentModeInfo?.active_dataset_id || undefined : undefined,
        execute: true,
      });
      setTurns((prev) =>
        prev.map((turn) => (turn.id === turnId ? { ...turn, response } : turn)),
      );
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Erreur de communication avec l'API.";
      setTurns((prev) =>
        prev.map((turn) => (turn.id === turnId ? { ...turn, error: msg } : turn)),
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void sendQuestion(question);
  };

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Mode de données de l’Assistant
            </h2>
            <p className="text-xs text-slate-500">
              Chaque mode reste isolé : arXiv, Olist ou votre dataset utilisateur actif.
            </p>
          </div>
          <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
            <ShieldCheck className="h-3.5 w-3.5" /> SQLGlot Read-Only Actif
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
          {modes.map((mode) => {
            const active = mode.mode === selectedMode;
            return (
              <button
                key={mode.mode}
                type="button"
                disabled={!mode.available}
                onClick={() => setSelectedMode(mode.mode)}
                className={`rounded-xl border p-3.5 text-left transition ${
                  active
                    ? 'border-indigo-600 bg-indigo-50/60 ring-1 ring-indigo-600'
                    : 'border-slate-200 bg-white hover:bg-slate-50'
                } disabled:cursor-not-allowed disabled:opacity-50`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-slate-900">{mode.label}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                      mode.available
                        ? 'bg-emerald-50 text-emerald-700'
                        : 'bg-slate-100 text-slate-500'
                    }`}
                  >
                    {mode.available ? 'Disponible' : 'Indisponible'}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600">{mode.description}</p>
                {mode.active_dataset_name && (
                  <p className="mt-1.5 truncate text-[11px] font-medium text-indigo-700">
                    Table active : {mode.active_dataset_name}
                  </p>
                )}
              </button>
            );
          })}
        </div>
      </div>

      <div className="space-y-4 rounded-2xl border border-slate-200 bg-slate-50/50 p-5">
        {turns.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center">
            <Bot className="mx-auto h-8 w-8 text-indigo-600" />
            <h3 className="mt-2 text-sm font-semibold text-slate-900">
              Posez une question en français ou en anglais
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              DataSense relie votre question au schéma PostgreSQL, valide le SQL avec SQLGlot et exécute en lecture seule.
            </p>
            {currentModeInfo && currentModeInfo.example_questions.length > 0 && (
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {currentModeInfo.example_questions.map((ex) => (
                  <button
                    key={ex}
                    type="button"
                    onClick={() => void sendQuestion(ex)}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
                  >
                    {ex}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          <div className="space-y-6">
            {turns.map((turn) => (
              <AssistantTurnCard key={turn.id} turn={turn} />
            ))}
          </div>
        )}

        <form onSubmit={handleSubmit} className="flex flex-col gap-2 sm:flex-row">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Posez votre question analytique..."
            className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-900 shadow-xs focus:border-indigo-500 focus:outline-none"
          />
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={!question.trim() || submitting}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white shadow-xs transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              {submitting ? 'Analyse...' : 'Envoyer'}
            </button>
            {turns.length > 0 && (
              <button
                type="button"
                onClick={() => setTurns([])}
                title="Nouvelle conversation"
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-600 hover:bg-slate-50"
              >
                <RotateCcw className="h-4 w-4" />
              </button>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}
