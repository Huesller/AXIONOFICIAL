from __future__ import annotations

from dataclasses import replace
from typing import Any, Mapping, Protocol, runtime_checkable


@runtime_checkable
class PolicyContract(Protocol):
    """Structural contract for reusable AXION business policies.

    Policies answer business-rule questions without knowing about UI,
    rendering engines, storage, or customer instances.
    """

    def resolve(self, flag_name: str, default: bool = False) -> bool:
        """Resolve a boolean decision by name."""

    def with_updates(self, **changes: Any) -> "PolicyContract":
        """Return a copy with safe changes applied."""

    def to_dict(self) -> dict[str, Any]:
        """Serialize the policy to a stable dictionary."""


class BooleanPolicyMixin:
    """Reusable behavior for dataclass-based boolean policies.

    This keeps module-specific policies small while preserving the rule that
    unknown future flags must resolve safely instead of crashing older builds.
    """

    def resolve(self, flag_name: str, default: bool = False) -> bool:
        value = getattr(self, flag_name, default)
        return bool(value)

    def with_updates(self, **changes: Any):
        dataclass_fields = getattr(self, "__dataclass_fields__", {})
        allowed = set(dataclass_fields)
        safe_changes = {key: value for key, value in changes.items() if key in allowed}
        return replace(self, **safe_changes)


def policy_metadata(policy: Any) -> Mapping[str, Any]:
    """Return policy metadata without exposing the underlying mutable mapping."""

    return dict(getattr(policy, "metadata", {}) or {})


__all__ = ["BooleanPolicyMixin", "PolicyContract", "policy_metadata"]
