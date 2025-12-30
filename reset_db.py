from app.core.database import SessionLocal
from app.models.models import Balance

db = SessionLocal()

try:
    deleted = db.query(Balance).delete()
    db.commit()
    print(f"✅ Cleared balances table ({deleted} rows deleted)")
finally:
    db.close()
