import os

os.environ["POLLEN_DB"] = "sqlite://"  # in-memory
os.environ["POLLEN_RATE_LIMIT_PER_HOUR"] = "1000"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool

import app.db as app_db
from app.db import Base
from app.main import app
from app.tokens import hash_key, new_api_key

# Rebind the engine to a single shared in-memory connection so every session
# (and the app's create_all) sees the same database.
from sqlalchemy import create_engine

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
app_db.engine = engine
app_db.SessionLocal.configure(bind=engine)


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def api_key(client):
    from app.models import ApiKey

    key = new_api_key()
    with app_db.SessionLocal() as db:
        db.add(ApiKey(key_hash=hash_key(key), label="test", email="t@example.com"))
        db.commit()
    return key


@pytest.fixture()
def auth(api_key):
    return {"Authorization": f"Bearer {api_key}"}
