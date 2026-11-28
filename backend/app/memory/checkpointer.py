from pathlib import Path
import aiosqlite
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.config import settings


async def create_async_checkpointer(db_path: Path | None = None) -> tuple[AsyncSqliteSaver, aiosqlite.Connection]:
    """Create and initialize an AsyncSqliteSaver for LangGraph thread & interrupt persistence."""
    target = db_path or settings.checkpoint_db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(str(target))
    saver = AsyncSqliteSaver(conn)
    await saver.setup()
    return saver, conn
