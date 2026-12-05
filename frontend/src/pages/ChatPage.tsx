import { useState, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import {
  Send, Scale, CheckCircle2, FileText, BookOpen,
  User, ChevronRight, AlertTriangle, FileCheck, CheckSquare,
  Image as ImageIcon, Camera, X, Gavel, ShieldCheck, Landmark,
  Sparkles, ExternalLink
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import type { QueryResponse, Citation, PrecedentCase } from '../api/types';

interface Message {
  id: string;
  sender: 'user' | 'system';
  text?: string;
  response?: QueryResponse;
  timestamp: string;
}

export function ChatPage() {
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [checkedEvidence, setCheckedEvidence] = useState<Record<string, boolean>>({});
  const [selectedProvision, setSelectedProvision] = useState<Citation | null>(null);
  const [selectedPrecedent, setSelectedPrecedent] = useState<PrecedentCase | null>(null);
  const [precedentLoading, setPrecedentLoading] = useState(false);

  const openPrecedent = async (candidate: PrecedentCase) => {
    setSelectedPrecedent(candidate);
    setPrecedentLoading(true);
    try {
      const detail = await api.summarizePrecedent({
        case_name: candidate.case_name,
        case_id: candidate.case_id,
      });
      setSelectedPrecedent((current) => current?.case_name === candidate.case_name
        ? {
            ...current,
            ...detail.summary,
            judgment_text: detail.judgment_text,
            text_completeness: detail.text_completeness,
            source_label: detail.source_label || current.source_label,
            case_identity: detail.case_identity,
            case_identity_status: detail.case_identity_status,
            verification_status: detail.case_identity_status === 'local_document_title_conflicts_with_index'
              ? 'case_identity_conflict'
              : detail.summary.verification_status || current.verification_status,
          }
        : current);
    } catch {
      // Keep the candidate visible; its indexed snippet remains available if details cannot load.
    } finally {
      setPrecedentLoading(false);
    }
  };

  // Initial state
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 'welcome',
      sender: 'system',
      text: 'Welcome to LawLens. Describe your legal issue to see a preliminary analysis, matching statutory text, and local judgment candidates with their source status.',
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
  ]);

  // Handle escape key to close modals
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (selectedProvision) setSelectedProvision(null);
        if (selectedPrecedent) setSelectedPrecedent(null);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [selectedProvision, selectedPrecedent]);

  const toggleEvidenceCheck = (key: string) => {
    setCheckedEvidence((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const handleSend = async (overrideText?: string) => {
    const textToSend = overrideText || input;
    if (!textToSend.trim() || loading) return;

    const userText = textToSend.trim();
    const userMsgId = `user_${Date.now()}`;
    const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    setMessages((prev) => [
      ...prev,
      { id: userMsgId, sender: 'user', text: userText, timestamp: timeStr }
    ]);
    if (!overrideText) setInput('');
    setLoading(true);

    try {
      const resp = await api.query({ query: userText });
      const systemMsgId = `sys_${Date.now()}`;
      setMessages((prev) => [
        ...prev,
        { id: systemMsgId, sender: 'system', response: resp, timestamp: timeStr }
      ]);
      // SC corpus indexing runs in the background so statutes can return fast.
      // Recheck briefly and update this response in place when candidates are ready.
      if (resp.judgment_index_status === 'loading') {
        void (async () => {
          for (let attempt = 0; attempt < 10; attempt += 1) {
            await new Promise((resolve) => window.setTimeout(resolve, 1500));
            try {
              const refreshed = await api.query({ query: userText });
              setMessages((prev) => prev.map((message) => message.id === systemMsgId
                ? { ...message, response: refreshed }
                : message));
              if (refreshed.judgment_index_status !== 'loading') break;
            } catch {
              break;
            }
          }
        })();
      }
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err_${Date.now()}`,
          sender: 'system',
          text: `Error connecting to LawLens legal engine: ${err.message || 'Server error'}. Please verify backend connection and try again.`,
          timestamp: timeStr
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  const getEvidenceIcon = (index: number) => {
    switch (index % 4) {
      case 0: return FileText;
      case 1: return ImageIcon;
      case 2: return Camera;
      default: return FileCheck;
    }
  };

  const getConfidenceBadge = (level?: string) => {
    if (level === 'high') return { style: 'bg-[#F0F8F2] text-[#2F855A] border border-[#D3EAD8]', label: 'HIGH' };
    if (level === 'medium') return { style: 'bg-[#FFF7ED] text-[#C05621] border border-[#FEEBC8]', label: 'MEDIUM' };
    return { style: 'bg-slate-100 text-slate-600 border border-slate-200', label: 'LOW' };
  };

  const hasUserQuery = messages.some(m => m.sender === 'user');

  return (
    <div className="flex h-full min-h-0 flex-col w-full space-y-4">
      {/* Full-Width Page Header */}
      <div className="flex items-start justify-between pb-4 border-b border-[#EFECE6] w-full">
        <div className="flex items-start gap-4">
          <div className="h-12 w-12 rounded-2xl bg-[#F6F1E7] border border-[#E2D5B7] flex items-center justify-center text-[#8C6D3B] shrink-0 shadow-2xs">
            <Scale className="h-7 w-7" />
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-2xl sm:text-3xl font-bold font-serif-legal text-slate-900 tracking-tight">
                Legal Issue Assistant
              </h1>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wider bg-[#F6F1E7] text-[#8C6D3B] border border-[#E2D5B7]">
                Indian Law Corpus
              </span>
            </div>
            <p className="text-xs sm:text-sm text-slate-500 font-medium mt-1">
              Grounded legal intelligence under Bharatiya Nyaya Sanhita (BNS 2023), Bharatiya Sakshya Adhiniyam (BSA), BNSS & Supreme Court Precedents.
            </p>
          </div>
        </div>

        <div className="hidden sm:flex items-center gap-3">
          <Link
            to="/upload"
            className="px-4 py-2.5 bg-white hover:bg-[#F6F1E7] text-[#8C6D3B] border border-[#E2D5B7] rounded-xl text-xs sm:text-sm font-semibold flex items-center gap-2 transition-all shadow-2xs"
          >
            <FileText className="h-4 w-4" />
            <span>Analyze Contract / Document</span>
          </Link>
        </div>
      </div>

      {/* Full-Width Main Content Area */}
      <div className="flex-1 min-h-0 w-full overflow-y-auto space-y-6">

        {/* ===== EMPTY STATE (Full Width) ===== */}
        {!hasUserQuery && (
          <div className="flex-1 flex flex-col items-center justify-center py-16 px-4 bg-white rounded-3xl border border-[#EFECE6] shadow-xs">
            <div className="h-20 w-20 rounded-3xl bg-gradient-to-br from-[#F6F1E7] to-[#E2D5B7] border border-[#E2D5B7] flex items-center justify-center text-[#8C6D3B] mb-6 shadow-sm">
              <Scale className="h-10 w-10" />
            </div>
            <h2 className="text-2xl sm:text-3xl font-bold font-serif-legal text-slate-900 text-center mb-3">
              What legal issue can I help clarify?
            </h2>
            <p className="text-sm sm:text-base text-slate-500 text-center max-w-2xl mb-8 leading-relaxed">
              Describe an incident or dispute in natural language. LawLens searches its local statutory and judgment records, shows potentially relevant provisions and judgment candidates with their source status, and provides an evidence preservation checklist.
            </p>

            {/* 3 Core Intelligence Pillars */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-5 w-full max-w-3xl mb-10">
              <div className="bg-[#FAF8F5] rounded-2xl border border-[#EFECE6] p-5 text-center space-y-2 hover:border-[#E2D5B7] transition-all shadow-2xs">
                <div className="h-12 w-12 rounded-xl bg-[#F0F8F2] text-emerald-600 flex items-center justify-center mx-auto mb-2">
                  <ShieldCheck className="h-6 w-6" />
                </div>
                <div className="text-sm font-bold text-slate-800 font-serif-legal">Legality Assessment</div>
                <div className="text-xs text-slate-500 leading-relaxed">Evaluation of legal rights, liabilities, and statutory grounds</div>
              </div>
              <div className="bg-[#FAF8F5] rounded-2xl border border-[#EFECE6] p-5 text-center space-y-2 hover:border-[#E2D5B7] transition-all shadow-2xs">
                <div className="h-12 w-12 rounded-xl bg-[#EFF6FF] text-blue-600 flex items-center justify-center mx-auto mb-2">
                  <FileText className="h-6 w-6" />
                </div>
                <div className="text-sm font-bold text-slate-800 font-serif-legal">BNS 2023 Provisions</div>
                <div className="text-xs text-slate-500 leading-relaxed">Statutory text from the local corpus with its source status</div>
              </div>
              <div className="bg-[#FAF8F5] rounded-2xl border border-[#EFECE6] p-5 text-center space-y-2 hover:border-[#E2D5B7] transition-all shadow-2xs">
                <div className="h-12 w-12 rounded-xl bg-[#FFF7ED] text-amber-600 flex items-center justify-center mx-auto mb-2">
                  <Gavel className="h-6 w-6" />
                </div>
                <div className="text-sm font-bold text-slate-800 font-serif-legal">Judicial Precedents</div>
                <div className="text-xs text-slate-500 leading-relaxed">Supreme Court judgments with case facts, rulings, and key evidence</div>
              </div>
            </div>

            {/* Example Queries */}
            <div className="space-y-3 w-full max-w-3xl">
              <div className="text-xs font-bold text-slate-400 uppercase tracking-wider text-center">
                Select an example legal inquiry to test
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                {[
                  { text: 'Someone stole my gold chain while I was traveling on a train', desc: 'Theft & Stolen Property' },
                  { text: 'Fatal car collision on highway caused by reckless and negligent driver', desc: 'Rash Driving & Negligence' },
                  { text: 'I defended myself against a physical assault with an iron rod', desc: 'Right of Private Defence' },
                  { text: 'Online payment phishing fraud where bank account was compromised', desc: 'Cyber & Financial Fraud' }
                ].map((example, i) => (
                  <button
                    key={i}
                    onClick={() => handleSend(example.text)}
                    className="p-4 bg-[#FAF8F5] hover:bg-[#F6F1E7] text-left border border-[#EFECE6] hover:border-[#E2D5B7] rounded-xl transition-all cursor-pointer group shadow-2xs"
                  >
                    <div className="text-sm font-semibold text-slate-800 group-hover:text-[#8C6D3B] transition-colors">
                      "{example.text}"
                    </div>
                    <div className="text-xs text-slate-400 font-medium mt-1">
                      Category: {example.desc}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* ===== MESSAGE STREAM (Full Width) ===== */}
        {hasUserQuery && (
          <div className="space-y-8 w-full">
            {messages.filter(m => m.id !== 'welcome').map((msg) => (
              <div key={msg.id} className="space-y-6 w-full">
                {/* User Question Bubble */}
                {msg.text && (
                  <div className={`flex items-start gap-3 w-full ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}>
                    {msg.sender === 'system' && (
                      <div className="h-10 w-10 rounded-full bg-[#F6F1E7] border border-[#E2D5B7] flex items-center justify-center text-[#8C6D3B] shrink-0 mt-0.5">
                        <Scale className="h-5 w-5" />
                      </div>
                    )}
                    <div className={`max-w-3xl rounded-2xl p-5 text-sm leading-relaxed ${
                      msg.sender === 'user'
                        ? 'bg-[#E4EDF8] text-slate-900 rounded-tr-none font-medium shadow-2xs border border-[#D0DFEE]'
                        : 'bg-white text-slate-800 border border-[#EFECE6] shadow-2xs'
                    }`}>
                      <div className="text-base font-medium">{msg.text}</div>
                      <div className={`text-xs font-normal mt-2 ${msg.sender === 'user' ? 'text-slate-500 text-right' : 'text-slate-400'}`}>
                        {msg.timestamp}
                      </div>
                    </div>
                    {msg.sender === 'user' && (
                      <div className="h-10 w-10 rounded-full bg-[#0B132B] text-white flex items-center justify-center text-sm font-bold shrink-0 mt-0.5 shadow-xs">
                        <User className="h-5 w-5" />
                      </div>
                    )}
                  </div>
                )}

                {/* Dynamic Legal Response Output */}
                {msg.response && (
                  <div className="space-y-6 w-full">

                    {/* ════ 1. LEGALITY & KEY ANALYSIS CARD ════ */}
                    <div className="bg-white rounded-3xl border border-[#EFECE6] p-6 sm:p-8 shadow-xs space-y-6 w-full">
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#EFECE6] pb-5">
                        <div className="flex items-center gap-4">
                          <div className="h-12 w-12 rounded-2xl bg-[#0B132B] text-white flex items-center justify-center shrink-0 shadow-sm">
                            <ShieldCheck className="h-7 w-7 text-amber-200" />
                          </div>
                          <div>
                            <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
                              IDENTIFIED LEGAL ISSUE & CLASSIFICATION
                            </div>
                            <h3 className="text-2xl sm:text-3xl font-bold font-serif-legal text-slate-900 capitalize mt-1">
                              {msg.response.category.replace(/_/g, ' ')}
                            </h3>
                          </div>
                        </div>

                        {/* Confidence Score Badge */}
                        {(() => {
                          const badge = getConfidenceBadge(msg.response.confidence_level);
                          return (
                            <div className="bg-[#FAF8F5] border border-[#EFECE6] px-5 py-3 rounded-2xl sm:text-right shrink-0">
                              <div className="text-xs font-bold uppercase text-slate-400 tracking-wider" title="This is the classifier's score for its text category. It is not a probability that a legal conclusion is correct or that a case will succeed.">MODEL CATEGORY SCORE</div>
                              <div className="flex items-center sm:justify-end gap-2.5 mt-1">
                                <span className="text-2xl font-bold font-serif-legal text-slate-900">{Math.round(msg.response.confidence * 100)}%</span>
                                <span className={`px-3 py-1 rounded-full text-xs font-bold ${badge.style}`}>
                                  {badge.label}
                                </span>
                              </div>
                            </div>
                          );
                        })()}
                      </div>

                      {/* Answer Rendered with Generous Typography */}
                      <div className="bg-[#FAF8F5] rounded-2xl border border-[#EFECE6] p-6 sm:p-7 shadow-inner">
                        <div className="prose prose-base max-w-none text-slate-800">
                          <ReactMarkdown
                            components={{
                              h1: ({ children }) => <h4 className="font-serif-legal font-bold text-slate-900 text-lg sm:text-xl mt-5 mb-2.5 first:mt-0 uppercase tracking-wide text-[#8C6D3B]">{children}</h4>,
                              h2: ({ children }) => <h4 className="font-serif-legal font-bold text-slate-900 text-base sm:text-lg mt-5 mb-2.5 first:mt-0 uppercase tracking-wide text-[#8C6D3B]">{children}</h4>,
                              h3: ({ children }) => <h5 className="font-serif-legal font-bold text-slate-900 text-sm sm:text-base mt-4 mb-2 first:mt-0 uppercase tracking-wider text-[#8C6D3B]">{children}</h5>,
                              p: ({ children }) => <p className="text-sm sm:text-base text-slate-800 leading-relaxed mb-4 last:mb-0">{children}</p>,
                              strong: ({ children }) => <strong className="font-bold text-slate-900">{children}</strong>,
                              em: ({ children }) => <em className="italic text-slate-700">{children}</em>,
                              blockquote: ({ children }) => (
                                <blockquote className="border-l-4 border-[#C09858] bg-white p-4 my-4 rounded-r-xl italic text-sm text-slate-700 leading-relaxed shadow-2xs">
                                  {children}
                                </blockquote>
                              ),
                              ul: ({ children }) => <ul className="space-y-2 my-3 pl-5 list-disc text-sm sm:text-base text-slate-800 marker:text-[#8C6D3B]">{children}</ul>,
                              ol: ({ children }) => <ol className="space-y-2 my-3 pl-5 list-decimal text-sm sm:text-base text-slate-800 marker:text-[#8C6D3B] font-medium">{children}</ol>,
                              li: ({ children }) => <li className="leading-relaxed">{children}</li>,
                            }}
                          >
                            {msg.response.answer || 'Analysis based on your query under Indian law.'}
                          </ReactMarkdown>
                        </div>
                      </div>

                      {/* Known Facts & Missing Facts Side-by-Side */}
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                        {/* Known Facts */}
                        <div className="bg-[#F0F8F2] border border-[#D3EAD8] rounded-2xl p-5 space-y-2.5">
                          <div className="flex items-center gap-2 text-[#2F855A] font-bold text-sm">
                            <CheckCircle2 className="h-5 w-5" />
                            <span>Known Facts (from inquiry)</span>
                          </div>
                          <ul className="text-xs sm:text-sm text-slate-700 space-y-2 pl-1">
                            {msg.response.known_facts && msg.response.known_facts.length > 0 ? (
                              msg.response.known_facts.map((fact, idx) => (
                                <li key={idx} className="flex items-start gap-2">
                                  <span className="text-emerald-600 font-bold">•</span>
                                  <span className="leading-relaxed">{fact}</span>
                                </li>
                              ))
                            ) : (
                              <li className="text-slate-500 italic">• Facts extracted from user inquiry</li>
                            )}
                          </ul>
                        </div>

                        {/* Unstated / Missing Facts */}
                        <div className="bg-[#FFF7ED] border border-[#FEEBC8] rounded-2xl p-5 space-y-2.5">
                          <div className="flex items-center gap-2 text-[#C05621] font-bold text-sm">
                            <AlertTriangle className="h-5 w-5" />
                            <span>Unstated / Missing Facts for Precise Assessment</span>
                          </div>
                          <ul className="text-xs sm:text-sm text-slate-700 space-y-2 pl-1">
                            {msg.response.missing_facts && msg.response.missing_facts.length > 0 ? (
                              msg.response.missing_facts.map((mfact, idx) => (
                                <li key={idx} className="flex items-start gap-2">
                                  <span className="text-amber-600 font-bold">•</span>
                                  <span className="leading-relaxed">{mfact}</span>
                                </li>
                              ))
                            ) : (
                              <li className="text-slate-500 italic">• Additional factual context may further refine grounds</li>
                            )}
                          </ul>
                        </div>
                      </div>
                    </div>

                    {/* ════ 2. SUPREME COURT JUDICIAL PRECEDENTS ════ */}
                    {(
                      <div className="bg-white rounded-3xl border border-[#EFECE6] p-6 sm:p-8 shadow-xs space-y-5 w-full">
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-[#EFECE6] pb-4 text-slate-900 gap-2">
                          <div className="flex items-center gap-3">
                            <div className="h-9 w-9 rounded-xl bg-[#0B132B] text-white flex items-center justify-center shrink-0">
                              <Landmark className="h-5 w-5 text-amber-200" />
                            </div>
                            <div>
                              <h4 className="font-serif-legal font-bold text-lg sm:text-xl">
                                Supreme Court Judgment Candidates{msg.response.precedent_cases?.length ? ` (${msg.response.precedent_cases.length})` : ''}
                              </h4>
                              <p className="text-xs text-slate-500">Retrieved from the local judgment corpus; confirm source identity and relevance before relying on a case.</p>
                            </div>
                          </div>
                          <span className="text-xs text-slate-400 font-medium">Open a candidate to view its retrieved text and verification status</span>
                        </div>

                        {msg.response.judgment_index_status === 'loading' && (!msg.response.precedent_cases || msg.response.precedent_cases.length === 0) ? (
                          <p className="text-sm text-slate-600 rounded-xl bg-blue-50 border border-blue-100 p-4">The local Supreme Court judgment index is preparing. Statutory results are ready; candidates will appear here when indexing completes.</p>
                        ) : msg.response.precedent_cases && msg.response.precedent_cases.length > 0 ? (
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                          {msg.response.precedent_cases.map((pc, pIdx) => (
                            <div
                              key={pIdx}
                              className="bg-gradient-to-br from-[#FAF8F5] to-white rounded-2xl border border-[#EFECE6] p-5 space-y-3.5 shadow-2xs hover:border-[#E2D5B7] hover:shadow-xs transition-all flex flex-col justify-between"
                            >
                              <div className="space-y-3">
                                <div className="flex items-start justify-between gap-3">
                                  <div className="flex items-start gap-3">
                                    <div className="h-10 w-10 rounded-xl bg-[#0B132B] text-white flex items-center justify-center shrink-0 shadow-2xs mt-0.5">
                                      <Gavel className="h-5 w-5 text-amber-200" />
                                    </div>
                                    <div>
                                      <h5 className="text-base font-bold font-serif-legal text-slate-900 leading-snug">
                                        {pc.case_name}
                                      </h5>
                                      <div className="flex items-center gap-2.5 mt-1">
                                        <span className="text-xs font-semibold text-[#8C6D3B] bg-[#F6F1E7] px-2.5 py-0.5 rounded-md border border-[#E2D5B7]">
                                          {pc.court}
                                        </span>
                                        {pc.date && (
                                          <span className="text-xs text-slate-500 font-semibold">
                                            Year: {pc.date}
                                          </span>
                                        )}
                                      </div>
                                    </div>
                                  </div>
                                </div>

                                {/* Relevancy Summary */}
                                <div className="bg-[#EFF6FF] border border-[#DBEAFE] rounded-xl p-3.5">
                                  <div className="text-[11px] font-bold uppercase text-blue-700 tracking-wider mb-1">
                                    Retrieval Note — Relevance Unverified
                                  </div>
                                  <p className="text-xs sm:text-sm text-slate-700 leading-relaxed font-medium">
                                    {pc.why_retrieved}
                                  </p>
                                </div>

                                {/* Text Snippet Preview */}
                                {pc.text_snippet && (
                                  <div className="border-l-3 border-[#C09858] pl-3.5 py-1">
                                    <p className="text-xs sm:text-sm text-slate-600 leading-relaxed italic line-clamp-3">
                                      {pc.text_snippet}
                                    </p>
                                  </div>
                                )}
                              </div>

                              {/* Interactive Detail Action Button */}
                              <button
                                onClick={() => void openPrecedent(pc)}
                                className="w-full mt-2 py-2.5 px-4 bg-white hover:bg-[#F6F1E7] text-[#8C6D3B] border border-[#E2D5B7] hover:border-[#8C6D3B] rounded-xl text-xs sm:text-sm font-semibold flex items-center justify-center gap-2 transition-all cursor-pointer shadow-2xs"
                              >
                                <BookOpen className="h-4 w-4" />
                                <span>View Candidate Details</span>
                                <ChevronRight className="h-4 w-4" />
                              </button>
                            </div>
                          ))}
                        </div>
                        ) : msg.response.judgment_index_status === 'unavailable' ? (
                          <p className="text-sm text-amber-800 rounded-xl bg-amber-50 border border-amber-100 p-4">The local judgment index could not be opened. Statutory results are still available.</p>
                        ) : (
                          <p className="text-sm text-slate-600 rounded-xl bg-[#FAF8F5] border border-[#EFECE6] p-4">No relevant Supreme Court judgment candidates are available for this query yet.</p>
                        )}
                      </div>
                    )}

                    {/* ════ 3. ACTION GUIDANCE & INTERACTIVE EVIDENCE CHECKLIST ════ */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6 w-full">
                      {/* Action Guidance */}
                      {msg.response.next_steps && msg.response.next_steps.length > 0 && (
                        <div className="bg-white rounded-3xl border border-[#EFECE6] p-6 sm:p-7 shadow-xs space-y-4">
                          <div className="flex items-center gap-2.5 border-b border-[#EFECE6] pb-3.5 text-slate-900">
                            <BookOpen className="h-5 w-5 text-[#8C6D3B]" />
                            <h4 className="font-serif-legal font-bold text-base sm:text-lg">Action Guidance (Next Steps)</h4>
                          </div>
                          <div className="space-y-3.5">
                            {msg.response.next_steps.map((step, idx) => (
                              <div key={idx} className="flex items-start gap-3.5">
                                <span className="h-7 w-7 rounded-full bg-[#C09858] text-white flex items-center justify-center text-xs font-bold shrink-0 mt-0.5 shadow-2xs">
                                  {idx + 1}
                                </span>
                                <p className="text-xs sm:text-sm text-slate-700 leading-relaxed font-medium">
                                  {step}
                                </p>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Interactive Evidence Checklist */}
                      {msg.response.evidence_checklist && msg.response.evidence_checklist.length > 0 && (
                        <div className="bg-white rounded-3xl border border-[#EFECE6] p-6 sm:p-7 shadow-xs space-y-4">
                          <div className="flex items-center gap-2.5 border-b border-[#EFECE6] pb-3.5 text-slate-900">
                            <CheckSquare className="h-5 w-5 text-[#8C6D3B]" />
                            <h4 className="font-serif-legal font-bold text-base sm:text-lg">Interactive Evidence Checklist</h4>
                          </div>
                          <div className="space-y-3">
                            {msg.response.evidence_checklist.map((item, idx) => {
                              const checkKey = `${msg.id}_chk_${idx}`;
                              const isChecked = !!checkedEvidence[checkKey];
                              const ItemIcon = getEvidenceIcon(idx);
                              return (
                                <label
                                  key={idx}
                                  className="flex items-center gap-3.5 p-3.5 rounded-xl border border-[#EFECE6] bg-[#FAF8F5] hover:bg-white hover:border-[#E2D5B7] transition-all cursor-pointer text-xs sm:text-sm"
                                >
                                  <input
                                    type="checkbox"
                                    checked={isChecked}
                                    onChange={() => toggleEvidenceCheck(checkKey)}
                                    className="h-4.5 w-4.5 rounded border-slate-300 text-[#8C6D3B] focus:ring-[#8C6D3B]"
                                  />
                                  <div className="h-7 w-7 rounded-lg bg-[#F6F1E7] text-[#8C6D3B] flex items-center justify-center shrink-0">
                                    <ItemIcon className="h-4 w-4" />
                                  </div>
                                  <span className={`leading-snug ${isChecked ? 'line-through text-slate-400' : 'text-slate-700 font-medium'}`}>
                                    {item}
                                  </span>
                                </label>
                              );
                            })}
                          </div>
                        </div>
                      )}
                    </div>

                      {/* ════ 4. APPLICABLE STATUTORY PROVISIONS (PLACED LAST) ════ */}
                    {msg.response.citations?.some(cit => cit.source_type !== 'sc_judgment') && (
                      <div className="bg-white rounded-3xl border border-[#EFECE6] p-6 sm:p-8 shadow-xs space-y-5 w-full">
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-[#EFECE6] pb-4 text-slate-900 gap-2">
                          <div className="flex items-center gap-3">
                            <div className="h-9 w-9 rounded-xl bg-[#F6F1E7] text-[#8C6D3B] flex items-center justify-center shrink-0">
                              <FileText className="h-5 w-5" />
                            </div>
                            <div>
                              <h4 className="font-serif-legal font-bold text-lg sm:text-xl">
                                Retrieved Statutory Provisions ({msg.response.citations.filter(cit => cit.source_type !== 'sc_judgment').length})
                              </h4>
                              <p className="text-xs text-slate-500">Statutory corpus entries retrieved for this query; confirm the applicable version and source.</p>
                            </div>
                          </div>
                          <span className="text-xs text-slate-400">Open an entry to review retrieved text and its source status</span>
                        </div>

                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                          {msg.response.citations.filter(cit => cit.source_type !== 'sc_judgment').map((cit, idx) => {
                            const label = cit.section_number
                              ? `Section ${cit.section_number}`
                              : cit.case_name || `Provision ${idx + 1}`;
                            const sourceLabel = cit.source_type
                              ? cit.source_type.replace(/_/g, ' ').toUpperCase()
                              : 'STATUTE';
                            return (
                              <div
                                key={idx}
                                className="p-4 rounded-xl border border-[#EFECE6] bg-[#FAF8F5] hover:bg-white hover:border-[#E2D5B7] hover:shadow-xs transition-all cursor-pointer group flex flex-col justify-between"
                                onClick={() => setSelectedProvision(cit)}
                              >
                                <div>
                                  <div className="flex items-center justify-between gap-2">
                                    <div className="flex items-center gap-2.5">
                                      <div className="h-8 w-8 rounded-lg bg-[#F6F1E7] text-[#8C6D3B] flex items-center justify-center shrink-0">
                                        <FileText className="h-4 w-4" />
                                      </div>
                                      <div>
                                        <div className="font-bold text-sm text-slate-900 font-serif-legal group-hover:text-[#8C6D3B] transition-colors">
                                          {label}
                                        </div>
                                        <div className="text-[10px] text-slate-400 font-semibold uppercase tracking-wider">
                                          {sourceLabel}
                                        </div>
                                      </div>
                                    </div>
                                    <ChevronRight className="h-4 w-4 text-slate-400 group-hover:text-[#8C6D3B] group-hover:translate-x-0.5 transition-all shrink-0" />
                                  </div>
                                  <p className="text-xs text-slate-600 line-clamp-3 mt-2.5 leading-relaxed">
                                    {cit.text_snippet || 'Click to view full statutory explanation.'}
                                  </p>
                                </div>

                                <div className="mt-3 pt-2 border-t border-[#EFECE6]/60 flex items-center justify-between text-[11px] text-[#8C6D3B] font-medium group-hover:underline">
                                  <span>View Retrieved Text</span>
                                  <ExternalLink className="h-3 w-3" />
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="p-6 bg-white rounded-3xl border border-[#EFECE6] text-sm text-slate-600 flex items-center gap-3 animate-pulse shadow-xs w-full">
                <Scale className="h-6 w-6 text-[#8C6D3B] animate-spin shrink-0" />
                <span>Searching Indian legal corpus (BNS 2023, BSA, BNSS) and retrieving statutory authorities...</span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Floating Bottom Input Bar */}
      <div className="relative z-20 w-full shrink-0 border-t border-[#EFECE6] bg-[#FAF8F5] pt-3 pb-1">
        <div className="bg-white rounded-2xl border border-[#E2D5B7] p-2.5 pl-5 flex items-center gap-3 shadow-lg focus-within:ring-2 focus-within:ring-[#8C6D3B]/40 transition-all w-full min-h-[64px]">
          <Link
            to="/upload"
            title="Upload legal contract or agreement"
            className="text-slate-400 hover:text-[#8C6D3B] transition-colors"
          >
            <Sparkles className="h-5 w-5" />
          </Link>
          <input
            type="text"
            className="flex-1 min-w-0 h-11 bg-transparent border-none text-sm sm:text-base text-slate-900 placeholder:text-slate-400 focus:outline-none"
            placeholder="Describe your legal issue (e.g., someone stole my gold chain, fatal car collision, self defence)..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') handleSend();
            }}
            disabled={loading}
          />
          <button
            onClick={() => handleSend()}
            disabled={loading || !input.trim()}
            className="h-11 px-6 shrink-0 bg-[#8C6D3B] hover:bg-[#785B28] text-white rounded-xl text-sm font-semibold flex items-center gap-2 transition-colors disabled:opacity-50 shadow-xs cursor-pointer"
          >
            <Send className="h-4 w-4" />
            <span>Send</span>
          </button>
        </div>
      </div>

      {/* ===== 1. STATUTORY PROVISION DETAIL MODAL ===== */}
      {selectedProvision && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4 sm:p-6"
          onClick={() => setSelectedProvision(null)}
        >
          <div
            className="bg-white rounded-3xl border border-[#EFECE6] shadow-2xl w-full max-w-2xl max-h-[85vh] flex flex-col overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal Header */}
            <div className="flex items-center justify-between p-6 border-b border-[#EFECE6] bg-[#FAF8F5]">
              <div className="flex items-center gap-3.5">
                <div className="h-11 w-11 rounded-2xl bg-[#0B132B] text-white flex items-center justify-center shrink-0">
                  <FileText className="h-6 w-6 text-amber-200" />
                </div>
                <div>
                  <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    STATUTORY PROVISION DETAIL
                  </div>
                  <h3 className="text-lg sm:text-xl font-bold font-serif-legal text-slate-900">
                    {selectedProvision.section_number
                      ? `Section ${selectedProvision.section_number}`
                      : selectedProvision.case_name || 'Legal Provision'}
                  </h3>
                </div>
              </div>
              <button
                onClick={() => setSelectedProvision(null)}
                className="h-10 w-10 rounded-full bg-white hover:bg-red-50 border border-[#EFECE6] hover:border-red-200 flex items-center justify-center text-slate-400 hover:text-red-500 transition-colors cursor-pointer"
                aria-label="Close modal"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-6 sm:p-7 space-y-5 overflow-y-auto flex-1">
              {/* Source Type Badge */}
              <div className="flex items-center gap-2">
                <span className="px-3.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-[#F6F1E7] text-[#8C6D3B] border border-[#E2D5B7]">
                  {selectedProvision.source_type?.replace(/_/g, ' ').toUpperCase() || 'STATUTE'}
                </span>
                <span className="px-3.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-[#FFF7ED] text-[#9A3412] border border-[#FEEBC8]">
                  {selectedProvision.verified ? 'Corpus match' : 'Source verification required'}
                </span>
              </div>

              {/* Section Text */}
              <div className="bg-[#FAF8F5] rounded-2xl border border-[#EFECE6] p-5 sm:p-6">
                <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2.5">
                  Retrieved Statutory Corpus Text
                </div>
                <p className="text-sm sm:text-base text-slate-800 leading-relaxed whitespace-pre-line font-serif-legal">
                  {selectedProvision.text_snippet || 'No statutory text was returned for this provision.'}
                </p>
              </div>

              <div className="bg-[#FFF7ED] rounded-2xl border border-[#FEEBC8] p-4 text-sm text-slate-700">
                This corpus text has not been checked against an authoritative source or applicable statutory version. A separate plain-language explanation is not available in this response.
                {selectedProvision.source_label && <div className="mt-2 text-xs text-slate-500">Corpus record: {selectedProvision.source_label}</div>}
                {selectedProvision.source_url && <a className="mt-2 inline-block text-blue-700 underline" href={selectedProvision.source_url} target="_blank" rel="noreferrer">Open source</a>}
              </div>

              {/* Case Name (if applicable) */}
              {selectedProvision.case_name && selectedProvision.section_number && (
                <div className="bg-[#EFF6FF] rounded-2xl border border-[#DBEAFE] p-4">
                  <div className="text-xs font-bold uppercase tracking-wider text-blue-600 mb-1">Referenced Case</div>
                  <p className="text-sm text-slate-700 font-medium">{selectedProvision.case_name}</p>
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="p-4 sm:p-5 border-t border-[#EFECE6] bg-[#FAF8F5] rounded-b-3xl flex justify-end">
              <button
                onClick={() => setSelectedProvision(null)}
                className="px-6 py-2.5 bg-[#0B132B] hover:bg-[#1a2340] text-white rounded-xl text-sm font-semibold transition-colors cursor-pointer shadow-xs"
              >
                Close Provision
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ===== 2. ENHANCED SUPREME COURT PRECEDENT DETAIL MODAL ===== */}
      {selectedPrecedent && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4 sm:p-6"
          onClick={() => setSelectedPrecedent(null)}
        >
          <div
            className="bg-white rounded-3xl border border-[#EFECE6] shadow-2xl w-full max-w-3xl max-h-[90vh] flex flex-col overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal Header */}
            <div className="flex items-start justify-between p-6 sm:p-7 border-b border-[#EFECE6] bg-[#FAF8F5]">
              <div className="flex items-start gap-4">
                <div className="h-12 w-12 rounded-2xl bg-[#0B132B] text-white flex items-center justify-center shrink-0 shadow-sm mt-0.5">
                  <Landmark className="h-6 w-6 text-amber-200" />
                </div>
                <div>
                  <div className="flex items-center gap-2 mb-1.5">
                    <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-[#F6F1E7] text-[#8C6D3B] border border-[#E2D5B7]">
                    {selectedPrecedent.court || 'Court not independently verified'}
                    </span>
                    {selectedPrecedent.date && (
                      <span className="text-xs text-slate-500 font-semibold">
                        {selectedPrecedent.date}
                      </span>
                    )}
                  </div>
                  <h3 className="text-xl sm:text-2xl font-bold font-serif-legal text-slate-900 leading-snug">
                    {selectedPrecedent.case_name}
                  </h3>
                  {(selectedPrecedent.case_number || selectedPrecedent.citation) && (
                    <div className="mt-1 text-xs text-slate-500">
                      {[selectedPrecedent.case_number, selectedPrecedent.citation].filter(Boolean).join(' · ')}
                    </div>
                  )}
                </div>
              </div>
              <button
                onClick={() => setSelectedPrecedent(null)}
                className="h-10 w-10 rounded-full bg-white hover:bg-red-50 border border-[#EFECE6] hover:border-red-200 flex items-center justify-center text-slate-400 hover:text-red-500 transition-colors cursor-pointer shrink-0 ml-3"
                aria-label="Close modal"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

              {/* Keep the four-part plain-language summary and expose the source text separately. */}
            <div className="p-6 sm:p-8 space-y-6 overflow-y-auto flex-1 text-slate-800">
              {precedentLoading && (
                <div className="rounded-xl border border-blue-200 bg-blue-50 p-3 text-sm text-blue-900">
                  Retrieving the judgment and organizing matching source passages…
                </div>
              )}
              <div className="bg-[#FFF7ED] rounded-2xl border border-[#FEEBC8] p-4 text-sm text-slate-700">
                <strong>Source verification required.</strong>{' '}
                {selectedPrecedent.case_identity_status === 'local_document_title_conflicts_with_index'
                  ? `The title printed in the retrieved document${selectedPrecedent.case_identity?.case_title ? ` (“${selectedPrecedent.case_identity.case_title}”)` : ''} conflicts with the indexed case label. Any summary below describes the retrieved document, not necessarily the indexed candidate. Confirm the identity against an authoritative source before relying on it.`
                  : selectedPrecedent.verification_status === 'local_text_extractive_summary_source_unverified'
                  ? 'The four sections below contain short passages selected from the local judgment text. They are not paraphrases; confirm the case and source against the original judgment before relying on them.'
                  : selectedPrecedent.verification_status === 'local_text_summarized_source_unverified'
                  ? 'The details below are generated from indexed judgment text in the local corpus. The case identity and source have not been independently authenticated; confirm them against the original judgment before relying on this summary.'
                  : 'The local judgment corpus did not provide a generated case summary. Review the retrieved text below and confirm the case against an authoritative source.'}
                {selectedPrecedent.source_label && <div className="mt-2 text-xs text-slate-500">Corpus record: {selectedPrecedent.source_label}</div>}
                <div className="mt-1 text-xs text-slate-500">Indexed text coverage: {selectedPrecedent.text_completeness?.replace(/_/g, ' ') || 'unknown'}</div>
                {selectedPrecedent.source_url && <a className="mt-2 inline-block text-blue-700 underline" href={selectedPrecedent.source_url} target="_blank" rel="noreferrer">Open source</a>}
              </div>
              <>
              {/* 1. What was the matter */}
              <div className="bg-[#FAF8F5] rounded-2xl border border-[#EFECE6] p-5 space-y-2">
                <div className="flex items-center gap-2 text-[#8C6D3B]">
                  <BookOpen className="h-5 w-5" />
                  <h4 className="font-serif-legal font-bold text-sm uppercase tracking-wider">
                    1. What Was The Matter (Facts & Background)
                  </h4>
                </div>
                <p className="text-sm sm:text-base text-slate-700 leading-relaxed font-normal">
                  {selectedPrecedent.matter_summary || 'No clear facts passage was identified in the retrieved text. Review the full source below.'}
                </p>
                {selectedPrecedent.legal_issues && <p className="text-sm text-slate-700"><strong>Issues:</strong> {selectedPrecedent.legal_issues}</p>}
                {selectedPrecedent.arguments && <p className="text-sm text-slate-700"><strong>Parties’ arguments:</strong> {selectedPrecedent.arguments}</p>}
              </div>

              {/* 2. What judgment judge gave */}
              <div className="bg-[#F0F8F2] rounded-2xl border border-[#D3EAD8] p-5 space-y-2">
                <div className="flex items-center gap-2 text-[#2F855A]">
                  <Gavel className="h-5 w-5" />
                  <h4 className="font-serif-legal font-bold text-sm uppercase tracking-wider">
                    2. What Judgment The Judge Gave (Judicial Holding)
                  </h4>
                </div>
                {selectedPrecedent.judicial_holdings?.length ? (
                  <div className="space-y-4">
                    {selectedPrecedent.judicial_holdings.map((holding, index) => (
                      <div key={`${holding.legal_issue || 'holding'}-${index}`} className="space-y-2">
                        {holding.legal_issue && <h5 className="text-sm font-bold text-slate-800">{holding.legal_issue}</h5>}
                        {holding.conclusion && <p className="text-sm sm:text-base text-slate-800 leading-relaxed">{holding.conclusion}</p>}
                        {holding.reasoning && <p className="text-sm text-slate-700"><strong>Court’s reasoning:</strong> {holding.reasoning}</p>}
                        {holding.supporting_excerpt && <blockquote className="border-l-2 border-emerald-500 pl-3 text-sm italic text-slate-600">“{holding.supporting_excerpt}”</blockquote>}
                        {holding.locator && <div className="text-xs text-slate-500">{holding.locator}</div>}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm sm:text-base text-slate-800 leading-relaxed font-normal">
                    {selectedPrecedent.judgment_held || 'No clear court holding passage was identified in the retrieved text. Review the full source below.'}
                  </p>
                )}
                {!selectedPrecedent.judicial_holdings?.length && selectedPrecedent.reasoning && <p className="text-sm text-slate-700"><strong>Court’s reasoning:</strong> {selectedPrecedent.reasoning}</p>}
              </div>

              {/* 3. What all key evidence provided */}
              <div className="bg-[#EFF6FF] rounded-2xl border border-[#DBEAFE] p-5 space-y-2">
                <div className="flex items-center gap-2 text-blue-700">
                  <FileCheck className="h-5 w-5" />
                  <h4 className="font-serif-legal font-bold text-sm uppercase tracking-wider">
                    3. Key Evidence Relied Upon & Evaluated
                  </h4>
                </div>
                <p className="text-sm sm:text-base text-slate-800 leading-relaxed font-normal">
                  {selectedPrecedent.key_evidence || 'No clear passage describing evidence was identified in the retrieved text.'}
                </p>
              </div>

              {/* 4. Key Takeaway */}
              {(
                <div className="bg-[#FFF7ED] rounded-2xl border border-[#FEEBC8] p-5 space-y-2">
                  <div className="flex items-center gap-2 text-[#C05621]">
                    <ShieldCheck className="h-5 w-5" />
                    <h4 className="font-serif-legal font-bold text-sm uppercase tracking-wider">
                      4. Key Legal Takeaway & Practical Precedent Rule
                    </h4>
                  </div>
                  <p className="text-sm sm:text-base text-slate-800 leading-relaxed font-normal">
                    {selectedPrecedent.precedent_rule || selectedPrecedent.key_takeaway || 'No clear court conclusion was identified for this section. Review the full source below.'}
                  </p>
                  {selectedPrecedent.precedent_rule_evidence && <blockquote className="border-l-2 border-orange-400 pl-3 text-sm italic text-slate-600">“{selectedPrecedent.precedent_rule_evidence}”</blockquote>}
                </div>
              )}
                </>

              {/* Judicial Text Snippet */}
              {(selectedPrecedent.quotation || selectedPrecedent.text_snippet) && (
                <div className="border-l-4 border-[#C09858] bg-[#FAF8F5] p-5 rounded-r-2xl space-y-1.5">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    {selectedPrecedent.quotation ? 'Exact excerpt matched in indexed judgment text' : 'Retrieved judgment text excerpt — not a quotation'}
                  </div>
                  <p className="text-xs sm:text-sm text-slate-700 italic leading-relaxed font-serif-legal">
                    {selectedPrecedent.quotation || selectedPrecedent.text_snippet}
                  </p>
                  {selectedPrecedent.quote_locator && <div className="text-xs text-slate-500">{selectedPrecedent.quote_locator}</div>}
                </div>
              )}
              {selectedPrecedent.judgment_text && (
                <details id="judgment-source-viewer" className="bg-white rounded-2xl border border-[#EFECE6] p-5">
                  <summary className="cursor-pointer text-sm font-bold text-slate-800">View full retrieved judgment text</summary>
                  <p className="mt-2 text-xs text-slate-500">Text extracted from the local corpus. Completeness and external authenticity are not independently verified.</p>
                  <pre className="mt-4 max-h-96 overflow-auto whitespace-pre-wrap break-words text-xs leading-relaxed text-slate-700 font-sans">
                    {selectedPrecedent.judgment_text}
                  </pre>
                </details>
              )}
            </div>

            {/* Modal Footer */}
            <div className="p-4 sm:p-5 border-t border-[#EFECE6] bg-[#FAF8F5] rounded-b-3xl flex justify-end">
              <button
                onClick={() => setSelectedPrecedent(null)}
                className="px-6 py-2.5 bg-[#0B132B] hover:bg-[#1a2340] text-white rounded-xl text-sm font-semibold transition-colors cursor-pointer shadow-xs"
              >
                Close Precedent Details
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
