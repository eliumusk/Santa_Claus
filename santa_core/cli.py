"""Command line interface for the minimal Santa Claus state kernel."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from santa_core.action_tree import ActionTree
from santa_core.actions import ACTION_TYPES
from santa_core.feedback import get_hidden_label_feedback
from santa_core.scoring import build_agent_score, parse_number_map
from santa_core.workspace import SantaWorkspace


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = args.func(args)
    except Exception as exc:  # noqa: BLE001 - CLI should print concise errors.
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if payload is not None:
        print(json.dumps(payload, ensure_ascii=True, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="santa", description="Minimal Santa action-tree CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Initialize a Santa run directory")
    init_parser.add_argument("run_dir")
    init_parser.add_argument("--mission", help="Path to mission JSON")
    init_parser.add_argument("--overwrite", action="store_true")
    init_parser.set_defaults(func=cmd_init)

    propose_parser = subparsers.add_parser("propose", help="Record an action proposal")
    add_run_arg(propose_parser)
    propose_parser.add_argument("--parent", default="root")
    propose_parser.add_argument("--type", required=True, choices=ACTION_TYPES)
    propose_parser.add_argument("--hypothesis", required=True)
    propose_parser.add_argument("--round", type=int)
    propose_parser.add_argument("--expected-output", action="append", default=[])
    propose_parser.add_argument("--cost", action="append", help="Cost estimate as KEY=VALUE")
    propose_parser.add_argument("--score", type=float)
    propose_parser.add_argument("--score-component", action="append", help="Agent score component as KEY=VALUE")
    propose_parser.add_argument("--score-reason", default="")
    propose_parser.add_argument("--metadata-json", default="{}")
    propose_parser.add_argument("--created-by", default="claude_code")
    propose_parser.set_defaults(func=cmd_propose)

    select_parser = subparsers.add_parser("select", help="Mark a proposed action as selected")
    add_run_arg(select_parser)
    select_parser.add_argument("node_id")
    select_parser.add_argument("--reason", default="")
    select_parser.add_argument("--score", type=float)
    select_parser.set_defaults(func=cmd_select)

    start_parser = subparsers.add_parser("start", help="Mark an action as running")
    add_run_arg(start_parser)
    start_parser.add_argument("node_id")
    start_parser.set_defaults(func=cmd_start)

    complete_parser = subparsers.add_parser("complete", help="Mark an action as completed")
    add_run_arg(complete_parser)
    complete_parser.add_argument("node_id")
    complete_parser.add_argument("--artifact", action="append", default=[])
    complete_parser.add_argument("--metric", action="append", help="Metric as KEY=VALUE")
    complete_parser.add_argument("--cost", action="append", help="Observed cost as KEY=VALUE")
    complete_parser.add_argument("--reward", type=float)
    complete_parser.add_argument("--notes", default="")
    complete_parser.add_argument("--extra-json", default="{}")
    complete_parser.set_defaults(func=cmd_complete)

    fail_parser = subparsers.add_parser("fail", help="Mark an action as failed")
    add_run_arg(fail_parser)
    fail_parser.add_argument("node_id")
    fail_parser.add_argument("--reason", required=True)
    fail_parser.add_argument("--extra-json", default="{}")
    fail_parser.set_defaults(func=cmd_fail)

    list_parser = subparsers.add_parser("list", help="List action nodes")
    add_run_arg(list_parser)
    list_parser.add_argument("--status")
    list_parser.add_argument("--type", choices=ACTION_TYPES)
    list_parser.set_defaults(func=cmd_list)

    show_parser = subparsers.add_parser("show", help="Show one action node")
    add_run_arg(show_parser)
    show_parser.add_argument("node_id")
    show_parser.set_defaults(func=cmd_show)

    hash_parser = subparsers.add_parser("hash", help="Print visible workspace state hash")
    add_run_arg(hash_parser)
    hash_parser.set_defaults(func=cmd_hash)

    feedback_parser = subparsers.add_parser("get-feedback", help="Reveal hidden labels into evidence.csv")
    add_run_arg(feedback_parser)
    feedback_parser.add_argument("--labels", required=True)
    feedback_parser.add_argument("--object-id", action="append", required=True)
    feedback_parser.add_argument("--property-name", default="label")
    feedback_parser.add_argument("--round", type=int, default=0)
    feedback_parser.add_argument("--label-column")
    feedback_parser.add_argument("--cost", type=float, default=1.0)
    feedback_parser.add_argument("--confidence", type=float, default=1.0)
    feedback_parser.set_defaults(func=cmd_get_feedback)

    return parser


def add_run_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("run_dir")


def cmd_init(args: argparse.Namespace) -> dict[str, Any]:
    mission = read_json_arg(args.mission) if args.mission else None
    workspace = SantaWorkspace.create(args.run_dir, mission=mission, overwrite=args.overwrite)
    return {"run_dir": str(workspace.run_dir), "mission_path": str(workspace.mission_path)}


def cmd_propose(args: argparse.Namespace) -> dict[str, Any]:
    tree = ActionTree(args.run_dir)
    score = build_agent_score(
        total=args.score,
        components=parse_number_map(args.score_component),
        reason=args.score_reason,
    )
    return tree.propose(
        action_type=args.type,
        hypothesis=args.hypothesis,
        parent_id=args.parent,
        round_index=args.round,
        expected_outputs=args.expected_output,
        cost_estimate=parse_number_map(args.cost),
        score=score,
        metadata=parse_json_text(args.metadata_json),
        created_by=args.created_by,
    )


def cmd_select(args: argparse.Namespace) -> dict[str, Any]:
    return ActionTree(args.run_dir).select(args.node_id, reason=args.reason, score=args.score)


def cmd_start(args: argparse.Namespace) -> dict[str, Any]:
    return ActionTree(args.run_dir).start(args.node_id)


def cmd_complete(args: argparse.Namespace) -> dict[str, Any]:
    return ActionTree(args.run_dir).complete(
        args.node_id,
        artifacts=args.artifact,
        metrics=parse_number_map(args.metric),
        cost=parse_number_map(args.cost),
        reward=args.reward,
        notes=args.notes,
        extra=parse_json_text(args.extra_json),
    )


def cmd_fail(args: argparse.Namespace) -> dict[str, Any]:
    return ActionTree(args.run_dir).fail(
        args.node_id,
        reason=args.reason,
        extra=parse_json_text(args.extra_json),
    )


def cmd_list(args: argparse.Namespace) -> list[dict[str, Any]]:
    return ActionTree(args.run_dir).list_nodes(status=args.status, action_type=args.type)


def cmd_show(args: argparse.Namespace) -> dict[str, Any]:
    return ActionTree(args.run_dir).get(args.node_id)


def cmd_hash(args: argparse.Namespace) -> dict[str, Any]:
    workspace = SantaWorkspace.load(args.run_dir)
    return {"state_hash": workspace.state_hash()}


def cmd_get_feedback(args: argparse.Namespace) -> dict[str, Any]:
    rows = get_hidden_label_feedback(
        run_dir=args.run_dir,
        labels_path=args.labels,
        object_ids=args.object_id,
        property_name=args.property_name,
        round_index=args.round,
        label_column=args.label_column,
        cost=args.cost,
        confidence=args.confidence,
    )
    return {"returned": len(rows), "evidence": rows}


def read_json_arg(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def parse_json_text(text: str) -> dict[str, Any]:
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object")
    return payload


if __name__ == "__main__":
    raise SystemExit(main())

