from __future__ import annotations

import subprocess
from pathlib import Path


LANGUAGE_SUFFIXES = {
    ".py": "py",
    ".js": "js",
    ".jsx": "js",
    ".ts": "ts",
    ".tsx": "ts",
    ".go": "go",
}


class GitError(RuntimeError):
    """Raised when git interaction fails."""


class GitRepo:
    def __init__(self, root: Path):
        self.root = root

    @classmethod
    def discover(cls, start: Path | None = None) -> "GitRepo":
        start = start or Path.cwd()
        result = subprocess.run(
            ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise GitError("Current directory is not inside a git repository.")
        return cls(Path(result.stdout.strip()))

    def git(self, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.root), *args],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            message = result.stderr.strip() or result.stdout.strip() or "git command failed"
            raise GitError(message)
        return result.stdout

    def resolve_ref(self, ref: str) -> str:
        return self.git("rev-parse", ref).strip()

    def list_files(self, ref: str) -> list[str]:
        output = self.git("ls-tree", "-r", "--name-only", ref)
        return [line.strip() for line in output.splitlines() if line.strip()]

    def read_file(self, ref: str, file_path: str) -> str:
        return self.git("show", f"{ref}:{file_path}")

    def detect_languages(self, ref1: str, ref2: str) -> list[str]:
        detected: set[str] = set()
        for ref in (ref1, ref2):
            for file_path in self.list_files(ref):
                suffix = Path(file_path).suffix.lower()
                language = LANGUAGE_SUFFIXES.get(suffix)
                if language:
                    detected.add(language)
        return sorted(detected)

    def file_language(self, file_path: str) -> str | None:
        return LANGUAGE_SUFFIXES.get(Path(file_path).suffix.lower())
