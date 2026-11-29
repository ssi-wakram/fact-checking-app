import type {
  BackendAnalysisState,
  BackendFactCheckReport,
  BackendWorkflowEvent,
} from "./api-types";
import type {
  AgentActivity,
  AgentId,
  AgentNodeState,
  AgentState,
  Claim,
  ClaimStatus,
  EvidenceItem,
  EvidenceStance,
  FactCheckResult,
  ResearcherProgress,
  Verdict,
} from "./types";

const TERMINAL = new Set(["completed", "failed", "no_claims", "verified"]);

function mapVerdict(raw?: string): Verdict | undefined {
  if (!raw) return undefined;
  const v = raw.toUpperCase();
  if (v === "SUPPORTED" || v === "MOSTLY_SUPPORTED") return "supported";
  if (v === "CONTRADICTED" || v === "UNSUPPORTED") return "refuted";
  if (v === "MISLEADING") return "misleading";
  return "unverifiable";
}

function mapStance(raw: string): EvidenceStance {
  if (raw === "supports") return "supporting";
  if (raw === "contradicts") return "contradicting";
  return "neutral";
}

function phaseToAgent(phase: string, payload: Record<string, unknown>): AgentId {
  if (phase === "research") {
    return payload.research_round !== undefined && Number(payload.research_round) > 0
      ? "verifier"
      : "researcher_a";
  }
  const map: Record<string, AgentId> = {
    extract: "extractor",
    research: "researcher_a",
    skeptic: "skeptic",
    verify: "verifier",
    report: "report",
  };
  return map[phase] ?? "extractor";
}

function eventToActivity(ev: BackendWorkflowEvent): AgentActivity {
  const agent = phaseToAgent(ev.phase, ev.payload);
  let state: AgentState = "working";
  if (ev.payload.error) state = "failed";
  else if (
    ev.message.toLowerCase().includes("complete") ||
    ev.message.toLowerCase().includes("finalized") ||
    ev.message.toLowerCase().includes("identified")
  ) {
    state = "completed";
  }
  if (ev.payload.decision === "continue_research") state = "retrying";

  return {
    id: `ev-${ev.seq}`,
    agent,
    state,
    message: ev.message,
    timestamp: ev.timestamp,
    claimId: ev.claim_id ?? undefined,
  };
}

function claimStatus(
  claimId: string,
  state: BackendAnalysisState,
  lastPhase?: string,
): ClaimStatus {
  const ver = state.verifications.find((v) => v.claim_id === claimId);
  if (ver) return "complete";
  if (lastPhase === "verify") return "verifying";
  if (state.research.some((r) => r.claim_id === claimId)) return "verifying";
  if (state.claims.some((c) => c.claim_id === claimId)) {
    if (lastPhase === "research" || lastPhase === "skeptic") return "researching";
    return state.research.length ? "researching" : "pending";
  }
  return "pending";
}

export function buildAgentPipeline(
  events: BackendWorkflowEvent[],
  status: string,
): AgentNodeState[] {
  const agents: AgentId[] = [
    "extractor",
    "researcher_a",
    "researcher_b",
    "skeptic",
    "verifier",
    "report",
  ];
  const lastByPhase = new Map<string, BackendWorkflowEvent>();
  for (const ev of events) {
    lastByPhase.set(ev.phase, ev);
  }

  const done = TERMINAL.has(status) || status === "completed";

  return agents.map((agent) => {
    let detail = "Waiting for pipeline";
    let state: AgentState = "waiting";
    let progress: number | undefined;

    const extract = lastByPhase.get("extract");
    const research = lastByPhase.get("research");
    const skeptic = lastByPhase.get("skeptic");
    const verify = lastByPhase.get("verify");
    const report = lastByPhase.get("report");

    if (agent === "extractor" && extract) {
      detail = extract.message;
      state = done || research ? "completed" : "working";
      progress = research || done ? 100 : 55;
    } else if (agent === "researcher_a" || agent === "researcher_b") {
      if (research) {
        detail = research.message;
        state = skeptic || done ? "completed" : "working";
        progress = skeptic || done ? 100 : 70;
      }
    } else if (agent === "skeptic" && skeptic) {
      detail = skeptic.message;
      state = verify || done ? "completed" : "working";
      progress = verify || done ? 100 : 65;
    } else if (agent === "verifier" && verify) {
      detail = verify.message;
      if (verify.payload.decision === "continue_research") {
        state = "retrying";
        progress = 45;
      } else {
        state = report || done ? "completed" : "working";
        progress = report || done ? 100 : 80;
      }
    } else if (agent === "report" && report) {
      detail = report.message;
      state = done ? "completed" : "working";
      progress = done ? 100 : 90;
    }

    return { agent, state, detail, progress };
  });
}

