"""Append-only Scientific Action Tree storage."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from santa_core.actions import NODE_STATUSES, normalize_action_type
from santa_core.workspace import SCHEMA_VERSION, SantaWorkspace


NODE_ID_PATTERN = re.compile(r"^act_(\d{6})$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ActionTree:
    """Minimal tree that records scientific action proposals and results."""

    def __init__(self, run_dir: str | Path):
        self.workspace = SantaWorkspace.load(run_dir)
        self.run_dir = self.workspace.run_dir

    def propose(
        self,
        *,
        action_type: str,
        hypothesis: str,
        parent_id: str = "root",
        round_index: int | None = None,
        expected_outputs: list[str] | None = None,
        cost_estimate: dict[str, float] | None = None,
        score: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        created_by: str = "claude_code",
    ) -> dict[str, Any]:
        node_id = self._next_node_id()
        now = utc_now()
        proposal = {
            "hypothesis": hypothesis,
            "expected_outputs": expected_outputs or [],
            "cost_estimate": cost_estimate or {},
            "score": score or {},
            "metadata": metadata or {},
            "created_by": created_by,
        }
        node = {
            "schema_version": SCHEMA_VERSION,
            "node_id": node_id,
            "parent_id": parent_id,
            "round": round_index,
            "action_type": normalize_action_type(action_type),
            "status": "proposed",
            "created_at": now,
            "updated_at": now,
            "input_state_hash": self.workspace.state_hash(),
            "output_state_hash": None,
            "proposal": proposal,
            "selection": None,
            "result": None,
        }
        self._write_node(node)
        self._write_json(self._node_dir(node_id) / "proposal.json", proposal)
        self._append_event("proposed", node_id, {"parent_id": parent_id, "action_type": node["action_type"]})
        return node

    def select(self, node_id: str, *, reason: str = "", score: float | None = None) -> dict[str, Any]:
        node = self.get(node_id)
        node["status"] = "selected"
        node["updated_at"] = utc_now()
        node["selection"] = {"reason": reason, "score": score, "selected_at": node["updated_at"]}
        self._write_node(node)
        self._append_event("selected", node_id, node["selection"])
        return node

    def start(self, node_id: str) -> dict[str, Any]:
        node = self.get(node_id)
        node["status"] = "running"
        node["updated_at"] = utc_now()
        node.setdefault("runtime", {})["started_at"] = node["updated_at"]
        self._write_node(node)
        self._append_event("started", node_id, {})
        return node

    def complete(
        self,
        node_id: str,
        *,
        artifacts: list[str] | None = None,
        metrics: dict[str, float] | None = None,
        cost: dict[str, float] | None = None,
        reward: float | None = None,
        notes: str = "",
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        node = self.get(node_id)
        now = utc_now()
        result = {
            "completed_at": now,
            "artifacts": artifacts or [],
            "metrics": metrics or {},
            "cost": cost or {},
            "reward": reward,
            "notes": notes,
            "extra": extra or {},
        }
        self._record_action_output(node, result, status="completed")
        if node["action_type"] == "EVALUATE_MODEL":
            self._record_feedback_evaluation(node, result)
        node["status"] = "completed"
        node["updated_at"] = now
        node["output_state_hash"] = self.workspace.state_hash()
        node["result"] = result
        self._write_node(node)
        self._write_json(self._node_dir(node_id) / "result.json", result)
        self._append_event("completed", node_id, result)
        return node

    def fail(self, node_id: str, *, reason: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        node = self.get(node_id)
        now = utc_now()
        result = {"failed_at": now, "reason": reason, "extra": extra or {}}
        self._record_action_output(node, result, status="failed")
        node["status"] = "failed"
        node["updated_at"] = now
        node["output_state_hash"] = self.workspace.state_hash()
        node["result"] = result
        self._write_node(node)
        self._write_json(self._node_dir(node_id) / "result.json", result)
        self._append_event("failed", node_id, result)
        return node

    def get(self, node_id: str) -> dict[str, Any]:
        path = self._node_dir(node_id) / "node.json"
        if not path.exists():
            raise FileNotFoundError(f"Unknown action node: {node_id}")
        return self._read_json(path)

    def list_nodes(
        self,
        *,
        status: str | None = None,
        action_type: str | None = None,
    ) -> list[dict[str, Any]]:
        if status and status not in NODE_STATUSES:
            allowed = ", ".join(NODE_STATUSES)
            raise ValueError(f"Unknown status '{status}'. Allowed: {allowed}")
        normalized_type = normalize_action_type(action_type) if action_type else None
        nodes: list[dict[str, Any]] = []
        for path in sorted(self.workspace.nodes_dir.glob("act_*/node.json")):
            node = self._read_json(path)
            if status and node["status"] != status:
                continue
            if normalized_type and node["action_type"] != normalized_type:
                continue
            nodes.append(node)
        return nodes

    def _record_action_output(self, node: dict[str, Any], result: dict[str, Any], *, status: str) -> None:
        """Append a compact result ledger entry to visible workspace state."""
        payload = {
            "schema_version": SCHEMA_VERSION,
            "timestamp": utc_now(),
            "node_id": node["node_id"],
            "parent_id": node["parent_id"],
            "round": node.get("round"),
            "action_type": node["action_type"],
            "status": status,
            "artifacts": result.get("artifacts", []),
            "metrics": result.get("metrics", {}),
            "cost": result.get("cost", {}),
            "reward": result.get("reward"),
            "notes": result.get("notes", ""),
            "failure_reason": result.get("reason"),
        }
        SantaWorkspace.append_jsonl(self.workspace.action_outputs_path, payload)

    def _record_feedback_evaluation(self, node: dict[str, Any], result: dict[str, Any]) -> None:
        """Record benchmark/hidden-label evaluations in the feedback ledger."""
        payload = {
            "schema_version": SCHEMA_VERSION,
            "timestamp": utc_now(),
            "node_id": node["node_id"],
            "round": node.get("round"),
            "evaluation_type": "benchmark_or_hidden_label",
            "artifacts": result.get("artifacts", []),
            "metrics": result.get("metrics", {}),
            "cost": result.get("cost", {}),
            "notes": result.get("notes", ""),
        }
        SantaWorkspace.append_jsonl(self.workspace.feedback_evaluations_path, payload)

    def _next_node_id(self) -> str:
        max_index = 0
        for path in self.workspace.nodes_dir.glob("act_*"):
            match = NODE_ID_PATTERN.match(path.name)
            if match:
                max_index = max(max_index, int(match.group(1)))
        return f"act_{max_index + 1:06d}"

    def _node_dir(self, node_id: str) -> Path:
        return self.workspace.nodes_dir / node_id

    def _write_node(self, node: dict[str, Any]) -> None:
        node_dir = self._node_dir(node["node_id"])
        node_dir.mkdir(parents=True, exist_ok=True)
        self._write_json(node_dir / "node.json", node)

    def _append_event(self, event_type: str, node_id: str, payload: dict[str, Any]) -> None:
        event = {
            "schema_version": SCHEMA_VERSION,
            "event_id": uuid.uuid4().hex,
            "timestamp": utc_now(),
            "event_type": event_type,
            "node_id": node_id,
            "payload": payload,
        }
        SantaWorkspace.append_jsonl(self.workspace.events_path, event)

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _write_json(path: Path, payload: dict[str, Any]) -> None:
        path.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
