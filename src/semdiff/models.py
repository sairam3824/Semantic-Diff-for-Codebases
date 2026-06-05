from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class UnitKind(str, Enum):
    FUNCTION = "function"
    CLASS = "class"


class Classification(str, Enum):
    UNCHANGED = "UNCHANGED"
    RENAMED = "RENAMED"
    REFACTORED = "REFACTORED"
    BEHAVIOR_CHANGED = "BEHAVIOR_CHANGED"
    REWRITTEN = "REWRITTEN"
    ADDED = "ADDED"
    REMOVED = "REMOVED"


class OutputFormat(str, Enum):
    CLI = "cli"
    HTML = "html"
    JSON = "json"


@dataclass(slots=True, frozen=True)
class CodeUnit:
    kind: UnitKind
    language: str
    file_path: str
    name: str
    qualified_name: str
    source: str
    start_line: int
    end_line: int

    @property
    def cache_key(self) -> str:
        return ":".join(
            [
                self.file_path,
                self.kind.value,
                self.qualified_name,
                str(self.start_line),
                str(self.end_line),
            ]
        )

    @property
    def display_name(self) -> str:
        return f"{self.file_path}:{self.qualified_name}"

    def embedding_payload(self) -> str:
        return "\n".join(
            [
                f"language: {self.language}",
                f"kind: {self.kind.value}",
                f"path: {self.file_path}",
                f"qualified_name: {self.qualified_name}",
                "",
                self.source,
            ]
        )


@dataclass(slots=True, frozen=True)
class MatchedPair:
    before: CodeUnit
    after: CodeUnit
    similarity: float
    direct_match: bool = False


@dataclass(slots=True)
class DiffEntry:
    classification: Classification
    before: CodeUnit | None = None
    after: CodeUnit | None = None
    similarity: float | None = None
    summary: str | None = None

    @property
    def file_path(self) -> str:
        if self.after is not None:
            return self.after.file_path
        if self.before is not None:
            return self.before.file_path
        return ""

    @property
    def unit_name(self) -> str:
        if self.after is not None:
            return self.after.qualified_name
        if self.before is not None:
            return self.before.qualified_name
        return ""


@dataclass(slots=True)
class SemanticDiffResult:
    repo_root: Path
    ref1: str
    ref2: str
    sha1: str
    sha2: str
    languages: list[str]
    entries: list[DiffEntry] = field(default_factory=list)

    def grouped(self) -> dict[Classification, list[DiffEntry]]:
        groups = {classification: [] for classification in Classification}
        for entry in self.entries:
            groups[entry.classification].append(entry)
        return groups
