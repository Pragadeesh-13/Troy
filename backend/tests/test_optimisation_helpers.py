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


def test_apply_customer_scope_sends_one_command_per_execute():
    class _PipelinedFake(_FakeRawConnection):
        def __init__(self):
            super().__init__()
            self.in_pipeline = 0
            self.pipeline_entered = 0

        def pipeline(self):
            parent = self

            class _Ctx:
                def __enter__(self_inner):
                    parent.in_pipeline += 1
                    parent.pipeline_entered += 1

                def __exit__(self_inner, exc_type, exc, tb):
                    parent.in_pipeline -= 1

            return _Ctx()

        def fetchall(self):
            return [{"table_name": "orders"}, {"table_name": "transactions"}]

    raw = _PipelinedFake()
    url = "postgresql://test-scope-pipeline"
    crm_postgres._scoped_tables.pop(url, None)
    try:
        crm_postgres._apply_customer_scope(raw, url, "usr_001")
    finally:
        crm_postgres._scoped_tables.pop(url, None)
    assert raw.pipeline_entered == 1
    # 1 schema query + 3 individual CREATE OR REPLACE TEMP VIEW statements (users, orders, transactions)
    assert len(raw.calls) == 4
    for stmt, _ in raw.calls[1:]:
        rendered = stmt.as_string(None) if hasattr(stmt, "as_string") else str(stmt)
        assert ";" not in rendered


def test_sync_stream_step_clears_buffer_and_publishes_resync():
    from app import main
    from app.live import thread_feed

    tid = "test-sync-step-thread"
    queue = thread_feed.subscribe(tid)
    main.LIVE_STREAMS[tid] = "partial intro text"
    main.LIVE_MESSAGE_IDS[tid] = "msg-1"
    try:
        main._sync_stream_step(tid)
        assert tid in main.LIVE_STREAMS
        assert main.LIVE_STREAMS[tid] == ""
        assert tid not in main.LIVE_MESSAGE_IDS
        revision, event, payload = queue.get_nowait()
        assert revision >= 1
        assert event == "resync"
        assert payload == {}
    finally:
        thread_feed.unsubscribe(tid, queue)
        main.LIVE_STREAMS.pop(tid, None)
        main.LIVE_MESSAGE_IDS.pop(tid, None)
