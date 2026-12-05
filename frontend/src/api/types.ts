export type DisclaimerType = 'general_information' | 'ai_generated_risk_indicator' | 'not_legal_advice';
export type DisclaimerSeverity = 'info' | 'warning';
export type RiskBand = 'LOW' | 'MODERATE' | 'ELEVATED' | 'HIGH' | 'VERY_HIGH' | 'NOT_APPLICABLE';
export type SourceType = 'bns_section' | 'sc_judgment' | 'bsa_section' | 'bnss_section' | 'ipc_section' | 'statute' | string;
export type RedFlagSeverity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW' | 'INFO';

export interface Disclaimer {
  type: DisclaimerType;
  text: string;
  severity: DisclaimerSeverity;
}

export interface Citation {
  source_type: SourceType;
  section_number: string | null;
  case_name: string | null;
  text_snippet: string;
  verified: boolean;
  source_label?: string | null;
  source_url?: string | null;
  verification_status?: string;
}

export interface PrecedentCase {
  case_name: string;
  case_id?: string | null;
  date?: string | null;
  court: string;
  why_retrieved: string;
  text_snippet: string;
  matter_summary?: string | null;
  judgment_held?: string | null;
  judicial_holdings?: Array<{
    legal_issue?: string | null;
    conclusion?: string | null;
    reasoning?: string | null;
    supporting_excerpt?: string | null;
    locator?: string | null;
    verification_status: string;
  }>;
  key_evidence?: string | null;
  key_takeaway?: string | null;
  legal_issues?: string | null;
  arguments?: string | null;
  reasoning?: string | null;
  final_order?: string | null;
  final_disposition?: {
    outcome?: string | null;
    explanation?: string | null;
    operative_excerpt?: string | null;
    locator?: string | null;
    verification_status: string;
    limitation?: string | null;
  } | null;
  holding_evidence?: string | null;
  holding_locator?: string | null;
  precedent_rule?: string | null;
  precedent_rule_evidence?: string | null;
  quotation?: string | null;
  quote_locator?: string | null;
  judgment_text?: string | null;
  text_completeness?: string;
  source_label?: string | null;
  source_url?: string | null;
  citation?: string | null;
  case_number?: string | null;
  case_identity_status?: string;
  case_identity?: {
    case_title?: string | null;
    decision_date?: string | null;
    court?: string | null;
    case_number?: string | null;
    citation?: string | null;
    identity_status?: string;
  };
  verification_status?: string;
  summary_method?: string;
}

export interface PrecedentDetailResponse {
  summary: Partial<PrecedentCase>;
  judgment_text: string;
  text_completeness: string;
  source_label?: string | null;
  case_identity_status: string;
  case_identity?: PrecedentCase['case_identity'];
  summary_status: string;
}

export interface QueryRequest {
  query: string;
  include_next_steps?: boolean;
  include_evidence_checklist?: boolean;
}

export interface QueryResponse {
  category: string;
  confidence: number;
  confidence_level?: string;
  domain_name?: string;
  has_corpus?: boolean;
  missing_corpus_reason?: string | null;
  needs_clarification?: boolean;
  clarifying_questions?: string[];
  known_facts?: string[];
  missing_facts?: string[];
  answer: string;
  citations: Citation[];
  precedent_cases?: PrecedentCase[];
  judgment_index_status?: 'not_started' | 'loading' | 'ready' | 'unavailable' | string;
  next_steps: string[];
  evidence_checklist: string[];
  disclaimer: Disclaimer;
}

export interface DocumentUploadResponse {
  document_id: string;
  filename: string;
  document_type: string;
  legal_document?: boolean;
  confidence?: number;
  explanation?: string;
  page_count: number;
  status: string;
  disclaimer: Disclaimer;
}

export interface ClauseInfo {
  clause_id: string;
  clause_type: string;
  text: string;
  risk_score: number;
  risk_band: RiskBand;
  why: string;
  citations: Citation[];
  page_number?: number;
  line_number?: number;
}

export interface RedFlagCard {
  finding_id?: string;
  clause_id: string;
  clause_title: string;
  risk_taxonomy_id?: string;
  severity: RedFlagSeverity;
  why_flagged: string;
  concern: string;
  evidence: string;
  legal_context: string;
  what_to_check: string;
  recommendation?: string;
  confidence?: number;
}

export interface RiskDimensions {
  financial_exposure: number;
  termination: number;
  liability: number;
  ambiguity: number;
  missing_protections: number;
  temporal_consistency: number;
}

export interface DocumentRiskResponse {
  document_id?: string;
  filename?: string;
  document_type?: string;
  page_count?: number;
  legal_document?: boolean;
  confidence?: number;
  explanation?: string;
  unknown_legal_status?: boolean;
  overall_score: number;
  risk_band: RiskBand;
  dimensions: RiskDimensions;
  clauses: ClauseInfo[];
  red_flags?: RedFlagCard[];
  total_extracted_clauses?: number;
  total_analyzed_clauses?: number;
  risk_bearing_clauses_count?: number;
  red_flags_count?: number;
  low_risk_count?: number;
  moderate_risk_count?: number;
  elevated_risk_count?: number;
  high_risk_count?: number;
  critical_risk_count?: number;
  coverage_details?: Record<string, any>;
  scoring_explanation?: string;
  disclaimer: Disclaimer;
}

export interface SimulationRequest {
  clause_id: string;
  modified_text: string;
}

export interface AffectedClause {
  affected_type: string;
  category_name?: string;
  score_change: number;
  impact_level?: string;
  explanation: string;
}

export interface SimulationResponse {
  original_score: number;
  new_score: number;
  score_delta: number;
  original_band: string;
  new_band: string;
  affected_clauses: AffectedClause[];
  resolved_risks?: string[];
  new_risks?: string[];
  explanation: string;
  disclaimer: Disclaimer;
}

export interface StandaloneSimulationRequest {
  clause_id?: string;
  clause_type?: string;
  original_text: string;
  modified_text: string;
}

export interface EvidenceChecklistRequest {
  category: string;
  context?: string;
}

export interface EvidenceChecklistResponse {
  category: string;
  checklist: string[];
  general_steps: string[];
  disclaimer: Disclaimer;
}

export interface HealthResponse {
  status: string;
  version: string;
  components: Record<string, string>;
}
