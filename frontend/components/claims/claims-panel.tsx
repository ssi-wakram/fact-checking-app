import type { Claim, Verdict } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/cn";

const STATUS_LABEL: Record<Claim["status"], string> = {
  pending: "Pending",
  researching: "Researching",
  verifying: "Verifying",
  complete: "Complete",
};

const STATUS_TONE: Record<
  Claim["status"],
  "slate" | "sky" | "amber" | "emerald"
> = {
  pending: "slate",
  researching: "sky",
  verifying: "amber",
  complete: "emerald",
};

const VERDICT_LABEL: Record<Verdict, string> = {
  supported: "Supported",
  refuted: "Refuted",
  misleading: "Misleading",
  unverifiable: "Unverifiable",
};

export function ClaimsPanel({ claims }: { claims: Claim[] }) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>Extracted factual claims</CardTitle>
        <Badge tone="sky">{claims.length} claims</Badge>
      </CardHeader>
      <CardContent className="space-y-3">
        {claims.map((claim) => (
          <div
            key={claim.id}
            className={cn(
              "rounded-lg border border-tf-border bg-tf-surface-2/60 p-4 transition-colors duration-300",
              claim.status === "researching" && "border-sky-500/30",
              claim.status === "verifying" && "border-amber-500/25",
            )}
          >
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <span className="font-mono text-[10px] text-slate-500">
                {claim.id}
              </span>
              <Badge tone={STATUS_TONE[claim.status]}>
                {STATUS_LABEL[claim.status]}
              </Badge>
              {claim.verdict ? (
                <Badge tone="default">{VERDICT_LABEL[claim.verdict]}</Badge>
              ) : null}
            </div>
            <p className="text-sm leading-relaxed text-slate-200">{claim.text}</p>
            <p className="mt-2 border-l-2 border-sky-500/30 pl-3 text-xs italic text-slate-500">
              &ldquo;{claim.quote}&rdquo;
            </p>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}