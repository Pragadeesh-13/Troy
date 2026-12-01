from simulator.db import get_crm_conn
from simulator.seed import SEED_USERS, seed_crm_db
from simulator.seed_extended import EXTENDED_SEED_USERS


def test_seed_crm_db_creates_all_personas(tmp_path):
    db_file = tmp_path / "crm_test.db"
    expected_users = len(SEED_USERS) + len(EXTENDED_SEED_USERS)
    res = seed_crm_db(db_path=db_file, reset=True)
    assert res["users_seeded"] == expected_users

    with get_crm_conn(db_file) as conn:
        users = conn.execute("SELECT * FROM users").fetchall()
        attempts = conn.execute("SELECT * FROM login_attempts").fetchall()
        otps = conn.execute("SELECT * FROM otp_logs").fetchall()
        sessions = conn.execute("SELECT * FROM sessions").fetchall()

    assert len(users) == expected_users
    assert len(attempts) > 0
    assert len(otps) > 0
    assert len(sessions) > 0

    # Re-seeding with reset=True remains idempotent
    res2 = seed_crm_db(db_path=db_file, reset=True)
    assert res2["users_seeded"] == expected_users
