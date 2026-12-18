import os
from datetime import datetime, timezone

os.environ["JWT_SECRET"] = "test-only-signing-key-do-not-use-in-production"
os.environ["DATABASE_URL"] = "sqlite://"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from application import create_app
from database import get_db
from rules import utc_now


@pytest.fixture
def clock():
    return [datetime(2030, 1, 1, tzinfo=timezone.utc)]


@pytest.fixture
def app_factory(tmp_path, clock):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}",
                           connect_args={"check_same_thread": False})
    sessions = sessionmaker(bind=engine)
    apps = []

    def make_app():
        app = create_app(engine)

        def override_db():
            with sessions() as session:
                yield session

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[utc_now] = lambda: clock[0]
        apps.append(app)
        return app

    yield make_app
    for app in apps:
        app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def client(app_factory):
    with TestClient(app_factory()) as test_client:
        yield test_client
