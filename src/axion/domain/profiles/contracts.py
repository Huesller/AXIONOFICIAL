from __future__ import annotations

from dataclasses import replace
from typing import Any, Mapping, Protocol, runtime_checkable


@runtime_checkable
class ProfileContract(Protocol):
    """Structural contract for reusable AXION profiles.

    A profile is a named reusable composition of strategies, policies and
    configuration. It must be selectable by id and serializable without
    depending on a specific module implementation.
    """

    id: str
    name: str

    def with_updates(self, **changes: Any) -> "ProfileContract":
        """Return a copy with safe changes applied."""

    def to_dict(self) -> dict[str, Any]:
        """Serialize the profile to a stable dictionary."""


class DataclassProfileMixin:
    """Reusable behavior for immutable dataclass-based profiles."""

    def with_updates(self, **changes: Any):
        dataclass_fields = getattr(self, "__dataclass_fields__", {})
        allowed = set(dataclass_fields)
        safe_changes = {key: value for key, value in changes.items() if key in allowed}
        return replace(self, **safe_changes)


def profile_metadata(profile: Any) -> Mapping[str, Any]:
    """Return profile metadata without exposing the underlying mutable mapping."""

    return dict(getattr(profile, "metadata", {}) or {})


__all__ = ["DataclassProfileMixin", "ProfileContract", "profile_metadata"]
