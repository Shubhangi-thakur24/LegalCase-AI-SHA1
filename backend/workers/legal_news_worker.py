"""Standalone legal news scheduler; run with `python -m backend.workers.legal_news_worker`."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete

from backend.api.legal_news import refresh_with_lock
from backend.core.config import get_settings
from backend.core.logging import configure_logging
from backend.database.models.api_request_metric import APIRequestMetric
from backend.database.session import SessionLocal


async def run() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = logging.getLogger("backend.legal_news_worker")
    interval = max(30, settings.legal_news_refresh_interval_seconds)
    delay = interval
    last_cleanup = 0.0
    logger.info("Legal news worker started; interval_seconds=%s", interval)
    while True:
        try:
            await refresh_with_lock()
            delay = interval
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("Legal news refresh failed (%s)", type(exc).__name__)
            delay = min(interval, 10 if delay >= interval else delay * 2)
        if asyncio.get_running_loop().time() - last_cleanup >= 86400:
            try:
                async with SessionLocal() as db:
                    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.api_metrics_retention_days)
                    await db.execute(delete(APIRequestMetric).where(APIRequestMetric.created_at < cutoff))
                    await db.commit()
                last_cleanup = asyncio.get_running_loop().time()
            except Exception as exc:
                logger.warning("API metric retention cleanup failed (%s)", type(exc).__name__)
        await asyncio.sleep(delay)


if __name__ == "__main__":
    asyncio.run(run())
