import type { FactCheckResult } from "./types";

export const SAMPLE_ARTICLE = {
  title: "Climate policy briefing — disputed figures",
  body: `The National Energy Council announced that renewable sources supplied 48% of grid electricity in Q3 2024, citing independent auditors.

Critics claim coal still generates more than 60% of US power. The briefing also states that electric vehicle adoption cut national transportation emissions by 22% since 2019.

A senator referenced a study saying carbon capture projects removed 12 million tons of CO₂ last year — a figure the environmental review board has not independently confirmed.

Analysts argue policy incentives alone cannot explain the reported drop in retail electricity prices, which the briefing links to expanded solar deployment.`,
};

export const INITIAL_AGENTS: FactCheckResult["agents"] = [
  { agent: "extractor", state: "waiting", detail: "Standing by" },
  { agent: "researcher_a", state: "waiting", detail: "Standing by" },
  { agent: "researcher_b", state: "waiting", detail: "Standing by" },
  { agent: "skeptic", state: "waiting", detail: "Standing by" },
  { agent: "verifier", state: "waiting", detail: "Standing by" },
  { agent: "report", state: "waiting", detail: "Standing by" },
];

export function buildMockResult(article: {
  title: string;
  body: string;
}): FactCheckResult {
  return {
    articleTitle: article.title,
    articleBody: article.body,
    overallCredibility: 61,
    summary:
      "Two of four checkable claims align with authoritative sources. One claim misstates national coal share using outdated figures. Carbon capture tonnage could not be verified against public agency data.",
    completedAt: new Date().toISOString(),
    claims: [
      {
        id: "C1",
        text: "Renewable sources supplied 48% of grid electricity in Q3 2024.",
        quote: "renewable sources supplied 48% of grid electricity in Q3 2024",
        status: "complete",
        verdict: "supported",
        confidence: 84,
      },
      {
        id: "C2",
        text: "Coal still generates more than 60% of US power.",
        quote: "coal still generates more than 60% of US power",
        status: "complete",
        verdict: "refuted",
        confidence: 91,
      },
      {
        id: "C3",
        text: "Electric vehicle adoption cut national transportation emissions by 22% since 2019.",
        quote: "electric vehicle adoption cut national transportation emissions by 22%",
        status: "complete",
        verdict: "misleading",
        confidence: 72,
      },
      {
        id: "C4",
        text: "Carbon capture projects removed 12 million tons of CO₂ last year.",
        quote: "carbon capture projects removed 12 million tons of CO₂",
        status: "complete",
        verdict: "unverifiable",
        confidence: 38,
      },
    ],
    evidence: [
      {
        id: "E1",
        claimId: "C1",
        title: "EIA Electricity Monthly Update — Q3 2024",
        url: "https://www.eia.gov/electricity/monthly/",
        snippet:
          "Renewables and nuclear combined reached 47–49% of utility-scale generation in the July–September window.",
        stance: "supporting",
        source: "U.S. Energy Information Administration",
        researcher: "a",
      },
      {
        id: "E2",
        claimId: "C1",
        title: "Grid operator briefing archive",
        url: "https://example.org/grid-q3-brief",
        snippet: "Independent audit letter confirms renewable share near 48% for the quarter cited.",
        stance: "supporting",
        source: "National Energy Council audit",
        researcher: "b",
      },
      {
        id: "E3",
        claimId: "C2",
        title: "EIA — U.S. electricity generation by source",
        url: "https://www.eia.gov/energyexplained/electricity/",
        snippet:
          "Coal accounted for roughly 16% of utility-scale generation in 2024, not a majority.",
        stance: "contradicting",
        source: "U.S. Energy Information Administration",
        researcher: "a",
      },
      {
        id: "E4",
        claimId: "C3",
        title: "EPA transportation sector trends",
        url: "https://www.epa.gov/ghgemissions/sources-transportation",
        snippet:
          "Transportation GHG fell ~17% from 2019–2024; EV growth contributed but was not the sole driver.",
        stance: "contradicting",
        source: "EPA",
        researcher: "b",
      },
      {
        id: "E5",
        claimId: "C3",
        title: "Industry EV adoption report 2025",
        url: "https://example.org/ev-adoption-2025",
        snippet: "EV share of new sales exceeded 12% nationally; aggregate emission attribution is multifactorial.",
        stance: "supporting",
        source: "Independent analysts",
        researcher: "a",
      },
      {
        id: "E6",
        claimId: "C4",
        title: "Global CCS facility database",
        url: "https://example.org/ccs-database",
        snippet: "No consolidated federal tally matches 12 Mt for the cited year; project-level data is fragmented.",
        stance: "neutral",
        source: "Research consortium",
        researcher: "b",
      },
    ],
    agents: [
      { agent: "extractor", state: "completed", detail: "4 claims extracted", progress: 100 },
      {
        agent: "researcher_a",
        state: "completed",
        detail: "7 sources synthesized",
        progress: 100,
      },
      {
        agent: "researcher_b",
        state: "completed",
        detail: "6 sources synthesized",
        progress: 100,
      },
      {
        agent: "skeptic",
        state: "completed",
        detail: "3 contradictions flagged",
        progress: 100,
      },
      {
        agent: "verifier",
        state: "completed",
        detail: "Verdicts finalized",
        progress: 100,
      },
      { agent: "report", state: "completed", detail: "Report ready", progress: 100 },
    ],
    timeline: [
      {
        id: "T1",
        agent: "extractor",
        state: "completed",
        message: "Identified 4 atomic factual claims",
        timestamp: "00:00:04",
      },
      {
        id: "T2",
        agent: "researcher_a",
        state: "completed",
        message: "Completed Tavily search pass — official statistics",
        timestamp: "00:00:18",
        claimId: "C1",
      },
      {
        id: "T3",
        agent: "researcher_b",
        state: "completed",
        message: "Cross-referenced grid audit documents",
        timestamp: "00:00:21",
        claimId: "C1",
      },
      {
        id: "T4",
        agent: "skeptic",
        state: "completed",
        message: "Located contradicting coal-generation statistics",
        timestamp: "00:00:32",
        claimId: "C2",
      },
      {
        id: "T5",
        agent: "verifier",
        state: "retrying",
        message: "Requesting additional search for CCS totals",
        timestamp: "00:00:41",
        claimId: "C4",
      },
      {
        id: "T6",
        agent: "verifier",
        state: "completed",
        message: "Marked C4 unverifiable — insufficient public data",
        timestamp: "00:00:52",
        claimId: "C4",
      },
      {
        id: "T7",
        agent: "report",
        state: "completed",
        message: "Structured report generated",
        timestamp: "00:00:58",
      },
    ],
    researchers: [
      {
        researcher: "a",
        queriesRun: 6,
        queriesTotal: 6,
        sourcesFound: 7,
        label: "Official / primary sources",
      },
      {
        researcher: "b",
        queriesRun: 5,
        queriesTotal: 5,
        sourcesFound: 6,
        label: "Independent journalism & datasets",
      },
    ],
  };
}

