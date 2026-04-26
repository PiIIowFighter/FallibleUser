#!/usr/bin/env python3
"""提交/推送前粗检：常见 API 密钥、本机路径、长 token。通过则退出 0，否则退出 1。"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

# 可接受的占位（避免误报文档里的 sk-...）
_RE_SK_PLACEHOLDER = re.compile(r"sk-\.\.\.|\bsk-test\b", re.I)

# 疑似真实 OpenAI 风格 key（长度足够）
_RE_SK_LONG = re.compile(r"sk-[a-zA-Z0-9]{24,}")
_RE_GH = re.compile(r"(ghp_|github_pat_)[a-zA-Z0-9]{20,}")
_RE_SLACK = re.compile(r"xoxb-[0-9]{8,}-[0-9]{8,}-[0-9a-zA-Z]{20,}")
_RE_ASSIGN_LONG = re.compile(
    r'(?:TRUESIM_API_KEY|OPENAI_API_KEY|API_KEY)\s*[:=]\s*["\'][^"\'\s]{12,}["\']'
)
# 本机 Windows 用户目录（强信号）
_RE_WIN_USER = re.compile(r'C:\\\\Users\\\\[^"\'\s`]+|\\\\Users\\\\[A-Za-z0-9._-]+')
_RE_PHONE = re.compile(r"(?<![0-9])1[3-9]\d{9}(?![0-9])")


def _read_text(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")


def _check_file(path: Path) -> list[str]:
    if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".zip"}:
        return []
    try:
        t = _read_text(path)
    except OSError:
        return [f"无法读取: {path}"]
    issues: list[str] = []
    s = t
    s = _RE_SK_PLACEHOLDER.sub("", s)
    if _RE_SK_LONG.search(s):
        issues.append(f"疑似长 sk- 密钥: {path}")
    if _RE_GH.search(t):
        issues.append(f"疑似 GitHub token: {path}")
    if _RE_SLACK.search(t):
        issues.append(f"疑似 Slack token: {path}")
    for m in _RE_ASSIGN_LONG.finditer(t):
        val = m.group(0)
        if "..." in val or "sk-..." in val:
            continue
        if "key" in val.lower() and len(val) < 30:
            continue
        issues.append(f"环境变量/赋值可能含密钥: {path} | {m.group(0)[:80]}...")
    if _RE_WIN_USER.search(t):
        issues.append(f"可能含本机用户路径: {path}")
    if _RE_PHONE.search(t):
        issues.append(f"可能含 11 位手机号: {path}")
    return issues


def _paths_to_scan(argv: list[str]) -> list[Path]:
    if argv:
        return [Path(a) for a in argv if Path(a).is_file()]
    root = Path(__file__).resolve().parent.parent
    r = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
        capture_output=True,
        text=True,
        cwd=root,
    )
    if r.returncode != 0:
        print("git diff --cached 失败；可显式: python tool/check_push_safety.py 文件1 文件2")
        return []
    paths = [root / line.strip() for line in r.stdout.splitlines() if line.strip()]
    if not paths:
        print("暂存区为空。请先 git add，再运行本脚本；或直接传入路径。")
    return [p for p in paths if p.is_file()]


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    files = _paths_to_scan(sys.argv[1:])
    if not files:
        print("无待检查文件。请先 git add，或: python tool/check_push_safety.py run_FallibleUser.python")
        return 0
    all_issues: list[str] = []
    for f in files:
        if not f.is_file():
            continue
        all_issues.extend(_check_file(f))
    if all_issues:
        print("检查未通过：")
        for i in all_issues:
            print("  -", i)
        return 1
    print("检查通过（未发现常见密钥/本机路径模式）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
