# config/ai_service.py
# Implements the Elimu AI RAG pipeline, connecting directly to the
# ChromaDB and Ollama instance that lives in the MyAgent project.

import chromadb
from ollama import embeddings, chat

# Absolute path to the persistent ChromaDB built by MyAgent/ingest.py
_CHROMA_PATH = r"C:\Users\Lootus\MyAgent\chroma_db"

_client = chromadb.PersistentClient(path=_CHROMA_PATH)
_collection = _client.get_collection("elimu_library")


def ask_ai(question: str) -> str:
    """
    Run a RAG query against the Elimu Library knowledge base.
    Returns the AI answer as a plain string.
    """
    try:
        question_embedding = embeddings(
            model="nomic-embed-text",
            prompt=question,
        )["embedding"]

        results = _collection.query(
            query_embeddings=[question_embedding],
            n_results=3,
        )

        context = "\n\n".join(results["documents"][0])

        prompt = (
            "You are Elimu AI, a helpful educational tutor for ElimuTalks — "
            "a Kenyan educational community focused on KCSE, CBC, and general academics.\n\n"
            f"Context from the Elimu Library:\n{context}\n\n"
            f"Question:\n{question}\n\n"
            "Answer clearly and concisely:"
        )

        response = chat(
            model="qwen2.5-coder:7b",
            messages=[{"role": "user", "content": prompt}],
        )

        return response["message"]["content"]

    except Exception as exc:  # pragma: no cover
        return f"Sorry, I couldn't process your question right now. ({exc})"
