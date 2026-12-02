"""Report agent: assemble a session's VALIDATED analyses into an executive
report (Markdown + PDF).

Any LLM-authored narrative is re-checked by the numeric-grounding gate against
the figures that already appear in the validated answers; if it introduces an
ungrounded number we fall back to a deterministic report that reproduces only
the validated findings. No fabricated numbers ever reach the report.
"""

from __future__ import annotations

import io
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.prompts import REPORT_SYSTEM
from app.config import Settings
from app.models import AgentRun, ChatSession, Report
from app.providers.base import LLMProvider
from app.schemas.report import ReportDraft
from app.security.validation import extract_numbers, validate_numeric_grounding

_CAP_LABELS = {
    "data_query": "Observed facts (SQL)",
    "statistics": "Statistical findings",
    "prediction": "Predictions",
    "document": "Document insights",
}

Section = tuple[str, list[str]]


class ReportError(ValueError):
    pass


def _collect_numbers(obj: Any, out: list[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_numbers(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_numbers(v, out)


def _grounded_numbers(runs: list[AgentRun]) -> list[float]:
    nums: list[float] = []
    for r in runs:
        nums.extend(extract_numbers(r.final_answer or ""))
        _collect_numbers(r.validation or {}, nums)
    return nums


def generate_report(
    db: Session, provider: LLMProvider, settings: Settings, *, session: ChatSession
) -> Report:
    runs = list(
        db.scalars(
            select(AgentRun)
            .where(AgentRun.session_id == session.id, AgentRun.status == "succeeded")
            .order_by(AgentRun.created_at)
        )
    )
    if not runs:
        raise ReportError("No completed analyses in this session to report on.")

    grounded_nums = _grounded_numbers(runs)
    evidence = "\n\n".join(
        f"[{r.intent or 'analysis'}] Q: {r.question}\nA: {r.final_answer}" for r in runs
    )
    draft, draft_ok = _draft(provider, evidence, grounded_nums)

    sections, summary_text = _build_sections(runs, draft, draft_ok)
    title = f"Analytics Report — {session.title}"
    subtitle = f"Generated {date.today().isoformat()} · {len(runs)} validated analyses"
    body_md = render_markdown(title, subtitle, sections)

    report = Report(
        workspace_id=session.workspace_id,
        session_id=session.id,
        title=title,
        summary=summary_text,
        body_markdown=body_md,
        run_count=len(runs),
        grounded=draft_ok,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def _draft(
    provider: LLMProvider, evidence: str, grounded_nums: list[float]
) -> tuple[ReportDraft, bool]:
    res = provider.structured(
        purpose="report", system=REPORT_SYSTEM, user=evidence, schema=ReportDraft
    )
    draft = res.value
    text = " ".join(
        [draft.executive_summary, *draft.key_findings, *draft.recommendations, draft.limitations]
    )
    report = validate_numeric_grounding(text, [], [], grounded_numbers=grounded_nums)
    return draft, report.grounded


def _build_sections(
    runs: list[AgentRun], draft: ReportDraft, draft_ok: bool
) -> tuple[list[Section], str]:
    sections: list[Section] = []

    if draft_ok and draft.executive_summary:
        summary = draft.executive_summary
    else:
        # Deterministic fallback: no invented prose, only validated findings.
        summary = (
            f"This report compiles {len(runs)} validated analyses. All figures are grounded in "
            "executed query and model results; narrative synthesis was reduced to the verified "
            "findings to avoid any unsupported claims."
        )
    sections.append(("Executive summary", [summary]))

    # Findings grouped by capability (fact / stat / prediction / document).
    by_cap: dict[str, list[str]] = {}
    for r in runs:
        label = _CAP_LABELS.get(r.intent or "", "Findings")
        line = f"**{r.question}** — {r.final_answer}"
        if r.sql:
            line += f"\n\n    Query: {r.sql.splitlines()[0] if r.sql else ''}"
        by_cap.setdefault(label, []).append(line)
    for label in _CAP_LABELS.values():
        if label in by_cap:
            sections.append((label, by_cap[label]))

    if draft_ok and draft.key_findings:
        sections.append(("Key findings", [f"- {f}" for f in draft.key_findings]))
    if draft_ok and draft.recommendations:
        sections.append(("Recommendations", [f"- {r}" for r in draft.recommendations]))

    limitations = [
        draft.limitations
        if (draft_ok and draft.limitations)
        else "Findings reflect the uploaded data only; predictions carry uncertainty and are not guarantees."
    ]
    sections.append(("Limitations & assumptions", limitations))
    return sections, summary


def render_markdown(title: str, subtitle: str, sections: list[Section]) -> str:
    parts = [f"# {title}", f"_{subtitle}_", ""]
    for heading, paras in sections:
        parts.append(f"## {heading}")
        parts.extend(paras)
        parts.append("")
    return "\n".join(parts).strip() + "\n"


def render_pdf(title: str, subtitle: str, sections: list[Section]) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=title)
    styles = getSampleStyleSheet()
    flow: list[Any] = [
        Paragraph(_esc(title), styles["Title"]),
        Paragraph(_esc(subtitle), styles["Italic"]),
        Spacer(1, 12),
    ]
    for heading, paras in sections:
        flow.append(Paragraph(_esc(heading), styles["Heading2"]))
        for p in paras:
            flow.append(Paragraph(_esc(p).replace("\n", "<br/>"), styles["BodyText"]))
            flow.append(Spacer(1, 4))
        flow.append(Spacer(1, 8))
    doc.build(flow)
    return buf.getvalue()


def _esc(text: str) -> str:
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("**", "")
    )


def render_report_pdf(report: Report) -> bytes:
    """Re-render a stored report to PDF from its section structure (markdown parse-back)."""
    title = report.title
    subtitle = f"{report.run_count} validated analyses"
    sections: list[Section] = []
    heading: str | None = None
    buf: list[str] = []
    for line in report.body_markdown.splitlines():
        if line.startswith("## "):
            if heading is not None:
                sections.append((heading, [b for b in buf if b.strip()]))
            heading, buf = line[3:].strip(), []
        elif line.startswith("# ") or line.startswith("_"):
            continue
        else:
            buf.append(line)
    if heading is not None:
        sections.append((heading, [b for b in buf if b.strip()]))
    return render_pdf(title, subtitle, sections)
