"""orgs models: core.regions (blueprint 11.1).

The table sits in the `core` schema because every module reads regions, while
`orgs` owns it (blueprint 10.3). Column names, types and index names mirror the
hand-written DDL exactly, so `alembic check` proves model and database agree.
"""

from datetime import datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import Boolean, DateTime, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from rescue.platform.db import Base


class Region(Base):
    """A city or district — the shard key every operational row carries."""

    __tablename__ = "regions"
    __table_args__ = (
        # Declared by hand so the name matches the DDL; GeoAlchemy2 would
        # otherwise invent `idx_regions_boundary`.
        Index("regions_boundary_gist", "boundary", postgresql_using="gist"),
        {"schema": "core"},
    )

    # Readable and stable, e.g. 'in-dl-delhi' — not an opaque id (blueprint 11.0).
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    timezone: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'Asia/Kolkata'")
    )
    boundary: Mapped[Any] = mapped_column(
        Geography(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    # Per-region overrides of the dispatch defaults: radii, TTLs, weights (16.3).
    dispatch_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
