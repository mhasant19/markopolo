"""Records decisions, and finds them again."""

from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.audit.application.audit_dto import AuditEntryDTO, ModelUseDTO
from src.modules.audit.domain.audit_words import ActorType
from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.audit.infrastructure.audit_query import AuditQuery
from src.modules.audit.infrastructure.audit_repository import AuditRepository


class AuditService:
    """The way every other module writes to the audit."""

    def __init__(self, session: AsyncSession) -> None:
        self._audit_repository = AuditRepository(session)
        self._audit_query = AuditQuery(session)

    async def record_decision(
        self,
        *,
        actor_type: ActorType,
        actor_name: str,
        decision: str,
        inputs: dict[str, Any],
        event_id: str | None = None,
        order_id: str | None = None,
        policy_version: int | None = None,
        cost_usd: Decimal | None = None,
        latency_ms: int | None = None,
    ) -> None:
        """Add one entry to the caller's transaction.

        This does not commit. The entry is saved or lost together with the change it
        describes, so the audit can never disagree with what really happened.

        `inputs` is what the actor saw when deciding. It is stored as JSON.
        """

        await self._audit_repository.insert(
            AuditEntry(
                actor_type=actor_type,
                actor_name=actor_name,
                decision=decision,
                inputs=inputs,
                event_id=event_id,
                order_id=order_id,
                policy_version=policy_version,
                cost_usd=cost_usd,
                latency_ms=latency_ms,
            )
        )

    async def list_order_entries(self, order_id: str) -> list[AuditEntryDTO]:
        """Return every decision about one order, oldest first."""

        return _to_dtos(await self._audit_query.find_by_order(order_id))

    async def list_event_entries(self, event_id: str) -> list[AuditEntryDTO]:
        """Return every decision one customer message caused, oldest first."""

        return _to_dtos(await self._audit_query.find_by_event(event_id))

    async def summarise_model_use(self, since: datetime) -> ModelUseDTO:
        """Return what the models cost and how long they took, from `since` until now."""

        return ModelUseDTO.model_validate(await self._audit_query.summarise_model_use(since))


def _to_dtos(entries: Iterable[AuditEntry]) -> list[AuditEntryDTO]:
    return [AuditEntryDTO.model_validate(entry) for entry in entries]
