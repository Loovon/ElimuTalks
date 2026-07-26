"""
elimu_ai.scheduler

Background Scheduler for Elimu AI

Runs periodic maintenance tasks without affecting chat requests.

Responsibilities

- Refresh embeddings
- Refresh vector database
- Clean expired conversation memory
- Future:
    • Crawl new Elimu Library documents
    • Generate daily discussion posts
    • Generate quizzes
"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler

logger = logging.getLogger("elimu_ai.scheduler")

scheduler = BackgroundScheduler(timezone="Africa/Nairobi")


def refresh_embeddings():
    try:
        from elimu_ai.embeddings import refresh_embeddings

        refresh_embeddings()
        logger.info("Embeddings refreshed.")

    except Exception:
        logger.exception("Embedding refresh failed")


def refresh_vector_database():
    try:
        from elimu_ai.vector_db import refresh_database

        refresh_database()
        logger.info("Vector database refreshed.")

    except Exception:
        logger.exception("Vector database refresh failed")


def cleanup_memory():
    try:
        from elimu_ai.memory import cleanup_memory

        cleanup_memory()
        logger.info("Conversation memory cleaned.")

    except Exception:
        logger.exception("
