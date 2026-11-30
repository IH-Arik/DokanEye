"""Block the repo-injection malware pattern found on 30 Nov 2026.

The attack added .vscode/tasks.json that silently runs an obfuscated script
when the folder is opened, and removed .env from .gitignore.
Runs in the pre-commit/pre-push hooks and in CI. Exit code 1 = unsafe.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SELF = "scripts/check_repo_safety.py"
BANNED_TOKENS = ("folderOpen", "allowAutomaticTasks")
SCRIPT_SUFFIXES = {".js", ".cjs", ".mjs", ".json", ".py", ".sh", ".bat", ".cmd", ".ps1", ".vbs", ""}
MAX_LINE = 2000
MAX_BLANK_RUN = 200
REQUIRED_IGNORES = (".env", ".vscode/")


def tracked_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True)
    return [p for p in out.stdout.splitlines() if p]


def read_text(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:4096]:
        return None  # binary (images, pptx)
    return data.decode("utf-8", errors="replace")


def check_file(rel: str, text: str | None) -> list[str]:
    problems = []
    name = rel.replace("\\", "/")
    if name.startswith(".vscode/"):
        problems.append(f"{name}: editor config must not be committed (.vscode/ is ignored)")
    if name == ".env" or name.endswith("/.env"):
        problems.append(f"{name}: secrets file must not be committed")
    if text is None or name == SELF:
        return problems
    for token in BANNED_TOKENS:
        if token in text:
            problems.append(f"{name}: contains '{token}' (auto-run editor task)")
    if Path(name).suffix in SCRIPT_SUFFIXES:
        for n, line in enumerate(text.splitlines(), 1):
            if len(line) > MAX_LINE or (" " * MAX_BLANK_RUN) in line or ("\t" * MAX_BLANK_RUN) in line:
                problems.append(f"{name}:{n}: very long or padded line (possible hidden code)")
                break
    return problems


def check_gitignore(root: Path) -> list[str]:
    text = read_text(root / ".gitignore") or ""
    lines = {line.strip() for line in text.splitlines()}
    return [f".gitignore: must contain '{entry}'" for entry in REQUIRED_IGNORES if entry not in lines]


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    problems = check_gitignore(root)
    for rel in tracked_files(root):
        problems += check_file(rel, read_text(root / rel))
    for p in problems:
        print(f"UNSAFE: {p}", file=sys.stderr)
    if problems:
        print("Repo safety check failed. See DEVLOG.md (30 Nov) for why.", file=sys.stderr)
        return 1
    print("Repo safety check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
