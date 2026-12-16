from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.main import app
from backend.models import Report, ReportStatus


def make_test_engine():
    return create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


def test_admin_panel_uses_reports_data_and_assets():
    client = TestClient(app)

    admin = client.get("/admin")
    assert admin.status_code == 200
    assert "Всего заявок" in admin.text
    assert "Новых заявок" in admin.text
    assert "Карта заявок" in admin.text
    assert "Список заявок" in admin.text
    assert "leaflet@1.9.4" in admin.text

    admin_js = client.get("/static/admin.js")
    assert admin_js.status_code == 200
    assert "/api/reports?limit=" in admin_js.text
    assert "L.map" in admin_js.text
    assert "Подробнее" in admin_js.text


def test_admin_report_list_is_sorted_newest_first():
    engine = make_test_engine()
    Base.metadata.create_all(engine)
    session = Session(engine)
    app.dependency_overrides[get_db] = lambda: session
    client = TestClient(app)

    try:
        now = datetime.now(timezone.utc)
        older = Report(
            title="Старая заявка",
            description="Описание старой заявки для проверки сортировки.",
            address="ул. Старая, 1",
            latitude=45,
            longitude=39,
            status=ReportStatus.NEW,
            created_at=now - timedelta(days=1),
            updated_at=now - timedelta(days=1),
        )
        newer = Report(
            title="Новая заявка",
            description="Описание новой заявки для проверки сортировки.",
            address="ул. Новая, 2",
            latitude=46,
            longitude=40,
            status=ReportStatus.IN_PROGRESS,
            created_at=now,
            updated_at=now,
        )
        session.add_all([older, newer])
        session.commit()

        response = client.get("/api/reports?limit=100&offset=0")
        assert response.status_code == 200
        reports = response.json()
        assert [item["id"] for item in reports] == [newer.id, older.id]
        assert reports[0]["status"] == "in_progress"
    finally:
        app.dependency_overrides.pop(get_db, None)
        session.close()
