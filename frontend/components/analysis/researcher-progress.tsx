import type { ResearcherProgress as ResearcherProgressType } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ProgressBar } from "@/components/ui/progress-bar";

export function ResearcherProgressPanel({
  researchers,
}: {
  researchers: ResearcherProgressType[];
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Researcher progress</CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        {researchers.map((r) => {
          const pct = r.queriesTotal
            ? Math.round((r.queriesRun / r.queriesTotal) * 100)
            : 0;
          return (
            <div key={r.researcher}>
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="font-medium text-slate-200">
                  Researcher {r.researcher.toUpperCase()}
                </span>
                <span className="text-slate-500">{r.label}</span>
              </div>
              <ProgressBar value={pct} />
              <div className="mt-2 flex gap-4 text-[11px] text-slate-500">
                <span>
                  Queries {r.queriesRun}/{r.queriesTotal}
                </span>
                <span>{r.sourcesFound} sources</span>
              </div>
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}