"""The administrative switch for each registered source.

The environment decides the default. The settings table lets an
administrator turn a source on or off without a redeploy, and the
table always wins over the environment once it has an entry for a
source.

The switch only decides whether the explorer may reach a source. It
never changes what a source permits: a source that does not allow its
material to be stored locally still does not, whether the switch is on
or off.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import LegalSourceSetting, User
from backend.legal_sources.registry import (
    enabled_by_environment,
    get_source,
    list_sources,
)


async def source_overrides(db: AsyncSession) -> dict[str, bool]:
    """Return the stored switch for every source that has one."""

    rows = (
        await db.scalars(select(LegalSourceSetting)).all()
    )

    return {row.source_id: bool(row.enabled) for row in rows}


async def is_source_enabled(
    source_id: str,
    db: AsyncSession,
) -> bool:
    """Return whether a source may be reached."""

    descriptor = get_source(source_id)

    if descriptor is None:
        return False

    override = await db.scalar(
        select(LegalSourceSetting).where(
            LegalSourceSetting.source_id == descriptor.source_id
        )
    )

    if override is not None:
        return bool(override.enabled)

    return enabled_by_environment(descriptor)


async def enabled_source_ids(db: AsyncSession) -> list[str]:
    """Return the identifiers of the sources that may be reached."""

    overrides = await source_overrides(db)

    enabled: list[str] = []

    for descriptor in list_sources():
        if descriptor.source_id in overrides:
            if overrides[descriptor.source_id]:
                enabled.append(descriptor.source_id)
            continue

        if enabled_by_environment(descriptor):
            enabled.append(descriptor.source_id)

    return enabled


async def set_source_enabled(
    source_id: str,
    *,
    enabled: bool,
    user: Optional[User],
    db: AsyncSession,
) -> LegalSourceSetting:
    """Turn a source on or off and record who did it."""

    descriptor = get_source(source_id)

    if descriptor is None:
        raise LookupError(f"The source '{source_id}' is not registered.")

    setting = await db.scalar(
        select(LegalSourceSetting).where(
            LegalSourceSetting.source_id == descriptor.source_id
        )
    )

    if setting is None:
        setting = LegalSourceSetting(
            source_id=descriptor.source_id,
            enabled=enabled,
            updated_by=user.id if user else None,
        )
        db.add(setting)
    else:
        setting.enabled = enabled
        setting.updated_by = user.id if user else None

    await db.commit()
    await db.refresh(setting)

    return setting


__all__ = [
    "enabled_source_ids",
    "is_source_enabled",
    "set_source_enabled",
    "source_overrides",
]
