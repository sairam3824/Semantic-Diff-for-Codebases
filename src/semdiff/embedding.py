from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

import numpy as np

from semdiff.models import CodeUnit


class Embedder(Protocol):
    model_name: str

    def embed_units(self, units: list[CodeUnit]) -> dict[str, list[float]]:
        """Return vectors keyed by unit cache key."""


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5"):
        self.model_name = model_name
        self._model = None

    def _load_model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ModuleNotFoundError as exc:
                raise RuntimeError(
                    "sentence-transformers is not installed. Install project dependencies first."
                ) from exc
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed_units(self, units: list[CodeUnit]) -> dict[str, list[float]]:
        if not units:
            return {}
        model = self._load_model()
        payloads = [unit.embedding_payload() for unit in units]
        embeddings = model.encode(payloads, normalize_embeddings=True)
        vectors = np.asarray(embeddings, dtype=float)
        return {
            unit.cache_key: vector.tolist()
            for unit, vector in zip(units, vectors, strict=True)
        }


class EmbeddingCache:
    def __init__(self, cache_root: Path, embedder: Embedder):
        self.cache_root = cache_root
        self.embedder = embedder

    def _cache_path(self, commit_sha: str) -> Path:
        model_slug = self.embedder.model_name.replace("/", "__")
        return self.cache_root / model_slug / f"{commit_sha}.json"

    def get_embeddings(self, commit_sha: str, units: list[CodeUnit]) -> dict[str, list[float]]:
        cache_path = self._cache_path(commit_sha)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cached: dict[str, list[float]] = {}
        if cache_path.exists():
            cached = json.loads(cache_path.read_text())

        missing_units = [unit for unit in units if unit.cache_key not in cached]
        if missing_units:
            cached.update(self.embedder.embed_units(missing_units))
            cache_path.write_text(json.dumps(cached, indent=2, sort_keys=True))

        return {unit.cache_key: cached[unit.cache_key] for unit in units if unit.cache_key in cached}
