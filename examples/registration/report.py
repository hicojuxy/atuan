"""Reconcile two synthetic intake channels in memory, with an optional review log."""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ("line", "ref", "via", "pid", "alias", "unit")
DIRECTORY = ("pid", "alias", "unit")

# Each revision requires independent confirmation in this imaginary exercise.
# The expected original record protects against applying a decision to stale data.
REVIEWS = (
    ("V1", (10, "E09", "A", "P06", "Cloud", "FN"), {"unit": "RE"}),
    ("V2", (11, "E10", "B", "", "Tide", "OP"), {"pid": "P07"}),
    ("V3", (12, "E11", "A", "P99", "Petal", "FN"), {"pid": "P08"}),
    ("V4", (13, "E12", "B", "P02", "Sable", ""), {"unit": "RE"}),
    ("V5", (15, "E14", "B", "P09", "Finch", "OP"), {"ref": "E14a"}),
    ("V5", (16, "E14", "B", "P08", "Petal", "FN"), {"ref": "E14b"}),
)
CHOICES = tuple(dict.fromkeys(r[0] for r in REVIEWS))

SCHEMA = """
CREATE TABLE directory(
    pid TEXT PRIMARY KEY NOT NULL CHECK (pid<>''),
    alias TEXT NOT NULL CHECK (alias<>''),
    unit TEXT NOT NULL CHECK (unit<>'')
);
CREATE TABLE feed(
    line INTEGER PRIMARY KEY CHECK (line>0), ref TEXT NOT NULL,
    via TEXT NOT NULL, pid TEXT NOT NULL, alias TEXT NOT NULL, unit TEXT NOT NULL
);
CREATE TABLE approvals(
    line INTEGER PRIMARY KEY REFERENCES feed(line), evidence TEXT NOT NULL,
    ref TEXT, pid TEXT, unit TEXT
);
"""


def read_csv(path, fields):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if tuple(next(rows, ())) != fields:
            raise ValueError("Unexpected columns in " + path.name)
        result = []
        for i, row in enumerate(rows, 2):
            if len(row) != len(fields):
                raise ValueError(f"Malformed row {i} in {path.name}")
            cells = [c.strip() for c in row]
            if fields == FIELDS:
                if not cells[0].isascii() or not cells[0].isdecimal():
                    raise ValueError(f"Invalid row key at {i}")
                cells[0] = int(cells[0])
            result.append(tuple(cells))
        return result


def fixture():
    return (read_csv(HERE / "directory.csv", DIRECTORY),
            read_csv(HERE / "incoming.csv", FIELDS))


def reconcile(directory, feed, confirmed=()):
    """Return a fresh, deterministic snapshot. No I/O outside this example."""
    selected = frozenset(confirmed)
    if selected.difference(CHOICES):
        raise ValueError("Unknown decision")
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO directory VALUES (?,?,?)", directory)
        db.executemany("INSERT INTO feed VALUES (?,?,?,?,?,?)", feed)
        for code, original, patch in REVIEWS:
            if code not in selected:
                continue
            key = original[0]
            previous = db.execute("SELECT * FROM feed WHERE line=?", (key,)).fetchone()
            if previous != original:
                raise ValueError(f"Record changed before {code} on line {key}")
            db.execute("INSERT INTO approvals VALUES (?,?,?,?,?)",
                       (key, code, patch.get("ref"), patch.get("pid"), patch.get("unit")))
        db.executescript((HERE / "reconcile.sql").read_text(encoding="utf-8"))
        db.row_factory = sqlite3.Row
        summary = dict(db.execute("SELECT * FROM counts").fetchone())
        people = [dict(r) for r in db.execute(
            "SELECT * FROM people JOIN directory USING(pid) ORDER BY pid")]
        audit = [dict(r) for r in db.execute("""
            SELECT c.line,c.via,c.pid,c.alias,c.unit,c.ref,c.verdict,c.evidence,
                   f.ref AS raw_ref,f.pid AS raw_pid,f.unit AS raw_unit
            FROM checks c JOIN feed f USING(line) ORDER BY c.line
        """)]
    summary.update(rows=len(audit),
                   accepted=sum(r["verdict"] == "ok" for r in audit),
                   replay=sum(r["verdict"] == "replay" for r in audit))
    summary["held"] = summary["rows"] - summary["accepted"] - summary["replay"]
    if summary["total"] != summary["a"] + summary["b"] - summary["both"]:
        raise RuntimeError("Channel totals do not reconcile")
    return {"counts": summary, "people": people, "audit": audit}


def render():
    directory, feed = fixture()
    states = [reconcile(directory, feed, [c for n, c in enumerate(CHOICES) if mask & (1 << n)])
              for mask in range(1 << len(CHOICES))]
    raw = json.dumps(states, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    template = (HERE / "template.html").read_text(encoding="utf-8")
    if template.count("__SNAPSHOTS__") != 1:
        raise ValueError("Expected one JSON slot")
    return template.replace("__SNAPSHOTS__", raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", choices=CHOICES, nargs="+", default=[])
    parser.add_argument("--html", action="store_true", help="rebuild the offline view")
    parser.add_argument("--json", action="store_true", help="include all records")
    args = parser.parse_args()
    if args.html:
        (HERE / "view.html").write_text(render(), encoding="utf-8", newline="\n")
    report = reconcile(*fixture(), args.confirm)
    print(json.dumps(report if args.json else report["counts"], indent=2))


if __name__ == "__main__":
    main()
