from __future__ import annotations

import json
from pathlib import Path

from santa_mvp.cli import main


def test_cli_dry_run_writes_run_context_from_natural_language(tmp_path: Path) -> None:
    out_dir = tmp_path / "run"

    code = main(
        [
            "--task",
            "训练一个模型，在 detecting-insults-in-social-commentary 上取得不错成绩",
            "--out-dir",
            str(out_dir),
            "--dry-run",
        ]
    )

    assert code == 0
    run_context = json.loads((out_dir / "run_context.json").read_text(encoding="utf-8"))
    manifest = json.loads((out_dir / "resource_manifest.json").read_text(encoding="utf-8"))
    environment = json.loads((out_dir / "environment_spec.json").read_text(encoding="utf-8"))

    assert run_context["task"]["text"].startswith("训练一个模型")
    assert run_context["task_pack_id"] == "detecting-insults-in-social-commentary"
    assert manifest["resources"][0]["id"] == "public_data"
    assert environment["manager"] == "uv"
    assert not (out_dir / "workers").exists()


def test_cli_launches_worker_request_only_when_asked(tmp_path: Path) -> None:
    out_dir = tmp_path / "run"

    code = main(
        [
            "--task",
            "训练一个模型，在 detecting-insults-in-social-commentary 上取得不错成绩",
            "--out-dir",
            str(out_dir),
            "--launch-evomaster",
            "--worker-goal",
            "Try a sklearn baseline.",
            "--dry-run",
        ]
    )

    assert code == 0
    request = json.loads((out_dir / "workers" / "worker_0" / "worker_request.json").read_text(encoding="utf-8"))
    assert request["goal"] == "Try a sklearn baseline."
    assert request["backend"] == "evomaster"
