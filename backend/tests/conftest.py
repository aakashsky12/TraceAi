import os
os.environ["JWT_SECRET"] = "test-only-secret-8347c124a97fd1356e0abac4bf1f7123"
os.environ["ENVIRONMENT"] = "test"
os.environ["COOKIE_SECURE"] = "false"
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.core.db import Base, get_db
from app.main import app
from app.api import dependencies, auth

class FakeCache:
    def __init__(self):
        self.data = {}
    def eval(self, script, keys, key, seconds):
        self.data[key] = self.data.get(key, 0)+1
        return self.data[key]
    def exists(self, key):
        return key in self.data
    def setex(self, key, seconds, value):
        self.data[key] = value
    def ping(self):
        return True

@pytest.fixture
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread":False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    def db():
        with sessionmaker(bind=engine, expire_on_commit=False)() as session:
            yield session
    cache = FakeCache()
    monkeypatch.setattr(dependencies, "cache", lambda:cache)
    monkeypatch.setattr(auth, "cache", lambda:cache)
    app.dependency_overrides[get_db] = db
    with TestClient(app, headers={"X-TraceAI-Request":"1"}) as client:
        yield client
    app.dependency_overrides.clear()
    engine.dispose()
