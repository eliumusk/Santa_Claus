"""Santa v2 runtime: thin orchestration kernel."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from .context import append_worker_to_run_log, ensure_scientific_context, with_scientific_context_resource
from .envs import prepare_environment
from .protocol import EnvironmentSpec, ResourceManifest, RunContext, TaskBrief, WorkerReport, WorkerRequest, write_json
from .reports import write_final_report, write_worker_report
from .scoring import score_submission
from .task_packs import TaskPack, infer_task_pack, load_task_pack
from .workers import build_evomaster_files, launch_evomaster


def utc_run_id(prefix: str = "run") -> str:
    return f"{prefix}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"


class Runtime:
    def __init__(
        self,
        repo_root: Path,
        task_text: str,
        out_dir: Path,
        task_pack_path: Path | None = None,
        env_manager: str | None = None,
        context_dir: Path | None = None,
    ) -> None:
        self.repo_root = repo_root.resolve()
        self.task = TaskBrief(text=task_text)
        self.out_dir = out_dir.resolve()
        self.context_dir = context_dir.resolve() if context_dir else self.out_dir / "scientific_context"
        inferred = task_pack_path or infer_task_pack(task_text, self.repo_root)
        self.task_pack: TaskPack | None = load_task_pack(inferred) if inferred else None
        self.env_manager = env_manager
        self.context: RunContext | None = None
        self.reports: list[WorkerReport] = []

    def prepare(self) -> RunContext:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        ensure_scientific_context(self.context_dir, self.task.text)
        base_resources = self.task_pack.resources if self.task_pack else ResourceManifest()
        resources = with_scientific_context_resource(base_resources, self.context_dir)
        environment = self.task_pack.environment if self.task_pack else EnvironmentSpec()
        if self.env_manager:
            environment = replace(environment, manager=self.env_manager)
        if environment.manager == "uv" and environment.path is None:
            env_name = self.task_pack.id if self.task_pack else "ad_hoc"
            environment = replace(environment, path=str(self.repo_root / ".santa" / "envs" / env_name))
        context = RunContext(
            run_id=utc_run_id(self.task_pack.id if self.task_pack else "adhoc"),
            task=self.task,
            resources=resources,
            environment=environment,
            task_pack_id=self.task_pack.id if self.task_pack else None,
            output_dir=str(self.out_dir),
        )
        self.context = context
        write_json(self.out_dir / "run_context.json", context.to_dict())
        write_json(self.out_dir / "resource_manifest.json", resources.to_dict())
        write_json(self.out_dir / "environment_spec.json", environment.to_dict())
        write_final_report(self.out_dir, context, self.reports)
        return context

    def make_worker_request(
        self,
        goal: str,
        backend: str = "evomaster",
        agent: str = "minimal",
        worker_id: str = "worker_0",
    ) -> WorkerRequest:
        return WorkerRequest(
            worker_id=worker_id,
            backend=backend,
            goal=goal,
            agent=agent,
            resources_path=str((self.out_dir / "resource_manifest.json").resolve()),
            environment_path=str((self.out_dir / "environment_spec.json").resolve()),
            output_dir=str((self.out_dir / "workers" / worker_id).resolve()),
        )

    def launch_worker(
        self,
        request: WorkerRequest,
        evo_root: Path,
        execute: bool,
        llm_alias: str = "openai",
        timeout_seconds: int = 600,
    ) -> WorkerReport | None:
        context = self.context or self.prepare()
        paths = build_evomaster_files(
            repo_root=self.repo_root,
            evo_root=evo_root.resolve(),
            out_dir=self.out_dir,
            task=context.task,
            request=request,
            manifest=context.resources,
            environment=context.environment,
            llm_alias=llm_alias,
            timeout_seconds=timeout_seconds,
        )
        if not execute:
            return None
        env = prepare_environment(context.environment, self.repo_root)
        report = launch_evomaster(evo_root.resolve(), request, paths, env, timeout_seconds)
        if self.task_pack and report.artifacts.get("submission_path"):
            score = score_submission(
                Path(report.artifacts["submission_path"]),
                self.task_pack.evaluation,
                context.resources,
                self.repo_root,
            )
            report = replace(report, score=score)
        self.reports.append(report)
        write_worker_report(paths["worker_dir"] / "worker_report.json", report)
        append_worker_to_run_log(self.context_dir, report)
        write_final_report(self.out_dir, context, self.reports)
        return report
