"""
Ingest elimu_knowledge.json into Qdrant cloud (production vector DB).

Uses local Ollama nomic-embed-text to generate embeddings,
then uploads to Qdrant cloud collection.

Environment variables required:
  QDRANT_URL        https://your-cluster.qdrant.io
  QDRANT_API_KEY    your-api-key

Or pass via CLI:
  python config/ingest_knowledge_qdrant.py --url https://... --api-key xxx

Run AFTER crawling:
  python config/crawl_elimu_knowledge.py
  python config/ingest_knowledge_qdrant.py

Options:
  --collection   Qdrant collection name   (default: elimu_knowledge)
  --vector-size  Embedding dimensions     (default: 768  for nomic-embed-text)
  --batch-size   Points per batch         (default: 50)
  --reset        Delete and recreate collection
"""

import sys
import os
import json
import pathlib
import argparse
import uuid

sys.path.insert(0, r"C:\Users\Lootus\MyAgent")

KNOWLEDGE_JSON = pathlib.Path(r"C:\Users\Lootus\MyAgent\elimu_knowledge.json")

# Ensure this config/ directory is on path for the import below
_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)

# Reuse the same chunking logic as the ChromaDB script
from ingest_knowledge_chroma import chunk_article, embed


def main():
    parser = argparse.ArgumentParser(description="Ingest knowledge hub into Qdrant")
    parser.add_argument("--url",        default=os.getenv("QDRANT_URL", "https://bec088f0-2eaf-4bbb-ad5b-a93b27aaec5b.us-east-2-0.aws.cloud.qdrant.io"))
    parser.add_argument("--api-key",    default=os.getenv("QDRANT_API_KEY", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhY2Nlc3MiOiJtIiwic3ViamVjdCI6ImFwaS1rZXk6ZWJhNTUyY2YtNTgzYy00N2I1LTg4MGMtMDQwNGNkM2RjYzgyIn0.NJj_3YWuCR06jROVzG6K8nrjnaL1K2E2dn1bIEtSqJc"))
    parser.add_argument("--collection", default="elimu_knowledge")
    parser.add_argument("--vector-size",type=int, default=768)
    parser.add_argument("--batch-size", type=int, default=50)
    parser.add_argument("--reset",      action="store_true")
    args = parser.parse_args()

    if not args.url or not args.api_key:
        print("ERROR: --url and --api-key (or QDRANT_URL / QDRANT_API_KEY env vars) required")
        sys.exit(1)

    if not KNOWLEDGE_JSON.exists():
        print(f"ERROR: {KNOWLEDGE_JSON} not found.")
        print("Run: python config/crawl_elimu_knowledge.py first")
        sys.exit(1)

    try:
        from qdrant_client import QdrantClient
        from qdrant_client.http.models import (
            Distance, VectorParams, PointStruct,
            Filter, FieldCondition, MatchValue,
        )
    except ImportError:
        print("ERROR: qdrant-client not installed.")
        print("Run: pip install qdrant-client")
        sys.exit(1)

    # Connect to Qdrant
    client = QdrantClient(url=args.url, api_key=args.api_key, timeout=60)
    print(f"Connected to Qdrant: {args.url}")

    # Create or reset collection
    collections = [c.name for c in client.get_collections().collections]
    if args.reset and args.collection in collections:
        client.delete_collection(args.collection)
        collections.remove(args.collection)
        print(f"Deleted collection '{args.collection}'")

    if args.collection not in collections:
        client.create_collection(
            collection_name=args.collection,
            vectors_config=VectorParams(
                size=args.vector_size,
                distance=Distance.COSINE,
            ),
        )
        print(f"Created collection '{args.collection}' (dim={args.vector_size})")
    else:
        info = client.get_collection(args.collection)
        print(f"Collection '{args.collection}': {info.points_count} existing points")

    # Load articles
    articles = json.loads(KNOWLEDGE_JSON.read_text(encoding="utf-8"))
    print(f"Loaded {len(articles)} knowledge articles")

    # Build all chunks
    all_chunks = []
    for article in articles:
        all_chunks.extend(chunk_article(article))
    print(f"Total chunks: {len(all_chunks)}")

    # Fetch existing IDs to skip duplicates
    print("Checking existing points...")
    existing_ids = set()
    try:
        offset = None
        while True:
            result, next_offset = client.scroll(
                collection_name=args.collection,
                limit=1000,
                with_payload=False,
                with_vectors=False,
                offset=offset,
            )
            for p in result:
                existing_ids.add(p.payload.get("chunk_id", "") if p.payload else "")
            if next_offset is None:
                break
            offset = next_offset
    except Exception:
        pass  # empty collection — no existing IDs

    new_chunks = [c for c in all_chunks if c["id"] not in existing_ids]
    print(f"New chunks to add: {len(new_chunks)}")

    if not new_chunks:
        print("Nothing new to add.")
        return

    # Ingest in batches
    added = errors = 0
    batch_size = args.batch_size

    for batch_start in range(0, len(new_chunks), batch_size):
        batch = new_chunks[batch_start:batch_start + batch_size]
        points = []

        for chunk in batch:
            try:
                emb = embed(chunk["text"])
                # Qdrant needs numeric IDs — use hash of the string ID
                point_id = abs(hash(chunk["id"])) % (2**63)
                payload  = {**chunk["metadata"], "chunk_id": chunk["id"], "text": chunk["text"]}
                points.append(PointStruct(
                    id=point_id,
                    vector=emb,
                    payload=payload,
                ))
            except Exception as exc:
                print(f"  Embed error: {chunk['id']}: {exc}")
                errors += 1

        if points:
            try:
                client.upsert(
                    collection_name=args.collection,
                    points=points,
                    wait=True,
                )
                added += len(points)
            except Exception as exc:
                print(f"  Upsert error: {exc}")
                errors += len(points)

        progress = batch_start + len(batch)
        print(f"  Progress: {progress}/{len(new_chunks)} ({added} added, {errors} errors)")

    final_count = client.get_collection(args.collection).points_count
    print(f"""
Qdrant ingestion complete:
  Added:          {added}
  Errors:         {errors}
  Total in collection: {final_count}
  Collection: {args.collection}
  URL: {args.url}
""")


if __name__ == "__main__":
    main()
