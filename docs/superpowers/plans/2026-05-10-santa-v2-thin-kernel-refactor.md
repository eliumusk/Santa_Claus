# Santa V2 Thin Kernel Refactor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the monolithic Santa MVP runner with a natural-language-first thin kernel where task packs are optional context and worker launches are runtime decisions.

**Architecture:** The CLI accepts `--task` as the primary input, builds a `run_context.json`, loads an optional task pack, and exposes small modules for protocol, task packs, environments, workers, scoring, and reports. `runner.py` becomes a thin shim; task-specific knowledge moves into `task_packs/`, and EvoMaster launch details live only in `workers/evomaster.py`.

**Tech Stack:** Python stdlib plus optional PyYAML for task packs, uv for environment isolation, EvoMaster as external worker backend, pytest.

---

### Task 1: Protocol and Task Pack Tests

**Files:**
- Create: `tests/test_santa_v2_protocol.py`
- Create: `tests/test_santa_v2_task_pack.py`

- [ ] Write tests for natural-language `TaskBrief`, `RunContext`, `ResourceManifest`, and `WorkerRequest` serialization.
- [ ] Write tests that load `task_packs/detecting-insults/task.yaml` and assert it contains only context/resources/evaluation/env hints, not fixed workers.
- [ ] Run the tests and confirm they fail before implementation.

### Task 2: Protocol and Task Pack Implementation

**Files:**
- Create: `santa_mvp/protocol.py`
- Create: `santa_mvp/task_packs.py`
- Create: `task_packs/detecting-insults/task.yaml`

- [ ] Implement dataclasses for `TaskBrief`, `Resource`, `ResourceManifest`, `EnvironmentSpec`, `WorkerRequest`, `WorkerReport`, `ScoreReport`, and `RunContext`.
- [ ] Implement `load_task_pack(path)` and `infer_task_pack(task, root)` for optional context loading.
- [ ] Add the detecting-insults task pack without fixed worker strategy.

### Task 3: Split Runtime Modules

**Files:**
- Create: `santa_mvp/envs.py`
- Create: `santa_mvp/workers.py`
- Create: `santa_mvp/scoring.py`
- Create: `santa_mvp/reports.py`
- Create: `santa_mvp/runtime.py`

- [ ] Move uv environment setup into `envs.py`.
- [ ] Move EvoMaster config rendering and subprocess execution into `workers.py`.
- [ ] Move ROC-AUC grading into `scoring.py`.
- [ ] Move final report writing into `reports.py`.
- [ ] Implement `Runtime.prepare()` and `Runtime.launch_worker()` around protocol objects.

### Task 4: Natural-Language-First CLI

**Files:**
- Create: `santa_mvp/cli.py`
- Replace: `santa_mvp/runner.py`
- Modify: `scripts/santa_mvp_runner.py`
- Create: `scripts/santa.py`

- [ ] Make `--task` the primary required input unless using `--preset detecting-insults`.
- [ ] Add optional `--task-pack`, `--launch-evomaster`, `--worker-goal`, `--agent`, `--out-dir`, `--execute`, and `--dry-run`.
- [ ] Generate `run_context.json`, `resource_manifest.json`, `environment_spec.json`, and optional worker request files.
- [ ] Keep no old CLI compatibility beyond script entry points.

### Task 5: End-to-End Verification

**Files:**
- Modify: `tests/test_santa_mvp_runner.py`
- Runtime output: `/tmp/santa_v2_verify`

- [ ] Replace old runner tests with v2 CLI/runtime tests.
- [ ] Run all Santa tests.
- [ ] Run a dry-run using only natural language plus `--preset detecting-insults`.
- [ ] Run one execute smoke with EvoMaster if model access is available.
