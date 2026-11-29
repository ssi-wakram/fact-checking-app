import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ProgressBar } from "@/components/ui/progress-bar";
import { Badge } from "@/components/ui/badge";

export function VerificationStatus({
  percent,
  done,
}: {
  percent: number;
  done: boolean;
}) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>Verification status</CardTitle>
        <Badge tone={done ? "emerald" : "sky"}>
          {done ? "Complete" : "In progress"}
        </Badge>
      </CardHeader>
      <CardContent>
        <p className="mb-3 text-sm text-slate-400">
          {done
            ? "All claims evaluated. View the full report on the results screen."
            : "Agents are researching and cross-checking extracted claims."}
        </p>
        <ProgressBar value={percent} />
        <p className="mt-2 text-right text-xs tabular-nums text-slate-500">
          {percent}%
        </p>
      </CardContent>
    </Card>
  );
}