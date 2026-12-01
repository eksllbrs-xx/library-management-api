# Library Management API

![tests](https://github.com/eksllbrs-xx/library-management-api/actions/workflows/tests.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)

A REST API for running a small library: a searchable book catalogue, member accounts with
JWT authentication, and borrowing/returning with loan limits and overdue tracking.

Built with **FastAPI**, **SQLAlchemy 2.0** and **Pydantic v2**, tested with **pytest**,
containerised with **Docker**, and checked on every push with **GitHub Actions**.

> This project grew out of an RFID-based library management system I built in C# and MySQL;
> here the same domain is redesigned as a clean, tested Python web API.

## Features

- **Authentication** – register and log in with email + password; passwords are hashed with
  PBKDF2-SHA256 and sessions use signed JWT bearer tokens.
- **Roles** – the first registered account is the *librarian* (admin); everyone else is a member.
- **Catalogue** – librarians add, edit and delete books; anyone can search by title, author or
  ISBN, filter to available books, and page through results.
- **Loans** – members borrow and return books. Business rules are enforced:
  - a copy must be available,
  - a member can't borrow the same book twice at once,
  - a member can have at most `MAX_ACTIVE_LOANS` active loans (default 3),
  - loans are due after `LOAN_DAYS` days (default 14).
- **Overdue tracking** – every loan reports `is_overdue`; librarians get an `/loans/overdue` report.
- **Data integrity** – available copies always stay consistent with active loans (e.g. a book
  can't be deleted, or its copies reduced, while copies are on loan).

## Tech stack

| Layer | Tools |
|-------|-------|
| API | FastAPI, Pydantic v2 |
| Data | SQLAlchemy 2.0 ORM, SQLite (any SQLAlchemy URL works, e.g. PostgreSQL/MySQL) |
| Auth | OAuth2 password flow, JWT (PyJWT), PBKDF2 password hashing |
| Tests | pytest, FastAPI TestClient, in-memory SQLite |
| DevOps | Docker, GitHub Actions (Python 3.11 & 3.12) |

## Project structure

```
app/
  main.py          # FastAPI app, routers, startup
  config.py        # settings from environment variables
  database.py      # engine, session, Base
  models.py        # User, Book, Loan tables
  schemas.py       # request/response models
  security.py      # password hashing, JWT, auth dependencies
  routers/
    auth.py        # /auth/register, /auth/login, /auth/me
    books.py       # /books  (search, CRUD)
    loans.py       # /loans  (borrow, return, my loans, overdue)
tests/             # pytest suite (auth, books, loans)
```

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # then set SECRET_KEY
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000/docs** for the interactive Swagger UI.

### With Docker

```bash
docker build -t library-api .
docker run -p 8000:8000 -e SECRET_KEY=change-me library-api
```

### Run the tests

```bash
pytest -v
```

## API overview

| Method | Endpoint | Who | Description |
|--------|----------|-----|-------------|
| POST | `/auth/register` | anyone | Create an account (first account = librarian) |
| POST | `/auth/login` | anyone | Get a JWT access token (form fields `username`, `password`) |
| GET | `/auth/me` | logged in | Current user |
| GET | `/books?q=&available=&page=&size=` | anyone | Search and page through books |
| GET | `/books/{id}` | anyone | Book details |
| POST | `/books` | librarian | Add a book |
| PATCH | `/books/{id}` | librarian | Update a book |
| DELETE | `/books/{id}` | librarian | Delete a book (no copies on loan) |
| POST | `/loans/borrow/{book_id}` | member | Borrow a book |
| POST | `/loans/{loan_id}/return` | owner or librarian | Return a book |
| GET | `/loans/me?active_only=` | member | My loans, with `is_overdue` |
| GET | `/loans/overdue` | librarian | All overdue loans |

### Example

```bash
# register + log in
curl -X POST localhost:8000/auth/register -H "Content-Type: application/json" \
  -d '{"email":"admin@library.ph","full_name":"Admin","password":"supersecret"}'
TOKEN=$(curl -s -X POST localhost:8000/auth/login \
  -d "username=admin@library.ph&password=supersecret" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# add a book
curl -X POST localhost:8000/books -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"isbn":"9780132350884","title":"Clean Code","author":"Robert C. Martin","total_copies":2}'

# search
curl "localhost:8000/books?q=clean"
```

## Configuration

| Variable | Default | Meaning |
|----------|---------|---------|
| `DATABASE_URL` | `sqlite:///./library.db` | SQLAlchemy database URL |
| `SECRET_KEY` | `change-me-in-production` | JWT signing key – **set this in production** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Token lifetime |
| `LOAN_DAYS` | `14` | Days until a loan is due |
| `MAX_ACTIVE_LOANS` | `3` | Active loans allowed per member |

## Possible next steps

- Alembic migrations and PostgreSQL in Docker Compose
- Fines for overdue loans and email reminders
- Reservations / waitlist when no copies are available

## Author

**Erika G. Llabres** – Software Developer & Computer Engineering Instructor
[LinkedIn](https://www.linkedin.com/in/erkallbrs)

Licensed under the MIT License.
