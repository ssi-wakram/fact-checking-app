"use client";

import { useEffect, useState, useCallback } from "react";
import {
  buildMockResult,
  DEMO_PHASES,
  SAMPLE_ARTICLE,
} from "@/lib/mock-data";
import type { AgentActivity, Claim, FactCheckResult } from "@/lib/types";
import { loadArticleFromSession } from "@/lib/session";

const PHASE_MS = 2200;

export function useDemoAnalysis() {
  const [article, setArticle] = useState({
    title: SAMPLE_ARTICLE.title,
    body: SAMPLE_ARTICLE.body,
  });
  const [phase, setPhase] = useState(0);
  const [timeline, setTimeline] = useState<AgentActivity[]>([]);
  const [done, setDone] = useState(false);

  const finalResult = buildMockResult(article);

  useEffect(() => {
    const stored = loadArticleFromSession();
    if (stored) setArticle(stored);
  }, []);

  useEffect(() => {
    if (phase >= DEMO_PHASES.length) {
      setDone(true);
      return;
    }
    const t = window.setTimeout(() => {
      const p = DEMO_PHASES[phase];
      if (p.timelineAppend) {
        setTimeline((prev) => [...prev, p.timelineAppend!]);
      }
      setPhase((x) => x + 1);
    }, PHASE_MS);
    return () => window.clearTimeout(t);
  }, [phase]);

  const currentPhase = DEMO_PHASES[Math.min(phase, DEMO_PHASES.length - 1)];

  const claims: Claim[] = finalResult.claims.map((c) => {
    const override = currentPhase.claims.find((x) => x.id === c.id);
    return { ...c, status: override?.status ?? c.status, verdict: undefined, confidence: undefined };
  });

  const evidence = finalResult.evidence.slice(0, currentPhase.evidenceCount);

  const live: Pick<
    FactCheckResult,
    "agents" | "claims" | "evidence" | "researchers" | "timeline"
  > = {
    agents: done ? finalResult.agents : currentPhase.agents,
    claims,
    evidence,
    researchers: currentPhase.researchers,
    timeline: done ? finalResult.timeline : timeline,
  };

  const verificationPct = done
    ? 100
    : Math.min(95, Math.round((phase / (DEMO_PHASES.length + 1)) * 100));

  return {
    article,
    live,
    done,
    verificationPct,
    finalResult,
    goToResults: useCallback(() => {
      if (typeof window !== "undefined") {
        sessionStorage.setItem("fact_checking_app_result_ready", "1");
      }
    }, []),
  };
}