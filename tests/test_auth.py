from tests.conftest import register_and_login


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_first_user_is_librarian_second_is_not(client):
    lib = register_and_login(client, "a@example.com")
    mem = register_and_login(client, "b@example.com")
    assert client.get("/auth/me", headers=lib).json()["is_librarian"] is True
    assert client.get("/auth/me", headers=mem).json()["is_librarian"] is False


def test_duplicate_email_rejected(client):
    register_and_login(client, "dup@example.com")
    r = client.post("/auth/register", json={"email": "DUP@example.com", "full_name": "X", "password": "password123"})
    assert r.status_code == 409


def test_wrong_password(client):
    register_and_login(client, "c@example.com")
    r = client.post("/auth/login", data={"username": "c@example.com", "password": "wrongpass1"})
    assert r.status_code == 401


def test_short_password_rejected(client):
    r = client.post("/auth/register", json={"email": "d@example.com", "full_name": "D", "password": "short"})
    assert r.status_code == 422


def test_me_requires_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401
