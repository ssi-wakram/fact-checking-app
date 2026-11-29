import type { AgentState } from "@/lib/types";
import { Badge } from "@/components/ui/badge";

const CONFIG: Record<
  AgentState,
  { label: string; tone: "slate" | "sky" | "emerald" | "amber" | "rose" }
> = {
  waiting: { label: "Waiting", tone: "slate" },
  working: { label: "Working", tone: "sky" },
  completed: { label: "Completed", tone: "emerald" },
  retrying: { label: "Retrying", tone: "amber" },
  failed: { label: "Failed", tone: "rose" },
};

export function AgentStateBadge({ state }: { state: AgentState }) {
  const { label, tone } = CONFIG[state];
  return <Badge tone={tone}>{label}</Badge>;
}