"""Offline handover exercise. Uses only the checked-in synthetic fixture."""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import re
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CUTS = ("14:00", "15:00", "16:00")
COLUMNS = ("event", "ticket", "area", "state", "happened", "received", "due", "source")
STATUSES = ("check", "overdue", "active", "late", "on_time")
REASONS = {
    "conflict": "同一事件编号有不同内容，请查原始记录",
    "missing": "缺少来源编号，请补录凭据",
    "mismatch": "区域或截止时间不同，请核对工单",
    "tie": "最后一分钟有多条状态，请确认顺序",
}


def clock(s):
    if not isinstance(s, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", s):
        raise ValueError("时间必须是同一天的 HH:MM")
    return s


def validate(row):
    if set(row) != set(COLUMNS) or any(not isinstance(v, str) for v in row.values()):
        raise ValueError("事件字段不完整")
    for key, prefix in (("event", "E"), ("ticket", "W")):
        if not re.fullmatch(prefix + r"[0-9]+", row[key]):
            raise ValueError(f"{key} 编号无效")
    if row["state"] not in ("OPEN", "CLOSED", "REOPEN"):
        raise ValueError("未知状态")
    if row["area"] not in ("前台", "会议室", "库房"):
        raise ValueError("未知区域")
    if row["source"] and not re.fullmatch(r"R\d+[A-Z]?", row["source"]):
        raise ValueError("未知来源格式")
    if clock(row["happened"]) > clock(row["received"]):
        raise ValueError("上报时间不能早于发生时间")
    clock(row["due"])
    return tuple(row[k] for k in COLUMNS)


def fixture():
    with (HERE / "events.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def snapshot(rows, cut):
    clock(cut)
    records = [validate(r) for r in rows]
    query = (HERE / "as_of.sql").read_text(encoding="utf8")
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE events(event, ticket, area, state,
                     happened, received, due, source)""")
        db.executemany("INSERT INTO events VALUES(?,?,?,?,?,?,?,?)", records)
        tickets = [dict(r) for r in db.execute(query, {"cut": cut})]
        receipts = db.execute(
            """SELECT * FROM events WHERE received <= ?
               ORDER BY received, happened, event, state, source""", (cut,)
        )
        by_id = {t["ticket"]: t for t in tickets}
        for t in tickets:
            t["rows"] = []
        for r in receipts:
            by_id[r["ticket"]]["rows"].append(dict(r))
    for item in tickets:
        issue = item["issue"]
        reason = REASONS[issue] if issue else ""
        if item["bucket"] == "overdue":
            reason = "复核重开原因和进度" if item["state"] == "REOPEN" else "核对是否已有完成记录"
        item["suggestion"] = reason
    counts = Counter(t["bucket"] for t in tickets)
    return {
        "cut": cut,
        "tickets": tickets,
        "counts": {k: counts[k] for k in STATUSES},
        "received": sum(t["receipts"] for t in tickets),
        "repeats": sum(t["repeats"] for t in tickets),
    }


def proposals(view):
    """Describe follow-ups. A note never changes an underlying ticket."""
    out = {}
    for t in view["tickets"]:
        if t["suggestion"]:
            refs = ", ".join(r["event"] + " / " + (r["source"] or "未填") for r in t["rows"])
            out[t["ticket"]] = {
                "op": "create",
                "kind": "task",
                "project": "handover",
                "title": t["ticket"] + " · " + t["suggestion"],
                "body": f"模拟交接 {view['cut']}  ·  {t['area']}\n{refs}",
            }
    return out


def scratch_store(path):
    """Load an isolated module instance without changing the user's store."""
    spec = importlib.util.spec_from_file_location("demo_store", ROOT / "store.py")
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)
    db.DB = path / "scratch.sqlite3"
    db.DEMO = True
    db.configure([{"id": "handover", "name": "模拟交接", "folder": str(path)}])
    db.init()
    return db


def offer(db, choices):
    if not choices:
        raise ValueError("没有可确认的待办")
    tid = db.remember(None, "整理本次模拟交接", {"actions": list(choices.values())})
    with db.connection() as con:
        return con.execute("SELECT id FROM turns WHERE thread = ?", (tid,)).fetchone()[0]


def simulate(view, selected):
    tasks = proposals(view)
    outside = set(selected).difference(tasks)
    if outside:
        raise ValueError("非本时点待确认工单：" + ", ".join(sorted(outside)))
    if not selected:
        return []
    with tempfile.TemporaryDirectory() as tmp:
        db = scratch_store(Path(tmp))
        token = offer(db, tasks)
        db.resolve(token, True, [i for i, key in enumerate(tasks) if key in selected])
        return sorted(row["title"] for row in db.items("handover"))


def render(rows):
    payload = json.dumps([snapshot(rows, cut) for cut in CUTS], ensure_ascii=False,
                         separators=(",", ":")).replace("<", r"\u003c")
    template = (HERE / "view.html").read_text(encoding="utf8")
    if template.count("__SNAPSHOTS__") != 1:
        raise ValueError("缺少数据位置")
    return template.replace("__SNAPSHOTS__", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--at", choices=CUTS, default="15:00")
    parser.add_argument("--confirm", nargs="+", default=[], metavar="W102")
    parser.add_argument("--html", type=Path, help="create a new offline HTML page")
    opts = parser.parse_args()
    rows = fixture()
    view = snapshot(rows, opts.at)
    print(view["cut"], view["counts"])
    for item in proposals(view).values():
        print(item["title"])
    if opts.confirm:
        try:
            accepted = simulate(view, opts.confirm)
        except ValueError as exc:
            parser.error(str(exc))
        print("临时库写入并回读", len(accepted), "条，临时库已清理")
        for title in accepted:
            print(title)
    if opts.html:
        if opts.html.suffix.lower() != ".html":
            parser.error("请提供一个新的 .html 文件名")
        text = render(rows)
        with opts.html.open("x", encoding="utf8", newline="\n") as file:
            file.write(text)
        print(opts.html)


if __name__ == "__main__":
    main()
