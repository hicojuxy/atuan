"""Exercise three real Atuan approvals against throwaway SQLite databases.

Run from the repository root with Python 3.11+:
    python examples/handover/approval_matrix.py --html approvals.html
Uses synthetic shift records. Implementation and tests developed with Codex.
"""
from __future__ import annotations

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

if __package__:
    from . import report
else:
    import report

TICKETS = ("W102", "W103", "W104")
MODES = ("once", "twice", "race", "invalid")


def read_back(db, token):
    with db.connection() as con:
        status = con.execute(
            "SELECT status FROM turns WHERE id=?", (token,)
        ).fetchone()[0]
        titles = [
            row[0] for row in con.execute("SELECT title FROM items ORDER BY id")
        ]
    return {"status": status, "titles": titles}


def run_case(proposals, mask, mode):
    if mode not in MODES or mask not in range(8):
        raise ValueError("Unknown scenario")
    selected = [n for n in range(3) if mask & (1 << n)]
    actions = {k: proposals[k].copy() for k in TICKETS}
    titles = [actions[TICKETS[i]]["title"] for i in selected]
    bad = None
    if mode == "invalid" and selected:
        bad = TICKETS[selected[-1]]
        actions[bad]["title"] = ""

    with tempfile.TemporaryDirectory() as root:
        db = report.scratch_store(Path(root))
        token = report.offer(db, actions)
        gate = Barrier(2, timeout=10) if mode == "race" else None

        def commit():
            if gate:
                gate.wait()
            try:
                db.resolve(token, True, selected.copy())
            except ValueError as err:
                return str(err)
            return "OK"

        if mode == "race":
            # Each resolve() opens its own SQLite connection to the same DB.
            with ThreadPoolExecutor(max_workers=2) as pool:
                attempts = [pool.submit(commit) for _ in range(2)]
                results = [attempt.result(timeout=20) for attempt in attempts]
        elif mode == "twice":
            results = [commit(), commit()]
        else:
            results = [commit()]
        state = read_back(db, token)

    success = bool(selected) and not bad
    expected = {
        "status": "accepted" if success else "pending",
        "titles": titles if success else [],
    }
    if state != expected or results.count("OK") != int(success):
        raise AssertionError((mask, mode, state, results, expected))
    if success and len(results) == 2:
        if not any("已经处理过" in message for message in results):
            raise AssertionError(("unexpected retry result", mode, results))
    if not selected and not all("至少选择" in message for message in results):
        raise AssertionError(("wrong empty selection error", mode, results))
    if bad and not all("长度上限为 180" in err for err in results):
        raise AssertionError(("wrong validation error", bad, results))
    return dict(mask=mask, mode=mode, invalid=bad, results=sorted(results), **state)


def run_matrix():
    proposals = report.proposals(report.snapshot(report.fixture(), "15:00"))
    cases = [
        run_case(proposals, mask, mode) for mask in range(8) for mode in MODES
    ]
    return {"tickets": list(TICKETS), "cases": cases}


def write_html(path, data):
    template = Path(__file__).with_name("approval_view.html").read_text("utf-8")
    marker = "__APPROVAL_DATA__"
    if template.count(marker) != 1:
        raise ValueError("Missing template marker")
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(template.replace(marker, payload))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--html", type=Path, help="New output file for the offline viewer")
    args = parser.parse_args()
    data = run_matrix()
    print(f"Verified {len(data['cases'])} scenarios using separate temporary databases.")
    for entry in data["cases"]:
        if entry["mask"] in (1, 3):
            print(entry["mask"], entry["mode"], entry["status"],
                  len(entry["titles"]), entry["results"])
    if args.html:
        write_html(args.html, data)
        print(args.html)


if __name__ == "__main__":
    main()
