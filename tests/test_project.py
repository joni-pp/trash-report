from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.database import Base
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
        root / "backend" / "main.py", root / "backend" / "database.py",
        root / "backend" / "models.py", root / "backend" / "schemas.py",
        root / "backend" / "init_db.py", root / "frontend" / "index.html",
        root / "frontend" / "admin.html", root / "frontend" / "styles.css",
        root / "frontend" / "app.js", root / "frontend" / "admin.js",
    ]
    assert all(path.is_file() for path in required)
