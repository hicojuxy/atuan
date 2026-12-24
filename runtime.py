"""Optional local model adapter. No implicit downloads and no remote fallback."""

import atexit
import json
import os
import secrets
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def loopback(url):
    u = urlsplit(url)
    if (
        u.scheme != "http"
        or u.hostname not in ("localhost", "127.0.0.1", "::1")
        or not u.port
        or u.username is not None
        or u.query
        or u.fragment
    ):
        raise ValueError("仅可使用带端口的本机 HTTP 地址。")
    return url.rstrip("/")


def request(url, body=None, key="", timeout=120):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(
        loopback(url), None if body is None else json.dumps(body).encode(), headers
    )
    with opener.open(req, timeout=timeout) as res:
        return json.loads(res.read(2_000_000))


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return str(sock.getsockname()[1])


class Model:
    def __init__(self):
        self.lock = threading.RLock()
        self.proc = None
        self.last = 0
        self.status = "off"
        self.demo = False

    @property
    def external(self):
        return bool(os.getenv("ATUAN_MODEL_URL")) and not self.demo

    @property
    def enabled(self):
        return not self.demo and bool(self.external or os.getenv("ATUAN_GGUF"))

    def start(self):
        if not self.enabled:
            raise RuntimeError("未启用模型。")
        if self.external:
            self.key = os.getenv("ATUAN_API_KEY", "")
            self.url = loopback(os.environ["ATUAN_MODEL_URL"])
            return
        if self.proc and self.proc.poll() is None:
            return
        model = Path(os.environ["ATUAN_GGUF"]).expanduser().resolve(strict=True)
        executable = shutil.which(os.getenv("ATUAN_SERVER", "llama-server"))
        if not executable:
            raise RuntimeError("找不到本机推理服务程序。")
        port = free_port()
        self.key = secrets.token_hex(24)
        self.url = f"http://127.0.0.1:{port}/v1"
        cmd = [
            str(Path(executable).resolve()),
            "-m",
            str(model),
            "--alias",
            "atuan",
            "--host",
            "127.0.0.1",
            "--port",
            port,
            "--api-key",
            self.key,
            "-np",
            "1",
            "-c",
            "8192",
            "--reasoning",
            "off",
            "--no-webui",
        ]
        self.status = "loading"
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("ATUAN_", "LLAMA_ARG_"))
        }
        self.proc = subprocess.Popen(
            cmd,
            cwd=model.parent,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 130
        while time.monotonic() < deadline and self.proc.poll() is None:
            try:
                request(f"http://127.0.0.1:{port}/health", key=self.key, timeout=2)
                return
            except OSError:
                time.sleep(0.4)
        raise RuntimeError("模型没有在规定时间内就绪。")

    def chat(self, body):
        with self.lock:
            try:
                self.start()
                self.status = "busy"
                result = request(self.url + "/chat/completions", body, self.key)
                self.status = "ready"
                self.last = time.monotonic()
                return result
            except Exception:
                self.stop()
                raise

    def stop(self):
        with self.lock:
            if self.proc and self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait()
            self.proc = None
            self.status = "off"


model = Model()


def complete(system, prompt, limit=600, schema=None):
    body = dict(
        model=os.getenv("ATUAN_MODEL_NAME", "atuan") if model.external else "atuan",
        temperature=0.1,
        max_tokens=limit,
        messages=[
            dict(role="system", content=system),
            dict(role="user", content=prompt),
        ],
    )
    if not model.external:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    if schema:
        body["response_format"] = {"type": "json_object", "schema": schema}
        body["temperature"] = 0
    result = model.chat(body)["choices"][0]
    text = (result["message"].get("content") or "").split("</think>")[-1].strip()
    if not text:
        raise RuntimeError("模型没有返回有效文本。")
    return text


def unload():
    model.stop()


def reap():
    while True:
        time.sleep(15)
        if model.status == "ready" and model.lock.acquire(blocking=False):
            try:
                if (
                    model.proc and model.proc.poll() is not None
                ) or time.monotonic() - model.last > 480:
                    model.stop()
            finally:
                model.lock.release()


atexit.register(unload)
