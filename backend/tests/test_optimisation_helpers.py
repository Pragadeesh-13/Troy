import sqlite3

from app import crm_postgres
from app.memory.store import get_memory_conn, init_memory_db


class _FakeRawConnection:
    def __init__(self):
        self.calls = []
        self.commits = 0

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        return self

    def commit(self):
        self.commits += 1


def test_connection_execute_rewrites_sqlite_only_sql():
    raw = _FakeRawConnection()
    conn = crm_postgres.Connection(raw)
    conn.execute("UPDATE tickets SET updated_at=datetime('now') WHERE thread_id=? AND status='active'", ("t1",))
    sql, params = raw.calls[0]
    assert "CURRENT_TIMESTAMP::text" in sql
    assert "datetime('now')" not in sql
    assert "%s" in sql
    assert params == ("t1",)


def test_pool_reset_discards_temp_views_only_once_for_scoped_connection():
    raw = _FakeRawConnection()
    with crm_postgres._scoped_connections_lock:
        crm_postgres._scoped_connections.add(raw)
    crm_postgres._reset_pooled_connection(raw)
    assert raw.calls == [("DISCARD TEMP", ())]
    assert raw.commits == 1
    crm_postgres._reset_pooled_connection(raw)
    assert len(raw.calls) == 1
    assert raw.commits == 1


def test_memory_sqlite_cache_reinitializes_when_file_is_replaced(tmp_path):
    db_path = tmp_path / "memory.db"
    init_memory_db(db_path)
    db_path.unlink()
    db_path.write_bytes(b"")
    # A stale cache entry for the old inode/empty replacement must not skip schema creation.
    with get_memory_conn(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM support_tickets").fetchone()[0] == 0
    verify = sqlite3.connect(db_path)
    try:
        names = {row[0] for row in verify.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        verify.close()
    assert "customer_memories" in names
