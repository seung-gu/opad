"""PreToolUse hook on Bash: lets a release tag through only when it is vMAJOR.MINOR.PATCH and above
every earlier release. Exit 2 blocks the command and hands the message back to Claude.

It reads `gh release create <tag>` and `git [-C dir] tag ... <tag>` in the command, after an
optional `cd dir`. A tag made another way (the GitHub web page) is not seen.
"""

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VERSION = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
SHELL_OPERATORS = set("();<>|&")
# git tag options that take the next word as their value, and the ones that list, delete or verify
# tags instead of creating one
GIT_VALUED_LONG = {"--message", "--file", "--local-user", "--cleanup", "--trailer"}
GIT_VALUED_SHORT = "mFu"
GIT_NOT_CREATING_LONG = {
    "--delete",
    "--list",
    "--verify",
    "--contains",
    "--no-contains",
    "--points-at",
    "--merged",
    "--no-merged",
}
GIT_NOT_CREATING_SHORT = "dlvn"
# gh release create options that take the next word as their value
GH_VALUED_LONG = {
    "--target",
    "--title",
    "--notes",
    "--notes-file",
    "--notes-start-tag",
    "--discussion-category",
    "--repo",
}
GH_VALUED_SHORT = "tnFR"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=20).stdout


def git_tag_name(args):
    """The tag a `git tag` with these arguments creates, or None if it lists, deletes or verifies."""
    value_next = False
    for a in args:
        if value_next:
            value_next = False
        elif a.startswith("--"):
            if a.split("=")[0] in GIT_NOT_CREATING_LONG:
                return None
            value_next = a in GIT_VALUED_LONG
        elif a.startswith("-"):
            for k, c in enumerate(a[1:], 1):
                if c in GIT_NOT_CREATING_SHORT:
                    return None
                if c in GIT_VALUED_SHORT:  # -m msg, -am msg, or -mmsg with the value attached
                    value_next = k == len(a) - 1
                    break
        else:
            return a
    return None


def gh_release_tag(args):
    """The tag a `gh release create` with these arguments makes: its first positional argument."""
    value_next = False
    for a in args:
        if value_next:
            value_next = False
        elif a.startswith("--"):
            value_next = a in GH_VALUED_LONG
        elif a.startswith("-"):
            value_next = len(a) == 2 and a[1] in GH_VALUED_SHORT
        else:
            return a
    return None


def created_tags(command, cwd):
    """(directory, tag name) for every `gh release create` or `git tag` in the command that makes a tag."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        words = list(lexer)
    except ValueError:  # unbalanced quotes: the shell would refuse the command too
        return []
    segments = [[]]
    for w in words:
        if set(w) <= SHELL_OPERATORS:
            segments.append([])
        else:
            segments[-1].append(w)
    found, here = [], Path(cwd)
    for seg in segments:
        if seg[:1] == ["cd"] and len(seg) > 1:
            here = here / os.path.expanduser(seg[1])
            continue
        if seg[:3] == ["gh", "release", "create"]:
            if name := gh_release_tag(seg[3:]):
                found.append((here, name))
            continue
        if seg[:1] != ["git"]:
            continue
        i, repo = 1, here
        while i < len(seg) and seg[i].startswith("-"):  # git's own options, before the command
            if seg[i] == "-C" and i + 1 < len(seg):
                repo = repo / os.path.expanduser(seg[i + 1])
            i += 2 if seg[i] in ("-C", "-c") else 1
        if seg[i : i + 1] == ["tag"] and (name := git_tag_name(seg[i + 1 :])):
            found.append((repo, name))
    return found


def released(repo):
    """Every vX.Y.Z tag, local or on origin: gh makes its tag on GitHub, so the local list can lag."""
    try:
        remote = [
            line.split("refs/tags/")[-1] for line in git(repo, "ls-remote", "--tags", "origin", "v*").splitlines()
        ]
    except subprocess.TimeoutExpired:
        remote = []
    tags = git(repo, "tag", "-l", "v*").split() + remote
    return [tuple(map(int, v.groups())) for t in tags if (v := VERSION.fullmatch(t))]


def problem(repo, name):
    """Why this tag must not be made, or None."""
    if not name.startswith("v") or Path(git(repo, "rev-parse", "--show-toplevel").strip() or "/") != REPO:
        return None
    if not (m := VERSION.fullmatch(name)):
        return f"{name}: release tags are vMAJOR.MINOR.PATCH, such as v0.21.0."
    earlier = released(repo)
    if earlier and tuple(map(int, m.groups())) <= max(earlier):
        return f"{name} is not above the last release, v%d.%d.%d." % max(earlier)
    return None


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    command = event.get("tool_input", {}).get("command", "")
    if "tag" not in command and "release" not in command:
        return 0
    problems = [p for repo, name in created_tags(command, event.get("cwd") or ".") if (p := problem(repo, name))]
    if not problems:
        return 0
    print("\n".join(problems), file=sys.stderr)
    print("Pick the version with the release skill (.claude/skills/release/SKILL.md) first.", file=sys.stderr)
    return 2


sys.exit(main())
