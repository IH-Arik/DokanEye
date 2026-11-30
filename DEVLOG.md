# DEVLOG

One entry per roadblock.

<!-- Template
### <date> — <short title>
- **Roadblock:**
- **I tried:**
- **I fixed it by:**
-->

### 30 Nov — Malware pushed into the repo under my name
- **Roadblock:** A push was rejected. GitHub had a commit I did not make: it replaced my last commit by force-push and added `.vscode/tasks.json` that silently runs a 34 KB obfuscated script (`.vscode/ing`) whenever the folder is opened in VS Code, and removed `.env` from `.gitignore`. This is a known attack on developers and job applicants.
- **I tried:** Read the files without running them, checked running processes and git hooks, compared the remote history with my local history.
- **I fixed it by:** Rebuilding the history from my clean local commits and force-pushing it, so the malicious commit is gone from `main`. Added `scripts/check_repo_safety.py` (with tests) that blocks `.vscode/`, auto-run editor tasks, whitespace-padded hidden code and committed `.env`, run by the pre-commit and pre-push hooks and by a GitHub Actions check. Next: change GitHub credentials, scan the PC, and turn on branch protection against force-push.
