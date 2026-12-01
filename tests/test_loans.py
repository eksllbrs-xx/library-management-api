from datetime import date, timedelta

from app.config import settings
from tests.conftest import register_and_login


def test_borrow_and_return(client, member, book):
    r = client.post(f"/loans/borrow/{book['id']}", headers=member)
    assert r.status_code == 201
    loan = r.json()
    assert loan["due_on"] == (date.today() + timedelta(days=settings.loan_days)).isoformat()
    assert client.get(f"/books/{book['id']}").json()["available_copies"] == 1

    r = client.post(f"/loans/{loan['id']}/return", headers=member)
    assert r.status_code == 200
    assert r.json()["returned_on"] == date.today().isoformat()
    assert client.get(f"/books/{book['id']}").json()["available_copies"] == 2


def test_cannot_borrow_same_book_twice(client, member, book):
    client.post(f"/loans/borrow/{book['id']}", headers=member)
    assert client.post(f"/loans/borrow/{book['id']}", headers=member).status_code == 409


def test_no_copies_left(client, librarian, member, book):
    other = register_and_login(client, "other@example.com")
    third = register_and_login(client, "third@example.com")
    assert client.post(f"/loans/borrow/{book['id']}", headers=member).status_code == 201
    assert client.post(f"/loans/borrow/{book['id']}", headers=other).status_code == 201
    assert client.post(f"/loans/borrow/{book['id']}", headers=third).status_code == 409


def test_loan_limit(client, librarian, member):
    ids = []
    for i in range(settings.max_active_loans + 1):
        r = client.post("/books", headers=librarian, json={"isbn": f"97899999{i:05d}", "title": f"B{i}", "author": "A"})
        ids.append(r.json()["id"])
    for book_id in ids[:-1]:
        assert client.post(f"/loans/borrow/{book_id}", headers=member).status_code == 201
    assert client.post(f"/loans/borrow/{ids[-1]}", headers=member).status_code == 409


def test_cannot_return_someone_elses_loan(client, member, book):
    loan = client.post(f"/loans/borrow/{book['id']}", headers=member).json()
    stranger = register_and_login(client, "stranger@example.com")
    assert client.post(f"/loans/{loan['id']}/return", headers=stranger).status_code == 404


def test_my_loans_and_overdue_requires_librarian(client, member, book):
    client.post(f"/loans/borrow/{book['id']}", headers=member)
    mine = client.get("/loans/me", headers=member).json()
    assert len(mine) == 1 and mine[0]["is_overdue"] is False
    assert client.get("/loans/overdue", headers=member).status_code == 403


def test_overdue_loans_listed_for_librarian(client, librarian, member, book):
    from app import models
    from tests.conftest import TestingSession

    loan = client.post(f"/loans/borrow/{book['id']}", headers=member).json()
    with TestingSession() as db:
        db_loan = db.get(models.Loan, loan["id"])
        db_loan.due_on = date.today() - timedelta(days=1)
        db.commit()
    overdue = client.get("/loans/overdue", headers=librarian).json()
    assert [l["id"] for l in overdue] == [loan["id"]]
    assert overdue[0]["is_overdue"] is True
