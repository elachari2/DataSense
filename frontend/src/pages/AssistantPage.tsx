import {
  Download,
  History,
  MessageSquarePlus,
  Quote,
  Send,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { apiClient, ApiError } from '../api/client';
import { SmartChart } from '../components/SmartChart';
import type { ToastMessage } from '../components/ToastBanner';
import type {
  AnalyzeResponse,
  ClarificationOption,
  ConversationMessage,
  ConversationSummary,
  DatasetMetadata,
  PageId,
} from '../types/api';

interface ChatTurn {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  response?: AnalyzeResponse;
}

interface AssistantPageProps {
  demoMode: 'olist' | 'arxiv' | null;
  onClearDemoMode: () => void;
  pendingQuestion: string | null;
  onConsumePendingQuestion: () => void;
  onNavigate: (page: PageId) => void;
  notify: (type: ToastMessage['type'], text: string) => void;
}

function downloadCsv(columns: string[], rows: Record<string, unknown>[], filename: string) {
  const escape = (val: unknown) => {
    const str = String(val ?? '');
    if (str.includes('"') || str.includes(',') || str.includes('\n')) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };
  const header = columns.map(escape).join(',');
  const lines = rows.map((r) => columns.map((c) => escape(r[c])).join(','));
  const blob = new Blob([header + '\n' + lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

function turnFromStoredMessage(msg: ConversationMessage): ChatTurn {
  if (msg.role === 'user') {
    return { id: String(msg.message_id), role: 'user', content: msg.content };
  }
  const p = msg.payload || {};
  return {
    id: String(msg.message_id),
    role: 'assistant',
    content: msg.content,
    response: {
      conversation_id: msg.conversation_id,
      status: String(p.status || 'success'),
      analysis_type: String(p.analysis_type || 'structured'),
      answer: msg.content,
      verified_numbers: (p.verified_numbers as AnalyzeResponse['verified_numbers']) || null,
      textual_evidence: (p.textual_evidence as AnalyzeResponse['textual_evidence']) || [],
      interpretation: (p.interpretation as string) || null,
      visualization: (p.visualization as AnalyzeResponse['visualization']) || null,
      clarification_options: (p.clarification_options as ClarificationOption[]) || [],
      follow_up_questions: (p.follow_up_questions as string[]) || [],
      dataset_name: '',
      notice: null,
      duration_seconds: 0,
    },
  };
}

export function AssistantPage({
  demoMode,
  onClearDemoMode,
  pendingQuestion,
  onConsumePendingQuestion,
  onNavigate,
  notify,
}: AssistantPageProps) {
  const [activeDataset, setActiveDataset] = useState<DatasetMetadata | null>(null);
  const [suggestedQuestions, setSuggestedQuestions] = useState<string[]>([
    'Donne-moi un aperçu de mes données.',
    'Y a-t-il des valeurs inhabituelles ou manquantes ?',
  ]);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [question, setQuestion] = useState('');
  const [sending, setSending] = useState(false);

  const loadContext = useCallback(async () => {
    try {
      if (!demoMode) {
        const listRes = await apiClient.listDatasets();
        const active =
          listRes.active_dataset || listRes.datasets.find((d) => d.is_active) || null;
        setActiveDataset(active);
        if (active) {
          try {
            const prof = await apiClient.getDatasetProfile(active.dataset_id);
            if (prof.profile.suggested_questions?.length) {
              setSuggestedQuestions(prof.profile.suggested_questions);
            }
          } catch {
            // Ignore profile errors
          }
        }
      }
      const scope = demoMode
        ? `demo:${demoMode}`
        : activeDataset
          ? `user:${activeDataset.dataset_id}`
          : undefined;
      const convList = await apiClient.listConversations(scope);
      setConversations(convList);
    } catch {
      // Keep assistant usable even if history cannot be listed
    }
  }, [demoMode, activeDataset?.dataset_id]);

  useEffect(() => {
    void loadContext();
  }, [loadContext]);

  const sendQuestion = useCallback(
    async (rawQuestion: string) => {
      const clean = rawQuestion.trim();
      if (!clean || sending) return;

      const userTurnId = `u-${Date.now()}`;
      setTurns((prev) => [...prev, { id: userTurnId, role: 'user', content: clean }]);
      setQuestion('');
      setSending(true);

      try {
        const res = await apiClient.analyze({
          question: clean,
          dataset_id: demoMode ? undefined : activeDataset?.dataset_id,
          demo_mode: demoMode,
          conversation_id: conversationId,
        });
        if (res.conversation_id && res.conversation_id !== conversationId) {
          setConversationId(res.conversation_id);
        }
        setTurns((prev) => [
          ...prev,
          {
            id: `a-${Date.now()}`,
            role: 'assistant',
            content: res.answer,
            response: res,
          },
        ]);
        const scope = demoMode
          ? `demo:${demoMode}`
          : activeDataset
            ? `user:${activeDataset.dataset_id}`
            : undefined;
        apiClient
          .listConversations(scope)
          .then(setConversations)
          .catch(() => {});
      } catch (err) {
        const msg =
          err instanceof ApiError
            ? err.message
            : "L'assistant n'a pas pu répondre pour le moment. Réessayez dans un instant.";
        setTurns((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            role: 'assistant',
            content: msg,
          },
        ]);
      } finally {
        setSending(false);
      }
    },
    [sending, demoMode, activeDataset?.dataset_id, conversationId],
  );

  useEffect(() => {
    if (pendingQuestion && pendingQuestion.trim()) {
      const q = pendingQuestion;
      onConsumePendingQuestion();
      void sendQuestion(q);
    }
  }, [pendingQuestion, onConsumePendingQuestion, sendQuestion]);

  const handleSelectConversation = async (id: string) => {
    try {
      const detail = await apiClient.getConversation(id);
      setConversationId(detail.conversation_id);
      setTurns(detail.messages.map(turnFromStoredMessage));
    } catch (err) {
      notify(
        'error',
        err instanceof ApiError ? err.message : 'Impossible de charger cette conversation.',
      );
    }
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await apiClient.deleteConversation(id);
      if (conversationId === id) {
        setConversationId(null);
        setTurns([]);
      }
      setConversations((prev) => prev.filter((c) => c.conversation_id !== id));
    } catch {
      notify('error', 'Impossible de supprimer cette conversation.');
    }
  };

  const handleClarificationPick = async (
    opt: ClarificationOption,
    originalQuestion?: string,
  ) => {
    if (activeDataset && !demoMode) {
      try {
        await apiClient.confirmDatasetColumn(activeDataset.dataset_id, {
          column: opt.column,
          meaning: opt.meaning,
          ambiguity_id: opt.ambiguity_id,
        });
        notify('success', `Précision enregistrée pour « ${opt.column} ».`);
      } catch {
        // Fallback to conversational answer below
      }
    }
    const followUp = originalQuestion
      ? `${originalQuestion} (en utilisant ${opt.column})`
      : `Utilise ${opt.column}`;
    await sendQuestion(followUp);
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void sendQuestion(question);
  };

  const sourceTitle = demoMode
    ? demoMode === 'olist'
      ? 'Démo E-commerce (Olist)'
      : 'Démo Publications (arXiv)'
    : activeDataset
      ? activeDataset.display_name || activeDataset.original_filename
      : 'Aucun fichier actif';

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Left Conversation History Sidebar */}
      <aside className="space-y-4 lg:col-span-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
              <History className="h-4 w-4 text-indigo-600" />
              Conversations
            </div>
            <button
              type="button"
              onClick={() => {
                setConversationId(null);
                setTurns([]);
              }}
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
            >
              <MessageSquarePlus className="h-3.5 w-3.5" />
              Nouvelle
            </button>
          </div>

          <div className="mt-3 space-y-1.5">
            {conversations.length === 0 ? (
              <p className="py-3 text-center text-xs text-slate-400">
                Aucune conversation enregistrée.
              </p>
            ) : (
              conversations.map((conv) => (
                <div
                  key={conv.conversation_id}
                  className={`group flex items-center justify-between gap-2 rounded-xl px-2.5 py-2 text-xs transition-colors ${
                    conversationId === conv.conversation_id
                      ? 'bg-indigo-50 font-medium text-indigo-900'
                      : 'text-slate-700 hover:bg-slate-50'
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => void handleSelectConversation(conv.conversation_id)}
                    className="min-w-0 flex-1 truncate text-left"
                  >
                    {conv.title}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDeleteConversation(conv.conversation_id)}
                    className="rounded p-1 text-slate-400 opacity-0 transition-opacity group-hover:opacity-100 hover:text-rose-600"
                    aria-label="Supprimer la conversation"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Données analysées
          </div>
          <div className="mt-1 text-sm font-semibold text-slate-900">{sourceTitle}</div>
          {demoMode ? (
            <button
              type="button"
              onClick={onClearDemoMode}
              className="mt-2.5 text-xs font-medium text-indigo-600 hover:text-indigo-700"
            >
              Revenir à mes données personnelles
            </button>
          ) : (
            !activeDataset && (
              <button
                type="button"
                onClick={() => onNavigate('home')}
                className="mt-2.5 text-xs font-medium text-indigo-600 hover:text-indigo-700"
              >
                Importer un fichier
              </button>
            )
          )}
        </div>
      </aside>

      {/* Main Conversational Panel */}
      <section className="flex min-h-[600px] flex-col rounded-2xl border border-slate-200 bg-white shadow-xs lg:col-span-9">
        <div className="flex-1 space-y-5 overflow-y-auto p-5 sm:p-6">
          {turns.length === 0 && (
            <div className="flex flex-col items-center justify-center py-8 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
                <Sparkles className="h-6 w-6" />
              </div>
              <h2 className="mt-3 text-lg font-semibold text-slate-900">
                Que souhaitez-vous comprendre aujourd&apos;hui ?
              </h2>
              <p className="mt-1 max-w-lg text-sm text-slate-500">
                Posez votre question en français ou en anglais. DataSense choisit
                automatiquement les calculs, la recherche dans les commentaires et le graphique
                le plus adapté.
              </p>

              <div className="mt-6 grid w-full max-w-2xl grid-cols-1 gap-2 sm:grid-cols-2">
                {suggestedQuestions.slice(0, 4).map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => void sendQuestion(q)}
                    className="rounded-xl border border-slate-200 px-3.5 py-2.5 text-left text-xs font-medium text-slate-700 hover:border-indigo-300 hover:bg-indigo-50/40"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {turns.map((turn, idx) => {
            if (turn.role === 'user') {
              return (
                <div key={turn.id} className="flex justify-end">
                  <div className="max-w-2xl rounded-2xl rounded-br-xs bg-indigo-600 px-4 py-3 text-sm text-white shadow-2xs">
                    {turn.content}
                  </div>
                </div>
              );
            }

            const res = turn.response;
            const prevUserTurn = turns
              .slice(0, idx)
              .reverse()
              .find((t) => t.role === 'user');
            const verified = res?.verified_numbers;

            return (
              <div key={turn.id} className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 sm:p-5">
                <p className="whitespace-pre-line text-sm leading-relaxed text-slate-900">
                  {turn.content}
                </p>

                {/* Clarification Options */}
                {res?.clarification_options && res.clarification_options.length > 0 && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    {res.clarification_options.map((opt) => (
                      <button
                        key={`${opt.ambiguity_id}-${opt.column}-${opt.meaning}`}
                        type="button"
                        onClick={() => void handleClarificationPick(opt, prevUserTurn?.content)}
                        className="rounded-xl border border-indigo-200 bg-white px-3.5 py-2 text-xs font-medium text-indigo-700 shadow-2xs hover:bg-indigo-50"
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                )}

                {/* Validated Chart or KPI */}
                <SmartChart spec={res?.visualization} />

                {/* Verified Numbers Table */}
                {verified && verified.rows.length > 0 && (
                  <div className="mt-3 overflow-hidden rounded-xl border border-slate-200 bg-white">
                    <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
                      <span className="text-xs font-semibold text-slate-700">
                        Chiffres vérifiés ({verified.row_count})
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          downloadCsv(
                            verified.columns,
                            verified.rows,
                            'analyse-datasense.csv',
                          )
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-50"
                      >
                        <Download className="h-3 w-3" />
                        Exporter CSV
                      </button>
                    </div>
                    <div className="overflow-x-auto">
                      <table className="min-w-full divide-y divide-slate-200 text-xs">
                        <thead className="bg-slate-50 text-left text-slate-600">
                          <tr>
                            {verified.columns.map((col) => (
                              <th key={col} className="px-3.5 py-2 font-semibold">
                                {res?.visualization?.column_labels?.[col] || col}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 text-slate-800">
                          {verified.rows.slice(0, 25).map((row, rIdx) => (
                            <tr key={rIdx} className="hover:bg-slate-50/70">
                              {verified.columns.map((col) => (
                                <td key={col} className="px-3.5 py-2 whitespace-nowrap">
                                  {row[col] === null || row[col] === undefined
                                    ? '—'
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

                {/* Retrieved Textual Evidence */}
                {res?.textual_evidence && res.textual_evidence.length > 0 && (
                  <div className="mt-3 space-y-2 rounded-xl border border-slate-200 bg-white p-4">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                      <Quote className="h-3.5 w-3.5 text-indigo-600" />
                      Extraits retrouvés dans vos données
                    </div>
                    <div className="space-y-2">
                      {res.textual_evidence.slice(0, 6).map((item, eIdx) => (
                        <div
                          key={eIdx}
                          className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-slate-800">
                              {item.entity_label ? `${item.entity_label} : ` : ''}
                              {item.entity || 'Élément'}
                            </span>
                            {item.relevance !== null && item.relevance !== undefined && (
                              <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700">
                                {item.relevance} % pertinent
                              </span>
                            )}
                          </div>
                          <p className="mt-1.5 leading-relaxed text-slate-700">
                            « {item.excerpt} »
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Distinct AI Interpretation block (Hybrid) */}
                {res?.interpretation && (
                  <div className="rounded-xl border border-teal-200 bg-teal-50/70 p-3.5 text-xs text-teal-950">
                    <div className="font-semibold text-teal-900">
                      Synthèse et interprétation
                    </div>
                    <p className="mt-1 leading-relaxed">{res.interpretation}</p>
                  </div>
                )}

                {/* Follow-up suggestions */}
                {res?.follow_up_questions && res.follow_up_questions.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {res.follow_up_questions.slice(0, 3).map((fq) => (
                      <button
                        key={fq}
                        type="button"
                        onClick={() => void sendQuestion(fq)}
                        className="rounded-full border border-slate-200 bg-white px-3 py-1 text-[11px] font-medium text-slate-600 hover:border-indigo-300 hover:text-indigo-700"
                      >
                        {fq}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            );
          })}

          {sending && (
            <div className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
              Analyse de vos données en cours...
            </div>
          )}
        </div>

        {/* Input Form */}
        <form
          onSubmit={handleSubmit}
          className="flex items-center gap-2 border-t border-slate-200 p-4"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Posez votre question en français ou en anglais..."
            className="flex-1 rounded-xl border border-slate-200 px-4 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={sending || !question.trim()}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            <span>Envoyer</span>
          </button>
        </form>
      </section>
    </div>
  );
}
