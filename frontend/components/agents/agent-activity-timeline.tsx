import type { AgentActivity, AgentNodeState } from "@/lib/types";
import { AGENT_LABELS } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { AgentStateBadge } from "./agent-state-badge";
import { ProgressBar } from "@/components/ui/progress-bar";
import { cn } from "@/lib/cn";
import {
  Bot,
  FileSearch,
  Search,
  ShieldAlert,
  Scale,
  FileText,
} from "lucide-react";

const ICONS = {
  extractor: FileSearch,
  researcher_a: Search,
  researcher_b: Search,
  skeptic: ShieldAlert,
  verifier: Scale,
  report: FileText,
} as const;

export function AgentPipeline({ agents }: { agents: AgentNodeState[] }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {agents.map((node) => {
        const Icon = ICONS[node.agent] ?? Bot;
        const active = node.state === "working" || node.state === "retrying";
        return (
          <div
            key={node.agent}
            className={cn(
              "rounded-lg border border-tf-border bg-tf-surface-2/80 p-3 transition-all duration-300",
              active && "border-sky-500/40 shadow-lg shadow-sky-950/40",
              node.state === "completed" && "border-emerald-500/20",
            )}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <span
                  className={cn(
                    "flex h-8 w-8 items-center justify-center rounded-md border border-tf-border bg-tf-bg",
                    active && "animate-pulse border-sky-500/40",
                  )}
                >
                  <Icon className="h-4 w-4 text-sky-300" />
                </span>
                <div>
                  <p className="text-xs font-medium text-slate-200">
                    {AGENT_LABELS[node.agent]}
                  </p>
                  <p className="text-[11px] text-slate-500">{node.detail}</p>
                </div>
              </div>
              <AgentStateBadge state={node.state} />
            </div>
            {node.progress !== undefined ? (
              <div className="mt-3">
                <ProgressBar
                  value={node.progress}
                  indeterminate={active && node.progress < 100}
                />
              </div>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}

export function AgentActivityTimeline({
  events,
  compact,
}: {
  events: AgentActivity[];
  compact?: boolean;
}) {
  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle>Agent activity timeline</CardTitle>
      </CardHeader>
      <CardContent className={compact ? "max-h-72 overflow-y-auto pr-2" : ""}>
        <ol className="relative space-y-0 border-l border-tf-border pl-4">
          {events.map((event, i) => (
            <li key={event.id} className="relative pb-6 last:pb-0">
              <span
                className={cn(
                  "absolute -left-[5px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-tf-bg",
                  event.state === "completed" && "bg-emerald-400",
                  event.state === "working" && "bg-sky-400 animate-pulse",
                  event.state === "retrying" && "bg-amber-400",
                  event.state === "failed" && "bg-rose-400",
                  event.state === "waiting" && "bg-slate-600",
                )}
              />
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[10px] font-mono text-slate-500">
                  {event.timestamp}
                </span>
                <span className="text-xs font-medium text-sky-200/90">
                  {AGENT_LABELS[event.agent]}
                </span>
                {event.claimId ? (
                  <span className="text-[10px] text-slate-500">{event.claimId}</span>
                ) : null}
              </div>
              <p
                className={cn(
                  "mt-1 text-sm text-slate-300",
                  i === 0 && "animate-in fade-in",
                )}
              >
                {event.message}
              </p>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  );
}