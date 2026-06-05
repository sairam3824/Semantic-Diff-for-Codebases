from __future__ import annotations

from pathlib import Path

import pytest

from semdiff.extractor import extract_units_for_ref
from semdiff.git_utils import GitRepo


def _supports_tree_sitter() -> bool:
    try:
        import tree_sitter_python  # noqa: F401
        import tree_sitter_javascript  # noqa: F401
    except ModuleNotFoundError:
        try:
            import tree_sitter_language_pack  # noqa: F401
        except ModuleNotFoundError:
            try:
                import tree_sitter_languages  # noqa: F401
            except ModuleNotFoundError:
                return False
    return True


@pytest.mark.skipif(not _supports_tree_sitter(), reason="tree-sitter backend not installed")
def test_extracts_python_and_javascript_units(git_fixture_repo: Path) -> None:
    repo = GitRepo(git_fixture_repo)
    head_sha = repo.resolve_ref("HEAD")

    python_units = extract_units_for_ref(repo, head_sha, ["py"])
    js_units = extract_units_for_ref(repo, head_sha, ["js"])

    python_names = {unit.qualified_name for unit in python_units}
    js_names = {unit.qualified_name for unit in js_units}

    assert "Greeter" in python_names
    assert "Greeter.welcome" in python_names
    assert "compute_total" in python_names
    assert "renameTarget" in js_names
    assert "helperArrow" in js_names
