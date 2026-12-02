from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_app_settings, get_llm_provider
from app.models import Report, User
from app.providers.base import LLMProvider
from app.schemas.report import ReportResponse, ReportSummary
from app.security.authz import authorize_workspace, get_current_user, get_db
from app.services import report_service, session_service
from app.services.report_service import ReportError, render_report_pdf

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["reports"])


@router.post("/sessions/{session_id}/report", response_model=ReportResponse, status_code=201)
def generate(
    workspace_id: str,
    session_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    provider: LLMProvider = Depends(get_llm_provider),
    settings: Settings = Depends(get_app_settings),
) -> ReportResponse:
    authorize_workspace(db, user, workspace_id)
    session = session_service.get_scoped(db, workspace_id=workspace_id, session_id=session_id)
    if session is None:
        raise HTTPException(404, "Session not found.")
    try:
        report = report_service.generate_report(db, provider, settings, session=session)
    except ReportError as exc:
        raise HTTPException(409, str(exc)) from exc
    return ReportResponse.model_validate(report)


@router.get("/reports", response_model=list[ReportSummary])
def list_reports(
    workspace_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ReportSummary]:
    authorize_workspace(db, user, workspace_id)
    rows = db.scalars(
        select(Report).where(Report.workspace_id == workspace_id).order_by(Report.created_at.desc())
    )
    return [ReportSummary.model_validate(r) for r in rows]


def _get_report(db: Session, workspace_id: str, report_id: str) -> Report:
    report = db.scalar(
        select(Report).where(Report.id == report_id, Report.workspace_id == workspace_id)
    )
    if report is None:
        raise HTTPException(404, "Report not found.")
    return report


@router.get("/reports/{report_id}", response_model=ReportResponse)
def get_report(
    workspace_id: str,
    report_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReportResponse:
    authorize_workspace(db, user, workspace_id)
    return ReportResponse.model_validate(_get_report(db, workspace_id, report_id))


@router.get("/reports/{report_id}/export")
def export_report(
    workspace_id: str,
    report_id: str,
    format: str = Query("md", pattern="^(md|pdf)$"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    authorize_workspace(db, user, workspace_id)
    report = _get_report(db, workspace_id, report_id)
    if format == "md":
        return Response(
            content=report.body_markdown,
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="report_{report_id}.md"'},
        )
    pdf = render_report_pdf(report)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="report_{report_id}.pdf"'},
    )
