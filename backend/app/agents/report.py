import json
from collections import Counter
from typing import Dict, List, Set
from uuid import uuid4

from pydantic import BaseModel, Field

from app.models.extractor import ExtractedClaim
from app.models.report import (
    ClaimReportSection,
    FactCheckReport,
    ReportRequest,
    SourceCredibilityRow,
    SourceSaysItem,
    allowed_source_urls,
    evidence_index,
    utc_now,
)
from app.models.verifier import VerdictType
from app.tools.llm import LLMService


class ReportNarrativeDraft(BaseModel):
    article_overview: str = Field(..., max_length=4000)
    overall_assessment: str = Field(..., max_length=4000)
    final_assessment: str = Field(..., max_length=4000)


REPORT_NARRATIVE_SYSTEM = """You write neutral Fact Checking App fact-check narratives.

Given article context and structured verification outcomes, produce concise professional prose.
Do not sensationalize. Do not invent facts, sources, or URLs. Refer only to provided claim summaries.

Output JSON with article_overview, overall_assessment, final_assessment (2–4 sentences each)."""


def _verdict_distribution(verifications) -> Dict[str, int]:
    counts = Counter(v.verdict.value for v in verifications)
    for key in VerdictType:
        counts.setdefault(key.value, 0)
    return dict(counts)


def _overall_credibility(verifications) -> float:
    if not verifications:
        return 0.0
    weights = {
        VerdictType.SUPPORTED: 1.0,
        VerdictType.MOSTLY_SUPPORTED: 0.85,
        VerdictType.MISLEADING: 0.35,
        VerdictType.UNSUPPORTED: 0.2,
        VerdictType.CONTRADICTED: 0.1,
        VerdictType.INSUFFICIENT_EVIDENCE: 0.45,
    }
    total = 0.0
    for v in verifications:
        total += v.confidence_score * weights.get(v.verdict, 0.5)
    return round(total / len(verifications), 1)


def _demo_narratives(
    request: ReportRequest, credibility: float, distribution: Dict[str, int]
) -> ReportNarrativeDraft:
    title = request.article_title or "Submitted article"
    supported = distribution.get(VerdictType.SUPPORTED.value, 0)
    contradicted = distribution.get(VerdictType.CONTRADICTED.value, 0)
    insufficient = distribution.get(VerdictType.INSUFFICIENT_EVIDENCE.value, 0)
    return ReportNarrativeDraft(
        article_overview=(
            f"This report evaluates {len(request.claims)} factual claim(s) extracted from "
            f'"{title}". Each claim was researched independently, challenged by a skeptic agent, '
            "and verified against retrieved public sources."
        ),
        overall_assessment=(
            f"The composite credibility index is {credibility}/100 (derived from verdict types and "
            f"per-claim confidence). The distribution includes {supported} supported, "
            f"{contradicted} contradicted, and {insufficient} insufficient-evidence finding(s)."
        ),
        final_assessment=(
            "Readers should treat this assessment as evidence-based but provisional: it reflects "
            "sources available at retrieval time and documented agent limitations below."
        ),
    )


async def _narratives(
    request: ReportRequest,
    credibility: float,
    distribution: Dict[str, int],
    llm: LLMService,
    use_llm: bool,
) -> ReportNarrativeDraft:
    if not use_llm:
        return _demo_narratives(request, credibility, distribution)
    summary = {
        "title": request.article_title,
        "claim_count": len(request.claims),
        "distribution": distribution,
        "credibility_index": credibility,
        "claims": [
            {
                "id": c.claim_id,
                "text": c.normalized_claim,
                "verdict": next(
                    v.verdict.value for v in request.verifications if v.claim_id == c.claim_id
                ),
            }
            for c in request.claims
        ],
    }
    return await llm.complete_structured(
        system=REPORT_NARRATIVE_SYSTEM,
        user=json.dumps(summary, indent=2),
        response_model=ReportNarrativeDraft,
        temperature=0.2,
    )


