from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from santa_core.action_tree import ActionTree
from santa_core.feedback import get_hidden_label_feedback
from santa_core.workspace import SantaWorkspace


class SantaCoreTests(unittest.TestCase):
    def test_action_lifecycle_persists_node_and_events(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            SantaWorkspace.create(run_dir, mission={"mission_id": "toy"})

            tree = ActionTree(run_dir)
            node = tree.propose(
                action_type="TRAIN_MODEL",
                hypothesis="A cheap baseline should establish a reference score.",
                expected_outputs=["metrics.json", "predictions.csv"],
                score={"total": 0.7, "reason": "low cost"},
            )
            self.assertEqual(node["node_id"], "act_000001")
            self.assertEqual(node["status"], "proposed")

            tree.select(node["node_id"], reason="best expected value", score=0.7)
            tree.start(node["node_id"])
            completed = tree.complete(
                node["node_id"],
                metrics={"validation_auc": 0.73},
                reward=0.2,
                artifacts=["workers/baseline/metrics.json"],
            )

            self.assertEqual(completed["status"], "completed")
            self.assertNotEqual(completed["input_state_hash"], completed["output_state_hash"])
            self.assertEqual(completed["result"]["metrics"]["validation_auc"], 0.73)
            self.assertTrue((run_dir / "tree" / "events.jsonl").read_text(encoding="utf-8"))
            self.assertTrue((run_dir / "workspace" / "action_outputs.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(len(tree.list_nodes(status="completed")), 1)

    def test_evaluate_model_records_feedback_evaluation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            SantaWorkspace.create(run_dir)
            tree = ActionTree(run_dir)
            node = tree.propose(
                action_type="EVALUATE_MODEL",
                hypothesis="Score a saved model with a benchmark grader.",
                expected_outputs=["metrics.json"],
            )

            completed = tree.complete(
                node["node_id"],
                metrics={"roc_auc": 0.81},
                cost={"benchmark_evaluations": 1.0},
                artifacts=["artifacts/metrics.json"],
            )

            self.assertEqual(completed["status"], "completed")
            feedback_log = run_dir / "feedback" / "evaluations.jsonl"
            self.assertIn('"node_id": "act_000001"', feedback_log.read_text(encoding="utf-8"))

    def test_hidden_label_feedback_appends_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            SantaWorkspace.create(run_dir)
            labels_path = Path(tmp) / "labels.csv"
            labels_path.write_text("object_id,label\no1,1\no2,0\n", encoding="utf-8")

            rows = get_hidden_label_feedback(
                run_dir=run_dir,
                labels_path=labels_path,
                object_ids=["o1", "o2"],
                property_name="active",
                round_index=1,
            )

            self.assertEqual([row["value"] for row in rows], ["1", "0"])
            with (run_dir / "workspace" / "evidence.csv").open(newline="", encoding="utf-8") as handle:
                evidence = list(csv.DictReader(handle))
            self.assertEqual(len(evidence), 2)
            self.assertEqual(evidence[0]["property_name"], "active")


if __name__ == "__main__":
    unittest.main()
