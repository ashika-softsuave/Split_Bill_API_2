from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.schemas import expenses as expense_schema
from app.models import models
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.models import User
from app.core.rate_limiter import rate_limiter


router = APIRouter()  # ✅ must be before using @router


@router.post("/expenses/", status_code=status.HTTP_201_CREATED,dependencies=[Depends(rate_limiter)])
def create_expense(
    expense: expense_schema.ExpenseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # ---------------- VALIDATIONS ----------------
    if expense.split_method not in ["equal", "exact", "percentage"]:
        raise HTTPException(status_code=400, detail="Invalid split method")

    paid_by_user = db.query(models.User).filter(
        models.User.id == expense.paid_by
    ).first()
    if not paid_by_user:
        raise HTTPException(status_code=400, detail="Paid_by user does not exist")

    users = db.query(models.User).filter(
        models.User.id.in_(expense.user_ids)
    ).all()
    if len(users) != len(expense.user_ids):
        raise HTTPException(status_code=400, detail="One or more user_ids do not exist")

    # ---------------- SPLIT CALCULATION ----------------
    if expense.split_method == "equal":
        split_amount = round(expense.amount / len(expense.user_ids), 2)
        amounts_owed = {uid: split_amount for uid in expense.user_ids}

    elif expense.split_method == "exact":
        if sum(expense.exact_splits.values()) != expense.amount:
            raise HTTPException(
                status_code=400,
                detail="Exact splits must sum to total amount"
            )
        amounts_owed = expense.exact_splits

    else:  # percentage
        if sum(expense.percentage_splits.values()) != 100:
            raise HTTPException(
                status_code=400,
                detail="Percentages must sum to 100"
            )
        amounts_owed = {
            uid: round(expense.amount * (pct / 100), 2)
            for uid, pct in expense.percentage_splits.items()
        }

    # ---------------- SAVE EXPENSE ----------------
    db_expense = models.Expense(
        amount=expense.amount,
        description=expense.description,
        paid_by=expense.paid_by,
        split_method=expense.split_method,
        user_ids=",".join(map(str, expense.user_ids))
    )

    db.add(db_expense)
    db.commit()
    db.refresh(db_expense)

    # ---------------- BALANCE UPDATE (SPLITWISE LOGIC) ----------------
    total_others_share = 0

    # 1️⃣ Non-payer users → they OWE money
    for user_id, share in amounts_owed.items():

        if user_id == expense.paid_by:
            continue

        total_others_share += share

        balance = db.query(models.Balance).filter(
            models.Balance.user_id == user_id
        ).first()

        user = db.query(models.User).filter(
            models.User.id == user_id
        ).first()

        if balance:
            balance.amount_owed += share
        else:
            db.add(models.Balance(
                user_id=user_id,
                user_name=user.name,
                amount_owed=share
            ))

    # 2️⃣ Payer → RECEIVES money (only once)
    payer_balance = db.query(models.Balance).filter(
        models.Balance.user_id == expense.paid_by
    ).first()

    if payer_balance:
        payer_balance.amount_owed -= total_others_share
    else:
        db.add(models.Balance(
            user_id=expense.paid_by,
            user_name=paid_by_user.name,
            amount_owed=-total_others_share
        ))

    db.commit()
    return db_expense
