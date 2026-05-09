"""Core Santa v2 protocol objects.

These dataclasses are intentionally domain-agnostic. They describe tasks,
resources, environments, worker requests, and reports, but not ML strategies.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class JsonModel:
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaskBrief(JsonModel):
    text: str
    source: str = "user"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Resource(JsonModel):
    id: str
    kind: str
    role: str
    path: str
    approved: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ResourceManifest(JsonModel):
    schema_version: str = "santa.v2"
    resources: list[Resource] = field(default_factory=list)

    def by_id(self, resource_id: str) -> Resource | None:
        return next((item for item in self.resources if item.id == resource_id), None)


@dataclass(frozen=True)
class EnvironmentSpec(JsonModel):
    schema_version: str = "santa.v2"
    manager: str = "uv"
    path: str | None = None
    packages: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class WorkerRequest(JsonModel):
    schema_version: str = "santa.v2"
    worker_id: str = "worker_0"
    backend: str = "evomaster"
    goal: str = ""
    agent: str = "minimal"
    resources_path: str = "resource_manifest.json"
    environment_path: str = "environment_spec.json"
    output_dir: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ScoreReport(JsonModel):
    metric_name: str
    metric: float | None
    direction: str
    error: str | None = None
    schema_version: str = "santa.v2"


@dataclass(frozen=True)
class WorkerReport(JsonModel):
    schema_version: str = "santa.v2"
    worker_id: str = "worker_0"
    backend: str = "evomaster"
    status: str = "planned"
    score: ScoreReport | None = None
    artifacts: dict[str, str | None] = field(default_factory=dict)
    logs: dict[str, str] = field(default_factory=dict)
    error: str | None = None


@dataclass(frozen=True)
class RunContext(JsonModel):
    schema_version: str = "santa.v2"
    run_id: str = "run"
    task: TaskBrief = field(default_factory=lambda: TaskBrief(text=""))
    resources: ResourceManifest = field(default_factory=ResourceManifest)
    environment: EnvironmentSpec = field(default_factory=EnvironmentSpec)
    task_pack_id: str | None = None
    output_dir: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    import json

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> dict[str, Any]:
    import json

    return json.loads(path.read_text(encoding="utf-8"))
