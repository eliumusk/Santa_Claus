"""Small report writers for Santa v2."""

from __future__ import annotations

from pathlib import Path

from .protocol import RunContext, WorkerReport, write_json


def write_final_report(out_dir: Path, context: RunContext, reports: list[WorkerReport]) -> None:
    lines = [
        "# Santa V2 Run Report",
        "",
        f"- Run ID: `{context.run_id}`",
        f"- Task: {context.task.text}",
        f"- Task pack: `{context.task_pack_id}`",
        f"- Output directory: `{out_dir}`",
        "",
        "## Workers",
        "",
    ]
    if not reports:
        lines.append("- No workers launched.")
    for report in reports:
        metric = report.score.metric if report.score else None
        lines.append(
            f"- `{report.worker_id}` backend={report.backend} status={report.status} metric={metric} "
            f"submission={report.artifacts.get('submission_path')}"
        )
    (out_dir / "final_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_worker_report(path: Path, report: WorkerReport) -> None:
    write_json(path, report.to_dict())
