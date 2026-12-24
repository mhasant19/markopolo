"""ORM model of the policies table."""

from datetime import datetime

from sqlalchemy import DateTime, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.shared.infrastructure.persistence.base_models import BaseModel


class Policy(BaseModel):
    """One version of a tenant's policy.

    Rows are never changed, and a database trigger enforces it. Past decisions point at the
    version they used, so that version must stay exactly as it was.
    """

    __tablename__ = "policies"

    # Chosen by the application, one higher than the last, so the database must not number it.
    version: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The whole policy as markdown. It is the only form the policy is kept in: models read
    # it to answer questions and to judge whether an action is allowed.
    body: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
