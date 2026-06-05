from __future__ import annotations

from pathlib import Path

import click

from semdiff.engine import SemanticDiffEngine
from semdiff.git_utils import GitError, GitRepo
from semdiff.languages import SUPPORTED_LANGUAGES
from semdiff.models import Classification, OutputFormat
from semdiff.reporting import render_result


def create_engine(repo: GitRepo) -> SemanticDiffEngine:
    return SemanticDiffEngine(repo)


def _parse_languages(value: str | None) -> list[str] | None:
    if not value:
        return None
    languages = [item.strip().lower() for item in value.split(",") if item.strip()]
    unknown = sorted(set(languages) - set(SUPPORTED_LANGUAGES))
    if unknown:
        valid = ", ".join(sorted(SUPPORTED_LANGUAGES))
        raise click.BadParameter(
            f"unknown language {', '.join(unknown)!r}. Expected one of: {valid}",
            param_hint="--lang",
        )
    return languages


def _parse_fail_on(values: tuple[str, ...]) -> set[Classification]:
    selected: set[Classification] = set()
    for value in values:
        for piece in value.split(","):
            normalized = piece.strip().upper()
            if not normalized:
                continue
            try:
                selected.add(Classification[normalized])
            except KeyError as exc:
                valid = ", ".join(item.value for item in Classification)
                raise click.BadParameter(
                    f"unknown classification {piece!r}. Expected one of: {valid}",
                    param_hint="--fail-on",
                ) from exc
    return selected


@click.command()
@click.argument("ref1", required=False)
@click.argument("ref2", required=False)
@click.option("--lang", "lang_filter", help="Comma-separated language list: py,js,ts,go.")
@click.option(
    "--output",
    "output_format",
    type=click.Choice([item.value for item in OutputFormat]),
    default=OutputFormat.CLI.value,
    show_default=True,
)
@click.option(
    "--fail-on",
    "fail_on",
    multiple=True,
    help="Exit non-zero when one of these classifications is present.",
)
@click.option(
    "--report-path",
    type=click.Path(path_type=Path, dir_okay=False),
    default=Path("semdiff-report.html"),
    show_default=True,
    help="File path for HTML output.",
)
def main(
    ref1: str | None,
    ref2: str | None,
    lang_filter: str | None,
    output_format: str,
    fail_on: tuple[str, ...],
    report_path: Path,
) -> None:
    """Produce semantic diffs between two git refs."""

    if ref1 == "install-hook":
        _install_hook("origin/main")
        return

    if not ref1 or not ref2:
        raise click.UsageError(
            "Provide two git refs, for example: semdiff HEAD origin/main, or use: semdiff install-hook"
        )

    failure_targets = _parse_fail_on(fail_on)

    try:
        repo = GitRepo.discover()
        engine = create_engine(repo)
        result = engine.diff(ref1=ref1, ref2=ref2, languages=_parse_languages(lang_filter))
        rendered = render_result(result, OutputFormat(output_format), report_path=report_path)
        click.echo(rendered)
        if failure_targets and any(entry.classification in failure_targets for entry in result.entries):
            raise click.ClickException(
                "Diff contains one of the requested fail-on classifications: "
                + ", ".join(sorted(item.value for item in failure_targets))
            )
    except GitError as exc:
        raise click.ClickException(str(exc)) from exc


def _install_hook(target_ref: str) -> None:
    try:
        repo = GitRepo.discover()
    except GitError as exc:
        raise click.ClickException(str(exc)) from exc

    hooks_dir = repo.root / ".git" / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_path = hooks_dir / "pre-push"
    backup_path = hooks_dir / "pre-push.semdiff.bak"
    if hook_path.exists() and "semdiff HEAD" not in hook_path.read_text():
        backup_path.write_text(hook_path.read_text())

    script = "\n".join(
        [
            "#!/bin/sh",
            "set -eu",
            f"semdiff HEAD {target_ref} --output cli --fail-on BEHAVIOR_CHANGED",
            "",
        ]
    )
    hook_path.write_text(script)
    hook_path.chmod(0o755)
    click.echo(f"Installed pre-push hook at {hook_path}")
