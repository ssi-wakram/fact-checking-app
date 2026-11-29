import { Suspense } from "react";
import { ResultsContent } from "./results-content";

export default function ResultsPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-6xl px-4 py-16 text-center text-sm text-slate-500">
          Loading results…
        </div>
      }
    >
      <ResultsContent />
    </Suspense>
  );
}