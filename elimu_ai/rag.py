"""
elimu_ai.rag

Retrieval Augmented Generation utilities.
"""

from elimu_ai.llm import embed
from elimu_ai.vector_db import query


def retrieve_context(query_text: str, top_k: int = 5) -> str:
    """
    Retrieve relevant document chunks from ChromaDB.
    Returns one concatenated context string.
    """

    try:
        embedding = embed(query_text)

        if not embedding:
            return ""

        results = query(
            embedding=embedding,
            top_k=top_k,
        )

        docs = results.get("documents", [])

        if not docs:
            return ""

        # Chroma returns nested lists
        if isinstance(docs[0], list):
            docs = docs[0]

        return "\n\n".join(
            d.strip()
            for d in docs
            if d
        )

    except Exception:
        return ""