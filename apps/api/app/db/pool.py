import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from typing import Any

from pgvector.psycopg import register_vector_async
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

from app.core.config import Settings
from app.core.logging import get_logger
from app.domain.models import TENANT_ID_PATTERN

logger = get_logger(__name__)
TENANT_ID_REGEX = re.compile(TENANT_ID_PATTERN)
_DROP_TO_RLS_ROLE_ATTR = "_citeops_drop_to_rls_role"


def validate_tenant_id(tenant_id: str) -> str:
    """Validate tenant slug format before binding to PostgreSQL RLS session state."""
    if not TENANT_ID_REGEX.fullmatch(tenant_id):
        raise ValueError(
            "Invalid tenant_id format; expected 2-63 lowercase alphanumeric, '-' or '_' chars."
        )
    return tenant_id


async def _configure_connection(
    conn: AsyncConnection[Any], *, strict_rls: bool = False
) -> None:
    """Register pgvector codecs and verify/enforce non-BYPASSRLS role-drop capability."""
    await register_vector_async(conn)
    can_drop = False
    has_bypass_rls = False
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT
                    (r.rolsuper OR r.rolbypassrls) AS has_bypass_rls,
                    (
                        current_user <> 'citeops_app'
                        AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'citeops_app')
                        AND pg_has_role(current_user, 'citeops_app', 'SET')
                    ) AS can_drop
                FROM pg_roles r
                WHERE r.rolname = current_user
                """
            )
            row = await cur.fetchone()
            if row is not None:
                has_bypass_rls = bool(row[0])
                can_drop = bool(row[1])
    except Exception as exc:
        logger.error("rls_role_capability_check_failed", error=str(exc))
        if strict_rls:
            raise RuntimeError("Unable to verify PostgreSQL RLS enforcement capability.") from exc
    finally:
        # Leave pooled connection in clean IDLE state (autocommit is False)
        await conn.commit()

    if has_bypass_rls and not can_drop:
        logger.error(
            "rls_bypass_privilege_detected",
            strict_rls=strict_rls,
            detail="Runtime DB role has BYPASSRLS and cannot drop to citeops_app.",
        )
        if strict_rls:
            raise RuntimeError(
                "Refusing to serve traffic with a BYPASSRLS database role that cannot drop "
                "to `citeops_app`. Apply migration 002_grant_rls_role.sql or connect as "
                "`citeops_app`."
            )

    setattr(conn, _DROP_TO_RLS_ROLE_ATTR, can_drop)


def create_db_pool(settings: Settings, conninfo: str | None = None) -> AsyncConnectionPool:
    """Create an async PostgreSQL connection pool compatible with pgvector and Neon."""
    strict_rls = settings.app_env in ("production", "staging")
    return AsyncConnectionPool(
        conninfo=conninfo or settings.database_url,
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        open=False,
        configure=partial(_configure_connection, strict_rls=strict_rls),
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
