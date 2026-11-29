"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { DashboardShell } from "@/components/layout/dashboard-shell";
import {
  CredibilitySummary,
  VerdictCard,
} from "@/components/results/verdict-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { fetchAnalysisReport, fetchAnalysisState } from "@/lib/api";
import { factCheckFromReport } from "@/lib/map-backend";
import { loadArticleFromSession, loadExecutionId } from "@/lib/session";
import type { FactCheckResult } from "@/lib/types";
import { Download, FileText } from "lucide-react";

export function ResultsContent() {
  const params = useSearchParams();
  const [sessionId, setSessionId] = useState<string | null>(null);
  const executionId = params.get("id") ?? sessionId;
  const [result, setResult] = useState<FactCheckResult | null>(null);
  const [markdown, setMarkdown] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setSessionId(loadExecutionId());
  }, []);

  useEffect(() => {
    if (!executionId) {
      setError("No analysis run found. Start a new fact-check from the home page.");
      setLoading(false);
      return;
    }

    let cancelled = false;
    let attempts = 0;

    async function load() {
      try {
        const payload = await fetchAnalysisReport(executionId!);
        const state = await fetchAnalysisState(executionId!);
        const article = loadArticleFromSession();
        const body = state.article_text ?? article?.body ?? "";
        if (!cancelled) {
          setResult(factCheckFromReport(payload.report, body, state));
          setMarkdown(payload.report.markdown);
          setError(null);
          setLoading(false);
        }
      } catch {
        attempts += 1;
        if (attempts < 40 && !cancelled) {
          window.setTimeout(load, 1500);
          return;
        }
        if (!cancelled) {
          setError(
            "Report is not ready yet or the run did not produce a report. Return to the analysis dashboard to monitor progress.",
          );
          setLoading(false);
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [executionId]);

  if (loading) {
    return (
      <DashboardShell title="Results" subtitle="Loading report from API…">
        <ResultsSkeleton />
      </DashboardShell>
    );
  }

  if (error || !result) {
    return (
      <DashboardShell title="Results" subtitle="Report unavailable">
        <p className="text-sm text-slate-400">{error}</p>
        <div className="mt-4 flex gap-2">
          <Link href="/">
            <Button variant="secondary">Home</Button>
          </Link>
          {executionId ? (
            <Link href={`/analysis?id=${encodeURIComponent(executionId)}`}>
              <Button>Back to analysis</Button>
            </Link>
          ) : null}
        </div>
      </DashboardShell>
    );
  }

  const stats = {
    supported: result.claims.filter((c) => c.verdict === "supported").length,
    refuted: result.claims.filter((c) => c.verdict === "refuted").length,
    misleading: result.claims.filter((c) => c.verdict === "misleading").length,
    unverifiable: result.claims.filter((c) => c.verdict === "unverifiable").length,
  };

  function downloadMarkdown() {
    if (!markdown) return;
    const blob = new Blob([markdown], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `fact-checking-app-${executionId ?? "report"}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <DashboardShell
      title="Fact-check results"
      subtitle={result.articleTitle}
      actions={
        <div className="flex gap-2">
          <Link href={executionId ? `/analysis?id=${executionId}` : "/analysis"}>
            <Button variant="ghost" className="text-xs">
              Back to analysis
            </Button>
          </Link>
          <Button
            variant="secondary"
            className="text-xs"
            disabled={!markdown}
            onClick={downloadMarkdown}
          >
            <Download className="h-4 w-4" />
            Download report
          </Button>
        </div>
      }
    >
      <Card className="mb-8 overflow-hidden border-sky-500/10 bg-gradient-to-br from-tf-surface to-tf-bg">
        <CardContent className="p-6 sm:p-8">
          <CredibilitySummary
            score={result.overallCredibility}
            summary={result.summary}
            stats={stats}
          />
        </CardContent>
      </Card>

      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
          Claim-by-claim verdicts
        </h2>
        <span className="text-xs text-slate-600">
          {result.claims.length} claims analyzed
        </span>
      </div>

      <div className="grid gap-6">
        {result.claims.map((claim) => (
          <VerdictCard
            key={claim.id}
            claim={claim}
            evidence={result.evidence.filter((e) => e.claimId === claim.id)}
          />
        ))}
      </div>

      <Card className="mt-10">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-sky-400" />
            Final report
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-slate-400">
            Structured verdict from the Report Agent, including citations grounded in
            researcher and skeptic sources.
          </p>
          <Button className="mt-4" disabled={!markdown} onClick={downloadMarkdown}>
            <Download className="h-4 w-4" />
            Download Markdown from API
          </Button>
        </CardContent>
      </Card>
    </DashboardShell>
  );
}

function ResultsSkeleton() {
  return (
    <div className="animate-pulse space-y-4">
      <div className="h-32 rounded-xl bg-tf-surface" />
      <div className="h-48 rounded-xl bg-tf-surface" />
    </div>
  );
}