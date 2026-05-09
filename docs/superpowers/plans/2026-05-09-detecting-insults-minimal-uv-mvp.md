# Detecting Insults Minimal UV MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Switch the Santa MVP from CPU-heavy image experiments to a lightweight text-classification benchmark using EvoMaster `minimal` workers and uv-isolated experiment execution.

**Architecture:** Codex remains the main orchestrator. The runner writes a file-based protocol, creates or reuses a uv virtual environment for worker-generated ML scripts, launches EvoMaster as an external process, and grades returned submissions with a local metric. EvoMaster receives only public data through an `input/` symlink and must write `best_submission/submission.csv`.

**Tech Stack:** Python stdlib runner, uv virtual environments, EvoMaster `minimal`, pandas/scikit-learn for local grading, pytest.

---

### Task 1: Add Tests for Text Task Defaults and Prompt Resolution

**Files:**
- Modify: `tests/test_santa_mvp_runner.py`

- [ ] Add tests that assert the default competition is `detecting-insults-in-social-commentary`, default agent is `minimal`, generated minimal prompt paths are absolute, and the public data symlink points to the prepared insults public directory.
- [ ] Run `python -m pytest tests/test_santa_mvp_runner.py -q` and confirm the new tests fail before implementation.

### Task 2: Implement Minimal Agent Defaults and Generic Prompt Absolutization

**Files:**
- Modify: `santa_mvp/runner.py`

- [ ] Add an `INSULTS_COMPETITION_ID` constant and make it the default competition/goal.
- [ ] Select `configs/minimal/gpt-5-example.yaml` when `--agent minimal` is used, while preserving `ml_master_2` and `minimal_kaggle` support.
- [ ] Convert relative `prompts/...` config values to absolute paths under `EvoMaster/playground/<agent>/prompts` for all supported generated configs.
- [ ] Generate text-classification strategies for the insults task.

### Task 3: Add UV Environment Protocol and Runtime Wiring

**Files:**
- Modify: `santa_mvp/runner.py`
- Modify: `tests/test_santa_mvp_runner.py`

- [ ] Add `environment_spec.json` with `manager`, `path`, and packages.
- [ ] Add `--env-manager none|uv`, defaulting to `uv`, and `--env-dir`.
- [ ] During `--execute`, create/reuse the uv venv and install lightweight ML packages.
- [ ] Pass the uv venv `PATH` and `VIRTUAL_ENV` into the EvoMaster subprocess so generated `python` commands use the isolated environment.

### Task 4: Add Local Grading for Detecting Insults

**Files:**
- Modify: `santa_mvp/runner.py`
- Modify: `tests/test_santa_mvp_runner.py`

- [ ] Grade `best_submission/submission.csv` against `private/gold_submission.csv` using ROC-AUC keyed by `Comment`.
- [ ] Record `metric`, `metric_name=roc_auc`, and any `grading_error` in `run_report.json`.
- [ ] Keep log metric extraction as fallback when no grader applies.

### Task 5: Verify and Run First Experiment

**Files:**
- Runtime outputs under `runs/santa_mvp/detecting_insults_round1/`

- [ ] Run pytest for the runner.
- [ ] Run a dry-run for the default insults task.
- [ ] Execute one or two `minimal` workers with uv enabled and network/model access.
- [ ] Summarize the best score, artifacts, and remaining issues.
