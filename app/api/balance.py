import csv
from tempfile import NamedTemporaryFile
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.schemas import balance as balance_schema
from app.models import models
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.rate_limiter import rate_limiter



router = APIRouter()

# @router.get("/balance/{user_id}", response_model=List[balance_schema.BalanceCreate])
# def get_balance(user_id: int, db: Session = Depends(get_db),current_user=Depends(get_current_user)):
#     """Get a user's balance by user ID."""
#     balance = db.query(models.Balance).filter(models.Balance.user_id == user_id).all()
#     return balance

@router.get("/balance/{user_id}", dependencies=[Depends(rate_limiter)])
def get_balance(
    user_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """
    Splitwise-style balance:
    Who owes whom and how much
    """

    user_balance = db.query(models.Balance).filter(
        models.Balance.user_id == user_id
    ).first()

    if not user_balance:
        raise HTTPException(status_code=404, detail="Balance not found")

    # Fully settled
    if user_balance.amount_owed == 0:
        return {
            "message": "The user doesn't owe to anyone or Balance is fully settled",
            "transactions": []
        }

    transactions = []

    # 🔴 USER HAS TO PAY
    if user_balance.amount_owed > 0:
        creditors = db.query(models.Balance).filter(
            models.Balance.amount_owed < 0
        ).all()

        remaining = user_balance.amount_owed

        for creditor in creditors:
            if remaining <= 0:
                break

            pay_amount = min(remaining, abs(creditor.amount_owed))

            transactions.append({
                "from_user_id": user_balance.user_id,
                "from_user_name": user_balance.user_name,
                "to_user_id": creditor.user_id,
                "to_user_name": creditor.user_name,
                "amount": pay_amount
            })

            remaining -= pay_amount

        return {
            "summary": f"{user_balance.user_name} has to pay",
            "total_payable": user_balance.amount_owed,
            "transactions": transactions
        }

    # 🟢 USER SHOULD RECEIVE
    debtors = db.query(models.Balance).filter(
        models.Balance.amount_owed > 0
    ).all()

    remaining = abs(user_balance.amount_owed)

    for debtor in debtors:
        if remaining <= 0:
            break

        pay_amount = min(remaining, debtor.amount_owed)

        transactions.append({
            "from_user_id": debtor.user_id,
            "from_user_name": debtor.user_name,
            "to_user_id": user_balance.user_id,
            "to_user_name": user_balance.user_name,
            "amount": pay_amount
        })

        remaining -= pay_amount

    return {
        "summary": f"People who owe {user_balance.user_name}",
        "total_receivable": abs(user_balance.amount_owed),
        "transactions": transactions
    }


@router.get("/download", response_class=FileResponse)
def download_balance_sheet(db: Session = Depends(get_db)):
    balances = db.query(models.Balance).all()
    
    if not balances:
        raise HTTPException(status_code=404, detail="No balances found")

    # Create a temporary CSV file for the balance sheet
    with NamedTemporaryFile(delete=False, mode='w', newline='') as temp_file:
        writer = csv.writer(temp_file)
        writer.writerow(['User ID', 'User Name', 'Amount Owed'])  # CSV header

        # Write each balance to the CSV file
        for balance in balances:
            writer.writerow([balance.user_id, balance.user_name, balance.amount_owed])

        # Get the file path
        temp_file_path = temp_file.name

    # Serve the CSV file as a downloadable file
    return FileResponse(
        path=temp_file_path,
        media_type='application/octet-stream',
        filename='balance_sheet.csv',
        headers={'Content-Disposition': 'attachment; filename=balance_sheet.csv'}
    )