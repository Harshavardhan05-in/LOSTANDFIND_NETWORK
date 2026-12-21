"""
Offline / CLI maintenance utility to backfill MobileCLIP-S0 embeddings
for active reports containing missing or legacy handcrafted embeddings.

Usage (from backend/ directory):
    python -m scripts.migrate_visual_embeddings --batch-size 25 --max-items 200
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from app.core.database import async_session_factory
from app.services.visual_embedding_service import VisualEmbeddingService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


async def run_migration(batch_size: int, max_items: int | None) -> dict[str, int]:
    async with async_session_factory() as db:
        stats = await VisualEmbeddingService.backfill_incompatible_embeddings(
            db, batch_size=batch_size, max_items=max_items
        )
        logger.info(
            "MobileCLIP embedding backfill finished: scanned=%d migrated=%d failed=%d",
            stats["scanned"],
            stats["migrated"],
            stats["failed"],
        )
        return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill MobileCLIP-S0 visual embeddings.")
    parser.add_argument("--batch-size", type=int, default=25)
    parser.add_argument("--max-items", type=int, default=None)
    args = parser.parse_args()
    asyncio.run(run_migration(batch_size=args.batch_size, max_items=args.max_items))


if __name__ == "__main__":
    main()
