"""Minimal Scientific Context helpers.

The context is deliberately just files. Codex remains the planner; Santa only
creates a small place to remember task context, data notes, run logs, and skills.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .protocol import Resource, ResourceManifest, WorkerReport


CONTEXT_FILES = {
    "context.md": "# Scientific Context\n\nTask: {task}\n\n## Current Understanding\n- Add task background, hypotheses, and open questions here.\n",
    "data.md": "# Data Context\n\n- Add datasets, papers, benchmarks, constraints, and resource notes here.\n",
    "run_log.md": "# Run Log\n\nSanta appends worker results here so the next Codex round has memory.\n",
    "skills/santa.md": """# Santa Main Agent Skill

## Operating rule
Codex is the planner. Santa is only the thin scaffold for context, environment, worker launch, artifacts, and memory.

## Start every Santa run
1. Read `run_context.json`, `resource_manifest.json`, and `environment_spec.json`.
2. Read `scientific_context/context.md`, `data.md`, `run_log.md`, and `skills/*.md`.
3. Decide the smallest useful next experiment; do not add controllers, task packs, or new abstractions unless they are necessary.

## Environment
- Follow `environment_spec.json`.
- If `manager` is `uv`, run Python/test commands through `uv run ...` from the repo root.
- Do not install packages ad hoc unless the current task truly needs them; record environment changes in `scientific_context/data.md`.

## Data, scoring, and ranking
- Keep task-specific evaluation, oracle use, and ranking plans in Scientific Context, not in generic Santa code.
- Treat private/oracle resources as main-agent-only unless you deliberately create an approved derived split for a worker.

## Loop
After each worker or local experiment, update `scientific_context/run_log.md`. Only promote stable reusable lessons into `skills/task.md` or `skills/bio.md`.
""",
    "skills/task.md": "# Task Skill\n\n- Add reusable lessons for this task here.\n",
    "skills/bio.md": "# Bio Skill\n\n- Add reusable biology or AI4Science lessons here.\n",
}


def ensure_scientific_context(context_dir: Path, task_text: str) -> Path:
    context_dir.mkdir(parents=True, exist_ok=True)
    for rel_path, template in CONTEXT_FILES.items():
        path = context_dir / rel_path
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(template.format(task=task_text), encoding="utf-8")
    return context_dir


def with_scientific_context_resource(manifest: ResourceManifest, context_dir: Path) -> ResourceManifest:
    resources = [resource for resource in manifest.resources if resource.id != "scientific_context"]
    resources.append(
        Resource(
            id="scientific_context",
            kind="directory",
            role="scientific_context",
            path=str(context_dir.resolve()),
        )
    )
    return ResourceManifest(resources=resources)


def scientific_context_dir(manifest: ResourceManifest) -> Path | None:
    resource = manifest.by_id("scientific_context")
    return Path(resource.path) if resource else None


def render_context_excerpt(context_dir: Path, max_chars: int = 6000) -> str:
    chunks: list[str] = []
    for rel_path in CONTEXT_FILES:
        path = context_dir / rel_path
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        if text:
            chunks.append(f"### {rel_path}\n{text}")
    combined = "\n\n".join(chunks).strip()
    if not combined:
        return "(No scientific context yet.)"
    if len(combined) <= max_chars:
        return combined
    return combined[: max_chars - 20].rstrip() + "\n...(truncated)"


def append_worker_to_run_log(context_dir: Path, report: WorkerReport) -> None:
    run_log = context_dir / "run_log.md"
    if not run_log.exists():
        ensure_scientific_context(context_dir, "")
    metric = report.score.metric if report.score else None
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    lines = [
        "",
        f"## {timestamp} - {report.worker_id}",
        f"- backend: {report.backend}",
        f"- status: {report.status}",
        f"- metric: {metric}",
        f"- artifacts: {report.artifacts}",
    ]
    if report.error:
        lines.append(f"- error: {report.error}")
    with run_log.open("a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
