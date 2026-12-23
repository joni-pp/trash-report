from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.main import app
from backend.models import Report, ReportStatus, User
from backend.services.image_service import ImageProcessingError, save_processed_image


def make_test_engine():
    return create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


def make_image_bytes(
    image_format: str = "PNG",
    size: tuple[int, int] = (100, 80),
) -> bytes:
    image = Image.new("RGB", size, (120, 160, 200))
    buffer = BytesIO()
    image.save(buffer, format=image_format)
    return buffer.getvalue()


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


def test_image_service_processes_and_resizes_image(tmp_path):
    source = make_image_bytes(size=(2400, 1200))
    filename = save_processed_image(source, tmp_path)

    saved_path = tmp_path / filename
    assert filename.endswith(".jpg")
    assert saved_path.is_file()

    with Image.open(saved_path) as image:
        assert image.format == "JPEG"
        assert image.size == (1600, 800)


def test_image_service_rejects_invalid_and_oversized_content(tmp_path):
    try:
        save_processed_image(b"not an image", tmp_path)
    except ImageProcessingError:
        pass
    else:
        raise AssertionError("Invalid image was accepted")

    try:
        save_processed_image(b"x" * 101, tmp_path, max_bytes=100)
    except ImageProcessingError:
        pass
    else:
        raise AssertionError("Oversized content was accepted")


def test_report_multiple_photo_upload(tmp_path, monkeypatch):
    import backend.routes.reports as reports_routes

    monkeypatch.setattr(reports_routes, "UPLOADS_DIR", tmp_path)

    engine = make_test_engine()
    Base.metadata.create_all(engine)
    session = Session(engine)
    app.dependency_overrides[get_db] = lambda: session
    client = TestClient(app)

    try:
        created = client.post(
            "/api/reports",
            json={
                "title": "Несколько фотографий",
                "description": "Нужно проверить несколько фотографий места.",
                "address": "ул. Фото, 10",
                "latitude": 45,
                "longitude": 39,
            },
        )
        assert created.status_code == 201
        report_id = created.json()["id"]

        uploaded = client.post(
            f"/api/reports/{report_id}/photos",
            files=[
                ("files", ("one.png", make_image_bytes(), "image/png")),
                ("files", ("two.webp", make_image_bytes("WEBP"), "image/webp")),
                ("files", ("three.jpg", make_image_bytes("JPEG"), "image/jpeg")),
            ],
        )
        assert uploaded.status_code == 200
        photo_paths = uploaded.json()["photo_paths"]
        assert len(photo_paths) == 3

        for photo_path in photo_paths:
            assert (tmp_path / photo_path.rsplit("/", 1)[-1]).is_file()

        too_many = client.post(
            f"/api/reports/{report_id}/photos",
            files=[
                ("files", ("one.png", make_image_bytes(), "image/png")),
                ("files", ("two.png", make_image_bytes(), "image/png")),
                ("files", ("three.png", make_image_bytes(), "image/png")),
                ("files", ("four.png", make_image_bytes(), "image/png")),
                ("files", ("five.png", make_image_bytes(), "image/png")),
                ("files", ("six.png", make_image_bytes(), "image/png")),
            ],
        )
        assert too_many.status_code == 400

        cumulative_limit = client.post(
            f"/api/reports/{report_id}/photos",
            files=[
                ("files", ("four.png", make_image_bytes(), "image/png")),
                ("files", ("five.png", make_image_bytes(), "image/png")),
                ("files", ("six.png", make_image_bytes(), "image/png")),
            ],
        )
        assert cumulative_limit.status_code == 400
    finally:
        app.dependency_overrides.pop(get_db, None)
        session.close()


def test_report_photo_upload_and_replacement(tmp_path, monkeypatch):
    import backend.routes.reports as reports_routes

    monkeypatch.setattr(reports_routes, "UPLOADS_DIR", tmp_path)

    engine = make_test_engine()
    Base.metadata.create_all(engine)
    session = Session(engine)
    app.dependency_overrides[get_db] = lambda: session
    client = TestClient(app)

    try:
        created = client.post(
            "/api/reports",
            json={
                "title": "Фото проблемы",
                "description": "Нужно проверить фотографию места.",
                "address": "ул. Фото, 5",
                "latitude": 45,
                "longitude": 39,
            },
        )
        assert created.status_code == 201
        report_id = created.json()["id"]

        first = client.post(
            f"/api/reports/{report_id}/photo",
            files={"file": ("problem.png", make_image_bytes(), "image/png")},
        )
        assert first.status_code == 200
        first_path = first.json()["photo_path"]
        first_file = tmp_path / first_path.rsplit("/", 1)[-1]
        assert first_file.is_file()

        second = client.post(
            f"/api/reports/{report_id}/photo",
            files={"file": ("problem.webp", make_image_bytes("WEBP"), "image/webp")},
        )
        assert second.status_code == 200
        second_path = second.json()["photo_path"]
        second_file = tmp_path / second_path.rsplit("/", 1)[-1]
        assert second_file.is_file()
        assert not first_file.exists()

        invalid = client.post(
            f"/api/reports/{report_id}/photo",
            files={"file": ("bad.txt", b"not an image", "text/plain")},
        )
        assert invalid.status_code == 400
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
        root / "backend" / "services" / "image_service.py",
        root / "frontend" / "index.html",
        root / "frontend" / "admin.html",
        root / "frontend" / "styles.css",
        root / "frontend" / "app.js",
        root / "frontend" / "map.js",
        root / "backend" / "routes" / "reports.py",
        root / "frontend" / "admin.js",
    ]
    assert all(path.is_file() for path in required)


