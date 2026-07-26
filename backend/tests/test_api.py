from io import BytesIO
from pathlib import Path

import pytest

from app import create_app
from app.extensions import db


@pytest.fixture()
def client(tmp_path: Path):
    class TestConfig:
        TESTING = True
        SECRET_KEY = "test"
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        SQLALCHEMY_TRACK_MODIFICATIONS = False
        SQLALCHEMY_ENGINE_OPTIONS = {}
        MAX_CONTENT_LENGTH = 5 * 1024 * 1024
        FILE_STORAGE_PATH = str(tmp_path / "uploads")
        CORS_ORIGINS = ["http://localhost"]
        AUTO_CREATE_TABLES = True

    app = create_app(TestConfig)
    with app.test_client() as test_client:
        yield test_client
    with app.app_context():
        db.drop_all()


def test_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.get_json()["ok"] is True


def test_upload_list_update_delete(client):
    response = client.post(
        "/api/v1/documents",
        data={
            "file": (BytesIO(b"legal document sample"), "sample.txt"),
            "title": "測試文件",
            "case_code": "TEST001",
            "tags": "測試,文件",
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 201
    document_id = response.get_json()["data"]["id"]

    listing = client.get("/api/v1/documents?q=TEST001").get_json()
    assert listing["meta"]["total"] == 1

    updated = client.patch(
        f"/api/v1/documents/{document_id}",
        json={"title": "更新後標題", "category_id": 2},
    )
    assert updated.status_code == 200
    assert updated.get_json()["data"]["title"] == "更新後標題"

    deleted = client.delete(f"/api/v1/documents/{document_id}")
    assert deleted.status_code == 200
    assert client.get("/api/v1/documents").get_json()["meta"]["total"] == 0
