from __future__ import annotations

from pathlib import Path

from santa_mvp.protocol import (
    EnvironmentSpec,
    Resource,
    ResourceManifest,
    RunContext,
    TaskBrief,
    WorkerRequest,
)


def test_run_context_is_natural_language_first(tmp_path: Path) -> None:
    task = TaskBrief(text="训练一个模型，在 detecting-insults 上取得不错成绩")
    manifest = ResourceManifest(
        resources=[
            Resource(
                id="public_data",
                kind="dataset",
                role="public_train_test",
                path="data/public",
            )
        ]
    )
    env = EnvironmentSpec(manager="uv", packages=["pandas", "scikit-learn"])
    ctx = RunContext(run_id="run_1", task=task, resources=manifest, environment=env)

    payload = ctx.to_dict()

    assert payload["task"]["text"] == task.text
    assert payload["resources"]["resources"][0]["id"] == "public_data"
    assert payload["environment"]["manager"] == "uv"
    assert "workers" not in payload


def test_worker_request_is_runtime_decision_not_task_config() -> None:
    request = WorkerRequest(
        worker_id="worker_0",
        backend="evomaster",
        goal="Try a lightweight baseline.",
        agent="minimal",
        resources_path="resource_manifest.json",
        environment_path="environment_spec.json",
    )

    payload = request.to_dict()

    assert payload["backend"] == "evomaster"
    assert payload["goal"] == "Try a lightweight baseline."
    assert payload["agent"] == "minimal"
