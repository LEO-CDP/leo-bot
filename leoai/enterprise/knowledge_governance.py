from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, ClassVar, Mapping

from leoai.enterprise.errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeValidationError,
)
from leoai.enterprise.models import (
    GovernanceAction,
    KNOWLEDGE_APPROVER_ROLES,
    PRIVILEGED_EXECUTIVE_ROLES,
    ExecutiveRole,
    TenantIdentity,
    normalize_executive_role,
)


@dataclass(frozen=True)
class KnowledgeSourceGovernancePolicy:
    """Authorize governance actions and calculate a source's next state.

    This policy is intentionally side-effect free. Callers must still enforce
    tenant-scoped access, optimistic concurrency, and ingestion readiness
    before persistence. Retrieval is independently constrained to approved,
    active, current, effective, and appropriately visible sources.
    """

    identity: TenantIdentity
    _roles: frozenset[ExecutiveRole] = field(init=False, repr=False)

    VISIBILITY_SCOPES: ClassVar[frozenset[str]] = frozenset({
        "internal",
        "partner",
        "public",
    })
    REVIEW_ACTIONS: ClassVar[frozenset[GovernanceAction]] = frozenset({
        GovernanceAction.APPROVE,
        GovernanceAction.REJECT,
    })
    TRANSITIONS: ClassVar[
        dict[GovernanceAction, tuple[frozenset[str], str]]
    ] = {
        GovernanceAction.SUBMIT_REVIEW: (
            frozenset({"draft", "rejected"}),
            "pending_review",
        ),
        GovernanceAction.APPROVE: (frozenset({"pending_review"}), "approved"),
        GovernanceAction.REJECT: (frozenset({"pending_review"}), "rejected"),
        GovernanceAction.WITHDRAW: (
            frozenset({"draft", "pending_review", "approved"}),
            "withdrawn",
        ),
        GovernanceAction.EXPIRE: (frozenset({"approved"}), "expired"),
    }

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "_roles",
            frozenset(
                normalized
                for role in self.identity.roles
                if (normalized := normalize_executive_role(role)) is not None
            ),
        )

    @property
    def roles(self) -> frozenset[ExecutiveRole]:
        return self._roles

    @property
    def can_review(self) -> bool:
        return bool(self.roles & KNOWLEDGE_APPROVER_ROLES)

    @property
    def can_self_approve(self) -> bool:
        return bool(self.roles & PRIVILEGED_EXECUTIVE_ROLES)

    @classmethod
    def access_action(cls, action: GovernanceAction) -> str:
        return "approve" if action in cls.REVIEW_ACTIONS else "manage"

    def validate_action(
        self,
        action: GovernanceAction,
        source: Mapping[str, Any],
    ) -> None:
        if action in self.REVIEW_ACTIONS and not self.can_review:
            raise TenantKnowledgeValidationError(
                "Only an authorized knowledge approver can approve or "
                "reject sources."
            )
        if (
            action == GovernanceAction.APPROVE
            and source.get("user_id") == self.identity.subject
            and not self.can_self_approve
        ):
            raise TenantKnowledgeConflictError(
                "Only Super Admin or CEO / Executive may approve "
                "a source they uploaded."
            )

    def next_state(
        self,
        source: Mapping[str, Any],
        action: GovernanceAction,
        visibility_scope: str | None,
        *,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        self.validate_action(action, source)
        approval_status = source["approval_status"]
        visibility = source["visibility_scope"]
        approved_by = source["approved_by"]
        approved_at = source["approved_at"]
        changed_at = now or datetime.now(timezone.utc)

        if action == GovernanceAction.SET_VISIBILITY:
            visibility = self._next_visibility(
                approval_status, visibility_scope
            )
        else:
            allowed_states, target = self.TRANSITIONS[action]
            if approval_status not in allowed_states:
                raise TenantKnowledgeConflictError(
                    f"Cannot {action.value} a source in "
                    f"'{approval_status}' state."
                )
            approval_status = target
            approved_by, approved_at = self._approval_audit(
                target, changed_at, approved_by, approved_at
            )
            if target in {"rejected", "withdrawn", "expired"}:
                visibility = "internal"

        return {
            "approval_status": approval_status,
            "visibility_scope": visibility,
            "approved_by": approved_by,
            "approved_at": approved_at,
            "updated_at": changed_at,
        }

    @staticmethod
    def _next_visibility(
        approval_status: str,
        visibility_scope: str | None,
    ) -> str:
        if visibility_scope is None:
            raise TenantKnowledgeValidationError(
                "A visibility scope is required."
            )
        if visibility_scope not in KnowledgeSourceGovernancePolicy.VISIBILITY_SCOPES:
            raise TenantKnowledgeValidationError(
                "Unsupported knowledge visibility scope."
            )
        if approval_status != "approved" and visibility_scope != "internal":
            raise TenantKnowledgeValidationError(
                "Only approved sources can use partner or public visibility."
            )
        return visibility_scope

    def _approval_audit(
        self,
        target: str,
        now: datetime,
        approved_by: str | None,
        approved_at: datetime | None,
    ) -> tuple[str | None, datetime | None]:
        if target == "approved":
            return self.identity.subject, now
        if target != "expired":
            return None, None
        return approved_by, approved_at
