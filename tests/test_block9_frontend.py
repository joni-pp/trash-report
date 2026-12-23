from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADMIN_HTML = ROOT / "frontend" / "admin.html"
ADMIN_JS = ROOT / "frontend" / "admin.js"


def test_admin_page_contains_block9_controls():
    html = ADMIN_HTML.read_text(encoding="utf-8")
    assert 'id="show-on-map"' in html
    assert 'id="delete-report"' in html
    assert 'id="detail-status"' in html
    assert 'id="save-status"' in html
    assert 'id="detail-map"' in html
    assert 'id="photo-dialog"' in html
    assert 'id="admin-map"' in html
    assert "leaflet/1.9.4" in html


def test_admin_script_contains_management_flow():
    js = ADMIN_JS.read_text(encoding="utf-8")
    assert "/api/admin/reports/" in js
    assert 'method: "DELETE"' in js
    assert "window.confirm" in js
    assert "showReportOnMap" in js
    assert 'method: "PATCH"' in js
    assert "/status" in js
    assert "detail-status" in js
    assert "openPhoto" in js
    assert "renderAdminMap" in js
    assert "status-filter" in js
    assert "noWrap: true" in js
    assert "maxBounds" in js
    assert "refresh()" in js
