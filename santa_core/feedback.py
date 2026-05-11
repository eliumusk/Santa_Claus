"""Minimal hidden-label feedback source for closed-loop toy experiments."""

from __future__ import annotations

import csv
import json
import uuid
from pathlib import Path
from typing import Any

from santa_core.action_tree import utc_now
from santa_core.workspace import EVIDENCE_COLUMNS, SantaWorkspace


def get_hidden_label_feedback(
    *,
    run_dir: str | Path,
    labels_path: str | Path,
    object_ids: list[str],
    property_name: str = "label",
    round_index: int = 0,
    label_column: str | None = None,
    source: str = "hidden_label_feedback",
    cost: float = 1.0,
    confidence: float = 1.0,
) -> list[dict[str, Any]]:
    """Reveal labels for selected objects and append them to evidence.csv."""
    workspace = SantaWorkspace.load(run_dir)
    label_rows = _read_label_rows(Path(labels_path), label_column=label_column)
    query_id = uuid.uuid4().hex

    evidence_rows: list[dict[str, Any]] = []
    missing: list[str] = []
    for object_id in object_ids:
        label = label_rows.get(object_id)
        if label is None:
            missing.append(object_id)
            continue
        evidence_rows.append(
            {
                "object_id": object_id,
                "property_name": property_name,
                "value": str(label),
                "source": source,
                "round": str(round_index),
                "cost": str(cost),
                "confidence": str(confidence),
                "metadata_json": json.dumps({"query_id": query_id}, ensure_ascii=True),
            }
        )

    if missing:
        raise KeyError(f"Missing labels for object_ids: {', '.join(missing)}")

    evidence_path = workspace.workspace_dir / "evidence.csv"
    with evidence_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=EVIDENCE_COLUMNS)
        for row in evidence_rows:
            writer.writerow(row)

    query_event = {
        "query_id": query_id,
        "timestamp": utc_now(),
        "labels_path": str(labels_path),
        "object_ids": object_ids,
        "property_name": property_name,
        "round": round_index,
        "returned": len(evidence_rows),
    }
    SantaWorkspace.append_jsonl(workspace.feedback_queries_path, query_event)

    return evidence_rows


def _read_label_rows(labels_path: Path, *, label_column: str | None) -> dict[str, str]:
    with labels_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "object_id" not in reader.fieldnames:
            raise ValueError("Hidden label CSV must contain an object_id column")
        value_column = label_column
        if value_column is None:
            value_candidates = [name for name in reader.fieldnames if name != "object_id"]
            if not value_candidates:
                raise ValueError("Hidden label CSV must contain at least one label column")
            value_column = value_candidates[0]
        if value_column not in reader.fieldnames:
            raise ValueError(f"Label column '{value_column}' not found in {labels_path}")
        return {row["object_id"]: row[value_column] for row in reader}
