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

### 1 Dec — Pocket area missed the real hand position
- **Roadblock:** The rule unit tests passed, but on a real frame the wrist of a hand going into the front pocket sat *above* the hip, outside my pocket box.
- **I tried:** Ran YOLO-pose on a shop image and printed every keypoint and the pocket boxes next to each other.
- **I fixed it by:** Moving the box up (0.7× body scale above the hip) and trimming it below (0.35×) so a relaxed arm hanging by the side does not count. Added a test for both cases.

### 1 Dec — CSRF check let empty tokens through
- **Roadblock:** A test posting the login form without a token was accepted.
- **I tried:** Read the check: `compare_digest("", "")` is true when the session has no token yet.
- **I fixed it by:** Rejecting the request when the session token is empty. The test that found it stays in `tests/test_web.py`.

### 1 Dec — No webcam on the build PC
- **Roadblock:** OpenCV found no camera on this desktop.
- **I tried:** Probed indexes 0–2 with DirectShow, Media Foundation and the default backend.
- **I fixed it by:** Making `CAMERA_SOURCE` accept a stream URL or a video file, testing the full app on a video. Next: a phone as the camera for the clips and the live demo.
