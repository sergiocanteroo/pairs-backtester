"""Format a Python file after Claude edits it."""

import json
import os
import subprocess
import sys
from pathlib import Path

root = Path(os.environ["CLAUDE_PROJECT_DIR"])
path = Path(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))
if path.suffix == ".py" and path.exists() and (root / "pyproject.toml").exists():
    subprocess.run(["uv", "run", "--quiet", "ruff", "format", str(path)], cwd=root, check=False)
