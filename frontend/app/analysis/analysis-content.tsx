"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { DashboardShell } from "@/components/layout/dashboard-shell";
import { ArticlePanel } from "@/components/analysis/article-panel";
import { ClaimsPanel } from "@/components/claims/claims-panel";
import {
  AgentActivityTimeline,
  AgentPipeline,
} from "@/components/agents/agent-activity-timeline";
import { ResearcherProgressPanel } from "@/components/analysis/researcher-progress";
import { EvidencePanel } from "@/components/evidence/evidence-panel";
import { VerificationStatus } from "@/components/analysis/verification-status";
import { Button } from "@/components/ui/button";
import { useFactCheckAnalysis } from "@/hooks/use-fact-check-analysis";
import { loadExecutionId, saveExecutionId } from "@/lib/session";
import { ArrowRight, Radio, WifiOff } from "lucide-react";

export function AnalysisContent() {
  const params = useSearchParams();
  const queryId = params.get("id");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const executionId = queryId ?? sessionId;

  useEffect(() => {
    setSessionId(loadExecutionId());
  }, []);

  useEffect(() => {
    if (queryId) saveExecutionId(queryId);
  }, [queryId]);

  const { article, live, streamError, connection, errors, state } =
    useFactCheckAnalysis(executionId);

  if (!executionId) {
    return (
      <DashboardShell title="Analysis dashboard" subtitle="No active run">
        <p className="text-sm text-slate-400">
          Submit an article from the home page to start a live fact-check.
        </p>
        <Link href="/" className="mt-4 inline-block">
          <Button>Back to home</Button>
        </Link>
      </DashboardShell>
    );
  }

  const done = live?.done ?? false;
  const failed = live?.failed ?? state?.status === "failed";
  const verificationPct = live?.verificationPct ?? 5;

  return (
    <DashboardShell
      title="Analysis dashboard"
      subtitle="Live multi-agent fact-check pipeline"
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <ConnectionBadge connection={connection} />
          {done ? (
            <Link href={`/results?id=${encodeURIComponent(executionId)}`}>
              <Button variant="primary" className="text-xs sm:text-sm">
                View results
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          ) : (
            <span className="text-xs text-slate-500">
              {failed ? "Run ended with errors" : "Pipeline running…"}
            </span>
          )}
        </div>
      }
    >
      {(streamError || errors.length > 0) && (
        <div className="mb-4 space-y-2 rounded-lg border border-amber-500/25 bg-amber-950/20 px-4 py-3 text-sm text-amber-100">
          {streamError ? <p>{streamError}</p> : null}
          {errors.map((e) => (
            <p key={e}>{e}</p>
          ))}
        </div>
      )}

      {failed && !done ? (
        <div className="mb-4 rounded-lg border border-rose-500/30 bg-rose-950/25 px-4 py-3 text-sm text-rose-100">
          Analysis did not complete successfully
          {state?.status === "no_claims"
            ? ": no verifiable claims were found in this article."
            : "."}{" "}
          Partial outputs below reflect what agents finished before the run stopped.
        </div>
      ) : null}

      <div className="mb-6 grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <VerificationStatus percent={verificationPct} done={done} />
        </div>
        <ResearcherProgressPanel researchers={live?.researchers ?? []} />
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-5">
          <ArticlePanel title={article.title} body={article.body} />
          <ClaimsPanel claims={live?.claims ?? []} />
        </div>
        <div className="space-y-6 lg:col-span-7">
          <div>
            <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Agent fleet
            </h2>
            <AgentPipeline agents={live?.agents ?? []} />
          </div>
          <div className="grid gap-6 md:grid-cols-2">
            <AgentActivityTimeline events={live?.timeline ?? []} compact />
            <EvidencePanel items={live?.evidence ?? []} />
          </div>
        </div>
      </div>

      {done ? (
        <div className="mt-10 flex justify-center border-t border-tf-border pt-8">
          <Link href={`/results?id=${encodeURIComponent(executionId)}`}>
            <Button>
              Open results report
              <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      ) : null}
    </DashboardShell>
  );
}

function ConnectionBadge({
  connection,
}: {
  connection: "idle" | "live" | "reconnecting" | "closed";
}) {
  if (connection === "live") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-950/40 px-2 py-1 text-[10px] text-emerald-200">
        <Radio className="h-3 w-3" /> Live SSE
      </span>
    );
  }
  if (connection === "reconnecting") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-950/40 px-2 py-1 text-[10px] text-amber-100">
        Reconnecting…
      </span>
    );
  }
  if (connection === "closed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-slate-600/40 bg-slate-900/60 px-2 py-1 text-[10px] text-slate-400">
        <WifiOff className="h-3 w-3" /> Stream ended
      </span>
    );
  }
  return null;
}