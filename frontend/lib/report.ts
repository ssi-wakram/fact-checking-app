import type { FactCheckResult } from "./types";
import { AGENT_LABELS, type Verdict } from "./types";

const VERDICT_LABEL: Record<Verdict, string> = {
  supported: "Supported",
  refuted: "Refuted",
  misleading: "Misleading",
  unverifiable: "Unverifiable",
};

export function buildMarkdownReport(result: FactCheckResult): string {
  const lines: string[] = [
    `# Fact Checking App Fact-Check Report`,
    ``,
    `**Article:** ${result.articleTitle}`,
    `**Overall credibility:** ${result.overallCredibility}%`,
    `**Generated:** ${result.completedAt}`,
    ``,
    `## Executive summary`,
    ``,
    result.summary,
    ``,
    `## Claims`,
    ``,
  ];

  for (const claim of result.claims) {
    const verdict = claim.verdict
      ? VERDICT_LABEL[claim.verdict]
      : "Pending";
    lines.push(
      `### ${claim.id}`,
      ``,
      `> ${claim.text}`,
      ``,
      `- **Verdict:** ${verdict}`,
      `- **Confidence:** ${claim.confidence ?? "—"}%`,
      ``,
    );
    const ev = result.evidence.filter((e) => e.claimId === claim.id);
    if (ev.length) {
      lines.push(`**Sources:**`);
      for (const e of ev) {
        lines.push(`- [${e.title}](${e.url}) (${e.stance})`);
      }
      lines.push(``);
    }
  }

  lines.push(`## Methodology`, ``, `Multi-agent pipeline: ${Object.values(AGENT_LABELS).join(" → ")}.`, ``);

  return lines.join("\n");
}

export function downloadReport(result: FactCheckResult): void {
  const md = buildMarkdownReport(result);
  const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `fact-checking-app-report-${Date.now()}.md`;
  a.click();
  URL.revokeObjectURL(url);
}