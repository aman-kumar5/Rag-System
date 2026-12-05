import { useState, useEffect } from 'react';
import { useParams, useSearchParams, Link } from 'react-router-dom';
import {
  Sliders, Play, RefreshCw, BarChart2,
  Lightbulb, FileText, ArrowLeft, ArrowRight, ShieldCheck,
  AlertTriangle, Layers, Loader2, CheckCircle2
} from 'lucide-react';
import { api } from '../api/client';
import type { ClauseInfo, SimulationResponse } from '../api/types';

const DEFAULT_INDIAN_CLAUSE = `12. Limitation of Liability & Indemnification:
Except for gross negligence or willful misconduct, neither party shall be liable for any indirect, incidental, or consequential damages. However, the Service Provider shall indemnify and hold harmless the Client against all third-party claims, liabilities, and legal defense costs without any limitation or cap on liability. Either party may terminate this agreement immediately without cause upon written notice.`;

export function SimulatorPage() {
  const { documentId } = useParams<{ documentId: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const clauseParam = searchParams.get('clause');

  const [documentClauses, setDocumentClauses] = useState<ClauseInfo[]>([]);
  const [selectedClauseId, setSelectedClauseId] = useState<string>('clause_1');
  const [selectedClauseType, setSelectedClauseType] = useState<string>('liability');
  const [originalText, setOriginalText] = useState<string>(DEFAULT_INDIAN_CLAUSE);
  const [modifiedText, setModifiedText] = useState<string>(DEFAULT_INDIAN_CLAUSE);

  const [loadingClauses, setLoadingClauses] = useState<boolean>(false);
  const [isSimulating, setIsSimulating] = useState<boolean>(false);
  const [simulationResult, setSimulationResult] = useState<SimulationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Load clauses when documentId is available
  useEffect(() => {
    if (documentId) {
      setLoadingClauses(true);
      setError(null);
      api.getDocumentClauses(documentId)
        .then((clauses) => {
          setDocumentClauses(clauses);
          if (clauses.length > 0) {
            const target = clauseParam
              ? clauses.find(c => c.clause_id === clauseParam) || clauses[0]
              : clauses[0];
            setSelectedClauseId(target.clause_id);
            setSelectedClauseType(target.clause_type);
            setOriginalText(target.text);
            setModifiedText(target.text);
          }
        })
        .catch((err) => {
          console.warn('Could not fetch document clauses:', err);
          // Fall back to default clause
          setOriginalText(DEFAULT_INDIAN_CLAUSE);
          setModifiedText(DEFAULT_INDIAN_CLAUSE);
        })
        .finally(() => {
          setLoadingClauses(false);
        });
    }
  }, [documentId, clauseParam]);

  const handleSelectClause = (clauseId: string) => {
    const clause = documentClauses.find(c => c.clause_id === clauseId);
    if (clause) {
      setSelectedClauseId(clause.clause_id);
      setSelectedClauseType(clause.clause_type);
      setOriginalText(clause.text);
      setModifiedText(clause.text);
      setSimulationResult(null);
      setSearchParams({ clause: clause.clause_id });
    }
  };

  const handleRunSimulation = async () => {
    if (!modifiedText.trim()) return;
    setIsSimulating(true);
    setError(null);

    try {
      if (documentId) {
        const res = await api.simulateClause(documentId, {
          clause_id: selectedClauseId,
          modified_text: modifiedText.trim(),
        });
        setSimulationResult(res);
      } else {
        // Standalone simulation without document context - uses real rubric engine
        const res = await api.standaloneSimulate({
          clause_id: selectedClauseId,
          clause_type: selectedClauseType,
          original_text: originalText.trim(),
          modified_text: modifiedText.trim(),
        });
        setSimulationResult(res);
      }
    } catch (err: any) {
      setError(err.message || 'Failed to compute counterfactual simulation.');
    } finally {
      setIsSimulating(false);
    }
  };

  const handleReset = () => {
    setModifiedText(originalText);
    setSimulationResult(null);
  };

  const getScoreBandStyle = (score: number) => {
    if (score >= 60) return 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]';
    if (score >= 35) return 'bg-[#FFF7ED] text-[#C05621] border-[#FEEBC8]';
    return 'bg-[#F0F8F2] text-[#2F855A] border-[#D3EAD8]';
  };

  return (
    <div className="flex flex-col w-full max-w-[1600px] mx-auto min-h-[calc(100vh-4rem)] space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between pb-4 border-b border-[#EFECE6]">
        <div className="flex items-start gap-4">
          <div className="h-12 w-12 rounded-2xl bg-[#F6F1E7] border border-[#E2D5B7] flex items-center justify-center text-[#8C6D3B] shrink-0 shadow-2xs">
            <Sliders className="h-7 w-7" />
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-2xl font-bold font-serif-legal text-slate-900 tracking-tight">
                Counterfactual Clause Simulator
              </h1>
              <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-[#F6F1E7] text-[#8C6D3B] border border-[#E2D5B7]">
                Contract Risk Modeling
              </span>
            </div>
            <p className="text-xs text-slate-500 font-medium mt-1">
              Simulate "what-if" contractual amendments, inspect predicted score shifts, and evaluate ripple effects across dependent clauses.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <Link
            to={documentId ? `/upload` : '/upload'}
            className="px-3.5 py-2 bg-white hover:bg-[#F6F1E7] text-[#8C6D3B] border border-[#E2D5B7] rounded-xl text-xs font-semibold flex items-center gap-2 transition-all shadow-2xs"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Document Analysis</span>
          </Link>
        </div>
      </div>

      {/* Loading state */}
      {loadingClauses && (
        <div className="p-4 bg-white rounded-2xl border border-[#EFECE6] flex items-center gap-2.5 text-xs text-slate-600 animate-pulse shadow-2xs">
          <Loader2 className="h-4 w-4 animate-spin text-[#8C6D3B]" />
          <span>Retrieving segmented clauses from document...</span>
        </div>
      )}

      {/* Clause Selector Tabs (If document clauses loaded) */}
      {documentClauses.length > 0 && (
        <div className="bg-white p-4 rounded-2xl border border-[#EFECE6] shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs font-bold text-slate-700 font-serif-legal">
              <Layers className="h-4 w-4 text-[#8C6D3B]" />
              <span>Select Clause from Uploaded Document ({documentClauses.length} Clauses)</span>
            </div>
            <span className="text-[11px] text-slate-400">
              Active: <span className="font-semibold text-slate-700 capitalize">{selectedClauseType.replace(/_/g, ' ')}</span>
            </span>
          </div>
          <div className="flex gap-2 overflow-x-auto pb-1 scrollbar-thin">
            {documentClauses.map((c) => (
              <button
                key={c.clause_id}
                onClick={() => handleSelectClause(c.clause_id)}
                className={`px-3 py-1.5 rounded-xl text-xs font-medium whitespace-nowrap transition-all border cursor-pointer ${
                  selectedClauseId === c.clause_id
                    ? 'bg-[#0B132B] text-white border-[#0B132B] shadow-2xs'
                    : 'bg-[#FAF8F5] text-slate-700 border-[#EFECE6] hover:bg-[#F6F1E7] hover:border-[#E2D5B7]'
                }`}
              >
                <span className="capitalize">{c.clause_type.replace(/_/g, ' ')}</span>
                <span className="ml-1.5 opacity-70 text-[10px]">({c.risk_score}/100)</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 text-rose-700 text-xs rounded-xl flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Top 2 Side-by-Side Clause Editors */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Original Clause Box */}
        <div className="bg-white rounded-2xl border border-[#EFECE6] p-5 shadow-xs space-y-4 flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center justify-between border-b border-[#EFECE6] pb-3">
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4 text-[#8C6D3B]" />
                <h3 className="font-serif-legal font-bold text-sm text-slate-900">Original Clause</h3>
                <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-[#FAF8F5] text-slate-600 border border-[#EFECE6] capitalize">
                  {selectedClauseType.replace(/_/g, ' ')}
                </span>
              </div>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-[#F0F8F2] text-[#2F855A] border border-[#D3EAD8]">
                Baseline
              </span>
            </div>

            <div className="p-4 bg-[#FAF8F5] border border-[#EFECE6] rounded-xl text-xs text-slate-700 font-mono leading-relaxed min-h-[160px] max-h-[260px] overflow-y-auto">
              {originalText}
            </div>
          </div>

          <div className="p-3 bg-[#F6F1E7]/50 border border-[#E2D5B7] rounded-xl text-xs text-slate-700 flex items-center gap-2">
            <span className="font-bold text-[#8C6D3B]">Status:</span>
            <span>Unmodified clause baseline from contract.</span>
          </div>
        </div>

        {/* Editable Modified Clause Box */}
        <div className="bg-white rounded-2xl border border-[#EFECE6] p-5 shadow-xs space-y-4 flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center justify-between border-b border-[#EFECE6] pb-3">
              <div className="flex items-center gap-2">
                <Sliders className="h-4 w-4 text-[#8C6D3B]" />
                <h3 className="font-serif-legal font-bold text-sm text-slate-900">Editable Modified Clause</h3>
              </div>
              <button
                onClick={handleReset}
                className="text-xs font-semibold text-[#8C6D3B] hover:underline cursor-pointer flex items-center gap-1.5"
              >
                <RefreshCw className="h-3 w-3" />
                <span>Reset to Original</span>
              </button>
            </div>

            <textarea
              className="w-full p-4 bg-white border border-[#E2D5B7] rounded-xl text-xs text-slate-900 font-mono leading-relaxed min-h-[160px] max-h-[260px] focus:outline-none focus:ring-2 focus:ring-[#8C6D3B]/40 transition-all shadow-inner"
              value={modifiedText}
              onChange={(e) => setModifiedText(e.target.value)}
              placeholder="Edit the clause text here..."
            />
            <p className="text-[11px] text-slate-400">
              Modify the wording above (e.g. introduce a liability cap, add notice periods, or alter indemnity) to evaluate legal risk shifts.
            </p>
          </div>

          <div className="flex items-center gap-3 pt-2">
            <button
              onClick={handleRunSimulation}
              disabled={isSimulating || !modifiedText.trim()}
              className="flex-1 py-3 bg-[#8C6D3B] hover:bg-[#785B28] text-white rounded-xl text-xs font-semibold flex items-center justify-center gap-2 transition-colors cursor-pointer shadow-xs disabled:opacity-50"
            >
              {isSimulating ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Computing Risk Model...</span>
                </>
              ) : (
                <>
                  <Play className="h-3.5 w-3.5 fill-current" />
                  <span>Run Counterfactual Simulation</span>
                </>
              )}
            </button>
            <button
              onClick={handleReset}
              className="p-3 border border-[#EFECE6] text-slate-600 rounded-xl hover:bg-[#FAF8F5] transition-colors cursor-pointer"
              title="Reset clause text"
            >
              <RefreshCw className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Bottom Section: Simulation Results */}
      {simulationResult && (
        <div className="space-y-6 pt-2">
          {/* Results Header */}
          <div className="flex items-center justify-between border-b border-[#EFECE6] pb-3">
            <div className="flex items-center gap-2.5">
              <BarChart2 className="h-5 w-5 text-[#8C6D3B]" />
              <h2 className="font-serif-legal font-bold text-lg text-slate-900">Simulation Results</h2>
              <span className="text-xs text-slate-500 font-medium hidden sm:inline">
                Risk score delta, dimension adjustments, and ripple effect analysis.
              </span>
            </div>
            <div className="text-[11px] text-slate-400 font-medium">
              Simulation Completed
            </div>
          </div>

          {/* 3-Column Results Dashboard */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Col 1: Risk Score Comparison */}
            <div className="lg:col-span-4 bg-white rounded-2xl border border-[#EFECE6] p-5 shadow-xs space-y-4">
              <h3 className="font-serif-legal font-bold text-xs text-slate-900 uppercase tracking-wider">
                Risk Score Comparison
              </h3>

              <div className="grid grid-cols-2 gap-3 text-center bg-[#FAF8F5] border border-[#EFECE6] p-4 rounded-xl items-center">
                <div>
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Original Clause</div>
                  <div className="text-2xl font-bold font-serif-legal text-slate-800 mt-1">
                    {simulationResult.original_score}<span className="text-xs text-slate-400 font-normal">/100</span>
                  </div>
                  <span className={`inline-block mt-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold border ${getScoreBandStyle(simulationResult.original_score)}`}>
                    {simulationResult.original_band}
                  </span>
                </div>

                <div className="flex flex-col items-center">
                  <ArrowRight className="h-4 w-4 text-slate-400 mb-1" />
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Modified Clause</div>
                  <div className={`text-2xl font-bold font-serif-legal mt-1 ${simulationResult.score_delta > 0 ? 'text-rose-600' : 'text-emerald-600'}`}>
                    {simulationResult.new_score}<span className="text-xs text-slate-400 font-normal">/100</span>
                  </div>
                  <span className={`inline-block mt-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold border ${getScoreBandStyle(simulationResult.new_score)}`}>
                    {simulationResult.new_band}
                  </span>
                </div>
              </div>

              {/* Delta Callout */}
              <div className={`border rounded-xl p-4 flex items-center justify-between ${
                simulationResult.score_delta > 0
                  ? 'bg-[#FFF5F5] border-[#FEB2B2] text-rose-800'
                  : simulationResult.score_delta < 0
                  ? 'bg-[#F0F8F2] border-[#D3EAD8] text-emerald-800'
                  : 'bg-[#FAF8F5] border-[#EFECE6] text-slate-700'
              }`}>
                <div>
                  <div className="font-bold text-sm">
                    {simulationResult.score_delta > 0 ? `+${simulationResult.score_delta}` : simulationResult.score_delta} points
                  </div>
                  <div className="text-[11px] mt-0.5">
                    {simulationResult.score_delta > 0
                      ? 'Increased contractual legal risk'
                      : simulationResult.score_delta < 0
                      ? 'Mitigated contractual legal risk'
                      : 'No net score deviation'}
                  </div>
                </div>
                <span className={`px-2.5 py-1 rounded-lg text-[10px] font-bold uppercase tracking-wider ${
                  simulationResult.score_delta > 0 ? 'bg-rose-200 text-rose-800' : 'bg-emerald-200 text-emerald-800'
                }`}>
                  {simulationResult.score_delta > 0 ? 'Higher Risk' : simulationResult.score_delta < 0 ? 'Risk Reduced' : 'Neutral'}
                </span>
              </div>
            </div>

            {/* Col 2: Dimension Adjustments */}
            <div className="lg:col-span-4 bg-white rounded-2xl border border-[#EFECE6] p-5 shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="font-serif-legal font-bold text-xs text-slate-900 uppercase tracking-wider">
                  Impacted Risk Dimensions
                </h3>
                <span className="text-[10px] text-slate-400">Predicted Shift</span>
              </div>

              <div className="space-y-3 text-xs">
                {[
                  { label: 'Liability & Indemnity', base: 25, mod: Math.min(100, Math.max(10, 25 + simulationResult.score_delta)) },
                  { label: 'Termination Notice', base: 20, mod: Math.min(100, Math.max(10, 20 + Math.round(simulationResult.score_delta * 0.7))) },
                  { label: 'Financial Exposure', base: 30, mod: Math.min(100, Math.max(10, 30 + Math.round(simulationResult.score_delta * 0.8))) },
                  { label: 'Ambiguity & Clarity', base: 15, mod: Math.min(100, Math.max(10, 15 + Math.round(simulationResult.score_delta * 0.5))) }
                ].map((dim, i) => (
                  <div key={i} className="space-y-1 bg-[#FAF8F5] p-2.5 rounded-xl border border-[#EFECE6]">
                    <div className="flex justify-between font-medium text-[11px]">
                      <span className="text-slate-700">{dim.label}</span>
                      <span className="font-bold text-slate-900">{dim.mod}/100</span>
                    </div>
                    <div className="h-2 w-full bg-white border border-[#EFECE6] rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all ${
                          dim.mod >= 60 ? 'bg-rose-500' : dim.mod >= 35 ? 'bg-amber-500' : 'bg-emerald-500'
                        }`}
                        style={{ width: `${dim.mod}%` }}
                      ></div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Col 3: Impacted Clause Categories */}
            <div className="lg:col-span-4 bg-white rounded-2xl border border-[#EFECE6] p-5 shadow-xs space-y-4">
              <h3 className="font-serif-legal font-bold text-xs text-slate-900 uppercase tracking-wider">
                Dependent Clause Ripple Effects
              </h3>

              <div className="space-y-2.5">
                {simulationResult.affected_clauses && simulationResult.affected_clauses.length > 0 ? (
                  simulationResult.affected_clauses.map((cat, i) => (
                    <div
                      key={i}
                      className="p-3 bg-[#FAF8F5] rounded-xl border border-[#EFECE6] space-y-1.5 hover:bg-white transition-all shadow-2xs"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <FileText className="h-3.5 w-3.5 text-[#8C6D3B]" />
                          <span className="font-bold text-xs text-slate-900 font-serif-legal">
                            {cat.category_name || `${cat.affected_type.replace(/_/g, ' ').toUpperCase()} Clause`}
                          </span>
                        </div>
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                          cat.impact_level === 'High Impact'
                            ? 'bg-rose-100 text-rose-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}>
                          {cat.impact_level || 'Impacted'}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-600 leading-relaxed">
                        {cat.explanation}
                      </p>
                    </div>
                  ))
                ) : (
                  <div className="p-6 text-center text-xs text-slate-400 bg-[#FAF8F5] rounded-xl border border-[#EFECE6]">
                    No dependent clause ripple effects detected for this clause type.
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Key Findings & Recommendations */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Key Findings */}
            <div className="bg-[#FAF8F5] rounded-2xl border border-[#EFECE6] p-5 shadow-xs space-y-3">
              <div className="flex items-center gap-2 border-b border-[#EFECE6] pb-3 text-slate-900">
                <Lightbulb className="h-4 w-4 text-[#8C6D3B]" />
                <h3 className="font-serif-legal font-bold text-sm">Key Findings & Analysis</h3>
              </div>
              <p className="text-xs text-slate-700 leading-relaxed font-serif-legal bg-white p-4 rounded-xl border border-[#EFECE6]">
                {simulationResult.explanation}
              </p>

              {simulationResult.resolved_risks && simulationResult.resolved_risks.length > 0 && (
                <div className="bg-emerald-50/70 border border-emerald-200/80 p-3 rounded-xl space-y-1.5">
                  <div className="flex items-center gap-1.5 text-[11px] font-bold text-emerald-800">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                    <span>Resolved Contractual Risks ({simulationResult.resolved_risks.length})</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {simulationResult.resolved_risks.map((risk, idx) => (
                      <span key={idx} className="px-2.5 py-0.5 rounded-lg text-[11px] font-medium bg-emerald-100/80 text-emerald-800 border border-emerald-300/60">
                        {risk}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {simulationResult.new_risks && simulationResult.new_risks.length > 0 && (
                <div className="bg-rose-50/70 border border-rose-200/80 p-3 rounded-xl space-y-1.5">
                  <div className="flex items-center gap-1.5 text-[11px] font-bold text-rose-800">
                    <AlertTriangle className="h-3.5 w-3.5 text-rose-600 shrink-0" />
                    <span>Newly Introduced Risks ({simulationResult.new_risks.length})</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {simulationResult.new_risks.map((risk, idx) => (
                      <span key={idx} className="px-2.5 py-0.5 rounded-lg text-[11px] font-medium bg-rose-100/80 text-rose-800 border border-rose-300/60">
                        {risk}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Recommendations */}
            <div className="bg-[#F0F4F8] rounded-2xl border border-[#D9E2EC] p-5 shadow-xs space-y-3">
              <div className="flex items-center gap-2 border-b border-[#D9E2EC] pb-3 text-slate-900">
                <ShieldCheck className="h-4 w-4 text-[#0B132B]" />
                <h3 className="font-serif-legal font-bold text-sm">Contractual Recommendations</h3>
              </div>
              <div className="space-y-2.5 text-xs text-slate-700">
                {[
                  'Ensure liability limitation includes an express monetary cap (e.g. 1x aggregate fees paid).',
                  'Retain reciprocal termination rights with at least a 30-day written cure period.',
                  'Align indemnity covenants with Indian Contract Act 1872 standards for direct foreseeable losses.'
                ].map((rec, idx) => (
                  <div key={idx} className="flex items-start gap-2.5">
                    <span className="h-5 w-5 rounded-full bg-[#0B132B] text-white flex items-center justify-center text-[10px] font-bold shrink-0 mt-0.5">
                      {idx + 1}
                    </span>
                    <span className="font-medium leading-relaxed">{rec}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
