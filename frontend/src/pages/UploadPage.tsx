import { useState } from 'react';
import { Link } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import {
  UploadCloud, FileText, CheckCircle2, ChevronRight,
  AlertTriangle, BookOpen, ShieldX, Sliders, RefreshCw, Loader2,
  ShieldAlert, Flag, FileDown
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import type { DocumentRiskResponse } from '../api/types';

export function UploadPage() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isNoContentError, setIsNoContentError] = useState(false);
  const [rejectedFilename, setRejectedFilename] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [activeClauseFilter, setActiveClauseFilter] = useState<string>('all');
  const [downloading, setDownloading] = useState(false);

  // REAL dynamic document analysis state
  const [analyzedDoc, setAnalyzedDoc] = useState<DocumentRiskResponse | null>(null);

  const handleDownloadReport = async () => {
    if (!analyzedDoc?.document_id || downloading) return;
    setDownloading(true);
    try {
      await api.downloadReport(analyzedDoc.document_id);
    } catch (err: any) {
      alert(err.message || 'Failed to download report.');
    } finally {
      setDownloading(false);
    }
  };

  const uploadFile = async (file: File) => {
    setLoading(true);
    setError(null);
    setIsNoContentError(false);
    setRejectedFilename(null);

    try {
      // 1. Upload file to backend OCR & Clause segmentation pipeline
      const uploadRes = await api.uploadDocument(file);
      
      // 2. Retrieve actual calculated risk response from backend
      const riskRes = await api.getDocumentRisk(uploadRes.document_id);

      // Attach filename & page count from upload response if missing
      setAnalyzedDoc({
        ...riskRes,
        filename: uploadRes.filename || file.name,
        page_count: uploadRes.page_count || 1,
      });
    } catch (err: any) {
      if (err instanceof ApiError && err.status === 400) {
        setIsNoContentError(true);
        setRejectedFilename(file.name);
      } else {
        setError(err.message || 'Failed to process and analyze the uploaded document.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      uploadFile(e.target.files[0]);
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      uploadFile(e.dataTransfer.files[0]);
    }
  };

  const resetUpload = () => {
    setAnalyzedDoc(null);
    setError(null);
    setIsNoContentError(false);
    setRejectedFilename(null);
    setActiveClauseFilter('all');
  };

  const getScoreColor = (val: number) => {
    if (val >= 60) return 'bg-[#E11D48] text-white';
    if (val >= 40) return 'bg-[#EA580C] text-white';
    if (val >= 25) return 'bg-[#D97706] text-white';
    return 'bg-[#059669] text-white';
  };

  const getScoreBarColor = (val: number) => {
    if (val >= 60) return 'bg-[#E11D48]';
    if (val >= 40) return 'bg-[#EA580C]';
    if (val >= 25) return 'bg-[#D97706]';
    return 'bg-[#059669]';
  };

  // Filter to show ONLY Moderate and High risk clauses (exclude LOW risk clauses)
  const highAndModerateClauses = analyzedDoc?.clauses?.filter((c) => {
    return c.risk_band !== 'LOW' && c.risk_band !== 'NOT_APPLICABLE' && c.risk_score > 20;
  }) || [];

  const filteredClauses = highAndModerateClauses.filter((c) => {
    if (activeClauseFilter === 'all') return true;
    return c.clause_type === activeClauseFilter;
  });

  const clauseTypes = Array.from(new Set(highAndModerateClauses.map(c => c.clause_type)));

  return (
    <div className="flex flex-col w-full max-w-[1600px] mx-auto min-h-[calc(100vh-4rem)] space-y-6">
      {/* Page Header */}
      <div className="flex items-start justify-between pb-4 border-b border-[#EFECE6]">
        <div className="flex items-start gap-4">
          <div className="h-12 w-12 rounded-2xl bg-[#F6F1E7] border border-[#E2D5B7] flex items-center justify-center text-[#8C6D3B] shrink-0 shadow-2xs">
            <FileText className="h-7 w-7" />
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-2xl font-bold font-serif-legal text-slate-900 tracking-tight">
                Document Analysis
              </h1>
              <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-[#F6F1E7] text-[#8C6D3B] border border-[#E2D5B7]">
                Clause Extraction & Risk Engine
              </span>
            </div>
            <p className="text-xs text-slate-500 font-medium mt-1">
              Upload legal agreements, contracts, or notices to extract clauses, evaluate multi-dimensional risk scores, and inspect red flags.
            </p>
          </div>
        </div>

        {analyzedDoc && (
          <div className="flex items-center gap-3">
            <button
              onClick={handleDownloadReport}
              disabled={downloading}
              className="px-5 py-2.5 bg-[#1E3A5F] hover:bg-[#15304F] text-white rounded-xl text-xs font-bold flex items-center gap-2 transition-all shadow-sm hover:shadow-md cursor-pointer disabled:opacity-50"
            >
              <FileDown className="h-4 w-4 text-[#C9A84C]" />
              <span>{downloading ? 'Annotating Contract...' : 'Download Annotated Contract (PDF)'}</span>
            </button>
            <button
              onClick={resetUpload}
              className="px-4 py-2.5 bg-[#8C6D3B] hover:bg-[#785B28] text-white rounded-xl text-xs font-semibold flex items-center gap-2 transition-colors shadow-xs cursor-pointer"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Upload Another Document</span>
            </button>
          </div>
        )}
      </div>

      {/* ERROR / REJECTION STATE */}
      {isNoContentError && (
        <div className="bg-[#FFF5F5] border-2 border-dashed border-[#FEB2B2] rounded-2xl p-8 text-center space-y-4 max-w-2xl mx-auto shadow-xs">
          <ShieldX className="h-10 w-10 text-rose-500 mx-auto" />
          <div>
            <h3 className="font-bold text-slate-900 text-sm">No Legal Content Detected</h3>
            <p className="text-xs text-rose-600 mt-1">
              The uploaded file <span className="font-semibold">"{rejectedFilename}"</span> does not contain recognizable legal text or enforceable agreement terms.
            </p>
          </div>
          <button
            onClick={resetUpload}
            className="px-5 py-2.5 bg-[#8C6D3B] hover:bg-[#785B28] text-white text-xs font-semibold rounded-xl inline-flex items-center gap-2 cursor-pointer shadow-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            <span>Try Another Document</span>
          </button>
        </div>
      )}

      {/* GENERIC ERROR DISPLAY */}
      {error && !isNoContentError && (
        <div className="p-4 bg-rose-50 border border-rose-200 text-rose-700 text-xs rounded-xl flex items-center gap-2 max-w-3xl mx-auto">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* 1. INITIAL UPLOAD ZONE (Rendered when no document is currently uploaded) */}
      {!analyzedDoc && !isNoContentError && (
        <div className="max-w-4xl mx-auto w-full space-y-6 pt-4">
          <div
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            className={`border-2 border-dashed rounded-3xl p-16 text-center transition-all bg-white shadow-xs space-y-5 ${
              isDragging
                ? 'border-[#8C6D3B] bg-[#F6F1E7]/50 scale-[1.01]'
                : 'border-[#E2D5B7] hover:border-[#8C6D3B]'
            }`}
          >
            {loading ? (
              <div className="flex flex-col items-center justify-center py-8 space-y-4">
                <Loader2 className="h-12 w-12 text-[#8C6D3B] animate-spin" />
                <h3 className="font-bold text-slate-900 text-base font-serif-legal">Processing & Analyzing Legal Document...</h3>
                <p className="text-xs text-slate-500 max-w-md leading-relaxed">
                  Executing PyMuPDF text extraction, legal gate classification, numbered clause segmentation, and multi-dimensional risk rubric evaluation.
                </p>
              </div>
            ) : (
              <>
                <div className="h-20 w-20 rounded-full bg-[#F6F1E7] text-[#8C6D3B] flex items-center justify-center mx-auto mb-2 shadow-2xs">
                  <UploadCloud className="h-10 w-10" />
                </div>
                <div className="space-y-1.5">
                  <h3 className="font-bold text-lg font-serif-legal text-slate-900">
                    Drag and drop your legal contract or agreement here
                  </h3>
                  <p className="text-xs text-slate-500 max-w-md mx-auto leading-relaxed">
                    Supported formats: PDF, DOCX, DOC, and TXT files (Up to 15MB). Scanned PDFs are OCR processed automatically.
                  </p>
                </div>

                <div className="pt-3">
                  <label className="inline-flex items-center gap-2.5 px-8 py-3.5 bg-[#8C6D3B] hover:bg-[#785B28] text-white rounded-xl text-xs font-bold cursor-pointer transition-all shadow-md hover:shadow-lg">
                    <FileText className="h-4.5 w-4.5" />
                    <span>Choose File</span>
                    <input
                      type="file"
                      className="hidden"
                      accept=".pdf,.doc,.docx,.txt"
                      onChange={handleFileChange}
                    />
                  </label>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* 2. DYNAMIC ANALYZED DOCUMENT VIEW (Full Viewport, Balanced Columns) */}
      {analyzedDoc && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Main Column (8 cols) */}
          <div className="lg:col-span-8 space-y-6">
            {/* Status & File Banner */}
            <div className="p-4 bg-white rounded-2xl border border-[#EFECE6] shadow-xs flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="h-11 w-11 rounded-xl bg-[#F6F1E7] text-[#8C6D3B] flex items-center justify-center font-bold text-xs uppercase shrink-0 border border-[#E2D5B7]">
                  {analyzedDoc.filename?.split('.').pop() || 'DOC'}
                </div>
                <div>
                  <h3 className="font-bold text-sm text-slate-900 font-serif-legal">
                    {analyzedDoc.filename}
                  </h3>
                  <p className="text-[11px] text-slate-500">
                    Category: <span className="font-medium text-slate-700 capitalize">{analyzedDoc.document_type || 'Legal Contract'}</span> • {analyzedDoc.page_count || 1} pages • {analyzedDoc.clauses?.length || 0} clauses extracted
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <button
                  onClick={handleDownloadReport}
                  disabled={downloading}
                  className="px-3.5 py-1.5 bg-[#1E3A5F] hover:bg-[#15304F] text-white text-xs font-semibold rounded-xl inline-flex items-center gap-1.5 transition-colors shadow-2xs disabled:opacity-50 cursor-pointer"
                >
                  <FileDown className="h-3.5 w-3.5 text-[#C9A84C]" />
                  <span>{downloading ? 'Annotating...' : 'Download Annotated Contract (PDF)'}</span>
                </button>
                <div className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                  <span className="text-xs font-semibold text-emerald-700">Analysis Complete</span>
                </div>
              </div>
            </div>

            {/* Document Risk Analysis Card */}
            <div className="bg-white rounded-2xl border border-[#EFECE6] p-6 shadow-xs space-y-6">
              <div className="flex items-start justify-between border-b border-[#EFECE6] pb-4">
                <div>
                  <h3 className="font-serif-legal font-bold text-lg text-slate-900">Document Risk Analysis</h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Aggregated rubric assessment grounded in Indian Contract Law and standard commercial practice.
                  </p>
                </div>

                <div className="bg-[#FAF8F5] border border-[#EFECE6] px-5 py-2.5 rounded-2xl text-right shrink-0">
                  <div className="text-[10px] font-bold uppercase text-slate-400 tracking-wider">OVERALL RISK SCORE</div>
                  <div className="flex items-center justify-end gap-2 mt-0.5">
                    <span className="text-2xl font-bold font-serif-legal text-slate-900">
                      {analyzedDoc.overall_score}<span className="text-xs text-slate-400 font-normal">/100</span>
                    </span>
                    <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${getScoreColor(analyzedDoc.overall_score)}`}>
                      {analyzedDoc.risk_band?.replace(/_/g, ' ') || 'MODERATE'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Risk Breakdown Progress Bars */}
              <div className="space-y-4">
                <h4 className="font-bold text-xs text-slate-900 font-serif-legal uppercase tracking-wider">
                  Risk Dimensions Breakdown
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  {[
                    { label: 'Financial Exposure', score: analyzedDoc.dimensions?.financial_exposure || 0 },
                    { label: 'Termination Risk', score: analyzedDoc.dimensions?.termination || 0 },
                    { label: 'Liability Risk', score: analyzedDoc.dimensions?.liability || 0 },
                    { label: 'Ambiguity Risk', score: analyzedDoc.dimensions?.ambiguity || 0 },
                    { label: 'Missing Protections', score: analyzedDoc.dimensions?.missing_protections || 0 },
                    { label: 'Temporal Consistency', score: analyzedDoc.dimensions?.temporal_consistency || 0 }
                  ].map((dim, i) => (
                    <div key={i} className="space-y-1.5 bg-[#FAF8F5] p-3 rounded-xl border border-[#EFECE6]">
                      <div className="flex justify-between text-[11px] font-medium">
                        <span className="text-slate-700 font-semibold">{dim.label}</span>
                        <span className="font-bold text-slate-900">{dim.score}/100</span>
                      </div>
                      <div className="h-2 w-full bg-white border border-[#EFECE6] rounded-full overflow-hidden">
                        <div className={`h-full ${getScoreBarColor(dim.score)} rounded-full transition-all`} style={{ width: `${dim.score}%` }}></div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Red Flag Cards (If detected) */}
            {analyzedDoc.red_flags && analyzedDoc.red_flags.length > 0 && (
              <div className="bg-white rounded-2xl border border-[#EFECE6] p-6 shadow-xs space-y-4">
                <div className="flex items-center gap-2 border-b border-[#EFECE6] pb-3 text-slate-900">
                  <ShieldAlert className="h-5 w-5 text-rose-600" />
                  <h3 className="font-serif-legal font-bold text-base">
                    Detected Legal Red Flags ({analyzedDoc.red_flags.length})
                  </h3>
                </div>
                <div className="space-y-3">
                  {analyzedDoc.red_flags.map((flag, idx) => (
                    <div key={idx} className="p-4 bg-rose-50/60 border border-rose-200 rounded-xl space-y-2">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <Flag className="h-4 w-4 text-rose-600" />
                          <h4 className="font-bold text-xs text-rose-950 font-serif-legal">{flag.clause_title}</h4>
                        </div>
                        <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-200 text-rose-900 uppercase">
                          {flag.severity} Severity
                        </span>
                      </div>
                      <p className="text-xs text-rose-900 font-medium">{flag.why_flagged}</p>
                      <p className="text-[11px] text-slate-600 italic border-l-2 border-rose-300 pl-3">
                        "{flag.evidence}"
                      </p>
                      {flag.what_to_check && (
                        <div className="text-[11px] text-slate-700 pt-1">
                          <span className="font-semibold text-rose-900">Recommendation:</span> {flag.what_to_check}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Segmented Clauses Detail List */}
            <div className="bg-white rounded-2xl border border-[#EFECE6] p-6 shadow-xs space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#EFECE6] pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="font-serif-legal font-bold text-base text-slate-900">
                      Identified Risk Clauses ({filteredClauses.length})
                    </h3>
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-[#FFF7ED] text-[#C05621] border border-[#FEEBC8]">
                      Moderate & High Risk Only
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Showing clauses with elevated legal risk. Low risk clauses are hidden for focused review. Click "Simulate Edit" to test amendments.
                  </p>
                </div>

                {/* Filter buttons */}
                {clauseTypes.length > 1 && (
                  <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
                    <button
                      onClick={() => setActiveClauseFilter('all')}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold transition-all cursor-pointer ${
                        activeClauseFilter === 'all'
                          ? 'bg-[#0B132B] text-white shadow-2xs'
                          : 'bg-[#FAF8F5] text-slate-600 hover:bg-[#F6F1E7]'
                      }`}
                    >
                      All ({highAndModerateClauses.length})
                    </button>
                    {clauseTypes.map((type) => (
                      <button
                        key={type}
                        onClick={() => setActiveClauseFilter(type)}
                        className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold capitalize transition-all cursor-pointer ${
                          activeClauseFilter === type
                            ? 'bg-[#0B132B] text-white shadow-2xs'
                            : 'bg-[#FAF8F5] text-slate-600 hover:bg-[#F6F1E7]'
                        }`}
                      >
                        {type.replace(/_/g, ' ')}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <div className="space-y-4">
                {filteredClauses.length > 0 ? (
                  filteredClauses.map((clause, idx) => (
                    <div key={clause.clause_id || idx} className="p-4 rounded-xl border border-[#EFECE6] bg-[#FAF8F5] space-y-3 hover:border-[#E2D5B7] transition-all">
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold px-2.5 py-0.5 rounded-md bg-white text-slate-800 border border-[#EFECE6] font-serif-legal capitalize">
                            {clause.clause_type?.replace(/_/g, ' ') || `Clause ${idx + 1}`}
                          </span>
                          <span className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full ${getScoreColor(clause.risk_score)}`}>
                            {clause.risk_score}/100 {clause.risk_band}
                          </span>
                        </div>

                        <Link
                          to={`/simulator/${analyzedDoc.document_id}?clause=${clause.clause_id}`}
                          className="inline-flex items-center gap-1.5 px-3 py-1 bg-[#8C6D3B] hover:bg-[#785B28] text-white text-xs font-semibold rounded-lg transition-colors shadow-2xs"
                        >
                          <Sliders className="h-3.5 w-3.5" />
                          <span>Simulate Edit</span>
                        </Link>
                      </div>

                      <p className="text-xs text-slate-800 font-mono leading-relaxed bg-white p-3.5 rounded-lg border border-[#EFECE6]">
                        "{clause.text}"
                      </p>

                      {clause.why && (
                        <p className="text-[11px] text-slate-600">
                          <span className="font-bold text-slate-800">Rationale:</span> {clause.why}
                        </p>
                      )}

                      {/* Location in original document */}
                      <div className="flex items-center gap-3 pt-1 border-t border-[#EFECE6] text-[11px] text-slate-500 font-medium">
                        <span className="inline-flex items-center gap-1 text-[#8C6D3B] font-semibold">
                          <FileText className="h-3.5 w-3.5" />
                          <span>Document Location:</span>
                        </span>
                        <span>Page {clause.page_number || 1}</span>
                        <span>•</span>
                        <span>Line {clause.line_number || 1}</span>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="p-8 text-center text-xs text-slate-500 bg-[#FAF8F5] rounded-xl border border-[#EFECE6] space-y-2">
                    <CheckCircle2 className="h-8 w-8 text-emerald-600 mx-auto" />
                    <p className="font-bold text-slate-700">No Moderate or High Risk Clauses Detected</p>
                    <p className="text-slate-400">All extracted clauses fell within standard low-risk boundaries.</p>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Right Side Column (4 cols) */}
          <div className="lg:col-span-4 space-y-6">
            {/* Quick Action Simulator Card */}
            <Link
              to={`/simulator/${analyzedDoc.document_id}?clause=${analyzedDoc.clauses?.[0]?.clause_id || 'clause_1'}`}
              className="block p-5 rounded-2xl bg-gradient-to-r from-[#0B132B] to-[#1E293B] text-white border border-[#C09858]/40 shadow-xs hover:border-[#C09858] transition-all group"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-xl bg-[#C09858] text-white flex items-center justify-center font-bold">
                    <Sliders className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="font-serif-legal font-bold text-sm text-amber-100">
                      Counterfactual Simulator
                    </div>
                    <div className="text-[11px] text-slate-300">
                      Test "what if" edits & risk score deltas
                    </div>
                  </div>
                </div>
                <ChevronRight className="h-5 w-5 text-amber-200 group-hover:translate-x-1 transition-transform" />
              </div>
            </Link>

            {/* Document Details Card */}
            <div className="bg-white rounded-2xl border border-[#EFECE6] p-5 shadow-xs space-y-4">
              <div className="flex items-center gap-2 border-b border-[#EFECE6] pb-3 text-slate-900">
                <FileText className="h-4 w-4 text-[#8C6D3B]" />
                <h3 className="font-serif-legal font-bold text-sm">Document Information</h3>
              </div>
              <div className="space-y-3 text-xs">
                <div className="flex justify-between items-center py-1 border-b border-[#FAF8F5]">
                  <span className="text-slate-500 font-medium">File Name</span>
                  <span className="font-bold text-slate-900 truncate max-w-[200px]">{analyzedDoc.filename}</span>
                </div>
                <div className="flex justify-between items-center py-1 border-b border-[#FAF8F5]">
                  <span className="text-slate-500 font-medium">Category</span>
                  <span className="font-bold text-slate-900 capitalize">{analyzedDoc.document_type || 'Contract'}</span>
                </div>
                <div className="flex justify-between items-center py-1 border-b border-[#FAF8F5]">
                  <span className="text-slate-500 font-medium">Total Pages</span>
                  <span className="font-bold text-slate-900">{analyzedDoc.page_count || 1} pages</span>
                </div>
                <div className="flex justify-between items-center py-1 border-b border-[#FAF8F5]">
                  <span className="text-slate-500 font-medium">Legal Status</span>
                  <span className="font-bold text-emerald-600">CONFIRMED LEGAL CONTRACT</span>
                </div>
              </div>
            </div>

            {/* Explanation / Summary Card */}
            {analyzedDoc.explanation && (
              <div className="bg-white rounded-2xl border border-[#EFECE6] p-5 shadow-xs space-y-3">
                <div className="flex items-center gap-2 border-b border-[#EFECE6] pb-3 text-slate-900">
                  <BookOpen className="h-4 w-4 text-[#8C6D3B]" />
                  <h3 className="font-serif-legal font-bold text-sm">Summary & Rationale</h3>
                </div>
                <div className="text-xs text-slate-600 leading-relaxed italic bg-[#FAF8F5] p-3.5 rounded-xl border border-[#EFECE6]">
                  <ReactMarkdown>{analyzedDoc.explanation}</ReactMarkdown>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
