"""Loopback-only desktop workspace server. No external dependencies."""

import argparse
import atexit
import json
import secrets
import sys
import tempfile
import threading
import time
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import agent
import demo
import projects
import runtime
import store

STATIC = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/cat.svg": ("cat.svg", "image/svg+xml"),
    "/desk.svg": ("desk.svg", "image/svg+xml"),
}
KEY = secrets.token_urlsafe(32)
gate = threading.Lock()
stage = ""


def state(force=False):
    return {
        "today": date.today().isoformat(),
        "items": store.items(),
        "threads": store.threads(),
        "projects": projects.snapshot(force),
        "demo": store.DEMO,
        "ai": runtime.model.enabled,
        "managed": runtime.model.enabled and not runtime.model.external,
        "model": runtime.model.status,
    }


def progress(s):
    global stage
    stage = s


def execute(route, p):
    if route == "/api/ask":
        q = store.value(p["question"], 3000, True)
        pid = store.project_id(p.get("project", ""))
        tid = int(p.get("thread", 0))
        mode = p.get("mode", "auto")
        if mode not in ("auto", "fast", "deep"):
            raise ValueError("请选择工作模式。")
        if not gate.acquire(blocking=False):
            raise ValueError("阿团正在处理上一条请求，请稍后再试。")
        try:
            progress("理解问题")
            result = agent.run(q, pid, tid, mode, progress)
            tid = store.remember(tid, q, result)
            return {"thread": tid, "turns": store.history(tid)}
        finally:
            progress("")
            gate.release()
    if route == "/api/decision":
        if not isinstance(p["accept"], bool):
            raise ValueError("请选择确认或取消。")
        tid = store.resolve(int(p["id"]), p["accept"], p.get("selected"))
        return {"thread": tid, "turns": store.history(tid)}
    if route == "/api/record":
        with store.connection(True) as con:
            record = store.apply(con, p)
        return {"saved": record}
    if route == "/api/thread":
        return {"turns": store.history(int(p["id"]))}
    if route == "/api/forget":
        with store.connection(True) as con:
            con.execute("DELETE FROM threads WHERE id=?", (int(p["id"]),))
        return {"deleted": True}
    if route == "/api/refresh":
        return state(True)
    if route == "/api/unload":
        if not gate.acquire(blocking=False):
            raise ValueError("请等当前回答生成完毕。")
        try:
            runtime.unload()
        finally:
            gate.release()
        return {"model": "off"}
    raise ValueError("未知请求。")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def allowed(self):
        origin = "http://" + self.server.authority
        return (
            self.headers.get("Host") == self.server.authority
            and self.headers.get("Origin", origin) == origin
            and self.headers.get("Sec-Fetch-Site", "none") in ("same-origin", "none")
        )

    def send(self, body, status=200, typ="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", typ + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        )
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_GET(self):
        top_level = (
            self.path == "/"
            and self.headers.get("Host") == self.server.authority
            and self.headers.get("Sec-Fetch-Mode") == "navigate"
        )
        if not top_level and not self.allowed():
            return self.send({}, 403)
        self.server.last_active = time.monotonic()
        if self.path in STATIC:
            file, typ = STATIC[self.path]
            return self.send((store.BASE / "web" / file).read_bytes(), typ=typ)
        if self.path == "/api/status":
            return self.send({"model": runtime.model.status, "stage": stage})
        if self.path == "/api/state":
            return self.send(dict(state(), key=KEY))
        self.send({}, 404)

    def do_POST(self):
        if (
            not self.allowed()
            or self.headers.get("X-Atuan") != KEY
            or self.headers.get_content_type() != "application/json"
        ):
            return self.send({"error": "请刷新工作台后重试。"}, 403)
        try:
            self.server.last_active = time.monotonic()
            size = int(self.headers.get("Content-Length", 0))
            if size <= 0 or size > 256000:
                raise ValueError("请求过长或为空。")
            p = json.loads(self.rfile.read(size))
            if not isinstance(p, dict):
                raise ValueError("格式错误。")
            self.send(execute(self.path, p))
        except (ValueError, KeyError, TypeError, OverflowError) as e:
            self.send(
                {
                    "error": str(e)
                    if isinstance(e, ValueError)
                    else "输入格式有误，请检查。"
                },
                400,
            )
        except Exception as e:
            print("请求处理异常", type(e).__name__, file=sys.stderr)
            self.send({"error": "本地处理失败，请稍后重试。"}, 500)


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--port", type=int, default=8765)
    args.add_argument("--no-browser", action="store_true")
    args.add_argument(
        "--idle",
        type=int,
        default=0,
        help="Close unattended workbench after N idle minutes",
    )
    args.add_argument(
        "--demo", action="store_true", help="Run with disposable, fictional data"
    )
    opts = args.parse_args()
    if opts.demo:
        workspace = tempfile.TemporaryDirectory(prefix="atuan-demo-")
        atexit.register(workspace.cleanup)
        store.DB = Path(workspace.name) / "demo.sqlite3"
        store.DEMO = runtime.model.demo = True
        store.PROJECTS.update({p["id"]: p for p in demo.CATALOG})
        store.init()
        demo.seed(store)
    else:
        config = store.DB.with_name("projects.json")
        if config.is_file():
            store.configure(json.loads(config.read_bytes()))
        store.init()
    address = ("127.0.0.1", opts.port)
    try:
        server = ThreadingHTTPServer(address, Handler)
    except OSError:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.authority = "127.0.0.1:" + str(server.server_port)
    server.last_active = time.monotonic()

    def expire():
        while True:
            time.sleep(30)
            if (
                not gate.locked()
                and time.monotonic() - server.last_active > opts.idle * 60
            ):
                server.shutdown()
                return

    if opts.idle > 0:
        threading.Thread(target=expire, daemon=True).start()
    url = "http://" + server.authority + "/"
    print("阿团工作台", url, "\n保持此窗口开启。按 Ctrl+C 退出。", flush=True)
    threading.Thread(target=runtime.reap, daemon=True).start()
    if not opts.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        runtime.unload()
        server.server_close()


if __name__ == "__main__":
    main()
