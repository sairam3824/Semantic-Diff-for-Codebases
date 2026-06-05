from __future__ import annotations

from pathlib import Path

from semdiff.embedding import EmbeddingCache, SentenceTransformerEmbedder
from semdiff.extractor import extract_units_for_ref
from semdiff.git_utils import GitRepo
from semdiff.matcher import match_units
from semdiff.models import Classification, SemanticDiffResult
from semdiff.summarizer import AnthropicSummaryClient


class SemanticDiffEngine:
    def __init__(
        self,
        repo: GitRepo,
        embedder=None,
        summarizer=None,
        cache_root: Path | None = None,
    ):
        self.repo = repo
        self.embedder = embedder or SentenceTransformerEmbedder()
        self.summarizer = summarizer or AnthropicSummaryClient()
        self.cache = EmbeddingCache(cache_root or repo.root / ".semdiff" / "cache", self.embedder)

    def diff(self, ref1: str, ref2: str, languages: list[str] | None = None) -> SemanticDiffResult:
        languages = languages or self.repo.detect_languages(ref1, ref2)
        sha1 = self.repo.resolve_ref(ref1)
        sha2 = self.repo.resolve_ref(ref2)
        before_units = extract_units_for_ref(self.repo, ref1, languages)
        after_units = extract_units_for_ref(self.repo, ref2, languages)
        before_embeddings = self.cache.get_embeddings(sha1, before_units)
        after_embeddings = self.cache.get_embeddings(sha2, after_units)
        entries = match_units(before_units, after_units, before_embeddings, after_embeddings)
        if self.summarizer is not None:
            for entry in entries:
                if (
                    entry.classification == Classification.BEHAVIOR_CHANGED
                    and entry.before is not None
                    and entry.after is not None
                ):
                    entry.summary = self.summarizer.summarize_delta(entry.before, entry.after)

        return SemanticDiffResult(
            repo_root=self.repo.root,
            ref1=ref1,
            ref2=ref2,
            sha1=sha1,
            sha2=sha2,
            languages=languages,
            entries=entries,
        )
