# -*- coding: utf-8 -*-
"""Flask backend for FallibleUser local tool GUI."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from flask import Flask, jsonify, request, send_from_directory  # noqa: E402
from flask_cors import CORS  # noqa: E402

from tool.jobs import manager as job_manager  # noqa: E402
from tool.utils import (  # noqa: E402
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    REPO_ROOT,
    append_task_summaries_to_conversation,
    build_run_command,
    build_run_payload_from_request,
    build_showcase_command,
    format_unclear_presets_for_api,
    list_datasets,
    list_files_with_meta,
    list_trees,
    load_json,
    load_pretty_jsonl_objects,
    newest_file,
    normalize_base_url,
    parse_cases_for_api,
    safe_resolve_path,
    save_uploaded_dataset_file,
    summarize_metrics,
)

STATIC = Path(__file__).resolve().parent / "static"
app = Flask(__name__, static_folder=str(STATIC), static_url_path="/static")
CORS(app)

RUN_SCRIPT = REPO_ROOT / "run_FallibleUser.python"
SHOWCASE_SCRIPT = REPO_ROOT / "showcase" / "run_showcase_unclear_rewrites.py"


def _resolve_api_key_request(body: dict | None) -> str:
    b = body or {}
    s = (b.get("api_key") or "").strip()
    if s:
        return s
    return (os.environ.get("TRUESIM_API_KEY", "") or "").strip() or (
        os.environ.get("OPENAI_API_KEY", "") or ""
    ).strip()


def _resolve_base_url_request(body: dict | None) -> str:
    b = body or {}
    if b.get("base_url") is not None and str(b.get("base_url", "")).strip():
        return str(b.get("base_url", "")).strip()
    e = (os.environ.get("TRUESIM_BASE_URL", "") or "").strip()
    if e:
        return e
    return DEFAULT_BASE_URL


def _resolve_model_request(body: dict | None) -> str:
    b = body or {}
    if b.get("model") is not None and str(b.get("model", "")).strip():
        return str(b.get("model", "")).strip()
    e = (os.environ.get("TRUESIM_MODEL", "") or "").strip()
    if e:
        return e
    return DEFAULT_MODEL


def _env_for_subprocess(body: dict | None) -> dict[str, str]:
    env = {**os.environ}
    k = _resolve_api_key_request(body)
    if k:
        env["TRUESIM_API_KEY"] = k
        env["OPENAI_API_KEY"] = k
    bu = _resolve_base_url_request(body)
    if bu:
        env["TRUESIM_BASE_URL"] = bu
    m = _resolve_model_request(body)
    if m:
        env["TRUESIM_MODEL"] = m
    return env


@app.route("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.route("/favicon.ico")
def favicon():
    return ("", 204)


@app.post("/api/test-api")
def test_api():
    from openai import OpenAI

    data = request.get_json(silent=True) or {}
    try:
        api_key = (
            (data.get("api_key") or "").strip()
            or (os.environ.get("TRUESIM_API_KEY", "") or "").strip()
            or (os.environ.get("OPENAI_API_KEY", "") or "").strip()
        )
        if not api_key:
            return jsonify({"ok": False, "error": "No API key provided", "message": "Missing API key"}), 200
        raw_url = (data.get("base_url") or "").strip() or (os.environ.get("TRUESIM_BASE_URL", "") or "").strip()
        model = (data.get("model") or "").strip() or (os.environ.get("TRUESIM_MODEL", "") or "").strip() or DEFAULT_MODEL
        bu = normalize_base_url(raw_url) if raw_url else normalize_base_url(DEFAULT_BASE_URL)
        client = OpenAI(api_key=api_key, base_url=bu)
        r = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Say OK"}],
            max_tokens=8,
            temperature=0.0,
        )
        text = (r.choices[0].message.content or "").strip() or "(empty)"
        return jsonify({"ok": True, "message": "Connection successful", "response": text[:500]}), 200
    except Exception as e:  # noqa: BLE001
        return jsonify({"ok": False, "error": str(e), "message": "Connection failed"}), 200


@app.get("/api/defaults")
def api_defaults():
    presets, ets = format_unclear_presets_for_api()
    return (
        jsonify(
            {
                "mode": "test",
                "exp": "dfs_init_ctx_gate",
                "model": DEFAULT_MODEL,
                "base_url": DEFAULT_BASE_URL,
                "unclear_error_level": "medium",
                "unclear_presets": presets,
                "error_types": ets,
                "seed": 42,
            }
        ),
        200,
    )


@app.get("/api/datasets")
def api_datasets():
    return jsonify({"datasets": list_datasets()}), 200


@app.post("/api/datasets/upload")
def api_datasets_upload():
    f = request.files.get("file")
    try:
        ds = save_uploaded_dataset_file(f)
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except OSError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    return jsonify({"ok": True, "dataset": ds}), 200


@app.get("/api/trees")
def api_trees():
    return jsonify({"trees": list_trees()}), 200


@app.post("/api/run")
def api_run():
    data = request.get_json(silent=True) or {}
    if not _resolve_api_key_request(data):
        return (
            jsonify(
                {
                    "ok": False,
                    "error": "API key is required. Set it in the form, or set TRUESIM_API_KEY / OPENAI_API_KEY in the environment.",
                }
            ),
            400,
        )
    payload = build_run_payload_from_request(data)
    payload["api_key"] = _resolve_api_key_request(data)
    if not (payload.get("base_url") or "").strip():
        payload["base_url"] = _resolve_base_url_request(data)
    if not (payload.get("model") or "").strip():
        payload["model"] = _resolve_model_request(data)
    if not (payload.get("judge_model") or "").strip():
        payload["judge_model"] = payload.get("model")
    if not (payload.get("user_model") or "").strip():
        payload["user_model"] = payload.get("model")

    cmd = build_run_command(payload, run_script=RUN_SCRIPT)
    env = _env_for_subprocess(data)
    job_id = job_manager.create_job("run", cmd, env=env)
    return jsonify({"job_id": job_id, "status": "running"}), 200


@app.get("/api/run/<job_id>")
def api_run_status(job_id: str):
    j = job_manager.get(job_id)
    if not j:
        return jsonify({"error": "Unknown job_id"}), 404
    return jsonify(
        {
            "job_id": j["job_id"],
            "status": j["status"],
            "returncode": j["returncode"],
            "started_at": j["started_at"],
            "ended_at": j["ended_at"],
            "command": j["command"],
            "metrics_path": j.get("metrics_path"),
            "conversation_path": j.get("conversation_path"),
            "cases_path": j.get("cases_path"),
            "error": j.get("error"),
            "type": j.get("type"),
        }
    ), 200


@app.get("/api/run/<job_id>/logs")
def api_run_logs(job_id: str):
    if not job_manager.get(job_id):
        return jsonify({"error": "Unknown job_id"}), 404
    return jsonify({"job_id": job_id, "logs": job_manager.log_text(job_id)}), 200


@app.post("/api/run/<job_id>/stop")
def api_run_stop(job_id: str):
    ok, msg = job_manager.terminate_job(job_id)
    if not ok:
        return jsonify({"ok": False, "error": msg}), 400
    return jsonify({"ok": True, "message": msg}), 200


@app.get("/api/results")
def api_results():
    m = list_files_with_meta(REPO_ROOT / "output" / "metrics", "*.json")
    c = list_files_with_meta(REPO_ROOT / "output" / "conversation", "*.json")
    k = list_files_with_meta(REPO_ROOT / "output" / "cases", "*.jsonl")
    return jsonify({"metrics": m, "conversations": c, "cases": k}), 200


def _read_metrics_path(path_param: str | None):
    if path_param and str(path_param).strip():
        p = safe_resolve_path(str(path_param).strip())
    else:
        p = newest_file(REPO_ROOT / "output" / "metrics", "*.json")
        if p is None:
            raise FileNotFoundError("No metrics files in output/metrics")
    return p


@app.get("/api/metrics")
def api_metrics():
    path_q = request.args.get("path")
    try:
        p = _read_metrics_path(path_q)
        raw = load_json(p)
        rel = str(p.relative_to(REPO_ROOT)).replace("\\", "/")
    except (ValueError, OSError) as e:
        return jsonify({"error": str(e)}), 400
    sm = summarize_metrics(raw)
    return jsonify({"path": rel, "raw": raw, "summary": sm}), 200


def _read_conversation_path(path_param: str | None):
    if path_param and str(path_param).strip():
        p = safe_resolve_path(str(path_param).strip())
    else:
        p = newest_file(REPO_ROOT / "output" / "conversation", "*.json")
        if p is None:
            raise FileNotFoundError("No conversation files in output/conversation")
    return p


@app.get("/api/conversation")
def api_conversation():
    path_q = request.args.get("path")
    try:
        p = _read_conversation_path(path_q)
        raw = load_json(p)
        rel = str(p.relative_to(REPO_ROOT)).replace("\\", "/")
    except (ValueError, OSError) as e:
        return jsonify({"error": str(e)}), 400
    if isinstance(raw, list):
        tasks = append_task_summaries_to_conversation(raw)
    else:
        tasks = append_task_summaries_to_conversation([raw])
    return jsonify({"path": rel, "tasks": tasks}), 200


@app.post("/api/showcase/run")
def api_showcase_run():
    data = request.get_json(silent=True) or {}
    if not _resolve_api_key_request(data):
        return (
            jsonify(
                {
                    "ok": False,
                    "error": "API key is required. Set it in the form, or set TRUESIM_API_KEY / OPENAI_API_KEY in the environment.",
                }
            ),
            400,
        )
    b = {
        "mode": data.get("mode") or "top3",
        "api_key": _resolve_api_key_request(data),
        "base_url": _resolve_base_url_request(data),
        "model": _resolve_model_request(data),
        "temperature": data.get("temperature"),
        "max_tokens": data.get("max_tokens"),
        "timeout": data.get("timeout"),
        "target_slots": data.get("target_slots", "") or "",
        "primary_rewrite_target": (data.get("primary_rewrite_target") or "") or "",
    }
    for opt in ("input", "output_dir", "prompt_dir"):
        if data.get(opt) is not None and str(data.get(opt, "")).strip():
            b[opt] = str(data[opt]).strip()
    env = _env_for_subprocess(data)
    cmd = build_showcase_command(b, script=SHOWCASE_SCRIPT)
    job_id = job_manager.create_job("showcase", cmd, env=env)
    return jsonify({"job_id": job_id, "status": "running"}), 200


def _read_cases_path(path_param: str | None) -> Path:
    if path_param and str(path_param).strip():
        return safe_resolve_path(str(path_param).strip())
    p = newest_file(REPO_ROOT / "output" / "cases", "*.jsonl")
    if p is None:
        raise FileNotFoundError("No case files in output/cases")
    return p


@app.get("/api/cases")
def api_cases():
    path_q = request.args.get("path")
    try:
        p = _read_cases_path(path_q)
        text = p.read_text(encoding="utf-8", errors="replace")
        raw_objs = load_pretty_jsonl_objects(text)
        cases = [parse_cases_for_api(x) for x in raw_objs]
        rel = str(p.relative_to(REPO_ROOT)).replace("\\", "/")
    except (ValueError, OSError) as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"path": rel, "cases": cases, "raw_count": len(raw_objs)}), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
