#!/usr/bin/env python3
"""Choose the CI scope and required jobs from the commits supplied by GitHub Actions."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

DOC_FILES = {
    b"README.md",
    b"README.zh-CN.md",
    b"AGENTS.md",
    b".github/assets/readme-card.png",
}

SCOPE_JOBS: dict[str, list[str]] = {
    "docs": [],
    "python": ["static", "quality", "sdist", "linux", "abi3"],
    "full": ["static", "rust", "quality", "sdist", "linux", "wheels", "abi3"],
}

ZERO_SHA = "0" * 40
SHA_RE = re.compile(r"[0-9a-fA-F]{40}")


def scope_for_diff(diff: bytes) -> str:
    if not diff.endswith(b"\0"):
        return "full"
    scope = "docs"
    for path in diff[:-1].split(b"\0"):
        if (
            path in DOC_FILES
            or path.startswith(b"docs/")
            or re.fullmatch(rb"zensical[^/]*\.toml", path)
        ):
            continue
        if (
            path.startswith(b"examples/")
            or (path.startswith(b"python/") and path.endswith((b".py", b".pyi")))
            or re.fullmatch(rb"tests/[^/]*\.py", path)
        ):
            scope = "python"
        else:
            return "full"
    return scope


def _resolve_first_push_base(default_branch: str, head: str) -> str | None:
    if not default_branch:
        return None
    try:
        output = subprocess.check_output(  # noqa: S603
            [  # noqa: S607
                "git",
                "merge-base",
                f"refs/remotes/origin/{default_branch}",
                f"{head}^{{commit}}",
            ],
            text=True,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return output if SHA_RE.fullmatch(output) else None


def ci_scope() -> str:
    event = os.getenv("GITHUB_EVENT_NAME")
    ref = os.getenv("GITHUB_REF", "")
    ref_type = os.getenv("GITHUB_REF_TYPE", "")
    default_branch = os.getenv("DEFAULT_BRANCH", "main")

    if event == "workflow_dispatch" or ref_type == "tag":
        return "full"
    if event == "push":
        if ref == f"refs/heads/{default_branch}" or not ref.startswith("refs/heads/"):
            return "full"
    elif event != "pull_request":
        return "full"

    head = os.getenv("HEAD", "")
    base = os.getenv("BASE", "")
    if not SHA_RE.fullmatch(head) or head == ZERO_SHA:
        return "full"

    if event == "push" and base == ZERO_SHA:
        resolved = _resolve_first_push_base(default_branch, head)
        if resolved is None:
            return "full"
        base = resolved

    if not SHA_RE.fullmatch(base) or base == ZERO_SHA:
        return "full"

    # Include both sides of moves and any changes to the submodule pointer.
    command = [
        "git",
        "diff",
        "--name-only",
        "-z",
        "--no-renames",
        "--ignore-submodules=none",
    ]
    if event == "pull_request":
        command.append("--merge-base")
    command.extend([f"{base}^{{commit}}", f"{head}^{{commit}}", "--"])

    try:
        diff = subprocess.check_output(command)  # noqa: S603
    except (OSError, subprocess.CalledProcessError):
        return "full"
    return scope_for_diff(diff)


if __name__ == "__main__":
    scope = ci_scope()
    jobs = json.dumps(SCOPE_JOBS[scope], separators=(",", ":"))
    sys.stdout.write(f"scope={scope}\njobs={jobs}\n")