def _build_claim_sections(
    request: ReportRequest,
    allowed: Set[str],
) -> List[ClaimReportSection]:
    sections: List[ClaimReportSection] = []
    for claim in request.claims:
        verification = next(v for v in request.verifications if v.claim_id == claim.claim_id)
        what_sources_say: List[SourceSaysItem] = []
        for cite in verification.supporting_evidence + verification.contradicting_evidence:
            if cite.url not in allowed:
                continue
            what_sources_say.append(
                SourceSaysItem(
                    url=cite.url,
                    title=cite.title,
                    excerpt=cite.excerpt,
                    attribution=cite.source,
                )
            )

        supporting = [c for c in verification.supporting_evidence if c.url in allowed]
        contradicting = [c for c in verification.contradicting_evidence if c.url in allowed]

        sections.append(
            ClaimReportSection(
                claim_id=claim.claim_id,
                original_article_claim=claim.original_text,
                normalized_claim=claim.normalized_claim,
                what_sources_say=what_sources_say,
                verifier_conclusion=verification.reasoning,
                verdict=verification.verdict,
                confidence_score=verification.confidence_score,
                supporting_evidence=supporting,
                contradicting_evidence=contradicting,
                unresolved_questions=verification.unresolved_questions,
                limitations=verification.limitations,
            )
        )
    return sections


def _build_source_credibility(
    request: ReportRequest,
    allowed: Set[str],
) -> List[SourceCredibilityRow]:
    by_url: Dict[str, SourceCredibilityRow] = {}
    for row in request.research:
        for ev in row.evidence:
            if ev.url not in allowed:
                continue
            if ev.url not in by_url:
                by_url[ev.url] = SourceCredibilityRow(
                    url=ev.url,
                    title=ev.title,
                    publisher=ev.publisher,
                    publication_date=ev.publication_date,
                    source_quality=ev.source_quality.value,
                    researcher=row.researcher,
                    referenced_by_claims=[],
                )
            if ev.claim_id not in by_url[ev.url].referenced_by_claims:
                by_url[ev.url].referenced_by_claims.append(ev.claim_id)
    return sorted(by_url.values(), key=lambda r: r.url)


def _collect_unresolved_and_limits(request: ReportRequest) -> tuple[List[str], List[str]]:
    questions: List[str] = []
    limits: List[str] = []
    for v in request.verifications:
        questions.extend(v.unresolved_questions)
        limits.extend(v.limitations)
    for s in request.skeptic_results:
        limits.extend(s.missing_context)

    def uniq(items: List[str]) -> List[str]:
        seen: Set[str] = set()
        out: List[str] = []
        for i in items:
            key = i.strip()
            if key and key not in seen:
                seen.add(key)
                out.append(key)
        return out

    return uniq(questions), uniq(limits)


def validate_report_citations(report: FactCheckReport, allowed: Set[str]) -> List[str]:
    violations: List[str] = []
    for section in report.claims_analyzed:
        for cite in section.supporting_evidence + section.contradicting_evidence:
            if cite.url not in allowed:
                violations.append(
                    f"Fabricated or unknown citation URL in {section.claim_id}: {cite.url}"
                )
        for item in section.what_sources_say:
            if item.url not in allowed:
                violations.append(
                    f"Unknown source URL in what_sources_say for {section.claim_id}: {item.url}"
                )
    for row in report.source_credibility:
        if row.url not in allowed:
            violations.append(f"Unknown URL in source_credibility: {row.url}")
    return violations


