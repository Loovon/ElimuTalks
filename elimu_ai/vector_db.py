"""
elimu_ai.vector_db

Central interface for ChromaDB.

Responsibilities
----------------
- Open the Chroma database
- Create collections
- Query collections
- Add documents
- Delete documents
- Hide all Chroma logic from the rest of the project
"""

from pathlib import Path

import chromadb

# -------------------------------------------------------------------
# Database Location
# -------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

CHROMA_PATH = BASE_DIR / "chroma_db"

COLLECTION_NAME = "elimu_library"

# -------------------------------------------------------------------
# Singleton Client
# -------------------------------------------------------------------

_client = None
_collection = None


# -------------------------------------------------------------------
# Client
# -------------------------------------------------------------------

def get_client():
    """
    Returns the Chroma Persistent Client.
    """

    global _client

    if _client is None:

        _client = chromadb.PersistentClient(
            path=str(CHROMA_PATH)
        )

    return _client


# -------------------------------------------------------------------
# Collection
# -------------------------------------------------------------------

def get_collection():

    global _collection

    if _collection is not None:
        return _collection

    client = get_client()

    try:

        _collection = client.get_collection(
            COLLECTION_NAME
        )

    except Exception:

        _collection = client.create_collection(
            COLLECTION_NAME
        )

    return _collection


# -------------------------------------------------------------------
# Query
# -------------------------------------------------------------------

def query(
    embedding,
    top_k=5,
):

    collection = get_collection()

    return collection.query(
        query_embeddings=[embedding],
        n_results=top_k,
    )


# -------------------------------------------------------------------
# Insert
# -------------------------------------------------------------------

def add_documents(
    ids,
    documents,
    embeddings,
    metadatas=None,
):

    collection = get_collection()

    collection.add(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )


# -------------------------------------------------------------------
# Update
# -------------------------------------------------------------------

def update_documents(
    ids,
    documents=None,
    embeddings=None,
    metadatas=None,
):

    collection = get_collection()

    collection.update(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )


# -------------------------------------------------------------------
# Delete
# -------------------------------------------------------------------

def delete_documents(ids):

    collection = get_collection()

    collection.delete(ids=ids)


# -------------------------------------------------------------------
# Count
# -------------------------------------------------------------------

def count():

    return get_collection().count()


# -------------------------------------------------------------------
# Peek
# -------------------------------------------------------------------

def peek(limit=5):

    return get_collection().peek(limit)


# -------------------------------------------------------------------
# Exists
# -------------------------------------------------------------------

def exists():

    try:

        return count() > 0

    except Exception:

        return False
