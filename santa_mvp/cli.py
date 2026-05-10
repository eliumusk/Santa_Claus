"""Natural-language-first Santa v2 CLI."""

from __future__ import annotations

import argparse
from pathlib import Path

from .runtime import Runtime


PRESETS = {
    "detecting-insults": "训练一个模型，在 detecting-insults-in-social-commentary 上取得不错成绩",
}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Santa v2 thin kernel CLI")
    parser.add_argument("--task", default=None, help="Natural language task. This is the primary input.")
    parser.add_argument("--preset", choices=sorted(PRESETS), default=None)
    parser.add_argument("--task-pack", default=None, help="Optional context pack path.")
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--context-dir", default=None, help="Optional Scientific Context directory.")
    parser.add_argument("--repo-root", default=None)
    parser.add_argument("--evo-root", default=None)
    parser.add_argument("--env-manager", choices=["uv", "none"], default=None)
    parser.add_argument("--launch-evomaster", action="store_true")
    parser.add_argument("--worker-goal", default=None)
    parser.add_argument("--worker-id", default="worker_0", help="Subdirectory under workers/ for this EvoMaster run.")
    parser.add_argument("--agent", default="minimal")
    parser.add_argument("--llm-alias", default="openai")
    parser.add_argument("--timeout-seconds", type=int, default=600)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--execute", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    task_text = args.task or (PRESETS[args.preset] if args.preset else None)
    if not task_text:
        raise SystemExit("--task is required unless --preset is used")

    repo_root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[1]
    out_dir = Path(args.out_dir).resolve() if args.out_dir else repo_root / "runs" / "santa_v2"
    context_dir = Path(args.context_dir).resolve() if args.context_dir else None
    task_pack = Path(args.task_pack).resolve() if args.task_pack else None
    runtime = Runtime(
        repo_root=repo_root,
        task_text=task_text,
        out_dir=out_dir,
        task_pack_path=task_pack,
        env_manager=args.env_manager,
        context_dir=context_dir,
    )
    context = runtime.prepare()

    report = None
    if args.launch_evomaster:
        goal = args.worker_goal or "Try a simple robust baseline and produce the required artifacts."
        request = runtime.make_worker_request(goal=goal, agent=args.agent, worker_id=args.worker_id)
        evo_root = Path(args.evo_root).resolve() if args.evo_root else repo_root / "EvoMaster"
        report = runtime.launch_worker(
            request,
            evo_root=evo_root,
            execute=bool(args.execute),
            llm_alias=args.llm_alias,
            timeout_seconds=args.timeout_seconds,
        )

    mode = "execute" if args.execute else "dry-run"
    print(f"Santa v2 {mode}: {out_dir}")
    print(f"Task pack: {context.task_pack_id}")
    if args.launch_evomaster:
        print(f"Worker: {args.worker_id} backend=evomaster agent={args.agent}")
    if report:
        metric = report.score.metric if report.score else None
        print(f"Worker report: {report.status} metric={metric}")
    print(f"Run context: {out_dir / 'run_context.json'}")
    print(f"Final report: {out_dir / 'final_report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
