import {
  Scale, FileText, Settings, Target, AlertTriangle, Database,
  ArrowRight, ShieldCheck, CheckCircle2, Users, BookOpen
} from 'lucide-react';

export function AboutPage() {
  return (
    <div className="flex flex-col w-full max-w-[1600px] mx-auto min-h-[calc(100vh-4rem)] space-y-6">
      {/* Page Header */}
      <div className="flex items-start justify-between pb-4 border-b border-[#EFECE6] relative overflow-hidden">
        <div className="flex items-start gap-4">
          <div className="h-12 w-12 rounded-2xl bg-[#F6F1E7] border border-[#E2D5B7] flex items-center justify-center text-[#8C6D3B] shrink-0 shadow-2xs">
            <Scale className="h-7 w-7" />
          </div>
          <div>
            <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">ABOUT</div>
            <h1 className="text-3xl font-bold font-serif-legal text-slate-900 tracking-tight">
              About LawLens
            </h1>
            <p className="text-xs text-slate-500 font-medium mt-1 max-w-2xl leading-relaxed">
              Explainable AI for Indian Legal Intelligence. Helping legal professionals and individuals analyze documents, assess risks, find relevant legal citations, and simulate how contract modifications impact legal exposure.
            </p>
          </div>
        </div>

        {/* Top Right Grounding Badge */}
        <div className="flex items-center gap-3 shrink-0 pt-1">
          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#F6F1E7] text-[#7A5B27] text-xs font-semibold border border-[#E7DBC7] shadow-2xs">
            <ShieldCheck className="h-4 w-4 text-[#8C6D3B]" />
            <span>Citation Grounding</span>
          </div>
        </div>
      </div>

      {/* Main Grid Section */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column (7 cols) */}
        <div className="lg:col-span-7 space-y-6">
          {/* What it does Card */}
          <div className="bg-white rounded-2xl border border-[#EFECE6] p-6 shadow-xs space-y-4">
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-xl bg-[#F6F1E7] text-[#8C6D3B] flex items-center justify-center shrink-0">
                <FileText className="h-5 w-5" />
              </div>
              <h2 className="font-serif-legal font-bold text-xl text-slate-900 relative after:content-[''] after:block after:w-12 after:h-0.5 after:bg-[#8C6D3B] after:mt-1">
                What it does
              </h2>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">
              LawLens is an explainable AI legal-intelligence platform designed specifically for Indian law. It helps legal professionals and individuals analyze documents for risks, find relevant legal citations, and simulate how contract modifications might impact their legal exposure.
            </p>
          </div>

          {/* How it works Card */}
          <div className="bg-white rounded-2xl border border-[#EFECE6] p-6 shadow-xs space-y-6">
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-xl bg-[#F6F1E7] text-[#8C6D3B] flex items-center justify-center shrink-0">
                <Settings className="h-5 w-5" />
              </div>
              <h2 className="font-serif-legal font-bold text-xl text-slate-900 relative after:content-[''] after:block after:w-12 after:h-0.5 after:bg-[#8C6D3B] after:mt-1">
                How it works
              </h2>
            </div>

            <p className="text-xs text-slate-600 leading-relaxed">
              LawLens combines state-of-the-art natural language processing with a curated corpus of Indian laws (including the new BNS, BSA, and BNSS frameworks) and Supreme Court judgments. It provides highly contextualized, citation-backed insights.
            </p>

            {/* 3 Steps Workflow */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-center">
              <div className="bg-[#FAF8F5] border border-[#EFECE6] rounded-xl p-4 space-y-2 text-center relative group">
                <div className="h-8 w-8 rounded-lg bg-white border border-[#EFECE6] text-[#8C6D3B] flex items-center justify-center mx-auto">
                  <FileText className="h-4 w-4" />
                </div>
                <div className="font-bold text-xs text-slate-900 font-serif-legal">1. Understand</div>
                <p className="text-[11px] text-slate-500 leading-snug">
                  Analyze your query or document using advanced language processing.
                </p>
              </div>

              <div className="hidden md:flex items-center justify-center text-slate-300">
                <ArrowRight className="h-4 w-4" />
              </div>

              <div className="bg-[#FAF8F5] border border-[#EFECE6] rounded-xl p-4 space-y-2 text-center relative group">
                <div className="h-8 w-8 rounded-lg bg-[#0B132B] text-white flex items-center justify-center mx-auto">
                  <FileText className="h-4 w-4" />
                </div>
                <div className="font-bold text-xs text-slate-900 font-serif-legal">2. Retrieve</div>
                <p className="text-[11px] text-slate-500 leading-snug">
                  Find relevant provisions from Indian laws (BNS, BSA, BNSS) and Supreme Court precedents.
                </p>
              </div>

              <div className="hidden md:flex items-center justify-center text-slate-300">
                <ArrowRight className="h-4 w-4" />
              </div>

              <div className="bg-[#FAF8F5] border border-[#EFECE6] rounded-xl p-4 space-y-2 text-center relative group">
                <div className="h-8 w-8 rounded-lg bg-emerald-100 text-emerald-700 flex items-center justify-center mx-auto">
                  <Scale className="h-4 w-4" />
                </div>
                <div className="font-bold text-xs text-slate-900 font-serif-legal">3. Explain</div>
                <p className="text-[11px] text-slate-500 leading-snug">
                  Provide contextualized, citation-backed insights with clear reasoning.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column (5 cols) */}
        <div className="lg:col-span-5 space-y-6">
          {/* Key Product Principles Card */}
          <div className="bg-white rounded-2xl border border-[#EFECE6] p-6 shadow-xs space-y-4">
            <div className="flex items-center gap-3 border-b border-[#EFECE6] pb-3 text-slate-900">
              <Target className="h-5 w-5 text-[#8C6D3B]" />
              <h3 className="font-serif-legal font-bold text-base">Key Product Principles</h3>
            </div>

            <div className="space-y-3">
              <div className="flex items-start gap-3">
                <div className="h-8 w-8 rounded-lg bg-[#FAF8F5] border border-[#EFECE6] text-[#8C6D3B] flex items-center justify-center shrink-0 mt-0.5">
                  <ShieldCheck className="h-4 w-4" />
                </div>
                <div>
                  <div className="font-bold text-xs text-slate-900 font-serif-legal">Grounded in Indian Law</div>
                  <p className="text-[11px] text-slate-500">Responses are backed by BNS (2023), BSA, BNSS & Supreme Court precedents.</p>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="h-8 w-8 rounded-lg bg-[#FAF8F5] border border-[#EFECE6] text-[#8C6D3B] flex items-center justify-center shrink-0 mt-0.5">
                  <CheckCircle2 className="h-4 w-4" />
                </div>
                <div>
                  <div className="font-bold text-xs text-slate-900 font-serif-legal">Citations and Transparency</div>
                  <p className="text-[11px] text-slate-500">Every insight is supported with relevant legal citations.</p>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="h-8 w-8 rounded-lg bg-[#FAF8F5] border border-[#EFECE6] text-[#8C6D3B] flex items-center justify-center shrink-0 mt-0.5">
                  <Users className="h-4 w-4" />
                </div>
                <div>
                  <div className="font-bold text-xs text-slate-900 font-serif-legal">Explainable Insights</div>
                  <p className="text-[11px] text-slate-500">Clear reasoning, not just answers.</p>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="h-8 w-8 rounded-lg bg-[#FAF8F5] border border-[#EFECE6] text-[#8C6D3B] flex items-center justify-center shrink-0 mt-0.5">
                  <Scale className="h-4 w-4" />
                </div>
                <div>
                  <div className="font-bold text-xs text-slate-900 font-serif-legal">Designed for Legal Professionals & Individuals</div>
                  <p className="text-[11px] text-slate-500">Useful for both expert and non-expert users.</p>
                </div>
              </div>
            </div>
          </div>

          {/* Limitations and Disclaimers Card */}
          <div className="bg-[#FFFBEB] border border-[#FDE68A] rounded-2xl p-5 shadow-xs space-y-3">
            <div className="flex items-center gap-2 text-[#92400E]">
              <AlertTriangle className="h-4 w-4" />
              <h3 className="font-serif-legal font-bold text-xs uppercase tracking-wider">Limitations and Disclaimers</h3>
            </div>
            <ul className="text-xs text-[#92400E] space-y-2 leading-relaxed">
              <li className="flex items-start gap-1.5">
                <span className="font-bold">•</span>
                <span>LawLens is an AI tool, not a human lawyer. It can make mistakes.</span>
              </li>
              <li className="flex items-start gap-1.5">
                <span className="font-bold">•</span>
                <span>None of the outputs generated by LawLens should be construed as legal advice.</span>
              </li>
              <li className="flex items-start gap-1.5">
                <span className="font-bold">•</span>
                <span>Always consult a qualified legal professional before making decisions based on LawLens' analysis.</span>
              </li>
            </ul>
          </div>

          {/* Tech Stack Card */}
          <div className="bg-white rounded-2xl border border-[#EFECE6] p-5 shadow-xs space-y-3">
            <div className="flex items-center gap-2 border-b border-[#EFECE6] pb-3 text-slate-900">
              <Database className="h-4 w-4 text-[#8C6D3B]" />
              <h3 className="font-serif-legal font-bold text-sm">Tech Stack</h3>
            </div>
            <div className="space-y-2 text-xs">
              <div className="flex justify-between items-center p-2 bg-[#FAF8F5] rounded-lg border border-[#EFECE6]">
                <span className="font-bold text-slate-700">Frontend</span>
                <span className="text-slate-600 font-medium">React, TypeScript, Tailwind CSS, Recharts.</span>
              </div>
              <div className="flex justify-between items-center p-2 bg-[#FAF8F5] rounded-lg border border-[#EFECE6]">
                <span className="font-bold text-slate-700">Backend</span>
                <span className="text-slate-600 font-medium">Python, FastAPI (Phase 1+).</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Wide Banner */}
      <div className="bg-[#FAF8F5] border border-[#E2D5B7] rounded-2xl p-4 flex items-center gap-3 text-xs text-slate-700 shadow-2xs">
        <BookOpen className="h-5 w-5 text-[#8C6D3B] shrink-0" />
        <div>
          <span className="font-bold text-slate-900 font-serif-legal">Grounded in Indian Law:</span> Built on Bharatiya Nyaya Sanhita (BNS 2023), Bharatiya Sakshya Adhiniyam (BSA), Bharatiya Nagarik Suraksha Sanhita (BNSS) & Supreme Court Precedents.
        </div>
      </div>
    </div>
  );
}
