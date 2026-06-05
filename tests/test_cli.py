from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from semdiff.cli import main
from semdiff.models import Classification, CodeUnit, DiffEntry, SemanticDiffResult, UnitKind


class StubEmbedder:
    model_name = "stub-model"

    def embed_units(self, units: list[CodeUnit]) -> dict[str, list[float]]:
        vectors: dict[str, list[float]] = {}
        for unit in units:
            if unit.qualified_name in {"Greeter.greet", "Greeter.welcome"}:
                vectors[unit.cache_key] = [1.0, 0.0]
            elif unit.qualified_name == "helper":
                vectors[unit.cache_key] = [0.9, 0.1]
            elif unit.qualified_name == "compute_total":
                if "+ 1" in unit.source:
                    vectors[unit.cache_key] = [0.6, 0.8]
                else:
                    vectors[unit.cache_key] = [1.0, 0.0]
            else:
                vectors[unit.cache_key] = [0.0, 1.0]
        return vectors


class StubSummarizer:
    def summarize_delta(self, before: CodeUnit, after: CodeUnit) -> str | None:
        return f"{after.qualified_name} now changes runtime behavior."


def test_cli_json_output_and_fail_on(monkeypatch, git_fixture_repo: Path) -> None:
    monkeypatch.chdir(git_fixture_repo)

    before = CodeUnit(
        kind=UnitKind.FUNCTION,
        language="py",
        file_path="src/example.py",
        name="compute_total",
        qualified_name="compute_total",
        source="def compute_total(values):\n    return sum(values)\n",
        start_line=1,
        end_line=2,
    )
    after = CodeUnit(
        kind=UnitKind.FUNCTION,
        language="py",
        file_path="src/example.py",
        name="compute_total",
        qualified_name="compute_total",
        source="def compute_total(values):\n    return sum(values) + 1\n",
        start_line=1,
        end_line=2,
    )

    class StubEngine:
        def diff(self, ref1: str, ref2: str, languages=None) -> SemanticDiffResult:
            return SemanticDiffResult(
                repo_root=git_fixture_repo,
                ref1=ref1,
                ref2=ref2,
                sha1="a" * 40,
                sha2="b" * 40,
                languages=["py"],
                entries=[
                    DiffEntry(
                        classification=Classification.BEHAVIOR_CHANGED,
                        before=before,
                        after=after,
                        similarity=0.75,
                        summary="compute_total now changes runtime behavior.",
                    )
                ],
            )

    def create_stub_engine(repo):
        return StubEngine()

    monkeypatch.setattr("semdiff.cli.create_engine", create_stub_engine)
    runner = CliRunner()
    result = runner.invoke(main, ["HEAD~1", "HEAD", "--output", "json", "--fail-on", "BEHAVIOR_CHANGED"])

    assert result.exit_code != 0
    assert '"classification": "BEHAVIOR_CHANGED"' in result.output
    assert "compute_total now changes runtime behavior." in result.output


def test_install_hook_writes_expected_script(monkeypatch, git_fixture_repo: Path) -> None:
    monkeypatch.chdir(git_fixture_repo)
    runner = CliRunner()

    result = runner.invoke(main, ["install-hook"])
    hook_path = git_fixture_repo / ".git" / "hooks" / "pre-push"

    assert result.exit_code == 0
    assert hook_path.exists()
    assert "semdiff HEAD origin/main --output cli --fail-on BEHAVIOR_CHANGED" in hook_path.read_text()


def test_cli_reports_invalid_fail_on(monkeypatch, git_fixture_repo: Path) -> None:
    monkeypatch.chdir(git_fixture_repo)
    runner = CliRunner()

    result = runner.invoke(main, ["HEAD~1", "HEAD", "--fail-on", "MAYBE_CHANGED"])

    assert result.exit_code != 0
    assert "unknown classification 'MAYBE_CHANGED'" in result.output
    assert "Expected one of:" in result.output


def test_cli_reports_invalid_language(monkeypatch, git_fixture_repo: Path) -> None:
    monkeypatch.chdir(git_fixture_repo)
    runner = CliRunner()

    result = runner.invoke(main, ["HEAD~1", "HEAD", "--lang", "python"])

    assert result.exit_code != 0
    assert "unknown language 'python'" in result.output
    assert "Expected one of:" in result.output
