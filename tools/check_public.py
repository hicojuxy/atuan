"""Guard against accidentally tracking local-only artifacts in the source tree."""

import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent.parent
names = (
    subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0")
)
blocked = re.compile(
    r"(^|/)(data|private|\.cache|\.venv|__pycache__)/|(^|/)(projects\.json|\.env[^/]*)$|\.(db|sqlite3?|gguf|onnx|safetensors|log|key|pem|zip|pyc)(-.+)?$",
    re.I,
)
paths = re.compile(
    rb"(?i)(?:\b[a-z]:[\\/](?:users|documents and settings)[\\/]|/(?:home|users)/[\w.-]+/)"
)
errors = []
for name in filter(None, names):
    path = root / name
    if blocked.search(name) or path.is_symlink():
        errors.append(name)
    elif (
        path.is_file()
        and path.suffix.lower() != ".png"
        and paths.search(path.read_bytes())
    ):
        errors.append(name)
if errors:
    raise SystemExit("Remove local data or personal paths from: " + ", ".join(errors))
print("No tracked local-only artifacts or home directory paths detected.")
