"""Optional task-pack loading for Santa v2.

A task pack is context, not a plan: it may define resources, evaluation, and
environment hints, but it must not fix worker strategies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .protocol import EnvironmentSpec, Resource, ResourceManifest


@dataclass(frozen=True)
class TaskPack:
    id: str
    path: Path
    raw: dict[str, Any]
    resources: ResourceManifest
    evaluation: dict[str, Any]
    environment: EnvironmentSpec
    constraints: list[str] = field(default_factory=list)


FORBIDDEN_PLANNING_KEYS = {"workers", "strategies", "worker_strategies", "launches"}


def load_task_pack(path: Path) -> TaskPack:
    path = path.resolve()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    forbidden = sorted(FORBIDDEN_PLANNING_KEYS & set(raw))
    if forbidden:
        raise ValueError(f"Task pack must not define runtime worker decisions: {forbidden}")

    resources = ResourceManifest(
        resources=[
            Resource(
                id=item["id"],
                kind=item.get("kind", "file"),
                role=item.get("role", item["id"]),
                path=item["path"],
                approved=bool(item.get("approved", True)),
                metadata=item.get("metadata", {}),
            )
            for item in raw.get("resources", [])
        ]
    )
    env_raw = raw.get("environment", {})
    environment = EnvironmentSpec(
        manager=env_raw.get("manager", "uv"),
        path=env_raw.get("path"),
        packages=list(env_raw.get("packages", [])),
        metadata=env_raw.get("metadata", {}),
    )
    return TaskPack(
        id=raw["id"],
        path=path,
        raw=raw,
        resources=resources,
        evaluation=raw.get("evaluation", {}),
        environment=environment,
        constraints=list(raw.get("constraints", [])),
    )


def infer_task_pack(task_text: str, repo_root: Path) -> Path | None:
    text = task_text.lower()
    if "detecting-insults" in text or "insults-in-social" in text:
        return repo_root / "task_packs" / "detecting-insults" / "task.yaml"
    if "bgc" in text and "discovery" in text:
        return repo_root / "task_packs" / "bgc-discovery" / "task.yaml"
    if "bgc_discovery" in text.replace(" ", "_").replace("-", "_"):
        return repo_root / "task_packs" / "bgc-discovery" / "task.yaml"
    return None
