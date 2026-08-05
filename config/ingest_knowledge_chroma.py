"""
Ingest elimu_knowledge.json into the local ChromaDB collection.

Adds knowledge articles as rich chunks alongside the existing catalog data.
Uses the local Ollama embedding model (nomic-embed-text).

Run AFTER crawling:
  python config/crawl_elimu_knowledge.py
  python config/ingest_knowledge_chroma.py

Options:
  --collection  ChromaDB collection name  (default: elimu_library)
  --batch-size  Docs per batch            (default: 50)
  --reset       Delete and recreate collection first
"""

import sys
import os
import json
import pathlib
import argparse

sys.path.insert(0, r"C:\Users\Lootus\MyAgent")

KNOWLEDGE_JSON = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_knowledge.json")
CHROMA_PATH    = r"C:\Users\Lootus\MyAgent\chroma_db"


def embed(text: str) -> list:
    """Generate embedding using local Ollama."""
    from ollama import embeddings
    return embeddings(model="nomic-embed-text", prompt=text[:4096])["embedding"]


def chunk_article(article: dict) -> list:
    """
    Split an article into chunks for embedding.
    Returns list of {"id": str, "text": str, "metadata": dict}

    Strategy:
    - One chunk per section (heading + paragraphs + list items)
    - One chunk for the intro (title + description + structured fields)
    - One chunk per FAQ pair
    - All chunks share the article URL and key metadata
    """
    url  = article["url"]
    slug = article["slug"]
    base_meta = {
        "url":          url,
        "slug":         slug,
        "title":        (article.get("title") or "")[:200],
        "grade":        article.get("grade", "") or "",
        "subject":      article.get("subject", "") or "",
        "doc_type":     article.get("doc_type", "") or "",
        "curriculum":   article.get("curriculum", "") or "",
        "author":       article.get("author_name", "") or "",
        "date_modified":article.get("date_modified", "") or "",
        "source":       "knowledge_hub",
    }

    chunks = []

    # Intro chunk — always first
    intro_parts = []
    if article.get("title"):
        intro_parts.append("Title: " + article["title"])
    if article.get("description"):
        intro_parts.append("Description: " + article["description"])
    for k, v in [("Grade", article.get("grade")), ("Subject", article.get("subject")),
                  ("Type", article.get("doc_type")), ("Curriculum", article.get("curriculum"))]:
        if v:
            intro_parts.append(f"{k}: {v}")
    if intro_parts:
        chunks.append({
            "id":       f"knowledge:{slug}:intro",
            "text":     "\n".join(intro_parts),
            "metadata": {**base_meta, "chunk_type": "intro"},
        })

    # Section chunks
    for i, section in enumerate(article.get("sections", [])):
        parts = []
        if section.get("heading"):
            parts.append(section["heading"])
        parts.extend(section.get("paragraphs", []))
        for item in section.get("items", []):
            parts.append("- " + item)
        text = "\n".join(parts).strip()
        if len(text) > 50:
            chunks.append({
                "id":       f"knowledge:{slug}:section:{i}",
                "text":     text,
                "metadata": {**base_meta, "chunk_type": "section",
                              "section_heading": section.get("heading", "")[:100]},
            })

    # FAQ chunks
    for i, faq in enumerate(article.get("faqs", [])):
        text = f"Q: {faq['question']}\nA: {faq['answer']}"
        if len(text) > 30:
            chunks.append({
                "id":       f"knowledge:{slug}:faq:{i}",
                "text":     text,
                "metadata": {**base_meta, "chunk_type": "faq"},
            })

    return chunks


def main():
    parser = argparse.ArgumentParser(description="Ingest knowledge hub into ChromaDB")
    parser.add_argument("--collection", default="elimu_library")
    parser.add_argument("--batch-size", type=int, default=50)
    parser.add_argument("--reset",      action="store_true")
    args = parser.parse_args()

    if not KNOWLEDGE_JSON.exists():
        print(f"ERROR: {KNOWLEDGE_JSON} not found.")
        print("Run: python config/crawl_elimu_knowledge.py first")
        sys.exit(1)

    articles = json.loads(KNOWLEDGE_JSON.read_text(encoding="utf-8"))
    print(f"Loaded {len(articles)} knowledge articles")

    import chromadb
    client = chromadb.PersistentClient(path=CHROMA_PATH)

    if args.reset:
        try:
            client.delete_collection(args.collection)
            print(f"Deleted collection '{args.collection}'")
        except Exception:
            pass

    try:
        col = client.get_collection(args.collection)
        existing_count = col.count()
        print(f"Collection '{args.collection}': {existing_count} existing docs")
    except Exception:
        col = client.create_collection(
            name=args.collection,
            metadata={"hnsw:space": "cosine"},
        )
        existing_count = 0
        print(f"Created collection '{args.collection}'")

    # Get existing IDs
    if existing_count > 0:
        existing_ids = set(col.get(include=[])["ids"])
    else:
        existing_ids = set()

    # Build all chunks
    all_chunks = []
    for article in articles:
        for chunk in chunk_article(article):
            if chunk["id"] not in existing_ids:
                all_chunks.append(chunk)

    print(f"Chunks to add: {len(all_chunks)}")
    if not all_chunks:
        print("Nothing new to add.")
        return

    # Ingest in batches
    added = skipped = errors = 0
    batch_size = args.batch_size

    for batch_start in range(0, len(all_chunks), batch_size):
        batch = all_chunks[batch_start:batch_start + batch_size]

        ids       = []
        texts     = []
        metadatas = []
        embeddings_list = []

        for chunk in batch:
            try:
                emb = embed(chunk["text"])
                ids.append(chunk["id"])
                texts.append(chunk["text"])
                metadatas.append(chunk["metadata"])
                embeddings_list.append(emb)
            except Exception as exc:
                print(f"  Embed error for {chunk['id']}: {exc}")
                errors += 1

        if ids:
            try:
                col.add(
                    ids=ids,
                    documents=texts,
                    metadatas=metadatas,
                    embeddings=embeddings_list,
                )
                added += len(ids)
            except Exception as exc:
                print(f"  Batch add error: {exc}")
                errors += len(ids)

        progress = batch_start + len(batch)
        print(f"  Progress: {progress}/{len(all_chunks)} ({added} added, {errors} errors)...")

    print(f"""
ChromaDB ingestion complete:
  Added:   {added}
  Errors:  {errors}
  Total in collection: {col.count()}
  Path: {CHROMA_PATH}
""")


if __name__ == "__main__":
    main()
