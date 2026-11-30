import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from check_repo_safety import check_file, check_gitignore  # noqa: E402

AUTO_RUN = '{"tasks": [{"runOptions": {"runOn": "' + "folder" + 'Open"}}]}'


def test_blocks_vscode_folder():
    assert check_file(".vscode/tasks.json", AUTO_RUN)


def test_blocks_auto_run_task_anywhere():
    assert check_file("config/tasks.json", AUTO_RUN)


def test_blocks_whitespace_padded_script():
    assert check_file(".vscode/ing", " " * 500 + "var z='x';")
    assert check_file("tools/ing", " " * 500 + "var z='x';")


def test_blocks_env_file():
    assert check_file(".env", "SECRET=1")


def test_allows_normal_files():
    assert check_file("PLAN.md", "# Plan\nNormal text.") == []
    assert check_file("docs/screenshots/web.jpg", None) == []


def test_gitignore_must_keep_env_and_vscode(tmp_path):
    (tmp_path / ".gitignore").write_text("*.db\n")
    assert len(check_gitignore(tmp_path)) == 2
    (tmp_path / ".gitignore").write_text(".env\n.vscode/\n")
    assert check_gitignore(tmp_path) == []
