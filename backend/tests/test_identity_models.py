"""The User model works against the real schema, not just matches it.

Integration test: needs the db container, the migration applied and
backend/.env, so run pytest from `backend/`. Everything happens inside one
transaction that is rolled back, so the dev database is left untouched.
"""

import asyncio
from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from rescue.modules.identity.models import User
from rescue.platform.db import dispose_engine, get_engine

OLD = datetime(2000, 1, 1, tzinfo=UTC)


async def _exercise_user_model() -> dict[str, object]:
    engine = get_engine()
    seen: dict[str, object] = {}
    try:
        async with engine.connect() as conn:
            transaction = await conn.begin()  # never committed
            try:
                async with AsyncSession(bind=conn, expire_on_commit=False) as session:
                    # updated_at is set to the past on purpose: the trigger must move it.
                    user = User(display_name="Asha", email="ASHA@Example.COM", updated_at=OLD)
                    session.add(user)
                    await session.flush()
                    seen["uuid_version"] = user.id.version
                    seen["role"] = user.platform_role
                    seen["status"] = user.status

                    # citext: the account is found whatever case the email is typed in.
                    found = await session.scalar(
                        select(User).where(User.email == "asha@example.com")
                    )
                    seen["citext_match"] = found is not None

                    user.display_name = "Asha B."
                    await session.flush()
                    await session.refresh(user)
                    seen["trigger_moved_updated_at"] = user.updated_at > OLD

                    # Neither email nor phone: the contact CHECK must refuse the row.
                    with pytest.raises(IntegrityError):
                        async with session.begin_nested():  # savepoint
                            session.add(User(display_name="Nobody"))
                            await session.flush()
                    seen["contact_check_enforced"] = True
            finally:
                await transaction.rollback()
        return seen
    finally:
        await dispose_engine()


def test_user_model_defaults_citext_trigger_and_checks() -> None:
    seen = asyncio.run(_exercise_user_model())

    assert seen["uuid_version"] == 7, "id should come from uuidv7(), not uuid4"
    assert seen["role"] == "member"
    assert seen["status"] == "active"
    assert seen["citext_match"] is True
    assert seen["trigger_moved_updated_at"] is True
    assert seen["contact_check_enforced"] is True
