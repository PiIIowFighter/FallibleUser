# -*- coding: utf-8 -*-
"""CLI wrapper for run_FallibleUser.python and showcase script."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from tool.utils import (  # noqa: E402
    REPO_ROOT,
    apply_cli_run_defaults,
    build_run_command,
    load_json,
    list_files_with_meta,
    parse_comma_weights,
    summarize_metrics,
    validate_three_weights,
)


def _stream_process(cmd: list[str]) -> int:
    import subprocess

    p = subprocess.Popen(
        cmd,
        cwd=str(REPO_ROOT),
        env=os.environ.copy(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        shell=False,
    )
    assert p.stdout is not None
    out = sys.stdout.buffer
    while True:
        chunk = p.stdout.read(4096)
        if not chunk:
            break
        out.write(chunk)
        out.flush()
    return p.wait()


def _add_run_args(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--exp",
        type=str,
        choices=["dfs", "dfs_init", "dfs_init_gate", "dfs_init_ctx", "dfs_init_ctx_gate"],
        default=None,
    )
    p.add_argument("--tree-path", type=str, default=None)
    p.add_argument(
        "--mode",
        choices=["top3", "sample", "full", "test"],
        default=None,
    )
    p.add_argument("--sample-n", type=int, default=None)
    p.add_argument("--model", type=str, default=None)
    p.add_argument("--temperature", type=float, default=None)
    p.add_argument("--timeout", type=float, default=None)
    p.add_argument("--api-key", type=str, default=None)
    p.add_argument("--base-url", type=str, default=None)
    p.add_argument("--judge-model", type=str, default=None)
    p.add_argument("--user-model", type=str, default=None)
    p.add_argument("--judge-temperature", type=float, default=None)
    p.add_argument("--user-temperature", type=float, default=None)
    p.add_argument("--max-tokens", type=int, default=None)
    p.add_argument("--output-conversation-dir", type=str, default=None)
    p.add_argument("--output-metrics-dir", type=str, default=None)
    p.add_argument("--data-path", type=str, default=None)
    p.add_argument("--max-steps", type=int, default=None)
    p.add_argument("--max-turns-per-category-no-gate", type=int, default=None)
    p.add_argument("--cat-check-threshold", type=int, default=None)
    p.add_argument("--followup-threshold", type=int, default=None)
    p.add_argument("--tree-percentage", type=float, default=None)
    p.add_argument("--seed", type=int, default=42, help="与 FallibleUser run 一致，默认 42")
    p.add_argument("--verbose", action="store_true", help="详细输出")
    p.add_argument("--no-verbose", action="store_true", help="关闭详细输出")
    p.add_argument(
        "--unclear-error-level",
        choices=["low", "medium", "high", "custom"],
        default=None,
    )
    p.add_argument("--no-unclear-injection", action="store_true")
    p.add_argument("--unclear-p-trigger", type=float, default=None)
    p.add_argument("--unclear-weights", type=str, default=None)
    p.add_argument("--unclear-prompt-dir", type=str, default=None)


def _ns_to_run_dict(ns: argparse.Namespace) -> dict:
    keys = [
        "exp",
        "tree_path",
        "mode",
        "sample_n",
        "model",
        "temperature",
        "timeout",
        "api_key",
        "base_url",
        "judge_model",
        "user_model",
        "judge_temperature",
        "user_temperature",
        "max_tokens",
        "output_conversation_dir",
        "output_metrics_dir",
        "data_path",
        "max_steps",
        "max_turns_per_category_no_gate",
        "cat_check_threshold",
        "followup_threshold",
        "tree_percentage",
        "seed",
        "unclear_error_level",
        "unclear_p_trigger",
        "unclear_weights",
        "unclear_prompt_dir",
    ]
    d: dict = {}
    for k in keys:
        v = getattr(ns, k, None)
        if v is not None and v != "":
            d[k] = v
    if getattr(ns, "verbose", False) and not getattr(ns, "no_verbose", False):
        d["verbose"] = True
    elif getattr(ns, "no_verbose", False) and not getattr(ns, "verbose", False):
        d["verbose"] = False
    if getattr(ns, "no_unclear_injection", False):
        d["unclear_injection_enabled"] = False
    return d


def cmd_run(ns: argparse.Namespace) -> int:
    script = REPO_ROOT / "run_FallibleUser.python"
    payload = _ns_to_run_dict(ns)
    apply_cli_run_defaults(payload)
    uw = payload.get("unclear_weights")
    if isinstance(uw, str) and uw.strip():
        tup = parse_comma_weights(uw.strip())
        if tup is None:
            print("错误: --unclear-weights 需为三个逗号分隔的浮点数。", file=sys.stderr)
            return 1
        ok, err = validate_three_weights(*tup)
        if not ok:
            print(f"错误: {err}", file=sys.stderr)
            return 1
        payload["unclear_weights"] = [tup[0], tup[1], tup[2]]
    ulevel = payload.get("unclear_error_level")
    if ulevel == "custom":
        w = payload.get("unclear_weights")
        if not w:
            print(
                "错误: --unclear-error-level custom 必须同时提供 --unclear-weights W1,W2,W3，且和为 1。",
                file=sys.stderr,
            )
            return 1
        payload["unclear_error_level"] = "medium"
    cmd = build_run_command(payload, run_script=script)
    return _stream_process(cmd)


def _add_showcase_args(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--mode",
        required=True,
        choices=["test", "top3", "sample", "full"],
    )
    p.add_argument("--input", type=str, default=None)
    p.add_argument("--output-dir", type=str, default=None)
    p.add_argument("--prompt-dir", type=str, default=None)
    p.add_argument("--api-key", type=str, default=None)
    p.add_argument("--base-url", type=str, default=None)
    p.add_argument("--model", type=str, default=None)
    p.add_argument("--temperature", type=float, default=None)
    p.add_argument("--max-tokens", type=int, default=None)
    p.add_argument("--timeout", type=float, default=None)
    p.add_argument("--target-slots", type=str, default=None)
    p.add_argument("--primary-rewrite-target", type=str, default=None)


def _ns_to_showcase_dict(ns: argparse.Namespace) -> dict:
    m = {
        "mode": ns.mode,
        "input": ns.input,
        "output_dir": ns.output_dir,
        "prompt_dir": ns.prompt_dir,
        "api_key": ns.api_key,
        "base_url": ns.base_url,
        "model": ns.model,
        "temperature": ns.temperature,
        "max_tokens": ns.max_tokens,
        "timeout": ns.timeout,
        "target_slots": ns.target_slots,
        "primary_rewrite_target": ns.primary_rewrite_target,
    }
    return {k: v for k, v in m.items() if v is not None or k in ("target_slots", "primary_rewrite_target", "mode")}


def cmd_showcase(ns: argparse.Namespace) -> int:
    from tool.utils import build_showcase_command

    script = REPO_ROOT / "showcase" / "run_showcase_unclear_rewrites.py"
    payload = _ns_to_showcase_dict(ns)
    cmd = build_showcase_command(payload, script=script)
    return _stream_process(cmd)


def cmd_list_results(_ns: argparse.Namespace) -> int:
    metrics_dir = REPO_ROOT / "output" / "metrics"
    conv_dir = REPO_ROOT / "output" / "conversation"
    cases_dir = REPO_ROOT / "output" / "cases"
    for label, d, pat in (
        ("metrics", metrics_dir, "*.json"),
        ("conversations", conv_dir, "*.json"),
        ("cases", cases_dir, "*.jsonl"),
    ):
        print(f"=== {label} (newest first) ===")
        rows = list_files_with_meta(d, pat)
        if not rows:
            print("  (empty)\n")
            continue
        for r in rows:
            print(f"  {r['mtime']}  {r['size']}  {r['path']}")
        print()
    return 0


def cmd_inspect_metrics(ns: argparse.Namespace) -> int:
    path = Path(ns.path)
    if not path.is_absolute():
        path = REPO_ROOT / path
    data = load_json(path)
    oa = data.get("overall_evaluation") or {}
    print("Key metrics:")
    for k in (
        "total_test_samples",
        "total_hidden_requirements",
        "total_elicited",
        "average_elicitation_ratio",
        "average_tkqr",
    ):
        print(f"  {k}: {oa.get(k)}")
    print("\naction_type_effectiveness:")
    for at, v in (oa.get("action_type_effectiveness") or {}).items():
        print(f"  {at}: {v}")
    print("\naspect_type_elicitation:")
    for a, v in (oa.get("aspect_type_elicitation") or {}).items():
        print(f"  {a}: {v}")
    print("\napplication_type_statistics:")
    for a, v in (oa.get("application_type_statistics") or {}).items():
        print(f"  {a}: {v}")
    return 0


def _unclear_type_from_turn(turn: dict) -> str:
    t = turn.get("unclear_error_type")
    if t:
        return str(t)
    inj = turn.get("unclear_injection")
    if isinstance(inj, dict) and inj.get("error_type"):
        return str(inj["error_type"])
    return ""


def cmd_inspect_conversation(ns: argparse.Namespace) -> int:
    path = Path(ns.path)
    if not path.is_absolute():
        path = REPO_ROOT / path
    data = load_json(path)
    tasks = data if isinstance(data, list) else [data]
    for task in tasks:
        if not isinstance(task, dict):
            continue
        conv = task.get("conversation") or []
        print(f"task_id: {task.get('task_id')}")
        print(f"task_name: {task.get('task_name')}")
        print(f"total_turns: {len(conv) if isinstance(conv, list) else 0}\n")
        for turn in conv:
            if not isinstance(turn, dict):
                continue
            print(
                f"  turn {turn.get('turn')}: interviewer={turn.get('interviewer', '')[:80]!r}..."
            )
            print(f"    user: {(turn.get('user') or '')[:120]!r}...")
            print(f"    qa_action_type: {turn.get('qa_action_type')}")
            print(f"    pre_action_type: {turn.get('pre_action_type')}")
            print(f"    is_hit: {turn.get('is_hit')}")
            print(f"    elicited_requirement_ids: {turn.get('elicited_requirement_ids')}")
            print(f"    unclear_injected: {turn.get('unclear_injected')}")
            print(f"    unclear_error_type: {_unclear_type_from_turn(turn)}")
        print()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="FallibleUser tool CLI: run evaluation, showcase, inspect outputs",
    )
    sub = ap.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run run_FallibleUser.python")
    _add_run_args(p_run)
    p_run.set_defaults(func=cmd_run)

    p_sh = sub.add_parser("showcase", help="Run showcase/run_showcase_unclear_rewrites.py")
    _add_showcase_args(p_sh)
    p_sh.set_defaults(func=cmd_showcase)

    p_lr = sub.add_parser("list-results", help="List recent output files")
    p_lr.set_defaults(func=cmd_list_results)

    p_im = sub.add_parser("inspect-metrics", help="Print metrics summary")
    p_im.add_argument("--path", type=str, required=True)
    p_im.set_defaults(func=cmd_inspect_metrics)

    p_ic = sub.add_parser("inspect-conversation", help="Print conversation summary")
    p_ic.add_argument("--path", type=str, required=True)
    p_ic.set_defaults(func=cmd_inspect_conversation)

    a = ap.parse_args()
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
