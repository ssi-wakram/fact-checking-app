import type { Claim, EvidenceItem, Verdict } from "@/lib/types";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ProgressBar } from "@/components/ui/progress-bar";
import { CredibilityRing } from "@/components/ui/credibility-ring";
import { cn } from "@/lib/cn";

const VERDICT: Record<
  Verdict,
  { label: string; tone: "emerald" | "rose" | "amber" | "slate" }
> = {
  supported: { label: "Supported", tone: "emerald" },
  refuted: { label: "Refuted", tone: "rose" },
  misleading: { label: "Misleading", tone: "amber" },
  unverifiable: { label: "Unverifiable", tone: "slate" },
};

export function VerdictCard({
  claim,
  evidence,
}: {
  claim: Claim;
  evidence: EvidenceItem[];
}) {
  if (!claim.verdict || claim.confidence === undefined) return null;
  const v = VERDICT[claim.verdict];
  const supporting = evidence.filter((e) => e.stance === "supporting");
  const contradicting = evidence.filter((e) => e.stance === "contradicting");

  return (
    <Card
      className={cn(
        "overflow-hidden",
        claim.verdict === "refuted" && "border-rose-500/20",
        claim.verdict === "supported" && "border-emerald-500/20",
      )}
    >
      <CardContent className="p-0">
        <div className="border-b border-tf-border bg-tf-surface-2/50 px-5 py-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs text-slate-500">{claim.id}</span>
            <Badge tone={v.tone}>{v.label}</Badge>
          </div>
          <p className="mt-2 text-sm font-medium text-white">{claim.text}</p>
          <div className="mt-4">
            <div className="mb-1 flex justify-between text-[11px] text-slate-500">
              <span>Confidence</span>
              <span className="tabular-nums text-slate-300">
                {claim.confidence}%
              </span>
            </div>
            <ProgressBar value={claim.confidence} />
          </div>
        </div>
        <EvidenceSection
          title="Supporting evidence"
          items={supporting}
          empty="None cited"
        />
        <EvidenceSection
          title="Contradictory evidence"
          items={contradicting}
          empty="None found"
          bordered
        />
      </CardContent>
    </Card>
  );
}

function EvidenceSection({
  title,
  items,
  empty,
  bordered,
}: {
  title: string;
  items: EvidenceItem[];
  empty: string;
  bordered?: boolean;
}) {
  return (
    <div
      className={cn(
        "border-t border-tf-border p-4",
        bordered && "bg-tf-bg/30",
      )}
    >
      <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-500">
        {title}
      </h4>
      {items.length === 0 ? (
        <p className="text-xs text-slate-600">{empty}</p>
      ) : (
        <ul className="space-y-3">
          {items.map((ev) => (
            <li key={ev.id}>
              <a
                href={ev.url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm text-sky-300 hover:underline"
              >
                {ev.title}
              </a>
              <p className="mt-1 text-xs text-slate-500">{ev.snippet}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function CredibilitySummary({
  score,
  summary,
  stats,
}: {
  score: number;
  summary: string;
  stats: {
    supported: number;
    refuted: number;
    misleading: number;
    unverifiable: number;
  };
}) {
  const rows = [
    { label: "Supported", value: stats.supported, color: "bg-emerald-500" },
    { label: "Refuted", value: stats.refuted, color: "bg-rose-500" },
    { label: "Misleading", value: stats.misleading, color: "bg-amber-500" },
    { label: "Unverifiable", value: stats.unverifiable, color: "bg-slate-500" },
  ];
  const total = rows.reduce((a, b) => a + b.value, 0) || 1;

  return (
    <div className="grid gap-6 lg:grid-cols-[auto_1fr]">
      <div className="flex justify-center lg:justify-start">
        <div className="rounded-xl border border-tf-border bg-tf-surface/80 p-6">
          <CredibilityRing value={score} label="Credibility index" />
        </div>
      </div>
      <div>
        <h2 className="text-lg font-semibold text-white">
          Overall article credibility
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-400">{summary}</p>
        <div className="mt-6 space-y-3">
          <div className="flex h-3 overflow-hidden rounded-full bg-slate-800">
            {rows.map((r) =>
              r.value ? (
                <div
                  key={r.label}
                  className={cn(r.color, "transition-all duration-500")}
                  style={{ width: `${(r.value / total) * 100}%` }}
                />
              ) : null,
            )}
          </div>
          <div className="flex flex-wrap gap-4 text-xs text-slate-400">
            {rows.map((r) => (
              <span key={r.label} className="inline-flex items-center gap-1.5">
                <span className={cn("h-2 w-2 rounded-full", r.color)} />
                {r.label} ({r.value})
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}