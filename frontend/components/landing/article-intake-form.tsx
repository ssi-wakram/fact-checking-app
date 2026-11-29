"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { startAnalysis } from "@/lib/api";
import { SAMPLE_ARTICLE } from "@/lib/mock-data";
import { saveArticleForRun, saveExecutionId } from "@/lib/session";
import { Sparkles, FileType2 } from "lucide-react";

export function ArticleIntakeForm() {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(article: { title: string; body: string }) {
    setLoading(true);
    setError(null);
    try {
      const run = await startAnalysis({
        title: article.title || "Submitted article",
        text: article.body.trim(),
      });
      saveArticleForRun(article.title || "Submitted article", article.body.trim());
      saveExecutionId(run.execution_id);
      router.push(`/analysis?id=${encodeURIComponent(run.execution_id)}`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not reach the Fact Checking App API. Is the backend running?",
      );
      setLoading(false);
    }
  }

  return (
    <div className="w-full max-w-2xl space-y-5">
      <input
        type="text"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        placeholder="Article title (optional)"
        className="w-full rounded-lg border border-tf-border bg-tf-surface/80 px-4 py-3 text-sm text-slate-100 placeholder:text-slate-600 outline-none transition focus:border-sky-500/50 focus:ring-2 focus:ring-sky-500/20"
      />
      <textarea
        value={body}
        onChange={(e) => setBody(e.target.value)}
        placeholder="Paste article text here for multi-agent verification…"
        rows={10}
        className="w-full resize-y rounded-xl border border-tf-border bg-tf-surface/80 px-4 py-4 text-sm leading-relaxed text-slate-100 placeholder:text-slate-600 outline-none transition focus:border-sky-500/50 focus:ring-2 focus:ring-sky-500/20"
      />
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <Button
          loading={loading}
          disabled={!body.trim()}
          onClick={() => submit({ title, body })}
          className="sm:min-w-[180px]"
        >
          <Sparkles className="h-4 w-4" />
          Analyze Article
        </Button>
        <Button
          variant="secondary"
          disabled={loading}
          onClick={() => {
            setTitle(SAMPLE_ARTICLE.title);
            setBody(SAMPLE_ARTICLE.body);
            void submit(SAMPLE_ARTICLE);
          }}
        >
          <FileType2 className="h-4 w-4" />
          Load Sample Article
        </Button>
      </div>
      {error ? (
        <p className="rounded-lg border border-rose-500/30 bg-rose-950/30 px-3 py-2 text-sm text-rose-200">
          {error}
        </p>
      ) : (
        <p className="text-center text-xs text-slate-500 sm:text-left">
          Connects to your FastAPI backend ({process.env.NEXT_PUBLIC_API_URL ?? "set NEXT_PUBLIC_API_URL"}).
          Live agent events stream over SSE.
        </p>
      )}
    </div>
  );
}