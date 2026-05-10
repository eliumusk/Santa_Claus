"""Worker backend adapters for Santa v2."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .context import render_context_excerpt, scientific_context_dir
from .protocol import EnvironmentSpec, ResourceManifest, TaskBrief, WorkerReport, WorkerRequest, write_json


def default_base_config(evo_root: Path, agent: str) -> Path:
    name = "deepseek-v3.2-example.yaml" if agent == "ml_master_2" else "gpt-5-example.yaml"
    return evo_root / "configs" / agent / name


def _rewrite_line(text: str, key: str, value: str) -> str:
    return re.sub(rf"(?m)^({re.escape(key)}:\s*).*$", rf"\g<1>{value}", text, count=1)


def _yaml_value(value: str | bool | int | None) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    return json.dumps(value)


def _absolutize_prompt_paths(text: str, evo_root: Path, agent: str) -> str:
    prompt_dir = evo_root / "playground" / agent / "prompts"

    def repl(match: re.Match[str]) -> str:
        return f"{match.group(1)}{json.dumps(str((prompt_dir / match.group(2)).resolve()))}"

    return re.sub(r'(?m)^(\s*(?:system_prompt_file|user_prompt_file):\s*)"?prompts/([^"\n]+)"?\s*$', repl, text)


def _rewrite_agent_llms(text: str, llm_alias: str) -> str:
    text = _rewrite_line(text, "  default", _yaml_value(llm_alias))
    return re.sub(r'(?m)^(\s+llm:\s*)"[^"]+"\s*$', rf'\g<1>"{llm_alias}"', text)


def _rewrite_local_device(text: str, key: str, value: str | None) -> str:
    if value is None:
        return text
    yaml = "null" if value.lower() in {"none", "null", ""} else json.dumps(value)
    return re.sub(rf"(?m)^(\s{{4}}{re.escape(key)}:\s*).*$", rf"\g<1>{yaml}", text, count=1)


def render_evomaster_config(
    base_config: Path,
    evo_root: Path,
    agent: str,
    public_data_path: Path | None,
    llm_alias: str = "openai",
    timeout_seconds: int = 600,
) -> str:
    text = base_config.read_text(encoding="utf-8")
    text = _rewrite_agent_llms(text, llm_alias)
    text = re.sub(r"(?m)^(\s*max_tokens:\s*)65536\s*$", r"\g<1>32768", text)
    text = re.sub(r"(?m)^(\s{4}timeout:\s*).*$", rf"\g<1>{timeout_seconds}", text, count=1)
    text = _rewrite_local_device(text, "gpu_devices", "none")
    text = _rewrite_local_device(text, "cpu_devices", "none")
    symlinks = "{}"
    if public_data_path:
        symlinks = json.dumps({str(public_data_path.resolve()): "input"})
    text = re.sub(r"(?m)^(\s*symlinks:\s*).*$", rf"\g<1>{symlinks}", text, count=1)
    text = _absolutize_prompt_paths(text, evo_root, agent)
    return text


def render_worker_prompt(task: TaskBrief, request: WorkerRequest, manifest: ResourceManifest, repo_root: Path) -> str:
    resources = []
    description = ""
    for resource in manifest.resources:
        resources.append(f"- {resource.id}: role={resource.role}, path={resource.path}, approved={resource.approved}")
        if resource.id == "task_description":
            path = Path(resource.path)
            if not path.is_absolute():
                path = repo_root / path
            if path.exists():
                description = path.read_text(encoding="utf-8", errors="replace")[:6000]
    context_dir = scientific_context_dir(manifest)
    context_excerpt = render_context_excerpt(context_dir) if context_dir else "(No scientific context provided.)"
    return f"""# Santa Worker Request

## User Task
{task.text}

## Worker Goal
{request.goal}

## Resources
{os.linesep.join(resources)}

## Scientific Context Excerpt
{context_excerpt}

