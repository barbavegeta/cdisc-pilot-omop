"""Load the SDTM .xpt files into PostgreSQL schema `sdtm`, one table per dataset, values as submitted.

Column names are lower case. Character values are stripped and empty strings become NULL (SAS has no
character missing value); numeric values stay double precision. No other change: typing, date handling and
every mapping rule happen in dbt, where they are tested. A table sdtm.load_info records the file, its
SHA-256, encoding and row count for each dataset.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd
import psycopg

from .xpt import read_xpt


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def prepare(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    """Lower-case columns; strip character values and turn '' into None. Returns the frame and column types."""
    out = pd.DataFrame(index=df.index)
    types = {}
    for col in df.columns:
        s = df[col]
        name = col.lower()
        if pd.api.types.is_numeric_dtype(s):
            out[name] = s.astype("float64").astype(object).where(s.notna(), None)
            types[name] = "double precision"
        else:
            t = s.astype("string").str.strip()
            out[name] = t.astype(object).where(t.notna() & (t != ""), None)
            types[name] = "text"
    return out, types


def load_table(conn: psycopg.Connection, schema: str, table: str, df: pd.DataFrame, types: dict[str, str]) -> int:
    cols = ", ".join(f'"{c}" {types[c]}' for c in df.columns)
    conn.execute(f"DROP TABLE IF EXISTS {schema}.{table}")
    conn.execute(f"CREATE TABLE {schema}.{table} ({cols})")
    names = ", ".join(f'"{c}"' for c in df.columns)
    with conn.cursor().copy(f"COPY {schema}.{table} ({names}) FROM STDIN") as copy:
        for row in df.itertuples(index=False, name=None):
            copy.write_row(row)
    return len(df)


def load_sdtm(conn: psycopg.Connection, raw_dir: Path, schema: str = "sdtm") -> dict[str, int]:
    files = sorted(raw_dir.glob("*.xpt"))
    if not files:
        raise FileNotFoundError(f"no .xpt files in {raw_dir}; run 'cdisc-omop fetch' first")
    counts = {}
    with conn.transaction():
        conn.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
        conn.execute(f"DROP TABLE IF EXISTS {schema}.load_info")
        conn.execute(
            f"CREATE TABLE {schema}.load_info (dataset text PRIMARY KEY, file text NOT NULL, "
            "sha256 text NOT NULL, encoding text NOT NULL, n_rows integer NOT NULL)"
        )
        for path in files:
            data = read_xpt(path)
            df, types = prepare(data.df)
            table = path.stem.lower()
            counts[table] = load_table(conn, schema, table, df, types)
            conn.execute(
                f"INSERT INTO {schema}.load_info VALUES (%s, %s, %s, %s, %s)",
                (table, path.name, _sha256(path), data.encoding, counts[table]),
            )
    conn.commit()
    for table in counts:
        conn.execute(f"ANALYZE {schema}.{table}")
    conn.commit()
    return counts
