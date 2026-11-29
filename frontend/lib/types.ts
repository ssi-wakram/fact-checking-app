export type AgentId =
  | "extractor"
  | "researcher_a"
  | "researcher_b"
  | "skeptic"
  | "verifier"
  | "report";

export type AgentState =
  | "waiting"
  | "working"
  | "completed"
  | "retrying"
  | "failed";

export type ClaimStatus =
  | "pending"
  | "researching"
  | "verifying"
  | "complete";

export type Verdict =
  | "supported"
  | "refuted"
  | "misleading"
  | "unverifiable";

export type EvidenceStance = "supporting" | "contradicting" | "neutral";

export interface AgentActivity {
  id: string;
  agent: AgentId;
  state: AgentState;
  message: string;
  timestamp: string;
  claimId?: string;
}

export interface AgentNodeState {
  agent: AgentId;
  state: AgentState;
  detail: string;
  progress?: number;
}

export interface EvidenceItem {
  id: string;
  claimId: string;
  title: string;
  url: string;
  snippet: string;
  stance: EvidenceStance;
  source: string;
  researcher?: "a" | "b";
}

export interface Claim {
  id: string;
  text: string;
  quote: string;
  status: ClaimStatus;
  verdict?: Verdict;
  confidence?: number;
}

export interface ResearcherProgress {
  researcher: "a" | "b";
  queriesRun: number;
  queriesTotal: number;
  sourcesFound: number;
  label: string;
}

export interface FactCheckResult {
  articleTitle: string;
  articleBody: string;
  overallCredibility: number;
  summary: string;
  claims: Claim[];
  evidence: EvidenceItem[];
  agents: AgentNodeState[];
  timeline: AgentActivity[];
  researchers: ResearcherProgress[];
  completedAt: string;
}

export const AGENT_LABELS: Record<AgentId, string> = {
  extractor: "Extractor Agent",
  researcher_a: "Researcher Agent A",
  researcher_b: "Researcher Agent B",
  skeptic: "Skeptic Agent",
  verifier: "Verifier Agent",
  report: "Report Agent",
};