def render_markdown(report: FactCheckReport) -> str:
    lines: List[str] = [
        "# Fact Checking App Fact-Check Report",
        "",
        f"**Report ID:** {report.report_id}",
        f"**Generated:** {report.generated_at.isoformat()}",
        "",
        "## 1. Article overview",
        "",
        report.article_overview,
        "",
        "## 2. Overall assessment",
        "",
        report.overall_assessment,
        "",
        "## 3. Total claims extracted",
        "",
        str(report.total_claims_extracted),
        "",
        "## 4. Verdict distribution",
        "",
    ]
    for verdict, count in sorted(report.verdict_distribution.items()):
        lines.append(f"- **{verdict}:** {count}")
    lines.extend(["", "## 5. Individual claim analysis", ""])

    for section in report.claims_analyzed:
        lines.extend(
            [
                f"### {section.claim_id}",
                "",
                "**What the article claims (original wording):**",
                f"> {section.original_article_claim}",
                "",
                "**Normalized claim:**",
                section.normalized_claim,
                "",
                f"**Verifier verdict:** {section.verdict.value} (confidence {section.confidence_score}%)",
                "",
                "**What the verifier concludes:**",
                section.verifier_conclusion,
                "",
                "**What sources say:**",
            ]
        )
        if section.what_sources_say:
            for s in section.what_sources_say:
                lines.append(f"- [{s.title}]({s.url}) ({s.attribution}): \"{s.excerpt}\"")
        else:
            lines.append("- _No grounded source excerpts cited._")
        lines.extend(["", "**6. Evidence supporting this verdict:**", ""])
        if section.supporting_evidence:
            for e in section.supporting_evidence:
                lines.append(f"- [{e.title}]({e.url}) — \"{e.excerpt}\"")
        else:
            lines.append("- _None listed._")
        lines.extend(["", "**7. Evidence contradicting this verdict:**", ""])
        if section.contradicting_evidence:
            for e in section.contradicting_evidence:
                lines.append(f"- [{e.title}]({e.url}) — \"{e.excerpt}\"")
        else:
            lines.append("- _None listed._")
        if section.unresolved_questions:
            lines.extend(["", "**Unresolved questions (claim-level):**", ""])
            for q in section.unresolved_questions:
                lines.append(f"- {q}")
        if section.limitations:
            lines.extend(["", "**Limitations (claim-level):**", ""])
            for lim in section.limitations:
                lines.append(f"- {lim}")
        lines.append("")

    lines.extend(["## 8. Source credibility information", ""])
    if report.source_credibility:
        for row in report.source_credibility:
            pub = row.publication_date or "date unknown"
            claims = ", ".join(row.referenced_by_claims)
            lines.append(
                f"- [{row.title}]({row.url}) — quality: {row.source_quality}; "
                f"publisher: {row.publisher or 'n/a'}; published: {pub}; claims: {claims}"
            )
    else:
        lines.append("_No researcher sources indexed._")

    lines.extend(
        [
            "",
            "## 9. Confidence scores",
            "",
        ]
    )
    for section in report.claims_analyzed:
        lines.append(f"- {section.claim_id}: {section.confidence_score}%")

    lines.extend(["", "## 10. Unresolved questions and limitations", ""])
    if report.unresolved_questions:
        for q in report.unresolved_questions:
            lines.append(f"- {q}")
    if report.limitations:
        lines.append("")
        lines.append("**Limitations:**")
        for lim in report.limitations:
            lines.append(f"- {lim}")

    lines.extend(["", "## 11. Final assessment", "", report.final_assessment, ""])
    lines.extend(["", "---", report.methodology_note, ""])
    return "\n".join(lines)


async def build_fact_check_report(
    request: ReportRequest,
    *,
    llm: LLMService,
    use_llm: bool,
) -> FactCheckReport:
    allowed = allowed_source_urls(
        request.research, request.verifications, request.skeptic_results
    )
    distribution = _verdict_distribution(request.verifications)
    credibility = _overall_credibility(request.verifications)
    narratives = await _narratives(request, credibility, distribution, llm, use_llm)
    claim_sections = _build_claim_sections(request, allowed)
    source_rows = _build_source_credibility(request, allowed)
    unresolved, limitations = _collect_unresolved_and_limits(request)

    report = FactCheckReport(
        report_id=f"RPT-{uuid4().hex[:12]}",
        generated_at=utc_now(),
        article_title=request.article_title,
        article_overview=narratives.article_overview,
        overall_assessment=narratives.overall_assessment,
        total_claims_extracted=len(request.claims),
        verdict_distribution=distribution,
        claims_analyzed=claim_sections,
        source_credibility=source_rows,
        unresolved_questions=unresolved,
        limitations=limitations,
        final_assessment=narratives.final_assessment,
        markdown="",
    )
    report.markdown = render_markdown(report)
    violations = validate_report_citations(report, allowed)
    if violations:
        raise ValueError("Citation integrity check failed: " + "; ".join(violations))
    return report