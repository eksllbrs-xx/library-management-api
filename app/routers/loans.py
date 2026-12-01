"""Borrowing and returning books."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models, schemas
from app.config import settings
from app.database import get_db
from app.security import get_current_user, require_librarian

router = APIRouter(prefix="/loans", tags=["loans"])


def _to_out(loan: models.Loan, today: date | None = None) -> schemas.LoanOut:
    today = today or date.today()
    out = schemas.LoanOut.model_validate(loan)
    out.is_overdue = loan.returned_on is None and loan.due_on < today
    return out


@router.post("/borrow/{book_id}", response_model=schemas.LoanOut, status_code=status.HTTP_201_CREATED)
def borrow(book_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    book = db.get(models.Book, book_id)
    if book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    if book.available_copies < 1:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No copies available")

    active = select(func.count(models.Loan.id)).where(
        models.Loan.user_id == user.id, models.Loan.returned_on.is_(None)
    )
    if db.scalar(active) >= settings.max_active_loans:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Loan limit reached ({settings.max_active_loans} active loans)",
        )
    already = db.scalar(
        select(models.Loan).where(
            models.Loan.user_id == user.id,
            models.Loan.book_id == book.id,
            models.Loan.returned_on.is_(None),
        )
    )
    if already:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already have this book on loan")

    today = date.today()
    loan = models.Loan(user_id=user.id, book_id=book.id, borrowed_on=today,
                       due_on=today + timedelta(days=settings.loan_days))
    book.available_copies -= 1
    db.add(loan)
    db.commit()
    db.refresh(loan)
    return _to_out(loan)


@router.post("/{loan_id}/return", response_model=schemas.LoanOut)
def return_book(loan_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    loan = db.get(models.Loan, loan_id)
    if loan is None or (loan.user_id != user.id and not user.is_librarian):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Loan not found")
    if loan.returned_on is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Loan already returned")
    loan.returned_on = date.today()
    loan.book.available_copies += 1
    db.commit()
    db.refresh(loan)
    return _to_out(loan)


@router.get("/me", response_model=list[schemas.LoanOut])
def my_loans(active_only: bool = False, db: Session = Depends(get_db),
             user: models.User = Depends(get_current_user)):
    stmt = select(models.Loan).where(models.Loan.user_id == user.id)
    if active_only:
        stmt = stmt.where(models.Loan.returned_on.is_(None))
    return [_to_out(l) for l in db.scalars(stmt.order_by(models.Loan.due_on)).all()]


@router.get("/overdue", response_model=list[schemas.LoanOut], dependencies=[Depends(require_librarian)])
def overdue_loans(db: Session = Depends(get_db)):
    stmt = select(models.Loan).where(models.Loan.returned_on.is_(None), models.Loan.due_on < date.today())
    return [_to_out(l) for l in db.scalars(stmt.order_by(models.Loan.due_on)).all()]
