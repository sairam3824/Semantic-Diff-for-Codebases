from __future__ import annotations

from semdiff.matcher import classify_match, cosine_similarity, match_units
from semdiff.models import Classification, CodeUnit, MatchedPair, UnitKind


def make_unit(name: str, qualname: str, source: str, file_path: str = "src/example.py") -> CodeUnit:
    return CodeUnit(
        kind=UnitKind.FUNCTION,
        language="py",
        file_path=file_path,
        name=name,
        qualified_name=qualname,
        source=source,
        start_line=1,
        end_line=3,
    )


def test_classification_rules_cover_expected_buckets() -> None:
    unchanged = MatchedPair(make_unit("same", "same", "return 1"), make_unit("same", "same", "return 1"), 1.0)
    renamed = MatchedPair(make_unit("old_name", "old_name", "return 1"), make_unit("new_name", "new_name", "return 1 + 0"), 0.99)
    refactored = MatchedPair(make_unit("helper", "helper", "if x:\n return 1"), make_unit("helper", "helper", "return 1 if x else 0"), 0.94)
    behavior = MatchedPair(make_unit("compute", "compute", "return total"), make_unit("compute", "compute", "return total + 1"), 0.75)
    rewritten = MatchedPair(make_unit("rewrite", "rewrite", "return a"), make_unit("rewrite", "rewrite", "panic('boom')"), 0.12)

    assert classify_match(unchanged) == Classification.UNCHANGED
    assert classify_match(renamed) == Classification.RENAMED
    assert classify_match(refactored) == Classification.REFACTORED
    assert classify_match(behavior) == Classification.BEHAVIOR_CHANGED
    assert classify_match(rewritten) == Classification.REWRITTEN


def test_hungarian_matching_detects_same_file_rename() -> None:
    before = [
        make_unit("old_name", "old_name", "return 1"),
        make_unit("gone", "gone", "return 2"),
    ]
    after = [
        make_unit("new_name", "new_name", "return 1 + 0"),
        make_unit("added", "added", "return 3"),
    ]
    before_vectors = {
        before[0].cache_key: [1.0, 0.0],
        before[1].cache_key: [0.0, 1.0],
    }
    after_vectors = {
        after[0].cache_key: [0.99, 0.01],
        after[1].cache_key: [0.0, 0.0],
    }

    entries = match_units(before, after, before_vectors, after_vectors)
    classifications = {entry.unit_name: entry.classification for entry in entries}

    assert classifications["new_name"] == Classification.RENAMED
    assert classifications["gone"] == Classification.REMOVED
    assert classifications["added"] == Classification.ADDED


def test_direct_match_uses_embedding_similarity_for_changed_source() -> None:
    before = [make_unit("compute", "compute", "return total")]
    after = [make_unit("compute", "compute", "raise RuntimeError('boom')")]
    before_vectors = {before[0].cache_key: [1.0, 0.0]}
    after_vectors = {after[0].cache_key: [0.0, 1.0]}

    entries = match_units(before, after, before_vectors, after_vectors)

    assert len(entries) == 1
    assert entries[0].classification == Classification.REWRITTEN
    assert entries[0].similarity == 0.0


def test_cosine_similarity_rejects_mismatched_vector_dimensions() -> None:
    assert cosine_similarity([1.0, 0.0], [1.0]) == 0.0
