from sqlalchemy import Column, Integer, String, DateTime
from datetime import datetime
from app.core.database import Base

class APIUsageStats(Base):
    __tablename__ = "api_usage_stats"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    api_path = Column(String, index=True)
    method = Column(String)
    total_hits = Column(Integer, default=0)
    last_hit = Column(DateTime, default=datetime.utcnow)
