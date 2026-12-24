"""These checks use a temporary database and no live models."""

import json
import tempfile
import threading
import unittest
import urllib.request
from datetime import date
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import agent
import demo
import store
import workbench


class AgentTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        db = patch.object(store, "DB", Path(d.name) / "qa.sqlite3")
        db.start()
        self.addCleanup(db.stop)
        context = patch.dict(
            store.PROJECTS, {p["id"]: p for p in demo.CATALOG}, clear=True
        )
        context.start()
        self.addCleanup(context.stop)
        model = patch.object(agent.runtime.Model, "enabled", True)
        model.start()
        self.addCleanup(model.stop)
        store.init()

    def propose(self, query):
        t = workbench.execute("/api/ask", dict(question=query, mode="fast"))["turns"][
            -1
        ]
        self.assertEqual(t["status"], "pending")
        return t

    def test_approval(self):
        a = self.propose("明天提醒我检查 云图笔记 的发布页")
        self.assertEqual(store.items(), [])
        store.resolve(a["id"], True)
        with self.assertRaises(ValueError):
            store.resolve(a["id"], True)
        self.assertEqual(len(store.items()), 1)
        self.assertEqual(store.items()[0]["project"], "atlas")
        self.assertEqual(store.items()[0]["title"], "检查 云图笔记 的发布页")

    def test_cancel(self):
        a = self.propose("记笔记：只做测试")
        store.resolve(a["id"], False)
        self.assertEqual(store.items(), [])

    def test_tasks_from_notes(self):
        a = self.propose(
            "记笔记：联调\n待办：明天跑一次回归\n- [ ] 周五检查\n待办：明天跑一次回归"
        )
        store.resolve(a["id"], True)
        b = self.propose("按项目整理笔记并提取待办")
        self.assertEqual(len(b["response"]["actions"]), 2)
        store.resolve(b["id"], True)
        self.assertEqual(len(store.items()), 3)
        self.assertFalse(agent.run("整理笔记", mode="fast")["actions"])

    def test_stale_edit(self):
        a = self.propose("新建待办：打印项目说明")
        store.resolve(a["id"], True)
        t = store.items()[0]
        b = self.propose("完成待办：打印项目说明")
        workbench.execute("/api/record", dict(t, op="edit", title="改名后"))
        with self.assertRaises(ValueError):
            store.resolve(b["id"], True)
        self.assertFalse(store.items()[0]["done"])

    def test_transaction(self):
        action = dict(op="create", kind="task", title="测试")
        tid = store.remember(0, "测试", {"actions": [action, {**action, "due": "123"}]})
        with self.assertRaises(ValueError):
            store.resolve(store.history(tid)[0]["id"], True)
        self.assertFalse(store.items())

    def test_review_next_steps(self):
        tid = store.remember(
            0, "今日复盘", dict(kind="review", answer="明天试试", scope=["tide"])
        )
        raw = json.dumps({"tasks": ["核对计时", "补充说明"]}, ensure_ascii=False)
        with patch.object(agent.runtime, "complete", return_value=raw):
            a = agent.run("将最近复盘中的建议转为待办", tid=tid)
        self.assertEqual(len(a["actions"]), 2)
        self.assertEqual(store.items(), [])
        store.remember(tid, "提取待办", a)
        turn = store.history(tid)[-1]
        with self.assertRaises(ValueError):
            store.resolve(turn["id"], True, [8])
        store.resolve(turn["id"], True, [1])
        self.assertEqual(
            [(x["title"], x["project"]) for x in store.items()], [("补充说明", "tide")]
        )

    def test_calendar(self):
        now = date(2026, 12, 31)
        self.assertEqual(agent.parse_day("明天", now), date(2027, 1, 1))
        self.assertEqual(agent.parse_day("下周一", now), date(2027, 1, 4))
        self.assertEqual(
            agent.interval("上周", now), (date(2026, 12, 21), date(2026, 12, 27))
        )

    def test_scope(self):
        for p in ("tide", "atlas"):
            with store.connection(True) as c:
                store.apply(
                    c,
                    dict(op="create", kind="note", title=p, body=p + "正文", project=p),
                )
        answer = agent.run("查笔记", "tide", mode="fast")
        self.assertNotIn("atlas正文", answer["answer"])
        self.assertIn("tide正文", answer["answer"])

    def test_bench(self):
        with patch.object(
            agent.projects,
            "measurements",
            return_value=(["模拟数据"], "https://example.com"),
        ):
            a = agent.run("模型实测哪种配置最快", mode="fast")
            self.assertIn("模拟数据", a["answer"])

    def test_tools_are_read_only(self):
        plan = json.dumps(
            {
                "tools": ["tasks", "delete", "shell"],
                "draft": "answer",
                "query": "",
                "title": "",
            }
        )
        with patch.object(agent.runtime, "complete", side_effect=[plan, "没有任务"]):
            a = agent.run("给我个灵感")
            self.assertEqual(
                a["steps"],
                ["本地模型 · 选择工具", "待办清单", "本地模型 · 根据资料撰写"],
            )
            self.assertEqual(a["actions"], [])

    def test_no_external_origin(self):
        server = workbench.ThreadingHTTPServer(("127.0.0.1", 0), workbench.Handler)
        server.authority = "127.0.0.1:" + str(server.server_port)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for req in [
            urllib.request.Request(
                "http://" + server.authority + "/api/state",
                headers={"Origin": "https://example.com"},
            ),
            urllib.request.Request(
                "http://" + server.authority + "/api/record",
                b"{}",
                {"Content-Type": "application/json"},
            ),
        ]:
            with self.assertRaises(HTTPError) as cm:
                client.open(req)
            self.assertEqual(cm.exception.code, 403)

    def test_model_not_available(self):
        with patch.object(agent.runtime, "complete", side_effect=RuntimeError("off")):
            r = agent.run("今天有什么待办", mode="deep")
            self.assertIn("未完成", r["answer"])
            self.assertTrue(r["notice"])

    def test_no_fabricated_citations(self):
        with patch.object(agent.runtime, "complete", return_value="虚假信息 [999]"):
            r = agent.run("有哪些待办", mode="deep")
            self.assertNotIn("虚假", r["answer"])
            self.assertEqual(r["engine"], "本地工具")


if __name__ == "__main__":
    unittest.main()
