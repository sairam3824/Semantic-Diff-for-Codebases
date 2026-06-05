# Semantic Diff for Codebases

`semdiff` is a Python CLI for comparing two Git refs at the function and class level. It extracts code units with Tree-sitter, embeds them locally, matches likely renames and moves, and reports whether each unit was unchanged, renamed, refactored, behavior-changing, rewritten, added, or removed.

![Semantic diff report placeholder](docs/screenshots/report-placeholder.svg)

## Features

- Supports Python, JavaScript, TypeScript, and Go.
- Compares functions and classes instead of raw line ranges.
- Uses local sentence-transformer embeddings to detect semantic similarity.
- Finds same-file renames that normal `git diff` can obscure.
- Outputs terminal tables, JSON, or a standalone HTML report.
- Supports `--fail-on` for CI and pre-push checks.
- Optionally summarizes behavior changes with Anthropic when `ANTHROPIC_API_KEY` is set.

## Requirements

- Python 3.12 or newer
- Git
- Internet access for the first install and first embedding model download

## Installation

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Check that the CLI is installed:

```bash
semdiff --help
```

## Quick Start

Compare two refs:

```bash
semdiff main feature/refactor
```

Compare the previous commit with the current commit:

```bash
semdiff HEAD~1 HEAD
```

Limit analysis to selected languages:

```bash
semdiff main HEAD --lang py,js
```

Generate JSON:

```bash
semdiff main HEAD --output json
```

Generate an HTML report:

```bash
semdiff main HEAD --output html --report-path semdiff-report.html
```

Fail when behavior-changing units are found:

```bash
semdiff main HEAD --fail-on BEHAVIOR_CHANGED
```

Install the included pre-push hook:

```bash
semdiff install-hook
```

The hook compares `HEAD` against `origin/main` and fails on `BEHAVIOR_CHANGED` entries.

## CLI Reference

```text
semdiff <ref1> <ref2> [OPTIONS]
semdiff install-hook
```

Options:

- `--lang py,js,ts,go`: comma-separated language filter.
- `--output cli|json|html`: output format. Defaults to `cli`.
- `--report-path PATH`: destination for HTML output. Defaults to `semdiff-report.html`.
- `--fail-on CLASSIFICATION`: exit non-zero when a classification appears. May be repeated or comma-separated.

Classifications:

- `UNCHANGED`: source text is identical.
- `RENAMED`: qualified name changed while semantic similarity stayed very high.
- `REFACTORED`: qualified name stayed the same and the code changed with high semantic similarity.
- `BEHAVIOR_CHANGED`: semantic similarity suggests a meaningful logic change.
- `REWRITTEN`: semantic similarity is low.
- `ADDED`: unit exists only in the newer ref.
- `REMOVED`: unit exists only in the older ref.

## Optional AI Summaries

Set an Anthropic API key to add one-sentence summaries for `BEHAVIOR_CHANGED` entries:

```bash
export ANTHROPIC_API_KEY=your_key_here
```

Without this variable, semantic diffing still works; summaries are skipped.

## How It Works

1. Resolves both Git refs to commit SHAs.
2. Reads supported files from Git objects.
3. Extracts function and class units with Tree-sitter.
4. Embeds each code unit with `BAAI/bge-small-en-v1.5`.
5. Caches embeddings in `.semdiff/cache`.
6. Matches exact units first, then uses semantic similarity for unmatched same-file units.
7. Classifies each result and renders the requested output.

## Development

Run tests:

```bash
pytest
```

Compile-check the package:

```bash
python -m compileall -q src tests
```

Project layout:

```text
src/semdiff/          Package source
src/semdiff/templates HTML report template
tests/               Unit and integration tests
tests/fixtures/      Sample repository snapshots
docs/screenshots/    README assets
```

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for the full text.