def test_block10_backend_validation_messages_and_boundaries():
    engine = make_test_engine()
    Base.metadata.create_all(engine)
    session = Session(engine)
    app.dependency_overrides[get_db] = lambda: session
    client = TestClient(app)

    try:
        valid_payload = {
            "title": "Проверка валидации",
            "description": "Описание проблемы содержит минимум десять символов.",
            "address": "ул. Тестовая, 10",
            "latitude": 90,
            "longitude": -180,
        }

        valid = client.post("/api/reports", json=valid_payload)
        assert valid.status_code == 201
        report_id = valid.json()["id"]

        invalid_coordinates = valid_payload | {"latitude": 90.01}
        response = client.post("/api/reports", json=invalid_coordinates)
        assert response.status_code == 422
        assert response.json()["detail"] == "Выберите место на карте"

        missing_coordinates = valid_payload.copy()
        missing_coordinates.pop("latitude")
        response = client.post("/api/reports", json=missing_coordinates)
        assert response.status_code == 422
        assert response.json()["detail"] == "Выберите место на карте"

        short_description = valid_payload | {"description": "коротко"}
        response = client.post("/api/reports", json=short_description)
        assert response.status_code == 422
        assert response.json()["detail"] == "Введите описание проблемы"

        long_description = valid_payload | {"description": "x" * 2001}
        response = client.post("/api/reports", json=long_description)
        assert response.status_code == 422
        assert response.json()["detail"] == "Введите описание проблемы"

        response = client.post(
            f"/api/reports/{report_id}/photos",
            files=[],
        )
        assert response.status_code == 422
        assert response.json()["detail"] == "Добавьте хотя бы одну фотографию"

        too_many_files = [
            ("files", (f"{index}.png", make_image_bytes(), "image/png"))
            for index in range(6)
        ]
        response = client.post(
            f"/api/reports/{report_id}/photos",
            files=too_many_files,
        )
        assert response.status_code == 400
        assert response.json()["detail"] == "Можно загрузить максимум 5 фотографий"

        oversized = client.post(
            f"/api/reports/{report_id}/photos",
            files={
                "files": (
                    "large.jpg",
                    b"x" * (10 * 1024 * 1024 + 1),
                    "image/jpeg",
                )
            },
        )
        assert oversized.status_code == 400
        assert oversized.json()["detail"] == "Размер одного файла не должен превышать 10 МБ"

        unsupported = client.post(
            f"/api/reports/{report_id}/photos",
            files={
                "files": (
                    "document.txt",
                    b"plain text",
                    "text/plain",
                )
            },
        )
        assert unsupported.status_code == 400
        assert unsupported.json()["detail"] == "Поддерживаются только JPG, JPEG, PNG и WEBP"
    finally:
        app.dependency_overrides.pop(get_db, None)
        session.close()


def test_block10_frontend_validation_rules_are_present():
    root = Path(__file__).resolve().parents[1]
    app_js = (root / "frontend" / "app.js").read_text(encoding="utf-8")
    index_html = (root / "frontend" / "index.html").read_text(encoding="utf-8")

    assert "Выберите место на карте" in app_js
    assert "Введите описание проблемы" in app_js
    assert "Добавьте хотя бы одну фотографию" in app_js
    assert "Можно загрузить максимум 5 фотографий" in app_js
    assert "Размер одного файла не должен превышать 10 МБ" in app_js
    assert "Поддерживаются только JPG, JPEG, PNG и WEBP" in app_js
    assert "latitude < -90" in app_js
    assert "longitude > 180" in app_js
    assert 'maxlength="2000"' in index_html
    assert 'accept="image/jpeg,image/png,image/webp"' in index_html
