import { Suspense } from "react";
import { AnalysisContent } from "./analysis-content";

export default function AnalysisPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-6xl px-4 py-16 text-center text-sm text-slate-500">
          Loading analysis…
        </div>
      }
    >
      <AnalysisContent />
    </Suspense>
  );
}