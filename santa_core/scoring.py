"""Helpers for recording Claude/agent-provided action scores.

The first version intentionally does not compute scientific value by itself.
Claude Code or another main agent supplies the score and rationale; santa_core
only validates and stores that decision evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentScore:
    """A small, serializable action score supplied by the main agent."""

    total: float | None = None
    components: dict[str, float] = field(default_factory=dict)
    reason: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "components": self.components,
            "reason": self.reason,
            "metadata": self.metadata,
        }


def parse_number_map(items: list[str] | None) -> dict[str, float]:
    """Parse CLI values like ['cost=0.2', 'risk=0.8'] into floats."""
    parsed: dict[str, float] = {}
    if not items:
        return parsed
    for item in items:
        if "=" not in item:
            raise ValueError(f"Expected KEY=VALUE, got '{item}'")
        key, value = item.split("=", 1)
        key = key.strip()
        if not key:
            raise ValueError(f"Empty key in '{item}'")
        parsed[key] = float(value)
    return parsed


def build_agent_score(
    *,
    total: float | None = None,
    components: dict[str, float] | None = None,
    reason: str = "",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a JSON-ready score payload."""
    return AgentScore(
        total=total,
        components=components or {},
        reason=reason,
        metadata=metadata or {},
    ).to_dict()

