"""Shared database connection for the API, worker and local checks."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine


def make_engine():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    url = URL.create(
        "postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "hotpack"),
        password=os.getenv("DB_PASSWORD") or os.getenv("POSTGRES_PASSWORD") or "hotpack-local",
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "hotpack"),
    )
    return create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})


engine = make_engine()
