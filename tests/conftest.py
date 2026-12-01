import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def register_and_login(client, email, password="password123", name="Test User"):
    r = client.post("/auth/register", json={"email": email, "full_name": name, "password": password})
    assert r.status_code == 201, r.text
    r = client.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def librarian(client):
    return register_and_login(client, "librarian@example.com", name="Librarian")


@pytest.fixture()
def member(client, librarian):
    return register_and_login(client, "member@example.com", name="Member")


@pytest.fixture()
def book(client, librarian):
    r = client.post("/books", headers=librarian, json={
        "isbn": "9780132350884", "title": "Clean Code", "author": "Robert C. Martin",
        "published_year": 2008, "total_copies": 2,
    })
    assert r.status_code == 201, r.text
    return r.json()
