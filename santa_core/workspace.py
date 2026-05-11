"""Run directory and workspace helpers for Santa Claus."""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1

DEFAULT_MISSION: dict[str, Any] = {
    "schema_version": SCHEMA_VERSION,
    "mission_id": "santa-minimal",
    "object_type": "unknown",
    "target_property": "unknown",
    "feedback": "none",
    "budget": {},
    "success_criteria": {},
    "notes": "Fill this mission before running expensive actions.",
}

OBJECT_COLUMNS = ["object_id", "representation", "source", "status", "metadata_json"]
EVIDENCE_COLUMNS = [
    "object_id",
    "property_name",
    "value",
    "source",
    "round",
    "cost",
    "confidence",
    "metadata_json",
]


@dataclass
class SantaWorkspace:
    """Filesystem-backed scientific workspace.

    The workspace is deliberately simple: CSV/JSON/JSONL files that Claude Code
    can inspect and edit without needing a server or database.
    """

    run_dir: Path

    @classmethod
    def create(
        cls,
        run_dir: str | Path,
        *,
        mission: dict[str, Any] | None = None,
        overwrite: bool = False,
    ) -> "SantaWorkspace":
        workspace = cls(Path(run_dir))
        workspace.initialize(mission=mission, overwrite=overwrite)
        return workspace

    @classmethod
    def load(cls, run_dir: str | Path) -> "SantaWorkspace":
        workspace = cls(Path(run_dir))
        if not workspace.mission_path.exists():
            raise FileNotFoundError(f"Missing mission file: {workspace.mission_path}")
        return workspace

    @property
    def mission_path(self) -> Path:
        return self.run_dir / "mission.json"

    @property
    def workspace_dir(self) -> Path:
        return self.run_dir / "workspace"

    @property
    def tree_dir(self) -> Path:
        return self.run_dir / "tree"

    @property
    def nodes_dir(self) -> Path:
        return self.tree_dir / "nodes"

    @property
    def events_path(self) -> Path:
        return self.tree_dir / "events.jsonl"

    @property
    def action_outputs_path(self) -> Path:
        return self.workspace_dir / "action_outputs.jsonl"

    @property
    def feedback_dir(self) -> Path:
        return self.run_dir / "feedback"

    @property
    def feedback_queries_path(self) -> Path:
        return self.feedback_dir / "queries.jsonl"

    @property
    def feedback_evaluations_path(self) -> Path:
        return self.feedback_dir / "evaluations.jsonl"

    @property
    def workers_dir(self) -> Path:
        return self.run_dir / "workers"

    def initialize(
        self,
        *,
        mission: dict[str, Any] | None = None,
        overwrite: bool = False,
    ) -> None:
        if self.run_dir.exists() and any(self.run_dir.iterdir()) and not overwrite:
            raise FileExistsError(
                f"{self.run_dir} already exists and is not empty. Use overwrite=True to reuse it."
            )

        for directory in (
            self.workspace_dir,
            self.workspace_dir / "predictions",
            self.tree_dir,
            self.nodes_dir,
            self.feedback_dir,
            self.workers_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

        mission_payload = dict(DEFAULT_MISSION)
        if mission:
            mission_payload.update(mission)
            mission_payload.setdefault("schema_version", SCHEMA_VERSION)
        self._write_json(self.mission_path, mission_payload)

        self._ensure_csv(self.workspace_dir / "objects.csv", OBJECT_COLUMNS)
        self._ensure_csv(self.workspace_dir / "evidence.csv", EVIDENCE_COLUMNS)
        self._ensure_text(self.action_outputs_path, "")
        self._ensure_text(self.workspace_dir / "models.jsonl", "")
        self._write_json(
            self.workspace_dir / "policy_state.json",
            {
                "schema_version": SCHEMA_VERSION,
                "round": 0,
                "action_family_stats": {},
                "notes": [],
            },
        )
        self._ensure_text(self.events_path, "")
        self._ensure_text(self.feedback_queries_path, "")
        self._ensure_text(self.feedback_evaluations_path, "")

    def read_mission(self) -> dict[str, Any]:
        return self._read_json(self.mission_path)

    def state_hash(self) -> str:
        """Hash mission + visible workspace state.

        Hidden feedback labels are intentionally excluded. This hash represents
        the state that should be visible to scientific action executors.
        """
        digest = hashlib.sha256()
        for path in self._visible_state_files():
            relative = path.relative_to(self.run_dir).as_posix()
            digest.update(relative.encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
        return "sha256:" + digest.hexdigest()

    def _visible_state_files(self) -> list[Path]:
        paths = [self.mission_path]
        if self.workspace_dir.exists():
            paths.extend(path for path in self.workspace_dir.rglob("*") if path.is_file())
        return sorted(paths, key=lambda item: item.relative_to(self.run_dir).as_posix())

    @staticmethod
    def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=True, sort_keys=True) + "\n")

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _write_json(path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")

    @staticmethod
    def _ensure_text(path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text(content, encoding="utf-8")

    @staticmethod
    def _ensure_csv(path: Path, columns: list[str]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            return
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
