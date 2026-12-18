from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import psycopg

from app.config import DbConfig


@contextmanager
def get_connection(cfg: DbConfig) -> Iterator[psycopg.Connection]:
    conn = psycopg.connect(cfg.to_conninfo(), autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SET TIME ZONE 'UTC';")
        yield conn
    finally:
        conn.close()