export function mapEvidence(state: BackendAnalysisState): EvidenceItem[] {
  const items: EvidenceItem[] = [];
  for (const row of state.research) {
    for (const ev of row.evidence) {
      if (!ev.url) continue;
      items.push({
        id: ev.evidence_id,
        claimId: ev.claim_id,
        title: ev.title,
        url: ev.url,
        snippet: ev.excerpt || "(No excerpt)",
        stance: mapStance(ev.stance),
        source: ev.url,
        researcher: row.researcher,
      });
    }
  }
  return items;
}

export function mapClaims(
  state: BackendAnalysisState,
  events: BackendWorkflowEvent[],
): Claim[] {
  const lastPhase = events.length ? events[events.length - 1].phase : undefined;
  return state.claims.map((c) => {
    const ver = state.verifications.find((v) => v.claim_id === c.claim_id);
    return {
      id: c.claim_id,
      text: c.normalized_claim,
      quote: c.original_text,
      status: claimStatus(c.claim_id, state, lastPhase),
      verdict: mapVerdict(ver?.verdict),
      confidence: ver ? Math.round(ver.confidence_score) : undefined,
    };
  });
}

export function mapResearchers(state: BackendAnalysisState): ResearcherProgress[] {
  const by: Record<"a" | "b", { queries: number; sources: number }> = {
    a: { queries: 0, sources: 0 },
    b: { queries: 0, sources: 0 },
  };
  for (const row of state.research) {
    by[row.researcher].queries += row.queries_executed.length;
    by[row.researcher].sources += row.evidence.filter((e) => e.url).length;
  }
  const settingsTotal = 3;
  return (["a", "b"] as const).map((r) => ({
    researcher: r,
    queriesRun: by[r].queries,
    queriesTotal: Math.max(settingsTotal, by[r].queries || 1),
    sourcesFound: by[r].sources,
    label: r === "a" ? "Primary / official sources" : "Independent & dissenting",
  }));
}

export function mapTimeline(events: BackendWorkflowEvent[]): AgentActivity[] {
  return events.map(eventToActivity);
}

export function verificationProgress(
  events: BackendWorkflowEvent[],
  status: string,
): number {
  if (status === "completed") return 100;
  if (status === "failed" || status === "no_claims") return 100;
  const phases = new Set(events.map((e) => e.phase));
  let score = 8;
  if (phases.has("extract")) score = 22;
  if (phases.has("research")) score = 48;
  if (phases.has("skeptic")) score = 62;
  if (phases.has("verify")) score = 78;
  if (phases.has("report")) score = 92;
  return score;
}

export function analysisFromState(state: BackendAnalysisState): {
  claims: Claim[];
  evidence: EvidenceItem[];
  agents: AgentNodeState[];
  timeline: AgentActivity[];
  researchers: ResearcherProgress[];
  verificationPct: number;
  done: boolean;
  failed: boolean;
} {
  const events = state.events;
  return {
    claims: mapClaims(state, events),
    evidence: mapEvidence(state),
    agents: buildAgentPipeline(events, state.status),
    timeline: mapTimeline(events),
    researchers: mapResearchers(state),
    verificationPct: verificationProgress(events, state.status),
    done: state.status === "completed" && state.has_report,
    failed: state.status === "failed" || state.status === "no_claims",
  };
}

export function factCheckFromReport(
  report: BackendFactCheckReport,
  articleBody: string,
  state: BackendAnalysisState,
): FactCheckResult {
  const claims: Claim[] = report.claims_analyzed.map((section) => ({
    id: section.claim_id,
    text: section.normalized_claim,
    quote: section.original_article_claim,
    status: "complete",
    verdict: mapVerdict(section.verdict),
    confidence: Math.round(section.confidence_score),
  }));

  const evidence: EvidenceItem[] = [];
  for (const section of report.claims_analyzed) {
    for (const item of section.supporting_evidence) {
      evidence.push({
        id: `${section.claim_id}-sup-${item.url}`,
        claimId: section.claim_id,
        title: item.title,
        url: item.url,
        snippet: item.excerpt,
        stance: "supporting",
        source: item.url,
      });
    }
    for (const item of section.contradicting_evidence) {
      evidence.push({
        id: `${section.claim_id}-con-${item.url}`,
        claimId: section.claim_id,
        title: item.title,
        url: item.url,
        snippet: item.excerpt,
        stance: "contradicting",
        source: item.url,
      });
    }
  }

  const supported = report.verdict_distribution["SUPPORTED"] ?? 0;
  const mostly = report.verdict_distribution["MOSTLY_SUPPORTED"] ?? 0;
  const total = report.claims_analyzed.length || 1;
  const credibility = Math.round(((supported + mostly * 0.85) / total) * 100);

  return {
    articleTitle: report.article_title ?? state.article_title ?? "Article",
    articleBody,
    overallCredibility: Math.min(100, Math.max(0, credibility)),
    summary: report.overall_assessment || report.final_assessment,
    claims,
    evidence: evidence.length ? evidence : mapEvidence(state),
    agents: buildAgentPipeline(state.events, "completed"),
    timeline: mapTimeline(state.events),
    researchers: mapResearchers(state),
    completedAt: report.generated_at,
  };
}