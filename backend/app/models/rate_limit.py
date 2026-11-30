from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Integer, PrimaryKeyConstraint, String
from app.db.base import Base


class RateLimitCounter(Base):
    """
    BL-2.1: PostgreSQL-backed distributed rate limiter counter table.
    Enables horizontal scaling of backend API instances without in-memory state drift.
    Keyed by (key, window_start) with atomic upsert via INSERT ... ON CONFLICT DO UPDATE.
    """
    __tablename__ = "rate_limit_counters"

    key = Column(String(255), nullable=False)
    window_start = Column(DateTime(timezone=True), nullable=False, index=True)
    count = Column(Integer, nullable=False, default=1, server_default="1")

    __table_args__ = (
        PrimaryKeyConstraint("key", "window_start", name="pk_rate_limit_counters"),
    )

    def __repr__(self) -> str:
        return f"<RateLimitCounter key={self.key} window_start={self.window_start} count={self.count}>"
