# -*- coding: utf-8 -*-
"""Shared helpers for FallibleUser local tool (CLI + GUI)."""

from __future__ import annotations

import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

# FallibleUser repo root = parent of tool/
REPO_ROOT = Path(__file__).resolve().parent.parent

# GUI-managed datasets only (see list_datasets / upload)
TOOL_DATASETS_DIR = REPO_ROOT / "tool" / "datasets"

_DEFAULT_BASE_URL = "https://api.chatanywhere.tech/v1"
DEFAULT_BASE_URL = _DEFAULT_BASE_URL
DEFAULT_MODEL = "gpt-5.2"


def filename_safe(s: str, fallback: str = "file") -> str:
    out = re.sub(r'[<>:"/\\|?*\s]+', "_", (s or "").strip())
    out = re.sub(r"_+", "_", out).strip("._")
    return out or fallback


def normalize_base_url(url: Optional[str]) -> str:
    u = (url or "").strip()
    if not u:
        return DEFAULT_BASE_URL
    u = u.rstrip("/")
    if not u.endswith("/v1"):
        u = u + "/v1"
    return u


def _norm_key(rel: str) -> str:
    return rel.replace("\\", "/").strip("/")


def _is_allowed_relpath(rel_key: str) -> bool:
    if not rel_key:
        return False
    allowed = (
        "output",
        "data",
        "ReqElicitGym/data",
        "tool/datasets",
        "prompt",
        "showcase",
        "TypoAgent",
    )
    for p in allowed:
        if rel_key == p or rel_key.startswith(p + "/"):
            return True
    return False


def safe_resolve_path(
    user_path: Optional[str],
    *,
    must_exist: bool = True,
) -> Path:
    """
    Resolve a user-supplied path to an absolute path under REPO_ROOT.
    Rejects '..' and paths outside whitelisted directories.
    """
    if not user_path or not str(user_path).strip():
        raise ValueError("Path is empty")
    raw = Path(str(user_path).strip())
    if ".." in raw.parts:
        raise ValueError("Path must not contain '..'")
    root = REPO_ROOT.resolve()
    if raw.is_absolute():
        try:
            full = raw.resolve()
            rel = full.relative_to(root)
        except (ValueError, OSError) as e:
            raise ValueError("Path must be under the FallibleUser project root") from e
    else:
        full = (REPO_ROOT / raw).resolve()
        try:
            rel = full.relative_to(root)
        except ValueError as e:
            raise ValueError("Path must be under the FallibleUser project root") from e

    rel_key = _norm_key(str(rel))
    if not _is_allowed_relpath(rel_key):
        raise ValueError(
            "Path is not in an allowed directory (output, data, ReqElicitGym/data, tool/datasets, prompt, showcase, TypoAgent)"
        )

    if must_exist and not full.exists():
        raise FileNotFoundError(f"File or directory not found: {rel_key}")

    return full


