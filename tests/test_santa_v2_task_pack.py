from __future__ import annotations

from pathlib import Path

from santa_mvp.task_packs import infer_task_pack, load_task_pack


def test_detecting_insults_task_pack_contains_context_not_fixed_workers() -> None:
    pack = load_task_pack(Path("task_packs/detecting-insults/task.yaml"))

    assert pack.id == "detecting-insults-in-social-commentary"
    assert pack.evaluation["metric"] == "roc_auc"
    assert "workers" not in pack.raw
    assert "strategies" not in pack.raw
    assert pack.environment.packages == ["numpy", "pandas", "scipy", "scikit-learn"]


def test_infer_task_pack_from_natural_language() -> None:
    pack_path = infer_task_pack(
        "训练一个模型，在 detecting-insults-in-social-commentary 上取得不错成绩",
        Path("."),
    )

    assert pack_path == Path("task_packs/detecting-insults/task.yaml")
