"""
elimu_ai.embeddings

Central embedding service for Elimu AI.

Responsibilities
----------------
- Generate embeddings
- Batch embeddings
- Normalize inputs
- Hide the underlying provider

All embedding generation should go through this file.

Never call llm.embed() directly elsewhere.
"""

from __future__ import annotations

from typing import List

from elimu_ai.llm import embed as llm_embed


# ---------------------------------------------------------
# Single Embedding
# ---------------------------------------------------------

def generate_embedding(text: str) -> List[float]:
    """
    Generate an embedding for a single piece of text.

    Returns
    -------
    list[float]
    """

    if not text:
        return []

    text = text.strip()

    if not text:
        return []

    try:

        embedding = llm_embed(text)

        return embedding or []

    except Exception:

        return []


# ---------------------------------------------------------
# Batch Embeddings
# ---------------------------------------------------------

def generate_embeddings(texts: List[str]) -> List[List[float]]:
    """
    Generate embeddings for multiple texts.

    Empty texts are skipped safely.
    """

    vectors = []

    for text in texts:

        vectors.append(generate_embedding(text))

    return vectors


# ---------------------------------------------------------
# Validation
# ---------------------------------------------------------

def embedding_available() -> bool:
    """
    Quick provider health check.
    """

    try:

        vector = generate_embedding("hello")

        return len(vector) > 0

    except Exception:

        return False


# ---------------------------------------------------------
# Similarity
# ---------------------------------------------------------

def cosine_similarity(a: List[float], b: List[float]) -> float:
    """
    Compute cosine similarity between two vectors.
    """

    if not a or not b:
        return 0.0

    if len(a) != len(b):
        return 0.0

    dot = sum(x * y for x, y in zip(a, b))

    norm_a = sum(x * x for x in a) ** 0.5

    norm_b = sum(y * y for y in b) ** 0.5

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot / (norm_a * norm_b)


# ---------------------------------------------------------
# Convenience Alias
# ---------------------------------------------------------

embed = generate_embedding
