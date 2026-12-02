from __future__ import annotations

import os

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_app_settings, get_dataset_service
from app.ingestion.csv_ingest import IngestionError
from app.models import Dataset, User
from app.obs import get_logger, log_event, new_correlation_id
from app.schemas.dataset import DatasetResponse, DatasetSummary
from app.security.authz import authorize_workspace, get_current_user, get_db
from app.services.dataset_service import DatasetService

router = APIRouter(prefix="/workspaces/{workspace_id}/datasets", tags=["datasets"])
log = get_logger("api.datasets")


def _detail(dataset: Dataset, svc: DatasetService) -> DatasetResponse:
    profile = dataset.profile_json or {}
    return DatasetResponse(
        id=dataset.id,
        workspace_id=dataset.workspace_id,
        name=dataset.name,
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        data_quality_score=dataset.data_quality_score,
        schema_=dataset.schema_json,
        columns=profile.get("columns", {}),
        duplicate_rows=profile.get("duplicate_rows", 0),
        preview=svc.preview(dataset),
        created_at=dataset.created_at,
    )


@router.post("", response_model=DatasetResponse, status_code=201)
async def upload(
    workspace_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    svc: DatasetService = Depends(get_dataset_service),
    settings: Settings = Depends(get_app_settings),
) -> DatasetResponse:
    new_correlation_id()
    authorize_workspace(db, user, workspace_id)
    name = file.filename or "dataset.csv"
    ext = os.path.splitext(name)[1].lstrip(".").lower()
    if ext and ext not in settings.allowed_extensions:
        raise HTTPException(400, f"Unsupported file type: .{ext}")
    if ext not in ("csv", ""):
        raise HTTPException(400, "Phase 1/2 support CSV upload; other formats arrive in Phase 3.")
    data = await file.read()
    try:
        dataset = svc.register_csv(db, workspace_id=workspace_id, data=data, name=name)
    except IngestionError as exc:
        raise HTTPException(400, str(exc)) from exc
    log_event(log, "dataset_registered", dataset_id=dataset.id, rows=dataset.row_count)
    return _detail(dataset, svc)


@router.get("", response_model=list[DatasetSummary])
def list_datasets(
    workspace_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DatasetSummary]:
    authorize_workspace(db, user, workspace_id)
    rows = db.scalars(
        select(Dataset)
        .where(Dataset.workspace_id == workspace_id)
        .order_by(Dataset.created_at.desc())
    )
    return [DatasetSummary.model_validate(d) for d in rows]


@router.get("/{dataset_id}", response_model=DatasetResponse)
def get_dataset(
    workspace_id: str,
    dataset_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    svc: DatasetService = Depends(get_dataset_service),
) -> DatasetResponse:
    authorize_workspace(db, user, workspace_id)
    dataset = db.scalar(
        select(Dataset).where(Dataset.id == dataset_id, Dataset.workspace_id == workspace_id)
    )
    if dataset is None:
        raise HTTPException(404, "Dataset not found.")
    return _detail(dataset, svc)