def list_files_with_meta(
    directory: Path,
    pattern: str,
    *,
    max_depth: int = 0,
) -> List[Dict[str, Any]]:
    if not directory.exists():
        return []
    out: List[Dict[str, Any]] = []
    if max_depth == 0:
        for p in sorted(directory.glob(pattern), key=lambda x: x.stat().st_mtime, reverse=True):
            if not p.is_file():
                continue
            st = p.stat()
            out.append(
                {
                    "name": p.name,
                    "path": str(p.relative_to(REPO_ROOT)).replace("\\", "/"),
                    "size": st.st_size,
                    "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                }
            )
    else:
        for p in directory.rglob(pattern):
            if not p.is_file():
                continue
            st = p.stat()
            out.append(
                {
                    "name": p.name,
                    "path": str(p.relative_to(REPO_ROOT)).replace("\\", "/"),
                    "size": st.st_size,
                    "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                }
            )
    out.sort(key=lambda x: x["mtime"], reverse=True)
    return out


def newest_file(directory: Path, pattern: str) -> Optional[Path]:
    if not directory.is_dir():
        return None
    files = [p for p in directory.glob(pattern) if p.is_file()]
    if not files:
        return None
    return max(files, key=lambda p: p.stat().st_mtime)


def load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_pretty_jsonl_objects(text: str) -> List[Dict[str, Any]]:
    dec = json.JSONDecoder()
    idx = 0
    n = len(text)
    out: List[Dict[str, Any]] = []
    while idx < n:
        while idx < n and text[idx].isspace():
            idx += 1
        if idx >= n:
            break
        try:
            obj, end = dec.raw_decode(text, idx)
        except json.JSONDecodeError:
            break
        if isinstance(obj, dict):
            out.append(obj)
        idx = end
    return out


def format_unclear_presets_for_api() -> Tuple[Dict[str, Any], List[str]]:
    from ReqElicitGym.config import UNCLEAR_ERROR_TYPES, UNCLEAR_PRESETS

    presets: Dict[str, Any] = {}
    for k, v in UNCLEAR_PRESETS.items():
        w = v["weights"]
        presets[k] = {
            "p_trigger": v["p_trigger"],
            "weights": [float(w[0]), float(w[1]), float(w[2])],
        }
    return presets, list(UNCLEAR_ERROR_TYPES)


def summarize_metrics(data: Dict[str, Any]) -> Dict[str, Any]:
    oa = data.get("overall_evaluation") or {}
    return {
        "total_test_samples": oa.get("total_test_samples"),
        "total_hidden_requirements": oa.get("total_hidden_requirements"),
        "total_elicited": oa.get("total_elicited"),
        "average_elicitation_ratio": oa.get("average_elicitation_ratio"),
        "average_tkqr": oa.get("average_tkqr"),
        "average_ora": oa.get("average_ora"),
        "elicitation_ratio_from_totals": oa.get("elicitation_ratio_from_totals"),
        "action_type_effectiveness": oa.get("action_type_effectiveness") or {},
        "aspect_type_elicitation": oa.get("aspect_type_elicitation") or {},
        "application_type_statistics": oa.get("application_type_statistics") or {},
        "task_results": data.get("task_results") or [],
    }


def _task_conversation_summary(task: Dict[str, Any]) -> Dict[str, Any]:
    conv = task.get("conversation") or []
    if not isinstance(conv, list):
        conv = []
    hit_turns = 0
    unclear_turns = 0
    elicited: set = set()
    for turn in conv:
        if not isinstance(turn, dict):
            continue
        if turn.get("is_hit"):
            hit_turns += 1
        if turn.get("unclear_injected"):
            unclear_turns += 1
        ids = turn.get("elicited_requirement_ids") or []
        if isinstance(ids, list):
            for x in ids:
                elicited.add(x)
    return {
        "total_turns": len(conv),
        "hit_turns": hit_turns,
        "unclear_injected_turns": unclear_turns,
        "elicited_requirement_ids_unique": sorted(str(x) for x in elicited),
    }


def summarize_conversation_file(data: Union[List, Dict]) -> List[Dict[str, Any]]:
    if isinstance(data, dict):
        tasks = [data]
    else:
        tasks = list(data) if isinstance(data, list) else []
    out: List[Dict[str, Any]] = []
    for t in tasks:
        if not isinstance(t, dict):
            continue
        summ = _task_conversation_summary(t)
        out.append(
            {
                "task_id": t.get("task_id"),
                "task_name": t.get("task_name"),
                **summ,
            }
        )
    return out


def append_task_summaries_to_conversation(
    data: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    out = []
    for t in data:
        if not isinstance(t, dict):
            continue
        t2 = dict(t)
        t2["summary"] = _task_conversation_summary(t2)
        out.append(t2)
    return out


# --- Fallible / unclear weight validation (GUI + CLI) ---

WEIGHT_SUM_TOLERANCE = 1e-5

DEFAULT_GUI_CLI_MODE = "sample"
DEFAULT_GUI_CLI_EXP = "dfs_init_ctx_gate"


def validate_three_weights(w1: float, w2: float, w3: float) -> Tuple[bool, Optional[str]]:
    s = float(w1) + float(w2) + float(w3)
    if abs(s - 1.0) > WEIGHT_SUM_TOLERANCE:
        return False, f"unclear weights must sum to 1, got {s} (tolerance {WEIGHT_SUM_TOLERANCE})"
    return True, None


def parse_comma_weights(s: str) -> Optional[Tuple[float, float, float]]:
    if s is None or not str(s).strip():
        return None
    parts = [p.strip() for p in str(s).split(",")]
    if len(parts) != 3:
        return None
    try:
        return float(parts[0]), float(parts[1]), float(parts[2])
    except ValueError:
        return None


def apply_cli_run_defaults(d: Dict[str, Any]) -> None:
    """Match GUI: minimal `run` uses sample + dfs_init_ctx_gate, no tree_path in payload."""
    if "mode" not in d:
        d["mode"] = DEFAULT_GUI_CLI_MODE
    if "exp" not in d:
        d["exp"] = DEFAULT_GUI_CLI_EXP


# --- Build subprocess commands (list, no shell) ---


def _optional(cmd: List[str], flag: str, value: Any, *, allow_falsey: bool = False) -> None:
    if value is None and not allow_falsey:
        return
    if not allow_falsey and value == "":
        return
    cmd.extend([flag, str(value)])


def build_run_command(
    args: Dict[str, Any],
    *,
    run_script: Path,
    python: str = sys.executable,
) -> List[str]:
    """
    Map GUI/API or CLI namespace dict to run_FallibleUser.python argv.
    """
    cmd: List[str] = [python, str(run_script)]

    if args.get("exp") is not None:
        _optional(cmd, "--exp", args["exp"])
    if args.get("tree_path") is not None and str(args["tree_path"]).strip():
        _optional(cmd, "--tree-path", str(args["tree_path"]).strip())
    if args.get("mode") is not None:
        _optional(cmd, "--mode", args["mode"])
    if args.get("sample_n") is not None:
        _optional(cmd, "--sample-n", args["sample_n"])
    if args.get("model") is not None and str(args.get("model", "")).strip():
        _optional(cmd, "--model", str(args["model"]).strip())
    if args.get("temperature") is not None:
        _optional(cmd, "--temperature", args["temperature"])
    if args.get("timeout") is not None:
        _optional(cmd, "--timeout", args["timeout"])
    if args.get("api_key") is not None and str(args.get("api_key", "")).strip():
        _optional(cmd, "--api-key", str(args["api_key"]).strip())
    if args.get("base_url") is not None and str(args.get("base_url", "")).strip():
        _optional(cmd, "--base-url", str(args["base_url"]).strip())
    if args.get("judge_model") is not None and str(args.get("judge_model", "")).strip():
        _optional(cmd, "--judge-model", str(args["judge_model"]).strip())
    if args.get("user_model") is not None and str(args.get("user_model", "")).strip():
        _optional(cmd, "--user-model", str(args["user_model"]).strip())
    if args.get("judge_temperature") is not None:
        _optional(cmd, "--judge-temperature", args["judge_temperature"])
    if args.get("user_temperature") is not None:
        _optional(cmd, "--user-temperature", args["user_temperature"])
    if args.get("max_tokens") is not None:
        _optional(cmd, "--max-tokens", int(args["max_tokens"]))
    if args.get("output_conversation_dir") is not None and str(
        args.get("output_conversation_dir", "")
    ).strip():
        _optional(cmd, "--output-conversation-dir", str(args["output_conversation_dir"]).strip())
    if args.get("output_metrics_dir") is not None and str(args.get("output_metrics_dir", "")).strip():
        _optional(cmd, "--output-metrics-dir", str(args["output_metrics_dir"]).strip())
    if args.get("data_path") is not None and str(args.get("data_path", "")).strip():
        _optional(cmd, "--data-path", str(args["data_path"]).strip())
    if args.get("max_steps") is not None:
        _optional(cmd, "--max-steps", int(args["max_steps"]))
    if args.get("max_turns_per_category_no_gate") is not None:
        _optional(
            cmd,
            "--max-turns-per-category-no-gate",
            int(args["max_turns_per_category_no_gate"]),
        )
    if args.get("cat_check_threshold") is not None:
        _optional(cmd, "--cat-check-threshold", int(args["cat_check_threshold"]))
    if args.get("followup_threshold") is not None:
        _optional(cmd, "--followup-threshold", int(args["followup_threshold"]))
    if args.get("tree_percentage") is not None:
        _optional(cmd, "--tree-percentage", args["tree_percentage"])
    if args.get("seed") is not None:
        _optional(cmd, "--seed", int(args["seed"]))

    verbose = args.get("verbose")
    if verbose is True:
        cmd.append("--verbose")
    if verbose is False:
        cmd.append("--no-verbose")

    if args.get("unclear_error_level") is not None:
        _optional(cmd, "--unclear-error-level", args["unclear_error_level"])
    if args.get("no_unclear_injection") is True or args.get("unclear_injection_enabled") is False:
        cmd.append("--no-unclear-injection")
    if args.get("unclear_p_trigger") is not None:
        _optional(cmd, "--unclear-p-trigger", args["unclear_p_trigger"])
    uw = args.get("unclear_weights")
    if isinstance(uw, (list, tuple)) and len(uw) == 3:
        s = f"{float(uw[0])},{float(uw[1])},{float(uw[2])}"
        cmd.extend(["--unclear-weights", s])
    elif isinstance(uw, str) and uw.strip():
        cmd.extend(["--unclear-weights", uw.strip()])
    if args.get("unclear_prompt_dir") is not None and str(
        args.get("unclear_prompt_dir", "")
    ).strip():
        _optional(cmd, "--unclear-prompt-dir", str(args["unclear_prompt_dir"]).strip())

    return cmd


def build_run_payload_from_request(body: Dict[str, Any]) -> Dict[str, Any]:
    """Map POST /api/run JSON to build_run_command dict."""
    mode = body.get("mode")
    sample_n = body.get("sample_n")
    if mode == "full":
        sample_n = None
    p: Dict[str, Any] = {
        "exp": body.get("exp"),
        "mode": mode,
        "model": body.get("model"),
        "api_key": body.get("api_key"),
        "base_url": body.get("base_url"),
        "judge_model": body.get("judge_model"),
        "user_model": body.get("user_model"),
        "sample_n": sample_n,
        "max_steps": body.get("max_steps"),
        "temperature": body.get("temperature"),
        "judge_temperature": body.get("judge_temperature"),
        "user_temperature": body.get("user_temperature"),
        "max_tokens": body.get("max_tokens"),
        "timeout": body.get("timeout"),
        "seed": body.get("seed"),
        "data_path": body.get("data_path"),
        "tree_path": body.get("tree_path"),
        "verbose": body.get("verbose", True),
        "unclear_error_level": body.get("unclear_error_level", "medium"),
        "unclear_injection_enabled": body.get("unclear_injection_enabled", True),
        "unclear_p_trigger": body.get("unclear_p_trigger"),
        "unclear_weights": body.get("unclear_weights"),
    }
    w = body.get("unclear_weights")
    if w is not None and isinstance(w, dict):
        p["unclear_weights"] = [
            w.get("slot_omission"),
            w.get("specificity_reduction"),
            w.get("referential_ambiguity"),
        ]
    return p


def _ensure_default_gui_dataset() -> None:
    """If tool/datasets has no JSON files, copy a project test.json to default_test.json."""
    existing = list(TOOL_DATASETS_DIR.glob("*.json"))
    if existing:
        return
    for src in (REPO_ROOT / "data" / "test.json", REPO_ROOT / "ReqElicitGym" / "data" / "test.json"):
        if src.is_file():
            shutil.copy2(src, TOOL_DATASETS_DIR / "default_test.json")
            return


def _unique_dataset_path(stem: str) -> Path:
    """stem is filename without .json; avoid overwrite."""
    first = TOOL_DATASETS_DIR / f"{stem}.json"
    if not first.exists():
        return first
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return TOOL_DATASETS_DIR / f"{stem}_{ts}.json"


def save_uploaded_dataset_file(file_storage: Any) -> Dict[str, Any]:
    """
    Save an uploaded .json dataset under tool/datasets/.
    file_storage: Werkzeug FileStorage-like (filename, read() -> bytes).
    """
    if file_storage is None:
        raise ValueError("No file uploaded")
    TOOL_DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    fname = getattr(file_storage, "filename", None) or ""
    if not str(fname).strip():
        raise ValueError("No filename")
    raw_name = str(fname).strip()
    if not raw_name.lower().endswith(".json"):
        raise ValueError("Only .json files are allowed")
    base = Path(raw_name).name
    stem = filename_safe(Path(base).stem, fallback="dataset")
    dest = _unique_dataset_path(stem)
    data_bytes = file_storage.read()
    if not data_bytes:
        raise ValueError("Empty file")
    try:
        text = data_bytes.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ValueError("File must be UTF-8 encoded JSON") from e
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON: {e}") from e
    if not isinstance(parsed, (list, dict)):
        raise ValueError("JSON root must be a list or object")
    dest.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    st = dest.stat()
    return {
        "name": dest.name,
        "path": str(dest.relative_to(REPO_ROOT)).replace("\\", "/"),
        "size": st.st_size,
        "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
    }


def build_showcase_command(
    args: Dict[str, Any],
    *,
    script: Path,
    python: str = sys.executable,
) -> List[str]:
    cmd: List[str] = [python, str(script), "--mode", str(args.get("mode") or "test")]

    if args.get("input") is not None and str(args.get("input", "")).strip():
        _optional(cmd, "--input", str(args["input"]).strip())
    if args.get("output_dir") is not None and str(args.get("output_dir", "")).strip():
        _optional(cmd, "--output-dir", str(args["output_dir"]).strip())
    if args.get("prompt_dir") is not None and str(args.get("prompt_dir", "")).strip():
        _optional(cmd, "--prompt-dir", str(args["prompt_dir"]).strip())
    if args.get("api_key") is not None and str(args.get("api_key", "")).strip():
        _optional(cmd, "--api-key", str(args["api_key"]).strip())
    if args.get("base_url") is not None and str(args.get("base_url", "")).strip():
        _optional(cmd, "--base-url", str(args["base_url"]).strip())
    if args.get("model") is not None and str(args.get("model", "")).strip():
        _optional(cmd, "--model", str(args["model"]).strip())
    if args.get("temperature") is not None:
        _optional(cmd, "--temperature", float(args["temperature"]))
    if args.get("max_tokens") is not None:
        _optional(cmd, "--max-tokens", int(args["max_tokens"]))
    if args.get("timeout") is not None:
        _optional(cmd, "--timeout", float(args["timeout"]))
    ts = args.get("target_slots", "")
    if ts is not None:
        _optional(cmd, "--target-slots", str(ts), allow_falsey=True)
    pr = args.get("primary_rewrite_target", "")
    if pr is not None:
        _optional(
            cmd,
            "--primary-rewrite-target",
            str(pr).strip() if pr else "",
            allow_falsey=True,
        )
    return cmd


def list_datasets() -> List[Dict[str, Any]]:
    TOOL_DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    _ensure_default_gui_dataset()
    return list_files_with_meta(TOOL_DATASETS_DIR, "*.json")


def list_trees() -> List[Dict[str, Any]]:
    d1 = REPO_ROOT / "output" / "save_tree"
    d2 = d1 / "tool"
    out: List[Dict[str, Any]] = []
    for d in (d1, d2):
        if not d.is_dir():
            continue
        for p in d.glob("*.json"):
            name = p.name
            if "Typo_Tree" in name or "LLMTree" in name:
                st = p.stat()
                out.append(
                    {
                        "name": name,
                        "path": str(p.relative_to(REPO_ROOT)).replace("\\", "/"),
                        "size": st.st_size,
                        "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                    }
                )
    out.sort(key=lambda r: r["mtime"], reverse=True)
    return out


def parse_cases_for_api(row: Dict[str, Any]) -> Dict[str, Any]:
    rewrites = row.get("rewrites") or {}
    return {
        "id": row.get("id", ""),
        "task_id": row.get("task_id", ""),
        "turn": row.get("turn", 0),
        "interviewer": row.get("interviewer", ""),
        "original_answer": row.get("original_answer", ""),
        "rewrites": {
            "slot_omission": rewrites.get("slot_omission"),
            "specificity_reduction": rewrites.get("specificity_reduction"),
            "referential_ambiguity": rewrites.get("referential_ambiguity"),
        },
    }
