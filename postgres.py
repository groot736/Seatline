"""Postgres is authoritative. Redis leases absorb conflicting hold bursts."""
from contextlib import contextmanager, ExitStack
import time
import psycopg
from psycopg.rows import dict_row
import redis
from booking import Ledger, Problem, SEATS, LIMIT


class Session:
    def __init__(self, db):
        self.db = db

    def execute(self, sql, args=()):
        return self.db.execute(sql.replace("?", "%s"), args)

    def executemany(self, sql, rows):
        with self.db.cursor() as cur:
            cur.executemany(sql.replace("?", "%s"), rows)


class SharedLedger(Ledger):
    integrity_error = psycopg.IntegrityError

    def __init__(self, url, cache_url):
        self.url = url
        self.clock = time.time
        self.cache = redis.Redis.from_url(cache_url, socket_connect_timeout=1, socket_timeout=1)
        with psycopg.connect(url, connect_timeout=4) as db:
            db.execute("SELECT pg_advisory_xact_lock(73601)")
            db.execute("""CREATE TABLE IF NOT EXISTS reservations (
                token TEXT PRIMARY KEY, seats TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('held','booked','expired','released')),
                expires BIGINT NOT NULL, reference TEXT UNIQUE)""")
            db.execute("""CREATE TABLE IF NOT EXISTS claims (
                seat TEXT PRIMARY KEY, token TEXT NOT NULL REFERENCES reservations(token))""")
            db.execute("CREATE INDEX IF NOT EXISTS due ON reservations(status, expires)")
            db.execute("CREATE INDEX IF NOT EXISTS owner ON claims(token)")

    @contextmanager
    def connection(self):
        with psycopg.connect(self.url, row_factory=dict_row, connect_timeout=4,
                             autocommit=True) as db:
            with db.transaction():
                db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                yield Session(db)

    @contextmanager
    def write(self):
        with psycopg.connect(self.url, row_factory=dict_row, connect_timeout=4) as db:
            db.execute("SET LOCAL lock_timeout='4s'")
            # One lock per workshop, including confirm, cancellation and expiry.
            db.execute("SELECT pg_advisory_xact_lock(73601)")
            now = db.execute("SELECT floor(extract(epoch from clock_timestamp()))::bigint AS n").fetchone()["n"]
            db.execute("""WITH expired AS (UPDATE reservations SET status='expired'
                WHERE status='held' AND expires<=%s RETURNING token)
                DELETE FROM claims USING expired WHERE claims.token=expired.token""", (now,))
            yield Session(db), now

    @staticmethod
    def unlock(lock):
        try:
            lock.release()
        except redis.RedisError:
            pass  # TTL bounds a lost lease. A committed booking remains valid.

    def change(self, action, token, seats=None):
        with ExitStack() as stack:
            if (action == 'hold' and isinstance(seats, list) and 1 <= len(seats) <= LIMIT
                    and all(s in SEATS for s in seats)):
                for seat in sorted(set(seats)):
                    lock = self.cache.lock('seatline:hold:' + seat, timeout=8, blocking_timeout=1)
                    try:
                        if not lock.acquire():
                            raise Problem(409, 'Seat is busy. Refresh and retry.')
                        stack.callback(self.unlock, lock)
                    except redis.RedisError:
                        break  # Still serialized by Postgres if Redis is offline.
            return super().change(action, token, seats)
