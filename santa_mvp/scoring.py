"""Scoring adapters for Santa v2."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .protocol import ResourceManifest, ScoreReport


def grade_binary_auc(submission_path: Path, answers_path: Path, id_column: str, target_column: str) -> float:
    import pandas as pd
    from sklearn.metrics import roc_auc_score

    submission = pd.read_csv(submission_path)
    answers = pd.read_csv(answers_path)
    required = {id_column, target_column}
    if missing := required - set(submission.columns):
        raise ValueError(f"Submission missing columns: {sorted(missing)}")
    if missing := required - set(answers.columns):
        raise ValueError(f"Answers missing columns: {sorted(missing)}")
    if len(submission) != len(answers):
        raise ValueError("Submission and answers must have the same number of rows")
    submission = submission.copy()
    submission[target_column] = pd.to_numeric(submission[target_column])
    if submission[target_column].min() < 0 or submission[target_column].max() > 1:
        raise ValueError(f"{target_column} values must be probabilities in [0, 1]")
    submission = submission.sort_values(id_column).reset_index(drop=True)
    answers = answers.sort_values(id_column).reset_index(drop=True)
    if submission[id_column].tolist() != answers[id_column].tolist():
        raise ValueError(f"Submission and answers {id_column} values do not match")
    return float(roc_auc_score(answers[target_column], submission[target_column]))


def score_submission(
    submission_path: Path | None,
    evaluation: dict[str, Any],
    resources: ResourceManifest,
    repo_root: Path,
) -> ScoreReport | None:
    if submission_path is None:
        return None
    metric = evaluation.get("metric", "unknown")
    direction = evaluation.get("direction", "maximize")
    if evaluation.get("type") != "mlebench_binary_auc":
        return ScoreReport(metric_name=metric, metric=None, direction=direction, error="No scorer for evaluation type")

    gold_resource = resources.by_id(evaluation["gold_resource"])
    if gold_resource is None:
        return ScoreReport(metric_name=metric, metric=None, direction=direction, error="Gold resource missing")
    answers_path = Path(gold_resource.path)
    if not answers_path.is_absolute():
        answers_path = repo_root / answers_path
    answers_path = answers_path / evaluation.get("gold_file", "gold_submission.csv")
    try:
        value = grade_binary_auc(
            submission_path,
            answers_path,
            id_column=evaluation.get("id_column", "id"),
            target_column=evaluation.get("target_column", "label"),
        )
        return ScoreReport(metric_name=metric, metric=value, direction=direction)
    except Exception as exc:
        return ScoreReport(metric_name=metric, metric=None, direction=direction, error=str(exc))
