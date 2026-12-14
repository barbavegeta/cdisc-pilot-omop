"""Load OHDSI Athena vocabulary files into PostgreSQL schema `vocab`.

Athena ships tab-delimited files with a .csv extension. Concept names contain literal double quotes
(5" gauze), so CSV quoting is disabled by setting the quote character to a byte that never occurs. Dates are
YYYYMMDD, which PostgreSQL parses as dates directly.

`extract` unpacks an Athena zip into data/vocab/ (gitignored: the content is licensed). The load is skipped
when the same release with identical file sizes is already loaded. DRUG_STRENGTH is optional.
"""

from __future__ import annotations

import csv
import zipfile
from pathlib import Path

import psycopg

# Column types follow OMOP CDM v5.4, with text in place of varchar(n): Athena names can exceed the official
# widths, and PostgreSQL stores text and varchar identically.
TABLES: dict[str, str] = {
    "concept": """
        concept_id integer NOT NULL, concept_name text NOT NULL, domain_id text NOT NULL,
        vocabulary_id text NOT NULL, concept_class_id text NOT NULL, standard_concept text,
        concept_code text NOT NULL, valid_start_date date NOT NULL, valid_end_date date NOT NULL,
        invalid_reason text""",
    "vocabulary": """
        vocabulary_id text NOT NULL, vocabulary_name text NOT NULL, vocabulary_reference text,
        vocabulary_version text, vocabulary_concept_id integer NOT NULL""",
    "domain": "domain_id text NOT NULL, domain_name text NOT NULL, domain_concept_id integer NOT NULL",
    "concept_class": """
        concept_class_id text NOT NULL, concept_class_name text NOT NULL,
        concept_class_concept_id integer NOT NULL""",
    "relationship": """
        relationship_id text NOT NULL, relationship_name text NOT NULL, is_hierarchical text NOT NULL,
        defines_ancestry text NOT NULL, reverse_relationship_id text NOT NULL,
        relationship_concept_id integer NOT NULL""",
    "concept_relationship": """
        concept_id_1 integer NOT NULL, concept_id_2 integer NOT NULL, relationship_id text NOT NULL,
        valid_start_date date NOT NULL, valid_end_date date NOT NULL, invalid_reason text""",
    "concept_ancestor": """
        ancestor_concept_id integer NOT NULL, descendant_concept_id integer NOT NULL,
        min_levels_of_separation integer NOT NULL, max_levels_of_separation integer NOT NULL""",
    "concept_synonym": """
        concept_id integer NOT NULL, concept_synonym_name text NOT NULL, language_concept_id integer NOT NULL""",
    "drug_strength": """
        drug_concept_id integer NOT NULL, ingredient_concept_id integer NOT NULL, amount_value numeric,
        amount_unit_concept_id integer, numerator_value numeric, numerator_unit_concept_id integer,
        denominator_value numeric, denominator_unit_concept_id integer, box_size integer,
        valid_start_date date NOT NULL, valid_end_date date NOT NULL, invalid_reason text""",
}
OPTIONAL = {"drug_strength"}

INDEXES = [
    "ALTER TABLE vocab.concept ADD PRIMARY KEY (concept_id)",
    "CREATE INDEX ON vocab.concept (vocabulary_id, concept_code)",
    "CREATE INDEX ON vocab.concept (lower(concept_name))",
    "CREATE INDEX ON vocab.concept_synonym (lower(concept_synonym_name))",
    "CREATE INDEX ON vocab.concept_relationship (concept_id_1, relationship_id)",
    "CREATE INDEX ON vocab.concept_ancestor (ancestor_concept_id)",
    "CREATE INDEX ON vocab.concept_ancestor (descendant_concept_id)",
]

COPY_OPTIONS = "(FORMAT csv, DELIMITER E'\\t', HEADER true, QUOTE E'\\x01', ENCODING 'UTF8')"
CHUNK = 8 << 20


def extract(zip_path: Path, dest: Path) -> Path:
    """Unpack the Athena CSVs from zip_path into dest (flattening any folder inside the zip)."""
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            name = Path(info.filename).name
            if info.is_dir() or not name.upper().endswith(".CSV"):
                continue
            with zf.open(info) as src, (dest / name.upper()).open("wb") as out:
                while block := src.read(CHUNK):
                    out.write(block)
    return dest


def present(vocab_dir: Path) -> list[str]:
    missing = [f"{t.upper()}.csv" for t in TABLES if t not in OPTIONAL and not (vocab_dir / f"{t.upper()}.csv").exists()]
    if missing:
        raise FileNotFoundError(f"Missing Athena files in {vocab_dir}: {', '.join(missing)}")
    return [t for t in TABLES if (vocab_dir / f"{t.upper()}.csv").exists()]


def release(vocab_dir: Path) -> str:
    """The Athena release string, from the special 'None' row of VOCABULARY.csv."""
    with (vocab_dir / "VOCABULARY.csv").open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            if row["vocabulary_id"] == "None":
                return row["vocabulary_version"]
    raise ValueError("VOCABULARY.csv has no 'None' row; not an Athena export?")


def signature(vocab_dir: Path, tables: list[str]) -> str:
    sizes = ",".join(f"{t}:{(vocab_dir / f'{t.upper()}.csv').stat().st_size}" for t in tables)
    return f"{release(vocab_dir)}|{sizes}"


def loaded_signature(conn: psycopg.Connection) -> str | None:
    conn.execute("CREATE SCHEMA IF NOT EXISTS vocab")
    conn.execute("CREATE TABLE IF NOT EXISTS vocab.load_info (signature text NOT NULL, source text NOT NULL)")
    row = conn.execute("SELECT signature FROM vocab.load_info").fetchone()
    return row[0] if row else None


def create_tables(conn: psycopg.Connection) -> None:
    # CASCADE drops the dbt vocabulary views in schema cdm that read these tables; `dbt build` recreates them.
    for table, columns in TABLES.items():
        conn.execute(f"DROP TABLE IF EXISTS vocab.{table} CASCADE")
        conn.execute(f"CREATE TABLE vocab.{table} ({columns})")


def finish(conn: psycopg.Connection, sig: str, source: str) -> None:
    for statement in INDEXES:
        conn.execute(statement)
    conn.execute("DELETE FROM vocab.load_info")
    conn.execute("INSERT INTO vocab.load_info VALUES (%s, %s)", (sig, source))


def load(conn: psycopg.Connection, vocab_dir: Path, force: bool = False) -> dict:
    tables = present(vocab_dir)
    sig = signature(vocab_dir, tables)
    info = {"release": release(vocab_dir), "signature": sig}
    if not force and loaded_signature(conn) == sig:
        conn.commit()
        return {**info, "skipped": True}
    counts = {}
    with conn.transaction():
        create_tables(conn)
        for table in tables:
            with (
                conn.cursor().copy(f"COPY vocab.{table} FROM STDIN {COPY_OPTIONS}") as copy,
                (vocab_dir / f"{table.upper()}.csv").open("rb") as fh,
            ):
                while block := fh.read(CHUNK):
                    copy.write(block)
            counts[table] = conn.execute(f"SELECT count(*) FROM vocab.{table}").fetchone()[0]
        finish(conn, sig, "athena")
    for table in TABLES:
        conn.execute(f"ANALYZE vocab.{table}")
    conn.commit()
    return {**info, "skipped": False, "rows": counts}
