from __future__ import annotations

from collections import defaultdict
from math import sqrt

from scipy.optimize import linear_sum_assignment

from semdiff.models import Classification, CodeUnit, DiffEntry, MatchedPair


def cosine_similarity(vector_a: list[float], vector_b: list[float]) -> float:
    if not vector_a or not vector_b or len(vector_a) != len(vector_b):
        return 0.0
    dot = sum(left * right for left, right in zip(vector_a, vector_b, strict=True))
    norm_a = sqrt(sum(value * value for value in vector_a))
    norm_b = sqrt(sum(value * value for value in vector_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def classify_match(pair: MatchedPair) -> Classification:
    before = pair.before
    after = pair.after
    if before.source == after.source:
        return Classification.UNCHANGED
    if before.qualified_name != after.qualified_name and pair.similarity > 0.95:
        return Classification.RENAMED
    if before.qualified_name == after.qualified_name and pair.similarity > 0.90:
        return Classification.REFACTORED
    if 0.5 <= pair.similarity <= 0.90:
        return Classification.BEHAVIOR_CHANGED
    return Classification.REWRITTEN


def match_units(
    before_units: list[CodeUnit],
    after_units: list[CodeUnit],
    before_embeddings: dict[str, list[float]],
    after_embeddings: dict[str, list[float]],
) -> list[DiffEntry]:
    matched_pairs: list[MatchedPair] = []
    matched_before: set[str] = set()
    matched_after: set[str] = set()

    _direct_match_by_key(
        before_units,
        after_units,
        before_embeddings,
        after_embeddings,
        matched_pairs,
        matched_before,
        matched_after,
        key_fn=lambda unit: (unit.kind.value, unit.file_path, unit.qualified_name),
    )
    _direct_match_by_key(
        before_units,
        after_units,
        before_embeddings,
        after_embeddings,
        matched_pairs,
        matched_before,
        matched_after,
        key_fn=lambda unit: (unit.kind.value, unit.qualified_name),
    )

    remaining_before = [unit for unit in before_units if unit.cache_key not in matched_before]
    remaining_after = [unit for unit in after_units if unit.cache_key not in matched_after]

    by_file_before = defaultdict(list)
    by_file_after = defaultdict(list)
    for unit in remaining_before:
        by_file_before[(unit.kind.value, unit.file_path)].append(unit)
    for unit in remaining_after:
        by_file_after[(unit.kind.value, unit.file_path)].append(unit)

    for group_key, old_group in by_file_before.items():
        new_group = by_file_after.get(group_key, [])
        if not old_group or not new_group:
            continue
        similarity_matrix: list[list[float]] = []
        for old_unit in old_group:
            row = []
            for new_unit in new_group:
                row.append(
                    cosine_similarity(
                        before_embeddings.get(old_unit.cache_key, []),
                        after_embeddings.get(new_unit.cache_key, []),
                    )
                )
            similarity_matrix.append(row)

        cost_matrix = [[1 - score for score in row] for row in similarity_matrix]
        old_indexes, new_indexes = linear_sum_assignment(cost_matrix)
        for old_index, new_index in zip(old_indexes, new_indexes, strict=True):
            similarity = similarity_matrix[old_index][new_index]
            if similarity <= 0.85:
                continue
            old_unit = old_group[old_index]
            new_unit = new_group[new_index]
            matched_before.add(old_unit.cache_key)
            matched_after.add(new_unit.cache_key)
            matched_pairs.append(
                MatchedPair(
                    before=old_unit,
                    after=new_unit,
                    similarity=similarity,
                    direct_match=False,
                )
            )

    entries: list[DiffEntry] = []
    for pair in matched_pairs:
        entries.append(
            DiffEntry(
                classification=classify_match(pair),
                before=pair.before,
                after=pair.after,
                similarity=pair.similarity,
            )
        )

    for unit in before_units:
        if unit.cache_key in matched_before:
            continue
        entries.append(DiffEntry(classification=Classification.REMOVED, before=unit))

    for unit in after_units:
        if unit.cache_key in matched_after:
            continue
        entries.append(DiffEntry(classification=Classification.ADDED, after=unit))

    return sorted(
        entries,
        key=lambda entry: (
            entry.classification.value,
            entry.file_path,
            entry.unit_name,
        ),
    )


def _direct_match_by_key(
    before_units: list[CodeUnit],
    after_units: list[CodeUnit],
    before_embeddings: dict[str, list[float]],
    after_embeddings: dict[str, list[float]],
    matched_pairs: list[MatchedPair],
    matched_before: set[str],
    matched_after: set[str],
    key_fn,
) -> None:
    before_groups = defaultdict(list)
    after_groups = defaultdict(list)
    for unit in before_units:
        if unit.cache_key in matched_before:
            continue
        before_groups[key_fn(unit)].append(unit)
    for unit in after_units:
        if unit.cache_key in matched_after:
            continue
        after_groups[key_fn(unit)].append(unit)

    for key, old_group in before_groups.items():
        new_group = after_groups.get(key, [])
        if len(old_group) != 1 or len(new_group) != 1:
            continue
        old_unit = old_group[0]
        new_unit = new_group[0]
        matched_before.add(old_unit.cache_key)
        matched_after.add(new_unit.cache_key)
        similarity = (
            1.0
            if old_unit.source == new_unit.source
            else cosine_similarity(
                before_embeddings.get(old_unit.cache_key, []),
                after_embeddings.get(new_unit.cache_key, []),
            )
        )
        matched_pairs.append(
            MatchedPair(
                before=old_unit,
                after=new_unit,
                similarity=similarity,
                direct_match=True,
            )
        )
