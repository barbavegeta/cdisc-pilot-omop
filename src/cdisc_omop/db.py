"""PostgreSQL connections.

Settings come from the libpq environment variables (PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE), read
from .env when present. psycopg, psql, dbt, docker compose and the R scripts all read the same variables, so
there is one source of truth and no credentials in code.
"""

from __future__ import annotations

from pathlib import Path

import psycopg
from dotenv import load_dotenv

REPO = Path(__file__).resolve().parents[2]

# Schemas outside dbt: SDTM as loaded, and the Athena vocabulary files as loaded.
RAW_SCHEMAS = ("sdtm", "vocab")


def load_env() -> None:
    # override=False: variables already set in the shell (for example by CI) win over .env.
    load_dotenv(REPO / ".env", override=False)


def connect(**kwargs) -> psycopg.Connection:
    load_env()
    return psycopg.connect("", **kwargs)


def ensure_schemas(conn: psycopg.Connection, schemas: tuple[str, ...] = RAW_SCHEMAS) -> None:
    for s in schemas:
        conn.execute(f"CREATE SCHEMA IF NOT EXISTS {s}")
    conn.commit()