/** Progressive states for the analysis dashboard demo animation */
export const DEMO_PHASES: Array<{
  agents: FactCheckResult["agents"];
  claims: Array<{ id: string; status: FactCheckResult["claims"][0]["status"] }>;
  timelineAppend?: FactCheckResult["timeline"][0];
  researchers: FactCheckResult["researchers"];
  evidenceCount: number;
}> = [
  {
    agents: [
      { agent: "extractor", state: "working", detail: "Parsing article…", progress: 40 },
      { agent: "researcher_a", state: "waiting", detail: "Standing by" },
      { agent: "researcher_b", state: "waiting", detail: "Standing by" },
      { agent: "skeptic", state: "waiting", detail: "Standing by" },
      { agent: "verifier", state: "waiting", detail: "Standing by" },
      { agent: "report", state: "waiting", detail: "Standing by" },
    ],
    claims: [
      { id: "C1", status: "pending" },
      { id: "C2", status: "pending" },
      { id: "C3", status: "pending" },
      { id: "C4", status: "pending" },
    ],
    researchers: [
      { researcher: "a", queriesRun: 0, queriesTotal: 6, sourcesFound: 0, label: "Official / primary sources" },
      { researcher: "b", queriesRun: 0, queriesTotal: 5, sourcesFound: 0, label: "Independent journalism & datasets" },
    ],
    evidenceCount: 0,
  },
  {
    agents: [
      { agent: "extractor", state: "completed", detail: "4 claims extracted", progress: 100 },
      { agent: "researcher_a", state: "working", detail: "Searching EIA datasets…", progress: 55 },
      { agent: "researcher_b", state: "working", detail: "Querying audit archives…", progress: 48 },
      { agent: "skeptic", state: "waiting", detail: "Standing by" },
      { agent: "verifier", state: "waiting", detail: "Standing by" },
      { agent: "report", state: "waiting", detail: "Standing by" },
    ],
    claims: [
      { id: "C1", status: "researching" },
      { id: "C2", status: "pending" },
      { id: "C3", status: "pending" },
      { id: "C4", status: "pending" },
    ],
    timelineAppend: {
      id: "live-1",
      agent: "extractor",
      state: "completed",
      message: "Identified 4 atomic factual claims",
      timestamp: "Live",
    },
    researchers: [
      { researcher: "a", queriesRun: 2, queriesTotal: 6, sourcesFound: 2, label: "Official / primary sources" },
      { researcher: "b", queriesRun: 2, queriesTotal: 5, sourcesFound: 1, label: "Independent journalism & datasets" },
    ],
    evidenceCount: 2,
  },
  {
    agents: [
      { agent: "extractor", state: "completed", detail: "4 claims extracted", progress: 100 },
      { agent: "researcher_a", state: "completed", detail: "7 sources synthesized", progress: 100 },
      { agent: "researcher_b", state: "completed", detail: "6 sources synthesized", progress: 100 },
      { agent: "skeptic", state: "working", detail: "Hunting contradictions…", progress: 60 },
      { agent: "verifier", state: "waiting", detail: "Standing by" },
      { agent: "report", state: "waiting", detail: "Standing by" },
    ],
    claims: [
      { id: "C1", status: "verifying" },
      { id: "C2", status: "researching" },
      { id: "C3", status: "researching" },
      { id: "C4", status: "pending" },
    ],
    researchers: [
      { researcher: "a", queriesRun: 6, queriesTotal: 6, sourcesFound: 7, label: "Official / primary sources" },
      { researcher: "b", queriesRun: 5, queriesTotal: 5, sourcesFound: 6, label: "Independent journalism & datasets" },
    ],
    evidenceCount: 5,
  },
  {
    agents: [
      { agent: "extractor", state: "completed", detail: "4 claims extracted", progress: 100 },
      { agent: "researcher_a", state: "completed", detail: "7 sources synthesized", progress: 100 },
      { agent: "researcher_b", state: "completed", detail: "6 sources synthesized", progress: 100 },
      { agent: "skeptic", state: "completed", detail: "3 contradictions flagged", progress: 100 },
      { agent: "verifier", state: "retrying", detail: "Round 2 — CCS data gap", progress: 70 },
      { agent: "report", state: "waiting", detail: "Standing by" },
    ],
    claims: [
      { id: "C1", status: "verifying" },
      { id: "C2", status: "verifying" },
      { id: "C3", status: "verifying" },
      { id: "C4", status: "researching" },
    ],
    evidenceCount: 6,
    researchers: [
      { researcher: "a", queriesRun: 6, queriesTotal: 6, sourcesFound: 7, label: "Official / primary sources" },
      { researcher: "b", queriesRun: 5, queriesTotal: 5, sourcesFound: 6, label: "Independent journalism & datasets" },
    ],
  },
];