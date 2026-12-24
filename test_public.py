"""Tests for portable startup, data isolation and optional model boundaries."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import agent
import projects
import runtime
import store
import workbench


class PublicBuildTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for context in [
            patch.dict(store.PROJECTS, {}, clear=True),
            patch.object(store, "DB", self.root / "data" / "atuan.sqlite3"),
            patch.object(store, "DEMO", False),
            patch.object(runtime.model, "demo", False),
            patch.dict(os.environ, {"ATUAN_MODEL_URL": "", "ATUAN_GGUF": ""}),
        ]:
            context.start()
            self.addCleanup(context.stop)

    def test_demo_skips_real_config_and_models(self):
        self.root.joinpath("data").mkdir()
        store.DB.with_name("projects.json").write_text("malformed", encoding="utf-8")
        personal = store.DB
        with (
            patch.dict(os.environ, {"ATUAN_MODEL_URL": "http://localhost:1/v1"}),
            patch.object(
                projects, "git", side_effect=AssertionError("unexpected git operation")
            ),
            patch.object(
                runtime,
                "complete",
                side_effect=AssertionError("unexpected model operation"),
            ),
            patch.object(
                sys, "argv", ["workbench.py", "--demo", "--port", "0", "--no-browser"]
            ),
            patch.object(
                workbench.ThreadingHTTPServer, "serve_forever", return_value=None
            ),
            patch.object(workbench.threading.Thread, "start", return_value=None),
        ):
            workbench.main()
            state = workbench.state()
            self.assertTrue(state["demo"])
            self.assertFalse(state["ai"])
            self.assertEqual(len(state["projects"]), 3)
            self.assertFalse(personal.exists())
            self.assertNotEqual(store.DB, personal)
            self.assertNotIn("folder", json.dumps(state))
            draft = workbench.execute("/api/ask", {"question": "写一份今日复盘"})
            self.assertIn("云图笔记", draft["turns"][0]["response"]["answer"])
            result = workbench.execute(
                "/api/ask",
                {"question": "将最近复盘中的建议转为待办", "thread": draft["thread"]},
            )
            self.assertEqual(len(result["turns"][-1]["response"]["actions"]), 2)

    def test_empty_workspace_and_optional_config(self):
        store.init()
        self.assertEqual(store.items(), [])
        self.assertEqual(store.threads(), [])
        self.assertEqual(store.PROJECTS, {})
        self.assertFalse(runtime.model.enabled)
        self.assertEqual(agent.run("生成日报")["engine"], "本地工具")
        store.configure(json.loads((store.BASE / "projects.example.json").read_bytes()))
        self.assertEqual(projects.folder("atuan"), store.BASE)

    def test_only_explicit_markdown_in_project(self):
        store.configure([dict(id="sample", name="示例", folder=str(self.root))])
        (self.root / "README.md").write_text("公开样例", encoding="utf-8")
        self.assertEqual(projects.read_file("sample", "README.md"), "公开样例")
        self.assertEqual(projects.read_file("sample", str(store.BASE / "agent.py")), "")
        for doc in ("../other.md", "env.txt"):
            with self.assertRaises(ValueError):
                store.configure(
                    [dict(id="sample", name="示例", folder=".", documents=[doc])]
                )

    def test_configuration_identifiers(self):
        for key in ("bad id", "not/valid", 'a"x'):
            with self.assertRaises(ValueError):
                store.configure([dict(id=key, name="示例", folder=".")])
        with self.assertRaises(ValueError):
            store.configure([dict(id="same", name="示例", folder=".")] * 2)

    def test_local_model_boundary(self):
        self.assertEqual(
            runtime.loopback("http://127.0.0.1:1234/v1/"), "http://127.0.0.1:1234/v1"
        )
        for invalid in (
            "https://example.org:443",
            "http://127.0.0.1.example.org:8000",
            "http://127.0.0.1@other.invalid:1234",
        ):
            with self.assertRaises(ValueError):
                runtime.loopback(invalid)

    def test_query_cannot_trigger_spurious_model_proposal(self):
        store.init()
        plan = json.dumps({"tools": [], "draft": "task", "title": "示例", "query": ""})
        with (
            patch.dict(os.environ, {"ATUAN_MODEL_URL": "http://127.0.0.1:9000/v1"}),
            patch.object(projects, "snapshot", return_value=[]),
            patch.object(runtime, "complete", side_effect=[plan, "请先核对清单。"]),
        ):
            result = agent.run("根据我今天的记录，下一步可以先推进哪件事？")
            self.assertFalse(result["actions"])
            self.assertIn("待办清单", result["steps"])
            self.assertFalse(store.items())

    def test_model_failure_leaves_manual_mode_available(self):
        store.init()
        with (
            patch.dict(os.environ, {"ATUAN_MODEL_URL": "http://127.0.0.1:1234/v1"}),
            patch.object(runtime, "complete", side_effect=OSError("offline")),
            patch.object(projects, "snapshot", return_value=[]),
        ):
            result = agent.run("写一份工作复盘")
            self.assertEqual(result["engine"], "本地工具")
            self.assertIn("没有查到提交", result["answer"])
            self.assertTrue(result["notice"])
