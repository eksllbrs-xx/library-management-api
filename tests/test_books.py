def test_member_cannot_create_book(client, member):
    r = client.post("/books", headers=member, json={"isbn": "1234567890", "title": "T", "author": "A"})
    assert r.status_code == 403


def test_create_and_get_book(client, book):
    r = client.get(f"/books/{book['id']}")
    assert r.status_code == 200
    assert r.json()["available_copies"] == 2


def test_duplicate_isbn(client, librarian, book):
    r = client.post("/books", headers=librarian, json={"isbn": book["isbn"], "title": "X", "author": "Y"})
    assert r.status_code == 409


def test_search_and_pagination(client, librarian):
    for i in range(15):
        client.post("/books", headers=librarian, json={
            "isbn": f"978000000{i:04d}", "title": f"Python Book {i}", "author": "Guido"})
    client.post("/books", headers=librarian, json={"isbn": "9781111111111", "title": "Java Basics", "author": "James"})
    r = client.get("/books", params={"q": "python", "page": 2, "size": 10})
    data = r.json()
    assert data["total"] == 15
    assert len(data["items"]) == 5
    assert client.get("/books", params={"q": "james"}).json()["total"] == 1


def test_update_total_copies_keeps_loans_consistent(client, librarian, member, book):
    client.post(f"/loans/borrow/{book['id']}", headers=member)
    r = client.patch(f"/books/{book['id']}", headers=librarian, json={"total_copies": 5})
    assert r.json()["available_copies"] == 4
    r = client.patch(f"/books/{book['id']}", headers=librarian, json={"total_copies": 0})
    assert r.status_code == 422


def test_cannot_delete_book_on_loan(client, librarian, member, book):
    client.post(f"/loans/borrow/{book['id']}", headers=member)
    assert client.delete(f"/books/{book['id']}", headers=librarian).status_code == 400


def test_missing_book_404(client):
    assert client.get("/books/999").status_code == 404
