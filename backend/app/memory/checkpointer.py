from pathlib import Path
from typing import Any
import aiosqlite
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.config import settings


async def create_async_checkpointer(db_path: Path | None = None) -> tuple[Any, Any]:
    """Create and initialize a LangGraph checkpointer (PostgreSQL when DATABASE_URL is set, SQLite fallback for tests)."""
    if settings.database_url and db_path is None:
        from psycopg.rows import dict_row
        from psycopg_pool import AsyncConnectionPool
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

        pool = AsyncConnectionPool(
            conninfo=settings.database_url,
            min_size=1,
            max_size=10,
            max_idle=120,
            check=AsyncConnectionPool.check_connection,
            open=False,
            kwargs={
                "autocommit": True,
                "prepare_threshold": None,
                "row_factory": dict_row,
            },
        )
        await pool.open()
        saver = AsyncPostgresSaver(pool)
        await saver.setup()
        return saver, pool

    target = db_path or settings.checkpoint_db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(str(target))
    saver = AsyncSqliteSaver(conn)
    await saver.setup()
    return saver, conn
