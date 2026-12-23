"""Administrative API for viewing reports and dashboard statistics."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Report
from ..schemas import AdminReportDetail, AdminReportItem, AdminStats, ReportStatusUpdate

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats", response_model=AdminStats)
def get_stats(db: Session = Depends(get_db)) -> AdminStats:
    total = db.scalar(select(func.count(Report.id))) or 0
    counts = dict(
        db.execute(
            select(Report.status, func.count(Report.id)).group_by(Report.status)
        ).all()
    )
    return AdminStats(
        total=total,
        new=counts.get("new", 0),
        in_progress=counts.get("in_progress", 0),
        resolved=counts.get("resolved", 0),
    )


@router.get("/reports", response_model=list[AdminReportItem])
def list_reports(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[AdminReportItem]:
    query = select(Report).order_by(Report.created_at.desc(), Report.id.desc())
    if status:
        query = query.where(Report.status == status)
    reports = db.scalars(query.offset(offset).limit(limit)).all()
    return [AdminReportItem.model_validate(report) for report in reports]


@router.get("/reports/{report_id}", response_model=AdminReportDetail)
def get_report(report_id: int, db: Session = Depends(get_db)) -> AdminReportDetail:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    return AdminReportDetail.model_validate(report)


@router.patch("/reports/{report_id}/status", response_model=AdminReportDetail)
def update_report_status(
    report_id: int,
    payload: ReportStatusUpdate,
    db: Session = Depends(get_db),
) -> AdminReportDetail:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Заявка не найдена")

    report.status = payload.status
    db.commit()
    db.refresh(report)
    return AdminReportDetail.model_validate(report)
