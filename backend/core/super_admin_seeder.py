from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.dependencies import SUPER_ADMIN_ROLE
from backend.core.security import hash_password, is_strong_password, password_is_in_use, verify_password
from backend.database.models import User

logger = logging.getLogger(__name__)


async def seed_super_admin(db: AsyncSession) -> None:
    """Idempotent: create or promote the super-admin account."""
    settings = get_settings()
    email = (settings.super_admin_email or "").strip().lower()
    password = settings.super_admin_password

    if not email:
        logger.warning("Super-admin seed skipped: set SUPER_ADMIN_EMAIL.")
        return

    existing: User | None = await db.scalar(
        select(User).where(User.email == email)
    )

    if existing is None:
        if not password or not is_strong_password(password):
            logger.warning("Super-admin seed skipped: set a strong SUPER_ADMIN_PASSWORD.")
            return
        if await password_is_in_use(db, password):
            logger.warning("Super-admin seed skipped: configured password must be unique.")
            return
        admin = User(
            email=email,
            password_hash=hash_password(password),
            full_name="Super Administrator",
            role=SUPER_ADMIN_ROLE,
            is_active=True,
            is_verified=True,
        )
        db.add(admin)
        await db.commit()
        logger.info("Super-admin account created: %s", email)
    else:
        changed = False
        if (existing.role or "").strip().upper() != SUPER_ADMIN_ROLE:
            existing.role = SUPER_ADMIN_ROLE
            changed = True
        if not existing.is_active:
            existing.is_active = True
            changed = True
        if not existing.is_verified:
            existing.is_verified = True
            changed = True
        if password and is_strong_password(password) and not verify_password(password, existing.password_hash):
            if await password_is_in_use(db, password, exclude_user_id=existing.id):
                logger.warning("Configured super-admin password is already assigned; password was not changed.")
            else:
                existing.password_hash = hash_password(password)
                changed = True
        if changed:
            await db.commit()
            logger.info("Super-admin account reconciled: %s", email)
        else:
            logger.debug("Super-admin account already seeded: %s", email)
