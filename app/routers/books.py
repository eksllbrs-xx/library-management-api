"""Book catalogue endpoints: public search, librarian-only management."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.security import require_librarian

router = APIRouter(prefix="/books", tags=["books"])


def _get_book_or_404(db: Session, book_id: int) -> models.Book:
    book = db.get(models.Book, book_id)
    if book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    return book


@router.get("", response_model=schemas.BookPage)
def list_books(
    q: str | None = Query(default=None, description="Search title, author or ISBN"),
    available: bool | None = Query(default=None, description="Only books with copies available"),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(models.Book)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(models.Book.title).like(like),
                func.lower(models.Book.author).like(like),
                models.Book.isbn.like(f"%{q}%"),
            )
        )
    if available:
        stmt = stmt.where(models.Book.available_copies > 0)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(models.Book.title).offset((page - 1) * size).limit(size)).all()
    return schemas.BookPage(items=items, total=total, page=page, size=size)


@router.get("/{book_id}", response_model=schemas.BookOut)
def get_book(book_id: int, db: Session = Depends(get_db)):
    return _get_book_or_404(db, book_id)


@router.post("", response_model=schemas.BookOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_librarian)])
def create_book(payload: schemas.BookCreate, db: Session = Depends(get_db)):
    if db.scalar(select(models.Book).where(models.Book.isbn == payload.isbn)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A book with this ISBN already exists")
    book = models.Book(**payload.model_dump(), available_copies=payload.total_copies)
    db.add(book)
    db.commit()
    db.refresh(book)
    return book


@router.patch("/{book_id}", response_model=schemas.BookOut, dependencies=[Depends(require_librarian)])
def update_book(book_id: int, payload: schemas.BookUpdate, db: Session = Depends(get_db)):
    book = _get_book_or_404(db, book_id)
    data = payload.model_dump(exclude_unset=True)
    if "total_copies" in data:
        on_loan = book.total_copies - book.available_copies
        if data["total_copies"] < on_loan:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot set total copies below the {on_loan} currently on loan",
            )
        book.available_copies = data["total_copies"] - on_loan
    for field, value in data.items():
        setattr(book, field, value)
    db.commit()
    db.refresh(book)
    return book


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_librarian)])
def delete_book(book_id: int, db: Session = Depends(get_db)):
    book = _get_book_or_404(db, book_id)
    if book.available_copies < book.total_copies:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Book has copies on loan")
    db.delete(book)
    db.commit()
