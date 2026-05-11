---
name: santa
description: Use when Claude Code is the main agent for Santa Claus AI4Science/model-training tasks that need structured action tracking, safe evaluation, worker execution, or iterative model improvement.
---

# Santa Skill

## Source Of Truth

Use the run directory as the only durable state:

```text
runs/<run_id>/
  mission.json
  workspace/
    objects.csv
    evidence.csv
    action_outputs.jsonl
    models.jsonl
    policy_state.json
    predictions/
  tree/
    events.jsonl
    nodes/<node_id>/
      node.json
      proposal.json
      result.json
  feedback/
    queries.jsonl
    evaluations.jsonl
  workers/
  artifacts/
```

Do not create `wiki/`, `scientific_context/`, or markdown run logs unless the user asks for a report.

## Start

Initialize or reuse a run:

```bash
python -m santa_core.cli init runs/<run_id> --overwrite
```

Then read:

```text
runs/<run_id>/mission.json
runs/<run_id>/workspace/
runs/<run_id>/tree/events.jsonl
```

Use `uv run python -m santa_core.cli ...` instead if the project requires `uv`.

## Rule

Every nontrivial step must be an action node:

```text
propose -> select -> start -> execute -> complete/fail
```

Do not run experiments, workers, data downloads, training, or hidden-label evaluation without an action node.

## Action Types

```text
CLARIFY_GOAL      clarify task, labels, constraints, success criteria
DEFINE_OBJECT     define object id, representation, target, allowed labels
SEARCH_DATA       find, inspect, download, or validate data
BUILD_FEATURES    build preprocessing, features, embeddings, splits
TRAIN_MODEL       train/improve model using allowed training data only
PREDICT_POOL      write predictions/submissions for candidate objects
EVALUATE_MODEL    score predictions with benchmark, grader, or hidden labels
ACQUIRE_OBJECTS   select objects for feedback
GET_FEEDBACK      reveal labels/evidence for selected objects
ASK_HUMAN         ask a blocking question
UPDATE_POLICY     update model/action/acquisition preferences
PROMOTE_SKILL     save a reusable tested tool or lesson
```

If object, label, split, metric, feedback source, or leakage boundary is unclear, use `CLARIFY_GOAL`, `DEFINE_OBJECT`, `SEARCH_DATA`, or `ASK_HUMAN` before `TRAIN_MODEL`.

## Commands

Propose:

```bash
python -m santa_core.cli propose runs/<run_id> \
  --parent <parent_node_id> \
  --round <round_id> \
  --type <ACTION_TYPE> \
  --hypothesis "<what this action tests or changes>" \
  --score <0_to_1> \
  --score-component expected_value=<number> \
  --score-component cost=<number> \
  --score-reason "<why this action is worth doing>" \
  --expected-output <path>
```

Select:

```bash
python -m santa_core.cli select runs/<run_id> <node_id> \
  --score <0_to_1> \
  --reason "<why this node is selected now>"
```

Start:

```bash
python -m santa_core.cli start runs/<run_id> <node_id>
```

Complete:

```bash
python -m santa_core.cli complete runs/<run_id> <node_id> \
  --artifact <path> \
  --metric <key=value> \
  --cost <key=value> \
  --reward <number> \
  --notes "<short result>"
```

Fail:

```bash
python -m santa_core.cli fail runs/<run_id> <node_id> \
  --reason "<why it failed>"
```

Inspect:

```bash
python -m santa_core.cli list runs/<run_id>
python -m santa_core.cli show runs/<run_id> <node_id>
python -m santa_core.cli hash runs/<run_id>
```

## Parent And Round

- Use `--parent root` only for the first action or an independent branch.
- If an action depends on a previous action, use that previous node as `--parent`.
- Always set `--round`.
- Record failed attempts with `fail`; do not hide failed workers or failed commands.

## Data Safety

- `TRAIN_MODEL` may use public training data and current `workspace/evidence.csv`.
- `TRAIN_MODEL` must not read hidden labels, private labels, gold submissions, benchmark test labels, wet-lab results, or human labels not yet recorded as evidence.
- `PREDICT_POOL` writes predictions without reading hidden labels.
- `EVALUATE_MODEL` reads benchmark/hidden labels and writes metrics.
- `GET_FEEDBACK` reveals labels for selected objects and appends rows to `workspace/evidence.csv`.
- Never tune repeatedly on hidden labels without recording every evaluation.

## Feedback Files

`feedback/` is empty until feedback actions happen.

- `GET_FEEDBACK` writes `feedback/queries.jsonl`.
- Completing `EVALUATE_MODEL` writes `feedback/evaluations.jsonl`.
- If hidden labels or benchmark test labels are read and neither file changes, the protocol was violated.

Query labels:

```bash
python -m santa_core.cli get-feedback runs/<run_id> \
  --labels feedback/private_labels.csv \
  --object-id <object_id> \
  --property-name <property> \
  --round <round_id>
```

Then complete the corresponding `GET_FEEDBACK` node.

## Workers

Treat EvoMaster, DataMaster, scripts, and notebooks as executors.

For every worker:

1. Create an action node before launch.
2. Start the node.
3. Save outputs under `workers/<worker_id>/` or `artifacts/`.
4. Complete or fail the node with actual artifact paths.

Model workers should produce, when possible:

```text
artifacts/metrics.json
workspace/predictions/<model_id>.csv or artifacts/submission.csv
artifacts/model_card.json
reproducible script
```

When a model is produced, append one JSON line to `workspace/models.jsonl`.

## Finish Checklist

Before reporting completion:

1. `python -m santa_core.cli list runs/<run_id>` shows no `running` node.
2. Every important artifact path in completed nodes exists.
3. Hidden-label or benchmark evaluations are separate `EVALUATE_MODEL` actions.
4. Model artifacts are registered in `workspace/models.jsonl` if a model was trained.
5. Predictions are saved if later ranking, acquisition, or error analysis needs them.
