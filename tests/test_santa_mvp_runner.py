from __future__ import annotations

import json
from pathlib import Path

from santa_mvp.runner import main
from santa_mvp.scoring import grade_binary_auc


def test_runner_module_is_v2_cli_shim(tmp_path: Path) -> None:
    out_dir = tmp_path / "run"

    code = main(["--preset", "detecting-insults", "--out-dir", str(out_dir), "--dry-run"])

    assert code == 0
    run_context = json.loads((out_dir / "run_context.json").read_text(encoding="utf-8"))
    assert run_context["schema_version"] == "santa.v2"
    assert run_context["task_pack_id"] == "detecting-insults-in-social-commentary"


def test_binary_auc_grader_accepts_reordered_submission(tmp_path: Path) -> None:
    answers = tmp_path / "answers.csv"
    submission = tmp_path / "submission.csv"
    answers.write_text("Comment,Insult\na,0\nb,1\nc,0\nd,1\n", encoding="utf-8")
    submission.write_text("Comment,Insult\nd,0.9\nc,0.1\nb,0.8\na,0.2\n", encoding="utf-8")

    assert grade_binary_auc(submission, answers, id_column="Comment", target_column="Insult") == 1.0
