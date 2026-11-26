"""identity models: identity.users (blueprint 11.1, 14).

This table is only *who the person is*. How they log in lives in
identity.auth_identities, and their live sessions in identity.sessions, so a
user can gain or lose a login method without touching their identity.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, LargeBinary, Text, text
from sqlalchemy.dialects.postgresql import CITEXT, UUID
from sqlalchemy.orm import Mapped, mapped_column

from rescue.platform.db import Base

# Enums are text + CHECK, so adding a value is a one-line migration (11.0).
PLATFORM_ROLES = ("member", "platform_admin")
USER_STATUSES = ("active", "suspended", "deleted")
# E.164: '+' then 8-15 digits, the first of them non-zero.
PHONE_E164_PATTERN = r"^\+[1-9][0-9]{7,14}$"


def _one_of(column: str, values: tuple[str, ...]) -> str:
    """SQL for a CHECK built from the constants above, so the two cannot drift."""
    return f"{column} in ({', '.join(repr(value) for value in values)})"


class User(Base):
    """A person: citizens, responders and admins are all rows in this table."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(f"phone_e164 ~ '{PHONE_E164_PATTERN}'", name="phone_e164"),
        CheckConstraint(_one_of("platform_role", PLATFORM_ROLES), name="platform_role"),
        CheckConstraint(_one_of("status", USER_STATUSES), name="status"),
        # Someone must be reachable: an account with neither is useless.
        CheckConstraint("email is not null or phone_e164 is not null", name="contact"),
        {"schema": "identity"},
    )

    # UUIDv7 is time-ordered, so inserts stay at the right edge of the index (11.0).
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("uuidv7()")
    )
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    # citext: 'ASHA@example.com' and 'asha@example.com' are the same account.
    email: Mapped[str | None] = mapped_column(CITEXT, unique=True)
    phone_e164: Mapped[str | None] = mapped_column(Text, unique=True)
    platform_role: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'member'")
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    locale: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'en'"))
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Required for platform_admin (blueprint 14); encrypted, never the raw secret.
    totp_secret_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    # Moved by the core.touch_updated_at() trigger, not by application code (11.0).
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
