"""Read a limited set of local sources. No shell or network Git operations."""

import csv
import io
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import demo
import store
from store import BASE, PROJECTS

_cache = []
_expires = 0
_lock = threading.Lock()


def folder(pid):
    return (BASE / Path(PROJECTS[pid]["folder"]).expanduser()).resolve()


def read_file(pid, name):
    if store.DEMO:
        return demo.DOCS.get(pid, "") if name == "README.md" else ""
    root = folder(pid)
    path = (root / name).resolve()
    if (
        not path.is_relative_to(root)
        or not path.is_file()
        or path.stat().st_size > 2_000_000
    ):
        return ""
    return path.read_text(encoding="utf-8-sig", errors="replace")


def git(root, *args):
    cmd = [
        "git",
        "--no-optional-locks",
        "-C",
        str(root),
        "-c",
        "core.fsmonitor=false",
        "-c",
        "core.hooksPath=",
        "--no-pager",
        *args,
    ]
    return subprocess.run(
        cmd,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=10,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ).stdout


def inspect_project(pid):
    p = PROJECTS[pid]
    root = folder(pid)
    out = dict(
        id=pid,
        name=p["name"],
        description=p["description"],
        url=p.get("url", ""),
        commits=[],
        branch="",
        available=False,
        changed=None,
    )
    if not (root / ".git").exists():
        return out
    try:
        lines = git(
            root, "log", "--no-show-signature", "-60", "--format=%ct%x09%h%x09%s"
        )
        for line in lines.splitlines():
            sec, sha, subject = line.split("\t", 2)
            out["commits"].append(
                dict(
                    ts=int(sec),
                    date=datetime.fromtimestamp(int(sec)).date().isoformat(),
                    hash=sha,
                    subject=subject[:220],
                )
            )
        out["branch"] = git(root, "branch", "--show-current").strip() or "HEAD"
        out["available"] = True
        status = git(
            root,
            "status",
            "--porcelain=v1",
            "--untracked-files=no",
            "--ignore-submodules=all",
        )
        out["changed"] = len(status.splitlines())
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return out


def snapshot(force=False):
    global _cache, _expires
    if store.DEMO:
        return demo.snapshot()
    with _lock:
        if force or time.monotonic() >= _expires:
            with ThreadPoolExecutor(4) as pool:
                data = list(pool.map(inspect_project, PROJECTS))
            _cache = sorted(
                data,
                key=lambda p: p["commits"][0]["ts"] if p["commits"] else 0,
                reverse=True,
            )
            _expires = time.monotonic() + 90
        return _cache


def keywords(text):
    s = set(re.findall(r"[a-z0-9_.+-]+", text.lower()))
    for w in re.findall(r"[\u4e00-\u9fff]+", text):
        s.update(w[i : i + 2] for i in range(len(w) - 1))
    return s - {
        "项目",
        "最近",
        "帮我",
        "查询",
        "一下",
        "怎么",
        "什么",
        "可以",
        "如何",
        "情况",
        "哪个",
        "今天",
        "这个",
    }


def passages(q, pids):
    terms = keywords(q)
    found = []
    for pid in pids:
        names = PROJECTS[pid].get("documents", ["README.md"])
        for name in names:
            for i, line in enumerate(read_file(pid, name).splitlines(), 1):
                if len(line) < 8 or line.startswith(("!", chr(96) * 3)):
                    continue
                hits = terms & keywords(line)
                if hits:
                    found.append(
                        (
                            len(hits),
                            f"{PROJECTS[pid]['name']} · {name} L{i}",
                            line.strip()[:420],
                        )
                    )
    return sorted(found, key=lambda x: -x[0])[:5]


def measurements(question, pids):
    """Optional CSV reader. Return directly comparable runs only."""
    pid = next((k for k in pids if PROJECTS[k].get("benchmarks")), None)
    if not pid:
        return [], ""
    image = bool(re.search("图|image|绘画", question, re.I))
    path = "results/image.csv" if image else "results/text.csv"
    try:
        data = list(csv.DictReader(io.StringIO(read_file(pid, path))))
        if not data:
            return [], ""
        if image:
            sizes = {r["size"] for r in data}
            size = next(
                (s for s in sorted(sizes) if s in question), max(sizes, key=int)
            )
            rows = sorted(
                (r for r in data if r["size"] == size),
                key=lambda r: float(r["median_s"]),
            )
            lines = [
                f"{size}² · {r['scheduler']} {r['steps']} 步 · {r['precision']} · CFG {r['cfg']} · {r['median_s']} 秒，峰值 {r['peak_allocated_mib']} MiB"
                for r in rows[:6]
            ]
        else:
            lengths = sorted({r["input"] for r in data}, key=int, reverse=True)
            length = next((s for s in lengths if s in question), lengths[-1])
            models = sorted({r["model"] for r in data}, key=len, reverse=True)
            model = next((m for m in models if m.lower() in question.lower()), None)
            rows = sorted(
                (
                    r
                    for r in data
                    if r["input"] == length and (not model or model == r["model"])
                ),
                key=lambda r: -float(r["decode_tps"]),
            )
            lines = [
                f"{r['model']} · 输入 {length} token · 窗口 {r['window']} · KV {r['kv']} · {r['threads']} 线程 · {r['cpu_moe']} 层专家在 CPU · {r['decode_tps']} token/s · 首字 {r['ttft_ms']} ms"
                for r in rows[:6]
            ]
        return lines, PROJECTS[pid].get("url", "")
    except (ValueError, TypeError, KeyError, csv.Error):
        return [], ""
