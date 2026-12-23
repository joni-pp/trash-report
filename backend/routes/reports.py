from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Report, ReportPhoto, ReportStatus, User
from backend.schemas import ReportCreate, ReportRead, ReportStatusUpdate
from backend.services.image_service import ImageProcessingError, save_processed_image

router = APIRouter(prefix="/api/reports", tags=["reports"])

BASE_DIR = Path(__file__).resolve().parents[2]
UPLOADS_DIR = BASE_DIR / "uploads"


def _get_uploaded_file(photo_path: str) -> Path:
    return UPLOADS_DIR / Path(photo_path).name


def _delete_report_files(report: Report) -> None:
    for photo_path in report.photo_paths:
        photo_file = _get_uploaded_file(photo_path)
        if photo_file.is_file():
            photo_file.unlink()


@router.post("", response_model=ReportRead, status_code=status.HTTP_201_CREATED)
def create_report(payload: ReportCreate, db: Session = Depends(get_db)) -> Report:
    if payload.user_id is not None and db.get(User, payload.user_id) is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    report = Report(**payload.model_dump())
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("", response_model=list[ReportRead])
def list_reports(
    status_filter: ReportStatus | None = Query(default=None, alias="status"),
    user_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[Report]:
    query = select(Report).order_by(Report.created_at.desc(), Report.id.desc())
    if status_filter is not None:
        query = query.where(Report.status == status_filter)
    if user_id is not None:
        query = query.where(Report.user_id == user_id)
    return list(db.scalars(query.offset(offset).limit(limit)).all())


@router.get("/{report_id}", response_model=ReportRead)
def get_report(report_id: int, db: Session = Depends(get_db)) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Сообщение не найдено")
    return report


@router.patch("/{report_id}/status", response_model=ReportRead)
def update_report_status(
    report_id: int,
    payload: ReportStatusUpdate,
    db: Session = Depends(get_db),
) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Сообщение не найдено")

    report.status = payload.status
    db.commit()
    db.refresh(report)
    return report


@router.post("/{report_id}/photo", response_model=ReportRead)
async def upload_report_photo(
    report_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Сообщение не найдено")

    content = await file.read()
    try:
        filename = save_processed_image(content, UPLOADS_DIR)
    except ImageProcessingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    old_photo = report.photo_path
    report.photo_path = f"/uploads/{filename}"
    db.commit()
    db.refresh(report)

    if old_photo:
        old_file = _get_uploaded_file(old_photo)
        if old_file.is_file():
            old_file.unlink()

    return report


@router.post("/{report_id}/photos", response_model=ReportRead)
async def upload_report_photos(
    report_id: int,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Сообщение не найдено")

    if len(files) > 5:
        raise HTTPException(status_code=400, detail="Можно загрузить максимум 5 фотографий")
    if len(files) == 0:
        raise HTTPException(status_code=400, detail="Добавьте хотя бы одну фотографию")
    if len(report.photos) + len(files) > 5:
        raise HTTPException(status_code=400, detail="У сообщения может быть не более 5 фотографий")

    processed_paths: list[Path] = []
    try:
        for upload in files:
            content = await upload.read()
            filename = save_processed_image(content, UPLOADS_DIR)
            processed_paths.append(UPLOADS_DIR / filename)
    except ImageProcessingError as exc:
        for path in processed_paths:
            if path.is_file() and path.parent == UPLOADS_DIR:
                path.unlink()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    report.photos.extend(
        ReportPhoto(path=f"/uploads/{path.name}") for path in processed_paths
    )
    db.commit()
    db.refresh(report)
    return report


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(report_id: int, db: Session = Depends(get_db)) -> None:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Сообщение не найдено")

    _delete_report_files(report)
    db.delete(report)
    db.commit()
