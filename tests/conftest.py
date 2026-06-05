from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "sample_repo"


@pytest.fixture()
def git_fixture_repo(tmp_path: Path) -> Path:
    repo_path = tmp_path / "repo"
    shutil.copytree(FIXTURE_ROOT / "base", repo_path)
    _run(["git", "init"], repo_path)
    _run(["git", "config", "user.name", "Test User"], repo_path)
    _run(["git", "config", "user.email", "test@example.com"], repo_path)
    _run(["git", "add", "."], repo_path)
    _run(["git", "commit", "-m", "base"], repo_path)

    _replace_tree(FIXTURE_ROOT / "head", repo_path)
    _run(["git", "add", "."], repo_path)
    _run(["git", "commit", "-m", "head"], repo_path)
    return repo_path


def _replace_tree(source: Path, destination: Path) -> None:
    for path in destination.iterdir():
        if path.name == ".git":
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    for path in source.rglob("*"):
        relative = path.relative_to(source)
        target = destination / relative
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def _run(command: list[str], cwd: Path) -> str:
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr or result.stdout)
    return result.stdout.strip()
