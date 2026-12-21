import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from pgvector.psycopg import register_vector_async
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

from app.core.config import Settings
from app.domain.models import TENANT_ID_PATTERN

TENANT_ID_REGEX = re.compile(TENANT_ID_PATTERN)


def validate_tenant_id(tenant_id: str) -> str:
    """Validate tenant slug format before binding to PostgreSQL RLS session state."""
    if not TENANT_ID_REGEX.fullmatch(tenant_id):
        raise ValueError(
            "Invalid tenant_id format; expected 2-63 lowercase alphanumeric, '-' or '_' chars."
        )
    return tenant_id


_DROP_TO_RLS_ROLE_ATTR = "_citeops_drop_to_rls_role"


async def _configure_connection(conn: AsyncConnection[Any]) -> None:
    """Register pgvector codecs and detect hosted-DB RLS role-drop support once per connection."""
    await register_vector_async(conn)
    can_drop = False
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT current_user <> 'citeops_app' "
                "AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'citeops_app') "
                "AND pg_has_role(current_user, 'citeops_app', 'SET')"
            )
            row = await cur.fetchone()
            can_drop = bool(row and row[0])
    except Exception:
        can_drop = False
    finally:
        # Leave pooled connection in clean IDLE state (autocommit is False)
        await conn.commit()
    setattr(conn, _DROP_TO_RLS_ROLE_ATTR, can_drop)


def create_db_pool(settings: Settings, conninfo: str | None = None) -> AsyncConnectionPool:
    """Create an async PostgreSQL connection pool compatible with pgvector and Neon."""
    return AsyncConnectionPool(
        conninfo=conninfo or settings.database_url,
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        open=False,
        configure=_configure_connection,
        kwargs={"autocommit": False, "prepare_threshold": 0, "connect_timeout": 10},
    )


@asynccontextmanager
async def tenant_transaction(
    pool: AsyncConnectionPool,
    tenant_id: str,
) -> AsyncIterator[AsyncConnection[Any]]:
    """Open an ACID transaction with PostgreSQL RLS locked to `tenant_id`."""
    validated = validate_tenant_id(tenant_id)
    async with pool.connection() as conn:
        async with conn.transaction():
            if getattr(conn, _DROP_TO_RLS_ROLE_ATTR, False):
                await conn.execute(
                    "SELECT set_config('role', 'citeops_app', true), "
                    "set_config('app.current_tenant_id', %s, true)",
                    (validated,),
                )
            else:
                await conn.execute(
                    "SELECT set_config('app.current_tenant_id', %s, true)",
                    (validated,),
                )
            yield conn
