"""
elimu_ai.scheduler

Background scheduler for Elimu AI.

Runs maintenance tasks automatically.

Examples

- refresh embeddings
- clean memory
- update vector database
- crawl new documents
- create community discussions

This file DOES NOT serve chat requests.
"""

from apscheduler.schedulers.background import BackgroundScheduler
import logging

logger = logging.getLogger("elimu_ai.scheduler")

scheduler = BackgroundScheduler()


def refresh_embeddings():
    try:
        from elimu_ai.embeddings import refresh_embeddings
        refresh_embeddings()
        logger.info("Embeddings refreshed.")
    except Exception as e:
        logger.exception(e)


def refresh_catalog():
    try:
        from elimu_ai.vector_db import refresh_database
        refresh_database()
        logger.info("Catalog refreshed.")
    except Exception as e:
        logger.exception(e)


def cleanup_memory():
    try:
        from elimu_ai.memory import cleanup_memory
        cleanup_memory()
        logger.info("Memory cleaned.")
    except Exception as e:
        logger.exception(e)


def start_scheduler():

    if scheduler.running:
        return

    scheduler.add_job(
        refresh_embeddings,
        trigger="interval",
        hours=6,
    )

    scheduler.add_job(
        refresh_catalog,
        trigger="interval",
        hours=6,
    )

    scheduler.add_job(
        cleanup_memory,
        trigger="interval",
        hours=24,
    )

    scheduler.start()

    logger.info("Scheduler started.")
