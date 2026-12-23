"""Send Claude back to work when lint or tests fail. Skips code that already passed."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

root = Path(os.environ["CLAUDE_PROJECT_DIR"])
if not (root / "pyproject.toml").exists() or not list((root / "tests").glob("test_*.py")):
    sys.exit(0)

files = [root / "pyproject.toml"]
for folder in ("src", "tests"):
    files += [p for p in sorted((root / folder).rglob("*")) if p.suffix in {".py", ".j2"}]
digest = hashlib.sha256()
for file in files:
    digest.update(str(file.relative_to(root)).encode() + b"\0" + file.read_bytes() + b"\0")

marker = root / ".cache" / "last_passing_check"
if marker.exists() and marker.read_text() == digest.hexdigest():
    sys.exit(0)

for command in (["ruff", "check", "."], ["pytest", "-q", "-x"]):
    result = subprocess.run(
        ["uv", "run", *command],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        output = (result.stdout + result.stderr)[-4000:]
        print(f"`uv run {' '.join(command)}` failed:\n{output}", file=sys.stderr)
        sys.exit(2)

marker.parent.mkdir(exist_ok=True)
marker.write_text(digest.hexdigest())
