"""Text embeddings for knowledge search, computed inside this deployment (PRD B-11; design 15 Nov: local only).

  local - fastembed with a small ONNX model (BAAI/bge-small-en-v1.5, 384 dimensions). The model downloads once on
          first use; air-gapped deployments copy it into the fastembed cache beforehand.
  hash  - feature hashing of words and word pairs into 384 dimensions. Deterministic and offline; used by tests and
          development machines without the model. Quality is keyword-like.

Vectors are unit length, so cosine similarity is a dot product.
"""

from __future__ import annotations

import hashlib
import math
import re
import threading
from typing import Sequence

from ..config import get_settings

DIMENSIONS = 384
_WORD = re.compile(r"[a-z0-9]+")
_model = None
_lock = threading.Lock()


def model_name() -> str:
    s = get_settings()
    return "hash-384" if s.knowledge_embeddings == "hash" else s.knowledge_embedding_model


def _normalise(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [float(x) / norm for x in vector]


def _hash_embed(text: str) -> list[float]:
    words = [w for w in _WORD.findall(text.lower()) if len(w) > 1]
    vector = [0.0] * DIMENSIONS
    for feature in words + [f"{a} {b}" for a, b in zip(words, words[1:])]:
        digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % DIMENSIONS
        vector[index] += 1.0 if digest[4] & 1 else -1.0
    return _normalise(vector)


def _local_model():
    global _model
    with _lock:
        if _model is None:
            try:
                from fastembed import TextEmbedding
            except ImportError as error:  # pragma: no cover - depends on the deployment
                raise RuntimeError("The local embedding model is not installed (fastembed). Run `uv sync` in apps/api, "
                                   "or set KNOWLEDGE_EMBEDDINGS=hash for development.") from error
            settings = get_settings()
            _model = TextEmbedding(model_name=settings.knowledge_embedding_model,
                                   cache_dir=settings.knowledge_model_cache_dir or None)
        return _model


def embed(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    if get_settings().knowledge_embeddings == "hash":
        return [_hash_embed(t) for t in texts]
    return [_normalise(list(v)) for v in _local_model().embed(texts)]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    return float(sum(x * y for x, y in zip(a, b)))
