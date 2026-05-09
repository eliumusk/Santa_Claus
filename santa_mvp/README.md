# Santa MVP v2

Santa v2 is a thin orchestration kernel. The primary input is a natural-language task; task packs are optional context, not fixed plans.

## Core idea

Santa only manages a few domain-agnostic objects:

- `TaskBrief`: the user's natural-language goal.
- `ResourceManifest`: known datasets, documents, code, and grading-only resources.
- `EnvironmentSpec`: how worker code should run.
- `WorkerRequest`: a runtime decision made by the main agent.
- `WorkerReport` / `ScoreReport`: artifacts, logs, and independent scoring.

The kernel does not encode ML strategies. The main agent decides whether to launch EvoMaster, how many workers to launch, and what each worker should try.

## Dry run

```bash
python scripts/santa.py \
  --task "训练一个模型，在 detecting-insults-in-social-commentary 上取得不错成绩" \
  --out-dir /tmp/santa_v2_run \
  --dry-run
```

## Add an EvoMaster worker request

```bash
python scripts/santa.py \
  --task "训练一个模型，在 detecting-insults-in-social-commentary 上取得不错成绩" \
  --out-dir /tmp/santa_v2_worker \
  --launch-evomaster \
  --worker-goal "Try a robust sklearn baseline and write artifacts." \
  --dry-run
```

Use `--execute` instead of `--dry-run` to actually launch the worker.

## Task packs

Task packs live under `task_packs/`. They may define context, resources, evaluation, constraints, and environment hints. They must not define fixed workers or strategies.
