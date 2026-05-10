# Santa Main Agent Skill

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
