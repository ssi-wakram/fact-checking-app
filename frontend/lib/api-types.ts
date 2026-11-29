export type BackendWorkflowPhase =
  | "extract"
  | "research"
  | "skeptic"
  | "verify"
  | "report"
  | "run";

export interface BackendWorkflowEvent {
  seq: number;
  run_id: string;
  timestamp: string;
  phase: BackendWorkflowPhase;
  node: string;
  message: string;
  claim_id?: string | null;
  payload: Record<string, unknown>;
}

export interface BackendAnalysisState {
  execution_id: string;
  status: string;
  started_at: string;
  completed_at?: string | null;
  article_title?: string | null;
  article_text?: string | null;
  research_round: number;
  claim_count: number;
  errors: string[];
  has_report: boolean;
  claims: BackendClaim[];
  research: BackendClaimResearch[];
  skeptic_results: BackendSkepticResult[];
  verifications: BackendVerification[];
  events: BackendWorkflowEvent[];
}

export interface BackendClaim {
  claim_id: string;
  original_text: string;
  normalized_claim: string;
  importance: string;
  category: string;
}

export interface BackendEvidence {
  evidence_id: string;
  claim_id: string;
  researcher: "a" | "b";
  title: string;
  url: string;
  excerpt: string;
  stance: "supports" | "contradicts" | "irrelevant";
}

export interface BackendClaimResearch {
  claim_id: string;
  researcher: "a" | "b";
  queries_executed: string[];
  evidence: BackendEvidence[];
  warnings: string[];
}

export interface BackendVerification {
  claim_id: string;
  verdict: string;
  confidence_score: number;
  reasoning: string;
}

export type BackendSkepticResult = Record<string, unknown>;

export interface BackendFactCheckReport {
  report_id: string;
  generated_at: string;
  article_title?: string | null;
  article_overview: string;
  overall_assessment: string;
  final_assessment: string;
  markdown: string;
  claims_analyzed: {
    claim_id: string;
    normalized_claim: string;
    original_article_claim: string;
    verdict: string;
    confidence_score: number;
    verifier_conclusion: string;
    supporting_evidence: { url: string; title: string; excerpt: string }[];
    contradicting_evidence: { url: string; title: string; excerpt: string }[];
  }[];
  verdict_distribution: Record<string, number>;
}

export interface AnalyzeStartResponse {
  execution_id: string;
  status: string;
}