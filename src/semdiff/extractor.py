from __future__ import annotations

from semdiff.git_utils import GitRepo
from semdiff.languages import extract_units
from semdiff.models import CodeUnit


def extract_units_for_ref(repo: GitRepo, ref: str, languages: list[str]) -> list[CodeUnit]:
    collected: list[CodeUnit] = []
    allowed = set(languages)
    for file_path in repo.list_files(ref):
        language = repo.file_language(file_path)
        if language is None or language not in allowed:
            continue
        source = repo.read_file(ref, file_path)
        collected.extend(extract_units(language=language, file_path=file_path, source=source))
    return collected
