# -*- coding: utf-8 -*-
"""In-memory job manager with log + metadata on disk."""

from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import os
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from tool.utils import REPO_ROOT, newest_file

JOBS_DIR = REPO_ROOT / "output" / "tool" / "jobs"

# 写入磁盘与 job 元数据、API 返回时使用的占位符（真实密钥仅用于子进程 argv）
_REDACTED = "<redacted>"


def _redact_command_for_storage(cmd: List[str]) -> List[str]:
    """复制 argv 列表，将 --api-key 后的值替换为占位符，避免落盘或经 API 泄露。"""
    if not cmd:
        return []
    out: List[str] = []
    i = 0
    n = len(cmd)
    while i < n:
        a = cmd[i]
        if a == "--api-key":
            out.append(a)
            if i + 1 < n:
                out.append(_REDACTED)
                i += 2
            else:
                out.append(_REDACTED)
                i += 1
        else:
            out.append(a)
            i += 1
    return out


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


class JobManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}
        # Track subprocess handles so the user can terminate a run from the GUI
        self._procs: Dict[str, "subprocess.Popen"] = {}

    def terminate_job(self, job_id: str) -> tuple[bool, str]:
        with self._lock:
            proc = self._procs.get(job_id)
            job = self._jobs.get(job_id)
        if not job:
            return False, "Unknown job"
        if job.get("status") != "running":
            return False, "Job is not running"
        if not proc or proc.poll() is not None:
            return False, "Process already finished"
        with self._lock:
            job["cancelled_by_user"] = True
        try:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        except OSError as e:
            return False, str(e)
        return True, "terminated"

    def create_job(
        self,
        job_type: str,
        command: List[str],
        env: Optional[Dict[str, str]] = None,
        on_finish: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    ) -> str:
        JOBS_DIR.mkdir(parents=True, exist_ok=True)
        job_id = uuid.uuid4().hex[:16]
        log_path = JOBS_DIR / f"{job_id}.log"
        meta_path = JOBS_DIR / f"{job_id}.json"
        # 子进程使用完整 command；元数据/日志/内存 job 中不含真实 api key
        command_for_subprocess: List[str] = list(command)
        redacted_cmd = _redact_command_for_storage(command_for_subprocess)

        job: Dict[str, Any] = {
            "job_id": job_id,
            "type": job_type,
            "status": "pending",
            "command": redacted_cmd,
            "started_at": _utc_now_iso(),
            "ended_at": None,
            "returncode": None,
            "log_path": str(log_path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "metrics_path": None,
            "conversation_path": None,
            "cases_path": None,
            "error": None,
        }

        with self._lock:
            self._jobs[job_id] = job

        self._write_meta(job_id, job)

        def run() -> None:
            started = _parse_iso(job["started_at"]) or datetime.now(timezone.utc)
            err_text: Optional[str] = None
            code: Optional[int] = None
            merged_env = {**os.environ, **(env or {})}
            # Unbuffered child stdout so the GUI log updates during long runs (Windows + piped)
            merged_env["PYTHONUNBUFFERED"] = "1"
            # Windows: piped stdout defaults to ANSI/GBK; logs are read as UTF-8 — force UTF-8 from the child
            merged_env["PYTHONIOENCODING"] = "utf-8"
            merged_env["PYTHONUTF8"] = "1"
            try:
                with open(log_path, "wb") as logf:
                    proc = subprocess.Popen(
                        command_for_subprocess,
                        cwd=str(REPO_ROOT),
                        env=merged_env,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        shell=False,
                        bufsize=0,
                    )
                    with self._lock:
                        self._procs[job_id] = proc
                    job["status"] = "running"
                    self._write_meta(job_id, job)
                    head = (
                        f"[tool] job {job_id} started\n"
                        f"{json.dumps(redacted_cmd, ensure_ascii=False)}\n"
                    )
                    logf.write(head.encode("utf-8", errors="replace"))
                    logf.flush()
                    assert proc.stdout is not None
                    for chunk in iter(lambda: proc.stdout.read(4096), b""):
                        if not chunk:
                            break
                        logf.write(chunk)
                        logf.flush()
                    code = proc.wait()
            except Exception as e:  # noqa: BLE001
                err_text = str(e)
                code = -1
                try:
                    with open(log_path, "a", encoding="utf-8", errors="replace") as logf:
                        logf.write(f"\n[tool] exception: {err_text}\n")
                except OSError:
                    pass
            finally:
                with self._lock:
                    self._procs.pop(job_id, None)

            job["ended_at"] = _utc_now_iso()
            job["returncode"] = code
            if job.get("cancelled_by_user"):
                job["status"] = "cancelled"
                job["error"] = "Cancelled by user"
            elif code != 0:
                job["status"] = "failed"
                job["error"] = err_text or f"Process exited with code {code}"
            else:
                job["status"] = "completed"
                job["error"] = err_text
                if not err_text:
                    job["error"] = None

            if job_type == "run" and job.get("status") == "completed":
                m = newest_file(REPO_ROOT / "output" / "metrics", "*.json")
                c = newest_file(REPO_ROOT / "output" / "conversation", "*.json")
                if m and m.stat().st_mtime >= started.timestamp():
                    job["metrics_path"] = str(m.relative_to(REPO_ROOT)).replace("\\", "/")
                if c and c.stat().st_mtime >= started.timestamp():
                    job["conversation_path"] = str(c.relative_to(REPO_ROOT)).replace("\\", "/")
            elif job_type == "showcase" and job.get("status") == "completed":
                cases_dir = REPO_ROOT / "output" / "cases"
                latest = newest_file(cases_dir, "*.jsonl")
                if latest and latest.stat().st_mtime >= started.timestamp():
                    job["cases_path"] = str(latest.relative_to(REPO_ROOT)).replace("\\", "/")

            with self._lock:
                self._jobs[job_id] = job
            self._write_meta(job_id, job)
            if on_finish:
                on_finish(job_id, job)

        t = threading.Thread(target=run, daemon=True)
        t.start()
        return job_id

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            j = self._jobs.get(job_id)
            return dict(j) if j else None

    def log_text(self, job_id: str) -> str:
        p = JOBS_DIR / f"{job_id}.log"
        if not p.is_file():
            return ""
        try:
            return p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def _write_meta(self, job_id: str, job: Dict[str, Any]) -> None:
        meta_path = JOBS_DIR / f"{job_id}.json"
        try:
            meta_path.write_text(
                json.dumps(job, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass


manager = JobManager()
