from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from core.config import DATABASE_URL

# Serialises fresh anomaly assessments against quarantine declarations so a
# judgement can never be built on references this very quarantine excludes.
QUARANTINE_LOCK = 884302


@contextmanager
def transaction():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=5) as conn:
        yield conn


def shared_lock(conn):
    conn.execute("SELECT pg_advisory_xact_lock_shared(%s)", (QUARANTINE_LOCK,))


def exclusive_lock(conn):
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (QUARANTINE_LOCK,))
