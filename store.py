"""Local records, auditable proposals and atomic user approvals."""

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB = BASE / "data/atuan.sqlite3"
PROJECTS = {}
DEMO = False


def configure(rows):
    """Accept only user-selected roots, safe project IDs and Markdown documents."""
    catalog = {}
    if not isinstance(rows, list):
        raise ValueError("项目配置必须是列表。")
    for row in rows:
        pid = row["id"]
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", pid) or pid in catalog:
            raise ValueError("项目 ID 必须唯一，并以小写字母开头。")
        name = value(row["name"], 64, True)
        docs = row.get("documents", ["README.md", "CHANGELOG.md"])
        if (
            not isinstance(docs, list)
            or len(docs) > 20
            or any(
                not isinstance(doc, str)
                or Path(doc).is_absolute()
                or ".." in Path(doc).parts
                or not doc.lower().endswith(".md")
                for doc in docs
            )
        ):
            raise ValueError("请指定项目内的 Markdown 文档。")
        aliases = row.get("aliases", [])
        if not isinstance(aliases, list):
            raise ValueError("别名必须是列表。")
        catalog[pid] = dict(
            id=pid,
            name=name,
            aliases=[name.lower()] + [value(a, 60, True).lower() for a in aliases],
            description=value(row.get("description", ""), 180),
            folder=value(row["folder"], 2048, True),
            url=value(row.get("url", ""), 512),
            documents=docs,
            benchmarks=row.get("benchmarks") is True,
            releases=row.get("releases") is True,
        )
    PROJECTS.clear()
    PROJECTS.update(catalog)


KINDS = {"task": "待办", "note": "笔记", "review": "复盘"}


def now():
    return datetime.now().isoformat(timespec="microseconds")


def value(text, limit, required=False):
    if (
        not isinstance(text, str)
        or len(text) > limit
        or (required and not text.strip())
    ):
        raise ValueError(f"请检查输入，长度上限为 {limit} 个字符。")
    return text.strip()


def project_id(pid):
    if pid and pid not in PROJECTS:
        raise ValueError("没有这个项目。")
    return pid or ""


@contextmanager
def connection(write=False):
    con = sqlite3.connect(DB, timeout=6)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        if write:
            con.execute("BEGIN IMMEDIATE")
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with connection() as con:
        con.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS items(
          id INTEGER PRIMARY KEY AUTOINCREMENT,kind TEXT NOT NULL,project TEXT NOT NULL,
          title TEXT NOT NULL,body TEXT NOT NULL,due TEXT NOT NULL,done TEXT NOT NULL,
          created TEXT NOT NULL,updated TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS threads(
          id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,updated TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS turns(
          id INTEGER PRIMARY KEY AUTOINCREMENT,thread INTEGER REFERENCES threads(id) ON DELETE CASCADE,
          question TEXT NOT NULL,response TEXT NOT NULL,created TEXT NOT NULL,status TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS turn_thread ON turns(thread,id);
        """)


def items(pid=""):
    with connection() as con:
        return [
            dict(r)
            for r in con.execute(
                "SELECT * FROM items WHERE (?='' OR project=?) ORDER BY updated DESC,id DESC",
                (pid, pid),
            )
        ]


def apply(con, action):
    op = action.get("op")
    old = None
    if op != "create":
        old = con.execute(
            "SELECT * FROM items WHERE id=?", (int(action["id"]),)
        ).fetchone()
        if not old or old["updated"] != action.get("updated"):
            raise ValueError("记录已变更，请刷新后重新操作。")
        if op == "delete":
            con.execute("DELETE FROM items WHERE id=?", (old["id"],))
            return old["id"]
        if op == "toggle" and old["kind"] == "task":
            con.execute(
                "UPDATE items SET done=?,updated=? WHERE id=?",
                ("" if old["done"] else now(), now(), old["id"]),
            )
            return old["id"]
        if op != "edit":
            raise ValueError("暂不支持该操作。")
    kind = old["kind"] if old else action["kind"]
    if kind not in KINDS:
        raise ValueError("未知记录类型。")
    pid = project_id(action.get("project"))
    title = value(action.get("title"), 180, True)
    body = value(action.get("body", ""), 30000, kind != "task")
    due = value(action.get("due", ""), 10) if kind == "task" else ""
    if due:
        due = date.fromisoformat(due).isoformat()
    if old:
        con.execute(
            "UPDATE items SET project=?,title=?,body=?,due=?,updated=? WHERE id=?",
            (pid, title, body, due, now(), old["id"]),
        )
        return old["id"]
    stamp = now()
    return con.execute(
        "INSERT INTO items(kind,project,title,body,due,done,created,updated) VALUES(?,?,?,?,?,'',?,?)",
        (kind, pid, title, body, due, stamp, stamp),
    ).lastrowid


def threads():
    with connection() as con:
        return [
            dict(r) for r in con.execute("SELECT * FROM threads ORDER BY updated DESC")
        ]


def history(tid):
    if not tid:
        return []
    with connection() as con:
        if not con.execute("SELECT id FROM threads WHERE id=?", (tid,)).fetchone():
            raise ValueError("对话已删除。")
        return [
            {**dict(r), "response": json.loads(r["response"])}
            for r in con.execute(
                "SELECT * FROM turns WHERE thread=? ORDER BY id", (tid,)
            )
        ]


def remember(tid, question, response):
    with connection(True) as con:
        stamp = now()
        if not tid:
            tid = con.execute(
                "INSERT INTO threads(title,updated) VALUES(?,?)", (question[:36], stamp)
            ).lastrowid
        elif not con.execute(
            "UPDATE threads SET updated=? WHERE id=?", (stamp, tid)
        ).rowcount:
            raise ValueError("对话已删除。")
        status = "pending" if response.get("actions") else "read"
        con.execute(
            "INSERT INTO turns(thread,question,response,created,status) VALUES(?,?,?,?,?)",
            (tid, question, json.dumps(response, ensure_ascii=False), stamp, status),
        )
    return tid


def resolve(turn_id, accept, selected=None):
    with connection(True) as con:
        turn = con.execute("SELECT * FROM turns WHERE id=?", (turn_id,)).fetchone()
        if not turn or turn["status"] != "pending":
            raise ValueError("这项提议已经处理过了。")
        actions = json.loads(turn["response"])["actions"]
        if accept:
            if selected is None:
                selected = list(range(len(actions)))
            if (
                not isinstance(selected, list)
                or not selected
                or not all(type(i) is int and 0 <= i < len(actions) for i in selected)
            ):
                raise ValueError("请至少选择一条有效记录。")
            for i in sorted(set(selected)):
                a = actions[i]
                if a.get("op") not in ("create", "toggle"):
                    raise ValueError("不允许通过对话执行此操作。")
                apply(con, a)
            response = json.loads(turn["response"])
            response["selected"] = selected
            con.execute(
                "UPDATE turns SET response=? WHERE id=?",
                (json.dumps(response, ensure_ascii=False), turn_id),
            )
        con.execute(
            "UPDATE turns SET status=? WHERE id=?",
            ("accepted" if accept else "rejected", turn_id),
        )
        return turn["thread"]
