#!/usr/bin/env python3
"""Weekly self-improvement session (circuit Loop-4 style, PR-gated for code).

Cron (panda, UTC):  0 1 * * 0  cd /root/text2cad && ./improve.py >> logs/improve.log 2>&1

Authority tiers (Tam 2026-08-11):
- lessons.md / discover_lessons.md / BLOCKS.md doc text  -> commit to main
- ANY code change (text2cad, gate.py, blocks/*.py, ...)  -> branch + PR for Tam

Hard rule: blocks/testbench.py must be ALL PASS before anything is kept.
"""
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOC_TIER = {"lessons.md", "discover_lessons.md", "blocks/BLOCKS.md", "README.md"}

# 2026-11-29: #2-#8 piled up open and unreviewed, one more every week since
# 2026-08-23 (README.md "PR backlog"), each re-deriving fixes nobody had
# looked at yet. Past this many open+unreviewed improve/* PRs, push the
# branch for safekeeping but stop filing another one into an uncleared queue.
PR_BACKLOG_CAP = 3


def sh(cmd, **kw):
    return subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, **kw)


def load_env():
    for line in (HERE / ".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip().strip('"'))


PROMPT = """IMPORTANT — one-shot unattended headless session; keep issuing tool
calls until done, never assume a future turn.

You are the weekly SELF-IMPROVEMENT session of the text2cad pipeline (repo at
{here}). Your job: make next week's cycles cheaper, more reliable, and better
selling — based on EVIDENCE from this week, not speculation.

EVIDENCE — read first:
- logs/cycle-*.log and out/*/run.json from the last 7 days (cost, turns,
  failures, escalations, panel verdicts)
- lessons.md + discover_lessons.md (which lessons repeat? repeat = must
  graduate to code)
- blocks/BLOCKS.md (library gaps: what did builds hand-roll that deserves a
  verified block?)

THEN improve, in priority order:
1. Graduate any REPEATED lesson into code (gate linter check, block, or brief
   constraint) — never leave it as advisory text twice.
2. Tighten prompts in `text2cad` where logs show wasted turns or repeated
   misunderstandings.
3. Propose new golden blocks ONLY as code + testbench cases (they ship via PR
   and require Tam's approval — per BLOCKS.md policy).
4. Trim dead code / stale lessons.

RULES:
- Work directly in the repo files. Keep changes SMALL and evidence-linked:
  cite the log/run.json that motivated each change in the commit message body.
- MUST run `.venv/bin/python blocks/testbench.py` and get ALL PASS before you
  finish. If your change breaks it, fix or revert.
- Do NOT touch .env, out/, or credentials. Do NOT git commit/push — the
  wrapper handles git.

Reply with ONE line: a <=60-char summary of what you improved (or NO-CHANGE)."""


def dirty_files() -> set:
    """Paths `git status` calls modified or untracked, right now."""
    out = sh(["git", "status", "--porcelain", "--untracked-files=all"]).stdout
    return {l[3:].strip() for l in out.splitlines() if l.strip()}


def snapshot(paths) -> dict:
    """path -> content bytes, so an already-dirty DOC_TIER path can still be
    seen as touched if the session changes its bytes (see pre_dirty comment
    below). Scoped to DOC_TIER only — see why there, not to every pre-dirty
    path (PR #6, #9 on github.com/nohope88/text2cad tried that and both ended
    up bundling unrelated live edits to tg_bridge.py, which is pre-existing-
    dirty every single week, into the improve branch)."""
    snap = {}
    for p in paths:
        try:
            snap[p] = (HERE / p).read_bytes()
        except (FileNotFoundError, IsADirectoryError, PermissionError):
            snap[p] = None
    return snap


def open_improve_pr_count() -> int:
    r = sh(["gh", "pr", "list", "--state", "open", "--json", "headRefName"])
    try:
        heads = json.loads(r.stdout or "[]")
    except ValueError:
        return 0
    return sum(1 for h in heads if h.get("headRefName", "").startswith("improve/"))


def main() -> int:
    load_env()
    today = datetime.date.today().isoformat()
    branch = f"improve/{today}"
    sh(["git", "checkout", "main"])
    sh(["git", "pull"])
    # The working tree carries operational files that are deliberately NOT in
    # main (tg_bridge.py, qwen_proxy.py, gen_howto_video.py, ...) and owner
    # edits not yet committed. 2026-08-23 this script `git add -A`-ed all of
    # them into the improve branch and `git checkout main` then REMOVED them
    # from the working tree - the Telegram bridge, the video chain and the
    # owner's concept_image.py edits vanished until a session restored them
    # from the branch. Snapshot the pre-existing dirt; only what the SESSION
    # changes is ever staged, and the dirt rides across the checkout untouched.
    #
    # 2026-11-29: that snapshot was PATH-only, so once README.md/lessons.md
    # were dirty at some session's start, `changed = dirty_files() -
    # pre_dirty` could never include their path again, no matter how much a
    # LATER session edited their content - confirmed live, the working tree
    # still held older sessions' README.md/lessons.md edits, uncommitted,
    # weeks later (PR #6 proposed a content-snapshot fix 2026-10-11; it never
    # got reviewed, so main kept shipping the bug every week since, and PR #9
    # re-derived the same fix 2026-11-29 — still unreviewed).
    #
    # Both #6 and #9 snapshotted ALL of pre_dirty, not just DOC_TIER. That's
    # too wide: tg_bridge.py is pre-existing-dirty every week (live, hand-
    # edited Telegram bridge work unrelated to this script), and both PRs'
    # own diffs on github.com/nohope88/text2cad bundle a tg_bridge.py
    # document-saving change that closely matches what's already on main as
    # cbfacf1 (2026-10-22) — i.e. the exact "someone else's unrelated WIP
    # gets swept into the improve branch" failure this function's docstring
    # warns about, just via content-drift instead of `git add -A`. Only
    # DOC_TIER ever auto-merges to main, so only DOC_TIER needs the rescue;
    # restrict the snapshot to that subset and leave every other pre-existing
    # path untouched, same as before. (Tam: if reviewing #6/#7/#8/#9, check
    # each PR's file list before merging — more than one bundles a tg_bridge.py
    # diff that may now be stale against cbfacf1.)
    pre_dirty = dirty_files()
    pre_doc_snapshot = snapshot(pre_dirty & DOC_TIER)
    if pre_dirty:
        print(f"[{today}] pre-existing untracked/modified (left alone): {sorted(pre_dirty)}")
    sh(["git", "checkout", "-B", branch])

    env = dict(os.environ)
    env["PATH"] = f"{Path.home()}/.local/bin:" + env.get("PATH", "")
    allowed = "Bash,Read,Write,Edit,Glob,Grep,TodoWrite"
    r = subprocess.run(["claude", "-p", PROMPT.format(here=HERE),
                        "--model", "claude-sonnet-5", "--allowedTools", allowed,
                        "--add-dir", str(HERE), "--max-turns", "80",
                        "--output-format", "json"],
                       cwd=HERE, env=env, capture_output=True, text=True,
                       timeout=2 * 3600)
    print(f"[{today}] session tail: {r.stdout[-400:]}")

    tb = sh([str(HERE / ".venv/bin/python"), "blocks/testbench.py"], timeout=600)
    if "ALL PASS" not in tb.stdout:
        print("testbench FAILED after session — reverting everything")
        sh(["git", "checkout", "--", "."])
        sh(["git", "checkout", "main"])
        return 1

    now_dirty = dirty_files()
    newly_dirty = now_dirty - pre_dirty
    touched_pre_existing_docs = {
        p for p in (pre_dirty & DOC_TIER)
        if (HERE / p).is_file() and (HERE / p).read_bytes() != pre_doc_snapshot.get(p)
    }
    changed = sorted(newly_dirty | touched_pre_existing_docs)
    if not changed:
        print("no changes"); sh(["git", "checkout", "main"]); return 0

    sh(["git", "add", "--", *changed])
    sh(["git", "commit", "-m", f"improve: weekly session {today}"])
    if set(changed) <= DOC_TIER:
        sh(["git", "checkout", "main"])
        sh(["git", "merge", branch])
        sh(["git", "push"])
        sh(["git", "branch", "-D", branch])
        print(f"doc-tier changes merged to main: {changed}")
    else:
        sh(["git", "push", "-u", "origin", branch])
        backlog = open_improve_pr_count()
        if backlog >= PR_BACKLOG_CAP:
            print(f"code-tier changes pushed to {branch} but NOT opened as a PR — "
                  f"{backlog} improve/* PRs are already open and unreviewed "
                  f"(cap {PR_BACKLOG_CAP}, see README.md \"PR backlog\"); clear "
                  "that queue before this adds to it.")
        else:
            pr = sh(["gh", "pr", "create", "--title", f"improve: weekly session {today}",
                     "--body", "Automated self-improvement session. Code-tier changes "
                     f"require Tam's review.\n\nChanged: {', '.join(changed)}\n\n"
                     "Testbench: ALL PASS.", "--base", "main"])
            print(f"code-tier changes -> PR: {pr.stdout.strip() or pr.stderr[-200:]}")
        sh(["git", "checkout", "main"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