## Contract
- Work only with public/approved resources unless a resource is explicitly marked for grading by the orchestrator.
- Keep final runnable code at `best_solution/best_solution.py`.
- Keep final submission or primary artifact at `best_submission/submission.csv` when the task is benchmark-like.
- Do not print raw sensitive/toxic dataset rows back to the LLM; summarize shapes, columns, and metrics instead.
- Prefer simple, robust baselines before expensive training.

## Task Description Excerpt
{description}
"""


def build_evomaster_files(
    repo_root: Path,
    evo_root: Path,
    out_dir: Path,
    task: TaskBrief,
    request: WorkerRequest,
    manifest: ResourceManifest,
    environment: EnvironmentSpec,
    llm_alias: str = "openai",
    timeout_seconds: int = 600,
) -> dict[str, Path]:
    worker_dir = out_dir / "workers" / request.worker_id
    run_dir = worker_dir / "evomaster_run"
    worker_dir.mkdir(parents=True, exist_ok=True)
    write_json(worker_dir / "worker_request.json", request.to_dict())

    prompt_path = worker_dir / "task_prompt.md"
    prompt_path.write_text(render_worker_prompt(task, request, manifest, repo_root), encoding="utf-8")

    public = manifest.by_id("public_data")
    public_path = None
    if public:
        public_path = Path(public.path)
        if not public_path.is_absolute():
            public_path = repo_root / public_path
    config_path = worker_dir / "evomaster_config.yaml"
    config_path.write_text(
        render_evomaster_config(
            default_base_config(evo_root, request.agent),
            evo_root,
            request.agent,
            public_path,
            llm_alias=llm_alias,
            timeout_seconds=timeout_seconds,
        ),
        encoding="utf-8",
    )
    return {"worker_dir": worker_dir, "run_dir": run_dir, "prompt": prompt_path, "config": config_path}


def collect_artifacts(run_dir: Path) -> dict[str, str | None]:
    candidates = {
        "submission_path": [run_dir / "workspace/best_submission/submission.csv", run_dir / "workspaces/task_0/best_submission/submission.csv"],
        "code_path": [run_dir / "workspace/best_solution/best_solution.py", run_dir / "workspaces/task_0/best_solution/best_solution.py"],
    }
    out: dict[str, str | None] = {}
    for key, paths in candidates.items():
        out[key] = next((str(path) for path in paths if path.exists()), None)
    return out


def launch_evomaster(
    evo_root: Path,
    request: WorkerRequest,
    paths: dict[str, Path],
    runtime_env: dict[str, str] | None,
    timeout_seconds: int | None,
) -> WorkerReport:
    stdout_path = paths["worker_dir"] / "evomaster_stdout.log"
    stderr_path = paths["worker_dir"] / "evomaster_stderr.log"
    cmd = [
        sys.executable,
        str((evo_root / "run.py").resolve()),
        "--agent",
        request.agent,
        "--config",
        str(paths["config"].resolve()),
        "--task",
        str(paths["prompt"].resolve()),
        "--run-dir",
        str(paths["run_dir"].resolve()),
    ]
    started = time.time()
    status = "completed"
    error = None
    with stdout_path.open("w", encoding="utf-8") as stdout, stderr_path.open("w", encoding="utf-8") as stderr:
        try:
            proc = subprocess.run(cmd, cwd=str(evo_root), stdout=stdout, stderr=stderr, env=runtime_env, timeout=timeout_seconds)
            if proc.returncode != 0:
                status = "failed"
                error = f"returncode={proc.returncode}"
        except subprocess.TimeoutExpired as exc:
            status = "timeout"
            error = str(exc)
    artifacts = collect_artifacts(paths["run_dir"])
    if status == "failed" and artifacts.get("submission_path"):
        status = "completed_with_worker_error"
    return WorkerReport(
        worker_id=request.worker_id,
        backend=request.backend,
        status=status,
        artifacts=artifacts,
        logs={"stdout": str(stdout_path), "stderr": str(stderr_path)},
        error=error,
    )
