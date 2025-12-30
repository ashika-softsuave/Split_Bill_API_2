from datetime import datetime, timedelta
from fastapi import HTTPException, Request, Depends
from sqlalchemy.orm import Session
from dotenv import load_dotenv
import os

from app.models.api_usage_stats import APIUsageStats
from app.core.database import get_db
from app.models.api_usage import APIUsage
from app.core.dependencies import get_current_user

load_dotenv()


def rate_limiter(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    method = request.method
    path = request.url.path
    user_id = current_user.id

    # Load limits dynamically
    window = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", 60))

    if method == "GET":
        limit = int(os.getenv("GET_LIMIT", 3))
    elif method == "POST":
        limit = int(os.getenv("POST_LIMIT", 2))
    else:
        return  # no limit for other methods

    now = datetime.utcnow()

    # ===================== NEW CODE (START) =====================
    # Track TOTAL API HITS (Analytics)
    stats = db.query(APIUsageStats).filter(
        APIUsageStats.user_id == user_id,
        APIUsageStats.api_path == path,
        APIUsageStats.method == method
    ).first()

    if not stats:
        stats = APIUsageStats(
            user_id=user_id,
            api_path=path,
            method=method,
            total_hits=1,
            last_hit=now
        )
        db.add(stats)
    else:
        stats.total_hits += 1
        stats.last_hit = now

    db.commit()
    # ===================== NEW CODE (END) =====================

    usage = db.query(APIUsage).filter(
        APIUsage.user_id == user_id,
        APIUsage.api_path == path,
        APIUsage.method == method
    ).first()

    # First time access
    if not usage:
        usage = APIUsage(
            user_id=user_id,
            api_path=path,
            method=method,
            count=1,
            last_reset=now
        )
        db.add(usage)
        db.commit()
        return

    # Reset window if expired
    if now - usage.last_reset > timedelta(seconds=window):
        usage.count = 1
        usage.last_reset = now
        db.commit()
        return

    # Check limit
    if usage.count >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded: {limit} {method} requests per {window} seconds"
        )

    usage.count += 1
    db.commit()
