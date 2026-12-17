#!/usr/bin/env python3
"""Claude Code PreToolUse hook: before the first `git commit` of a staged change, ask for a comment
audit. Committing the same staged tree again goes through."""

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

AUDIT = (
    "Comment audit before committing. In the staged diff, delete every comment that restates the "
    "code or describes the change: history belongs in the commit message. Keep a comment only for "
    "a why the code cannot show, in as few words as possible. Restage, then commit again."
)


def commit_dir(command: str, cwd: str) -> str | None:
    """The directory a `git commit` in `command` runs in, following `cd` and `git -C`."""
    for part in re.split(r"&&|\|\||[;|\n]", command):
        try:
            words = shlex.split(part)
        except ValueError:
            words = part.split()
        if words[:1] == ["cd"] and len(words) > 1:
            cwd = os.path.join(cwd, os.path.expanduser(words[1]))
            continue
        while words and words[0] != "git":
            words.pop(0)
        words, where = words[1:], cwd
        while words and words[0].startswith("-"):
            if words[0] == "-C" and len(words) > 1:
                where = os.path.join(where, os.path.expanduser(words[1]))
            words = words[2:] if words[0] in ("-C", "-c") else words[1:]
        if words[:1] == ["commit"]:
            return where
    return None


def git(where: str, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", where, *args], capture_output=True, text=True, check=True
    ).stdout.strip()


event = json.load(sys.stdin)
where = commit_dir(event.get("tool_input", {}).get("command", ""), event.get("cwd") or os.getcwd())
if where is None:
    sys.exit(0)
try:
    if not git(where, "diff", "--cached", "--name-only"):
        sys.exit(0)
    tree = git(where, "write-tree")
    marker = Path(where, git(where, "rev-parse", "--git-path", "claude-comment-audit"))
except (subprocess.CalledProcessError, OSError):
    sys.exit(0)
if marker.is_file() and marker.read_text() == tree:
    sys.exit(0)
marker.write_text(tree)
print(AUDIT, file=sys.stderr)
sys.exit(2)
