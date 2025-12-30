from sqlalchemy import Column, Integer, String, DateTime
from datetime import datetime
from app.core.database import Base


class APIUsage(Base):
    __tablename__ = "api_usage"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    api_path = Column(String, index=True)
    method = Column(String, index=True)
    count = Column(Integer, default=1)
    last_reset = Column(DateTime, default=datetime.utcnow)
