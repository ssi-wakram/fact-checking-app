import type {
  AnalyzeStartResponse,
  BackendAnalysisState,
  BackendFactCheckReport,
} from "./api-types";

function apiBase(): string {
  const base = process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "");
  if (!base) {
    throw new Error(
      "NEXT_PUBLIC_API_URL is not set. Copy frontend/.env.example to .env.local.",
    );
  }
  return base;
}

export async function startAnalysis(input: {
  title?: string;
  text: string;
}): Promise<AnalyzeStartResponse> {
  const res = await fetch(`${apiBase()}/api/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: input.title, text: input.text }),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || `Failed to start analysis (${res.status})`);
  }
  return res.json();
}

export async function fetchAnalysisState(
  executionId: string,
): Promise<BackendAnalysisState> {
  const res = await fetch(`${apiBase()}/api/analysis/${executionId}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Analysis not found (${res.status})`);
  }
  return res.json();
}

export async function fetchAnalysisReport(executionId: string): Promise<{
  execution_id: string;
  status: string;
  report: BackendFactCheckReport;
}> {
  const res = await fetch(`${apiBase()}/api/analysis/${executionId}/report`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(body || `Report unavailable (${res.status})`);
  }
  return res.json();
}

export function analysisEventsUrl(executionId: string): string {
  return `${apiBase()}/api/analysis/${executionId}/events`;
}