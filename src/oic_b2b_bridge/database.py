"""PostgreSQL access helpers."""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

_DEFAULT_DSN = "postgresql+psycopg://oic:oic_pw@localhost:5432/oic_b2b"


def get_dsn() -> str:
    return os.environ.get("OIC_DATABASE_URL", _DEFAULT_DSN)


_engine: Engine | None = None


def engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_engine(get_dsn(), future=True, pool_pre_ping=True)
    return _engine


@contextmanager
def connection() -> Iterator:
    conn = engine().connect()
    try:
        conn.execute(text("SET search_path TO b2b"))
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
