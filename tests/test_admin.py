from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.main import app
from backend.models import Report, ReportPhoto


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db

    db = TestingSession()
    now = datetime.now(timezone.utc)
    db.add_all(
        [
            Report(
                title="Переполненный контейнер",
                description="Контейнер переполнен.",
                address="ул. Ленина, 10",
                latitude=45.01,
                longitude=38.99,
                status="new",
                created_at=now,
                updated_at=now,
            ),
            Report(
                title="Мусор рядом",
                description="Мусор находится рядом с площадкой.",
                address="ул. Мира, 20",
                latitude=45.02,
                longitude=39.01,
                status="resolved",
                created_at=now - timedelta(hours=1),
                updated_at=now - timedelta(hours=1),
            ),
        ]
    )
    db.commit()
    db.close()

    yield TestClient(app)

    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def test_admin_stats(client):
    response = client.get("/api/admin/stats")
    assert response.status_code == 200
    assert response.json() == {
        "total": 2,
        "new": 1,
        "in_progress": 0,
        "resolved": 1,
    }


def test_reports_are_newest_first(client):
    response = client.get("/api/admin/reports")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [1, 2]


def test_report_filter(client):
    response = client.get("/api/admin/reports?status=resolved")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "resolved"


def test_update_report_status(client):
    response = client.patch("/api/reports/1/status", json={"status": "in_progress"})
    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"

    filtered = client.get("/api/admin/reports?status=in_progress")
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["id"] == 1


def test_admin_update_report_status(client):
    response = client.patch("/api/admin/reports/1/status", json={"status": "resolved"})
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"


def test_admin_update_report_status_rejects_missing_report(client):
    response = client.patch("/api/admin/reports/999/status", json={"status": "resolved"})
    assert response.status_code == 404


def test_report_details_and_404(client):
    response = client.get("/api/admin/reports/1")
    assert response.status_code == 200
    assert response.json()["title"] == "Переполненный контейнер"

    missing = client.get("/api/admin/reports/999")
    assert missing.status_code == 404


def test_delete_report_removes_related_photos_and_files(client, tmp_path, monkeypatch):
    from backend.routes import reports as reports_routes

    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir()
    monkeypatch.setattr(reports_routes, "BASE_DIR", tmp_path)
    monkeypatch.setattr(reports_routes, "UPLOADS_DIR", uploads_dir)

    legacy = uploads_dir / "legacy.jpg"
    extra = uploads_dir / "extra.jpg"
    legacy.write_bytes(b"legacy")
    extra.write_bytes(b"extra")

    from backend.database import get_db
    db_override = app.dependency_overrides[get_db]
    db = db_override().__next__()
    report = db.get(Report, 1)
    report.photo_path = "/uploads/legacy.jpg"
    report.photos.append(ReportPhoto(path="/uploads/extra.jpg"))
    db.commit()
    db.close()

    response = client.delete("/api/reports/1")
    assert response.status_code == 204
    assert not legacy.exists()
    assert not extra.exists()
    assert client.get("/api/admin/reports/1").status_code == 404

    remaining = client.get("/api/admin/reports")
    assert remaining.status_code == 200
    assert [item["id"] for item in remaining.json()] == [2]
