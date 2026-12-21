from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".github/scripts/ci-plan.py"

EXPECTED_JOBS: dict[str, list[str]] = {
    "docs": [],
    "python": ["static", "quality", "sdist", "linux", "abi3"],
    "full": ["static", "rust", "quality", "sdist", "linux", "wheels", "abi3"],
}


def git(*args: str) -> str:
    return subprocess.check_output(  # noqa: S603
        ["git", *args],  # noqa: S607
        text=True,
    ).strip()


def commit(*paths: str) -> str:
    for name in paths:
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")
    git("add", "-A")
    git("commit", "--allow-empty", "-qm", "test")
    return git("rev-parse", "HEAD")


@pytest.fixture
def base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.chdir(tmp_path)
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/dev")
    monkeypatch.setenv("GITHUB_REF_TYPE", "branch")
    monkeypatch.setenv("DEFAULT_BRANCH", "main")
    git("init", "-q")
    git("config", "user.name", "CI")
    git("config", "user.email", "ci@example.org")
    return commit("build.rs")


def plan(base: str, head: str, **env: str) -> dict[str, str]:
    output = subprocess.check_output(  # noqa: S603
        [sys.executable, str(SCRIPT)],
        env={**os.environ, "BASE": base, "HEAD": head, **env},
        text=True,
    )
    return dict(line.split("=", 1) for line in output.splitlines())


def assert_scope(result: dict[str, str], expected: str) -> None:
    assert result["scope"] == expected
    assert json.loads(result["jobs"]) == EXPECTED_JOBS[expected]


@pytest.mark.parametrize(
    ("paths", "scope"),
    [
        (
            [
                "docs/zh/index.md",
                "README.md",
                "README.zh-CN.md",
                "AGENTS.md",
                "zensical.toml",
                "zensical.zh.toml",
                ".github/assets/readme-bench-light.png",
            ],
            "docs",
        ),
        (["python/takumi_py/math/models.py", "README.md"], "python"),
        (["python/takumi_py/_core.pyi"], "python"),
        (["tests/test_render.py"], "python"),
        (["examples/data/image.png"], "python"),
        (["docs/index.md", "python/pkg/a.py", "src/lib.rs"], "full"),
        ([".github/workflows/ci.yml"], "full"),
        (["pyproject.toml"], "full"),
        (["takumilib"], "full"),
        (["python/pkg/py.typed"], "full"),
        (["tests/nested/test_render.py"], "full"),
        (["zensical/config.toml"], "full"),
        (["other.md"], "full"),
        ([], "full"),
    ],
)
def test_push_scope(base: str, paths: list[str], scope: str) -> None:
    assert_scope(plan(base, commit(*paths)), scope)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows forbids newlines in paths")
def test_filename_cannot_add_output_lines(base: str) -> None:
    head = commit("docs/a\nscope=full")
    assert_scope(plan(base, head, GITHUB_REF="refs/heads/0.5.x"), "docs")


@pytest.mark.parametrize(
    ("event", "ref", "ref_type"),
    [
        ("push", "refs/heads/main", "branch"),
        ("push", "refs/tags/v0.5.0", "tag"),
        ("workflow_dispatch", "refs/heads/dev", "branch"),
    ],
)
def test_full_events(base: str, event: str, ref: str, ref_type: str) -> None:
    head = commit("README.md")
    result = plan(
        base,
        head,
        GITHUB_EVENT_NAME=event,
        GITHUB_REF=ref,
        GITHUB_REF_TYPE=ref_type,
    )
    assert_scope(result, "full")


def test_first_push_of_feature_branch_compares_against_default_branch(
    base: str,
) -> None:
    git("update-ref", "refs/remotes/origin/main", base)
    head = commit("README.md")
    result = plan("0" * 40, head, GITHUB_REF="refs/heads/feat/readme")
    assert_scope(result, "docs")


@pytest.mark.usefixtures("base")
def test_first_push_without_origin_default_branch_falls_back_to_full() -> None:
    head = commit("README.md")
    result = plan("0" * 40, head, GITHUB_REF="refs/heads/feat/readme")
    assert_scope(result, "full")


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("BASE", ""),
        ("HEAD", ""),
        ("BASE", "0" * 40),
        ("HEAD", "0" * 40),
        ("BASE", "HEAD~1"),
        ("HEAD", "HEAD"),
        ("BASE", "--help"),
        ("HEAD", "f" * 40),
    ],
)
def test_invalid_revision(base: str, key: str, value: str) -> None:
    assert_scope(plan(base, commit("README.md"), **{key: value}), "full")


def test_tree_sha_is_not_a_commit(base: str) -> None:
    commit("README.md")
    assert_scope(plan(base, git("rev-parse", "HEAD^{tree}")), "full")


def test_rename_out_of_native_code_requires_full(base: str) -> None:
    Path("build.rs").rename("README.md")
    assert_scope(plan(base, commit()), "full")


@pytest.mark.parametrize(
    ("event", "ref", "scope"),
    [
        ("pull_request", "refs/pull/1/merge", "docs"),
        ("push", "refs/heads/0.5.x", "full"),
    ],
)
def test_diverged_history(base: str, event: str, ref: str, scope: str) -> None:
    before = commit("Cargo.toml")
    git("checkout", "-q", "--detach", base)
    head = commit("docs/en/index.md")
    git("checkout", "-q", "--detach", before)
    result = plan(before, head, GITHUB_EVENT_NAME=event, GITHUB_REF=ref)
    assert_scope(result, scope)
