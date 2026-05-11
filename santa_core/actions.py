"""Shared action type definitions for the Scientific Action Tree."""

from __future__ import annotations

ACTION_TYPES = (
    "CLARIFY_GOAL",
    "DEFINE_OBJECT",
    "SEARCH_DATA",
    "BUILD_FEATURES",
    "TRAIN_MODEL",
    "PREDICT_POOL",
    "EVALUATE_MODEL",
    "ACQUIRE_OBJECTS",
    "GET_FEEDBACK",
    "ASK_HUMAN",
    "UPDATE_POLICY",
    "PROMOTE_SKILL",
)

ACTION_TYPE_SET = set(ACTION_TYPES)

NODE_STATUSES = (
    "proposed",
    "selected",
    "running",
    "completed",
    "failed",
    "cancelled",
)

TERMINAL_STATUSES = {"completed", "failed", "cancelled"}


def normalize_action_type(action_type: str) -> str:
    """Return a canonical action type or raise a clear error."""
    value = action_type.strip().upper()
    if value not in ACTION_TYPE_SET:
        allowed = ", ".join(ACTION_TYPES)
        raise ValueError(f"Unknown action_type '{action_type}'. Allowed: {allowed}")
    return value
