import { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { DisclaimerBanner } from '../components/DisclaimerBanner';
import { LoadingSpinner } from '../components/LoadingSpinner';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { api } from '../api/client';
import type { DocumentRiskResponse, ClauseInfo, RedFlagCard } from '../api/types';
import { ArrowRight, Sliders, AlertTriangle, ShieldX, ShieldAlert, CheckCircle2, Info, RefreshCw, FileDown } from 'lucide-react';

export function RiskDashboardPage() {
  const { documentId } = useParams<{ documentId: string }>();
  const [data, setData] = useState<DocumentRiskResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (!documentId) return;
    setLoading(true);
    api.getDocumentRisk(documentId)
      .then((res) => {
        setData(res);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to fetch document risk analysis.');
        setLoading(false);
      });
  }, [documentId]);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-full py-16 space-y-4">
        <LoadingSpinner size="lg" />
        <p className="text-slate-600 text-sm animate-pulse font-medium">
          Evaluating Document Risk Dimensions, Red Flags & Clause Rubric...
        </p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="max-w-4xl mx-auto p-6 bg-rose-50 border border-rose-200 rounded-xl text-rose-800 text-sm space-y-3">
        <h3 className="font-bold flex items-center gap-2 text-base">
          <AlertTriangle className="h-5 w-5" /> Error Loading Risk Analysis
        </h3>
        <p>{error || 'Unable to load risk breakdown.'}</p>
        <Link to="/upload" className="inline-flex items-center gap-1.5 font-semibold text-blue-600 hover:underline">
          &larr; Return to Document Upload
        </Link>
      </div>
    );
  }

  // NON-LEGAL DOCUMENT GATE
  if (data.legal_document === false || data.risk_band === 'NOT_APPLICABLE') {
    return (
      <div className="max-w-4xl mx-auto space-y-6 pb-12">
        <div className="bg-amber-50 border-2 border-amber-200 rounded-2xl p-8 text-slate-800 shadow-sm space-y-6">
          <div className="flex items-start gap-4">
            <div className="p-3 bg-amber-100 rounded-xl text-amber-700 shrink-0">
              <ShieldX className="h-8 w-8" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-amber-200 text-amber-800 uppercase tracking-wider">
                  Non-Legal Document Detected
                </span>
                <span className="text-xs text-slate-500 font-mono">ID: {documentId?.slice(0, 8)}</span>
              </div>
              <h2 className="text-2xl font-bold text-slate-900 mt-1">
                Legal Risk Analysis Not Applicable
              </h2>
              <p className="text-sm text-slate-600 mt-1 leading-relaxed">
                {data.explanation || 'This document does not contain enforceable legal contract clauses or binding statutory commitments.'}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 bg-white p-5 rounded-xl border border-amber-200 text-xs">
            <div>
              <div className="text-slate-400 font-medium uppercase text-[10px]">Detected Category</div>
              <div className="font-bold text-slate-800 text-sm mt-0.5 capitalize">
                {data.document_type ? data.document_type.replace(/_/g, ' ') : 'Non-Legal Document'}
              </div>
            </div>
            <div>
              <div className="text-slate-400 font-medium uppercase text-[10px]">Classification Confidence</div>
              <div className="font-bold text-slate-800 text-sm mt-0.5">
                {Math.round((data.confidence || 0.95) * 100)}%
              </div>
            </div>
            <div>
              <div className="text-slate-400 font-medium uppercase text-[10px]">Risk Score Status</div>
              <div className="font-bold text-emerald-600 text-sm mt-0.5 flex items-center gap-1">
                <CheckCircle2 className="h-4 w-4" /> NOT_APPLICABLE (0/100)
              </div>
            </div>
          </div>

          <div className="bg-amber-100/60 p-4 rounded-xl text-xs text-amber-900 space-y-1.5 border border-amber-200">
            <div className="font-semibold flex items-center gap-1.5">
              <Info className="h-4 w-4 text-amber-700 shrink-0" /> Why were risk scores omitted?
            </div>
            <p className="leading-relaxed text-amber-800 pl-5">
              LawLens' Risk Engine only scores documents containing legal rights, obligations, liability terms, or dispute mechanisms (such as Employment Contracts, Lease Agreements, NDAs, or Commercial Vendors). Scoring non-legal documents like fee receipts, invoices, or academic forms would generate misleading artificial risk ratings.
            </p>
          </div>

          <div className="flex justify-end pt-2">
            <Link
              to="/upload"
              className="bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold px-5 py-2.5 rounded-xl transition-colors inline-flex items-center gap-2 shadow-sm"
            >
              <RefreshCw className="h-4 w-4" /> Upload A Legal Contract
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const getBandColor = (band: string) => {
    switch (band) {
      case 'VERY_HIGH': return 'text-rose-700 bg-rose-100 border-rose-200';
      case 'HIGH': return 'text-orange-700 bg-orange-100 border-orange-200';
      case 'ELEVATED': return 'text-amber-700 bg-amber-100 border-amber-200';
      case 'MODERATE': return 'text-blue-700 bg-blue-100 border-blue-200';
      default: return 'text-emerald-700 bg-emerald-100 border-emerald-200';
    }
  };

  const getRedFlagSeverityBadge = (severity: string) => {
    switch (severity) {
      case 'CRITICAL': return 'bg-rose-600 text-white';
      case 'HIGH': return 'bg-orange-500 text-white';
      case 'MEDIUM': return 'bg-amber-500 text-white';
      default: return 'bg-blue-500 text-white';
    }
  };

  const getScoreBarColor = (score: number) => {
    if (score >= 80) return '#e11d48';
    if (score >= 60) return '#ea580c';
    if (score >= 40) return '#d97706';
    if (score >= 20) return '#2563eb';
    return '#059669';
  };

  const dimensionChartData = [
    { name: 'Financial', score: data.dimensions?.financial_exposure || 0 },
    { name: 'Termination', score: data.dimensions?.termination || 0 },
    { name: 'Liability', score: data.dimensions?.liability || 0 },
    { name: 'Ambiguity', score: data.dimensions?.ambiguity || 0 },
    { name: 'Missing Protection', score: data.dimensions?.missing_protections || 0 },
    { name: 'Temporal Consistency', score: data.dimensions?.temporal_consistency || 0 },
  ];

  const formattedDocType = (data.document_type || 'Contract').replace(/_/g, ' ');

  const handleDownloadReport = async () => {
    if (!documentId || downloading) return;
    setDownloading(true);
    try {
      await api.downloadReport(documentId);
    } catch (err: any) {
      alert(err.message || 'Failed to download report.');
    } finally {
      setDownloading(false);
    }
  };

  // Filter clauses: only show ELEVATED, HIGH, VERY_HIGH in risk section
  const riskBearingClauses = data.clauses.filter(
    (c) => c.risk_band === 'ELEVATED' || c.risk_band === 'HIGH' || c.risk_band === 'VERY_HIGH'
  );

  return (
    <div className="max-w-6xl mx-auto space-y-8 pb-12">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 pb-6">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-3xl font-bold text-slate-900">Document Risk Dashboard</h2>
            <span className="text-xs px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-600 font-mono">
              ID: {documentId?.slice(0, 8)}
            </span>
          </div>
          <p className="text-slate-500 text-sm mt-1 flex items-center gap-2">
            <span>Detected Document Type:</span>
            <span className="font-semibold text-slate-800 bg-slate-100 px-2 py-0.5 rounded capitalize">
              {formattedDocType}
            </span>
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={handleDownloadReport}
            disabled={downloading}
            className="inline-flex items-center gap-2 bg-[#1E3A5F] hover:bg-[#15304F] text-white text-sm font-semibold px-5 py-2.5 rounded-xl transition-colors shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <FileDown className="h-4 w-4" />
            {downloading ? 'Annotating Contract...' : 'Download Annotated Contract (PDF)'}
          </button>
          <div className="flex items-center gap-4 bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
            <div className="text-right">
              <div className="text-xs font-semibold uppercase text-slate-400">Overall Risk Score</div>
              <div className="text-3xl font-black text-slate-900">
                {data.overall_score}<span className="text-sm font-normal text-slate-400">/100</span>
              </div>
            </div>
            <div className={`px-4 py-2 rounded-xl text-xs font-bold border uppercase tracking-wider ${getBandColor(data.risk_band)}`}>
              {data.risk_band.replace(/_/g, ' ')}
            </div>
          </div>
        </div>
      </div>

      {/* Canonical Counts Summary */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <div className="bg-white p-3 rounded-xl border border-slate-200 text-center">
          <div className="text-xs text-slate-500 font-medium">Clauses Extracted</div>
          <div className="text-2xl font-bold text-slate-900">{data.total_extracted_clauses ?? data.clauses.length}</div>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200 text-center">
          <div className="text-xs text-slate-500 font-medium">Risk-Bearing</div>
          <div className="text-2xl font-bold text-orange-600">{data.risk_bearing_clauses_count ?? riskBearingClauses.length}</div>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200 text-center">
          <div className="text-xs text-slate-500 font-medium">Red Flags</div>
          <div className="text-2xl font-bold text-rose-600">{data.red_flags_count ?? (data.red_flags?.length || 0)}</div>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200 text-center">
          <div className="text-xs text-slate-500 font-medium">High Risk</div>
          <div className="text-2xl font-bold text-red-600">{(data.high_risk_count ?? 0) + (data.critical_risk_count ?? 0)}</div>
        </div>
        <div className="bg-white p-3 rounded-xl border border-slate-200 text-center">
          <div className="text-xs text-slate-500 font-medium">Low/Moderate</div>
          <div className="text-2xl font-bold text-emerald-600">{(data.low_risk_count ?? 0) + (data.moderate_risk_count ?? 0)}</div>
        </div>
      </div>

      {data.scoring_explanation && (
        <div className="bg-slate-50 border border-slate-200 rounded-xl p-3 text-xs text-slate-600 flex items-start gap-2 shadow-sm">
          <Info className="h-4 w-4 text-blue-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold text-slate-800">Scoring Methodology & Evidence Calibration: </span>
            {data.scoring_explanation}
          </div>
        </div>
      )}

      <DisclaimerBanner disclaimer={data.disclaimer} />

      {/* Red Flags Section (if present) */}
      {data.red_flags && data.red_flags.length > 0 && (
        <div className="space-y-4">
          <div className="flex items-center gap-2 text-rose-700 font-bold text-lg">
            <ShieldAlert className="h-5 w-5" />
            <h3>Identified Legal Red Flags ({data.red_flags.length})</h3>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.red_flags.map((flag: RedFlagCard, idx: number) => (
              <div key={idx} className="bg-white border-2 border-rose-100 hover:border-rose-200 rounded-2xl p-5 shadow-sm space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="font-bold text-slate-900 text-sm">
                    {flag.clause_title || `Clause Red Flag #${idx + 1}`}
                  </div>
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase tracking-wider ${getRedFlagSeverityBadge(flag.severity)}`}>
                    {flag.severity}
                  </span>
                </div>

                <div className="text-xs text-rose-800 font-medium bg-rose-50 p-2.5 rounded-lg border border-rose-100">
                  <span className="font-bold">Concern:</span> {flag.concern || flag.why_flagged}
                </div>

                {flag.evidence && (
                  <p className="text-xs text-slate-700 italic bg-slate-50 p-2.5 rounded border border-slate-200">
                    "{flag.evidence}"
                  </p>
                )}

                <div className="text-xs space-y-1 text-slate-600">
                  <p><span className="font-semibold text-slate-800">Legal Context:</span> {flag.legal_context}</p>
                  <p><span className="font-semibold text-slate-800">Targeted Recommendation:</span> {flag.recommendation || flag.what_to_check}</p>
                </div>

                <div className="pt-1 flex justify-end">
                  <Link
                    to={`/simulator/${documentId}?clause=${flag.clause_id}`}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-800 hover:underline"
                  >
                    <Sliders className="h-3.5 w-3.5" /> Modify & Re-simulate Risk <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Grid Layout: Dimensions & Segmented Clauses */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Risk Dimensions Chart */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col justify-between">
          <div>
            <h3 className="text-lg font-bold text-slate-900 mb-1">Risk Dimensions Breakdown</h3>
            <p className="text-xs text-slate-500 mb-6">Weighted rubric across 6 critical legal risk dimensions.</p>
          </div>

          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dimensionChartData} layout="vertical" margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
                <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 12, fill: '#64748b' }} />
                <YAxis dataKey="name" type="category" width={130} tick={{ fontSize: 12, fill: '#334155' }} />
                <Tooltip
                  formatter={(value: any) => [`${value}/100`, 'Risk Score']}
                  contentStyle={{ borderRadius: '8px', fontSize: '12px' }}
                />
                <Bar dataKey="score" radius={[0, 6, 6, 0]}>
                  {dimensionChartData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={getScoreBarColor(entry.score)} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Risk-Bearing Clauses Card */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-bold text-slate-900">
              Risk-Bearing Clauses ({riskBearingClauses.length})
            </h3>
            <span className="text-xs font-medium text-slate-500">Elevated / High / Critical Only</span>
          </div>

          <div className="flex-1 overflow-y-auto max-h-[420px] space-y-3.5 pr-2">
            {riskBearingClauses.length === 0 && (
              <div className="text-sm text-emerald-700 bg-emerald-50 p-4 rounded-xl border border-emerald-200 flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4" /> No elevated or high-risk clauses detected.
              </div>
            )}
            {riskBearingClauses.map((clause: ClauseInfo, index: number) => {
              const formattedClauseType = clause.clause_type
                ? clause.clause_type.replace(/_/g, ' ')
                : `Clause ${index + 1}`;

              return (
                <div key={clause.clause_id} className="p-4 rounded-xl border border-slate-200 bg-slate-50 hover:bg-white transition-colors space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold px-2.5 py-0.5 rounded-md bg-slate-200 text-slate-800 capitalize">
                        {formattedClauseType}
                      </span>
                      <span className={`text-[11px] font-bold px-2 py-0.5 rounded border ${getBandColor(clause.risk_band)}`}>
                        {clause.risk_score}/100 {clause.risk_band}
                      </span>
                      <span className="text-[10px] text-slate-400 font-mono">
                        Pg {clause.page_number ?? 1}, Ln {clause.line_number ?? 1}
                      </span>
                    </div>

                    <Link
                      to={`/simulator/${documentId}?clause=${clause.clause_id}`}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-800 hover:underline"
                    >
                      <Sliders className="h-3.5 w-3.5" /> Simulate Edit <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>

                  <p className="text-xs text-slate-800 italic leading-relaxed bg-white p-2.5 rounded border border-slate-200 font-mono">
                    "{clause.text}"
                  </p>

                  <p className="text-[11px] text-slate-600 font-medium">
                    <span className="font-bold text-slate-700">Rationale:</span> {clause.why}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* All Clauses Section (full list) */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-bold text-slate-900">All Analyzed Clauses ({data.clauses.length})</h3>
          <span className="text-xs font-medium text-slate-500">Complete clause list sorted by position</span>
        </div>
        <div className="overflow-y-auto max-h-[500px] space-y-3 pr-2">
          {data.clauses.map((clause: ClauseInfo, index: number) => {
            const formattedClauseType = clause.clause_type
              ? clause.clause_type.replace(/_/g, ' ')
              : `Clause ${index + 1}`;

            return (
              <div key={clause.clause_id} className="p-4 rounded-xl border border-slate-200 bg-slate-50 hover:bg-white transition-colors space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold px-2.5 py-0.5 rounded-md bg-slate-200 text-slate-800 capitalize">
                      {formattedClauseType}
                    </span>
                    <span className={`text-[11px] font-bold px-2 py-0.5 rounded border ${getBandColor(clause.risk_band)}`}>
                      {clause.risk_score}/100 {clause.risk_band}
                    </span>
                    <span className="text-[10px] text-slate-400 font-mono">
                      Pg {clause.page_number ?? 1}, Ln {clause.line_number ?? 1}
                    </span>
                  </div>

                  <Link
                    to={`/simulator/${documentId}?clause=${clause.clause_id}`}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-800 hover:underline"
                  >
                    <Sliders className="h-3.5 w-3.5" /> Simulate <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>

                <p className="text-xs text-slate-800 italic leading-relaxed bg-white p-2.5 rounded border border-slate-200 font-mono">
                  "{clause.text}"
                </p>

                <p className="text-[11px] text-slate-600 font-medium">
                  <span className="font-bold text-slate-700">Rationale:</span> {clause.why}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
