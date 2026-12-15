"""Stub vocabulary for CI and for builds before the Athena download.

CI cannot use Athena: the content is licensed and several GB. The stub loads, into the same `vocab` tables
the Athena loader creates, only the fixed concepts of the mapping specification (config/omop_mapping.yaml),
and the concepts named in the dbt crosswalk seeds, with their real IDs, names, vocabularies, codes, domains,
classes and standard flags. Every rule that uses one of them behaves as it does with Athena. Terms without a
crosswalk row get concept 0: coverage figures from a stub build mean nothing.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import psycopg

from .vocab import create_tables, finish

VALID_FROM, VALID_TO = date(1970, 1, 1), date(2099, 12, 31)
STUB_RELEASE = "stub (concepts of config/omop_mapping.yaml and the crosswalk seeds)"


# Concept 0 is in every Athena release: the target of every field with no matching concept.
NO_MATCH = (0, "No matching concept", "Metadata", "None", "Undefined", None, "No matching concept")


def stub_rows(spec: dict) -> list[tuple]:
    rows = [(*NO_MATCH, VALID_FROM, VALID_TO, None)]
    for c in spec["fixed_concepts"]:
        rows.append(
            (
                int(c["concept_id"]), str(c["name"]), c["domain"], c["vocabulary"], c["class"],
                c["standard"] or None, str(c["code"]), VALID_FROM, VALID_TO, None,
            )
        )
    return rows


def crosswalk_rows(seed_dir: Path) -> list[tuple]:
    """The concepts of the crosswalk seeds (none while the seeds hold only their header)."""
    rows = {}
    for path in sorted(seed_dir.glob("crosswalk_*.csv")):
        with path.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if int(r["concept_id"]):
                    rows[int(r["concept_id"])] = (
                        int(r["concept_id"]), r["concept_name"], r["domain_id"], r["vocabulary_id"],
                        r["concept_class_id"], r["standard_concept"] or None, r["concept_code"],
                        VALID_FROM, VALID_TO, None,
                    )
    return list(rows.values())


def load_stub(conn: psycopg.Connection, spec: dict, seed_dir: Path | None = None) -> dict:
    rows = stub_rows(spec)
    fixed = {r[0] for r in rows}
    rows += [r for r in (crosswalk_rows(seed_dir) if seed_dir else []) if r[0] not in fixed]
    with conn.transaction():
        conn.execute("CREATE SCHEMA IF NOT EXISTS vocab")
        conn.execute("CREATE TABLE IF NOT EXISTS vocab.load_info (signature text NOT NULL, source text NOT NULL)")
        create_tables(conn)
        with conn.cursor().copy("COPY vocab.concept FROM STDIN") as copy:
            for r in rows:
                copy.write_row(r)
        vocabularies = sorted({r[3] for r in rows} - {"None"})
        with conn.cursor().copy("COPY vocab.vocabulary FROM STDIN") as copy:
            copy.write_row(("None", "OMOP Standardized Vocabularies", None, STUB_RELEASE, 0))
            for v in vocabularies:
                copy.write_row((v, v, None, "stub", 0))
        with conn.cursor().copy("COPY vocab.domain FROM STDIN") as copy:
            for d in sorted({r[2] for r in rows}):
                copy.write_row((d, d, 0))
        with conn.cursor().copy("COPY vocab.concept_class FROM STDIN") as copy:
            for k in sorted({r[4] for r in rows}):
                copy.write_row((k, k, 0))
        # as in Athena, a standard concept is its own ancestor; the stub has no other ancestry
        with conn.cursor().copy("COPY vocab.concept_ancestor FROM STDIN") as copy:
            for r in rows:
                if r[5] == "S":
                    copy.write_row((r[0], r[0], 0, 0))
        finish(conn, f"{STUB_RELEASE}|{len(rows)}", "stub")
    conn.commit()
    return {"release": STUB_RELEASE, "concepts": len(rows)}
