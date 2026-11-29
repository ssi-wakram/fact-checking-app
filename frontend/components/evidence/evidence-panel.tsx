import type { EvidenceItem } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ExternalLink } from "lucide-react";
import { cn } from "@/lib/cn";

const STANCE: Record<
  EvidenceItem["stance"],
  { label: string; tone: "emerald" | "rose" | "slate" }
> = {
  supporting: { label: "Supporting", tone: "emerald" },
  contradicting: { label: "Contradicting", tone: "rose" },
  neutral: { label: "Neutral", tone: "slate" },
};

export function EvidencePanel({
  items,
  title = "Evidence discovered",
  limit,
}: {
  items: EvidenceItem[];
  title?: string;
  limit?: number;
}) {
  const visible = limit ? items.slice(0, limit) : items;

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>{title}</CardTitle>
        <Badge tone="default">{items.length} items</Badge>
      </CardHeader>
      <CardContent className="space-y-3">
        {visible.length === 0 ? (
          <p className="text-sm text-slate-500 animate-pulse">
            Awaiting researcher output…
          </p>
        ) : (
          visible.map((ev) => {
            const s = STANCE[ev.stance];
            return (
              <article
                key={ev.id}
                className={cn(
                  "rounded-lg border border-tf-border bg-tf-bg/40 p-3",
                  "transition hover:border-sky-500/25",
                )}
              >
                <div className="mb-1 flex flex-wrap items-center gap-2">
                  <Badge tone={s.tone}>{s.label}</Badge>
                  {ev.researcher ? (
                    <span className="text-[10px] text-slate-500">
                      Researcher {ev.researcher.toUpperCase()}
                    </span>
                  ) : null}
                </div>
                <a
                  href={ev.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="group inline-flex items-center gap-1 text-sm font-medium text-sky-300 hover:text-sky-200"
                >
                  {ev.title}
                  <ExternalLink className="h-3.5 w-3.5 opacity-60 group-hover:opacity-100" />
                </a>
                <p className="mt-1 text-[11px] text-slate-500">{ev.source}</p>
                <p className="mt-2 text-xs leading-relaxed text-slate-400">
                  {ev.snippet}
                </p>
              </article>
            );
          })
        )}
      </CardContent>
    </Card>
  );
}