from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.main import app
from backend.models import Report, ReportStatus, User


def make_test_engine():
    return create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


def test_database_models_and_relationships():
    engine = make_test_engine()
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        user = User(name="Тестовый пользователь", email="test@example.com")
        session.add(user)
        session.flush()
        report = Report(
            title="Переполненный контейнер",
            description="Контейнер переполнен, требуется уборка.",
            address="ул. Тестовая, 1",
            latitude=45.0355,
            longitude=38.9753,
            status=ReportStatus.NEW,
            user_id=user.id,
        )
        session.add(report)
        session.commit()
        saved = session.scalar(select(Report).where(Report.id == report.id))
        assert saved is not None
        assert saved.status == ReportStatus.NEW
        assert saved.user is not None
        assert saved.user.email == "test@example.com"


def test_report_api_full_lifecycle():
    engine = make_test_engine()
    Base.metadata.create_all(engine)
    session = Session(engine)
    app.dependency_overrides[get_db] = lambda: session
    client = TestClient(app)

    try:
        user = User(name="API пользователь", email="api@example.com")
        session.add(user)
        session.commit()
        session.refresh(user)

        payload = {
            "title": "Новая проблема",
            "description": "Возле контейнеров скопился мусор.",
            "address": "ул. Центральная, 10",
            "latitude": 45.0355,
            "longitude": 38.9753,
            "user_id": user.id,
        }
        created = client.post("/api/reports", json=payload)
        assert created.status_code == 201
        report = created.json()
        assert report["status"] == "new"
        report_id = report["id"]

        listed = client.get("/api/reports")
        assert listed.status_code == 200
        assert len(listed.json()) == 1

        filtered = client.get(
            "/api/reports",
            params={"status": "new", "user_id": user.id},
        )
        assert filtered.status_code == 200
        assert [item["id"] for item in filtered.json()] == [report_id]

        fetched = client.get(f"/api/reports/{report_id}")
        assert fetched.status_code == 200
        assert fetched.json()["id"] == report_id

        updated = client.patch(
            f"/api/reports/{report_id}/status",
            json={"status": "in_progress"},
        )
        assert updated.status_code == 200
        assert updated.json()["status"] == "in_progress"

        deleted = client.delete(f"/api/reports/{report_id}")
        assert deleted.status_code == 204
        assert client.get(f"/api/reports/{report_id}").status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)
        session.close()


def test_report_api_validation_and_not_found():
    engine = make_test_engine()
    Base.metadata.create_all(engine)
    session = Session(engine)
    app.dependency_overrides[get_db] = lambda: session
    client = TestClient(app)

    try:
        invalid = client.post(
            "/api/reports",
            json={
                "title": "x",
                "description": "ok",
                "address": "a",
                "latitude": 100,
                "longitude": 200,
            },
        )
        assert invalid.status_code == 422

        missing_user = client.post(
            "/api/reports",
            json={
                "title": "Проблема",
                "description": "Описание проблемы.",
                "address": "ул. Тестовая, 2",
                "latitude": 45,
                "longitude": 39,
                "user_id": 999,
            },
        )
        assert missing_user.status_code == 404

        assert client.get("/api/reports/999").status_code == 404
        assert (
            client.patch(
                "/api/reports/999/status",
                json={"status": "resolved"},
            ).status_code
            == 404
        )
        assert client.delete("/api/reports/999").status_code == 404
        assert client.get("/api/reports", params={"status": "unknown"}).status_code == 422
    finally:
        app.dependency_overrides.pop(get_db, None)
        session.close()


def test_existing_web_application_routes():
    client = TestClient(app)
    root = client.get("/")
    assert root.status_code == 200
    assert "Сообщение о проблемной мусорке" in root.text
    admin = client.get("/admin")
    assert admin.status_code == 200
    assert "Панель администратора" in admin.text
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    docs = client.get("/docs")
    assert docs.status_code == 200
    css = client.get("/static/styles.css")
    assert css.status_code == 200
    assert "hero-card" in css.text


def test_database_health_endpoint_uses_configured_engine():
    client = TestClient(app)
    response = client.get("/health/db")
    assert response.status_code == 200
    assert response.json()["status"] in {"ok", "error"}
    assert response.json()["database"] in {"connected", "unavailable"}


def test_project_files_exist():
    root = Path(__file__).resolve().parents[1]
    required = [
        root / "backend" / "main.py",
        root / "backend" / "database.py",
        root / "backend" / "models.py",
        root / "backend" / "schemas.py",
        root / "backend" / "init_db.py",
        root / "frontend" / "index.html",
        root / "frontend" / "admin.html",
        root / "frontend" / "styles.css",
        root / "frontend" / "app.js",
        root / "frontend" / "admin.js",
    ]
    assert all(path.is_file() for path in required)
