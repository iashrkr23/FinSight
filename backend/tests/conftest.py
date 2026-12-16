import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.seed import ensure_default_categories
from app.db.session import get_db
from app.main import create_app
import app.models  # noqa: F401


@pytest.fixture(scope="function")
def test_db(monkeypatch):
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    upload_tmp = tempfile.mkdtemp(prefix="finsight_uploads_")
    monkeypatch.setenv("UPLOAD_DIR", upload_tmp)
    from app.core.config import get_settings
    get_settings.cache_clear()
    url = f"sqlite:///{db_path}"
    engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    db = TestingSession()
    ensure_default_categories(db)
    db.close()

    try:
        yield TestingSession
    finally:
        engine.dispose()
        Path(db_path).unlink(missing_ok=True)
        import shutil
        shutil.rmtree(upload_tmp, ignore_errors=True)
        get_settings.cache_clear()


@pytest.fixture(scope="function")
def client(test_db):
    app = create_app()

    def override_get_db():
        db = test_db()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c


def register_and_get_headers(client: TestClient, email: str, name: str = "Test User", password: str = "StrongPass@123"):
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": password},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, resp.json()["user"]
