"""Stub vocabulary for CI and for builds before the Athena download.

CI cannot use Athena: the content is licensed and several GB. The stub loads, into the same `vocab` tables
the Athena loader creates, only the fixed concepts of the mapping specification (config/omop_mapping.yaml),
with their real IDs, names, vocabularies, codes, domains, classes and standard flags. Every rule that uses a
fixed concept therefore behaves as it does with Athena. Term matching (AE, MH, CM, LB) finds nothing in the
stub, so those records get concept 0: coverage figures from a stub build mean nothing.
"""

from __future__ import annotations

from datetime import date

import psycopg

from .vocab import create_tables, finish

VALID_FROM, VALID_TO = date(1970, 1, 1), date(2099, 12, 31)
STUB_RELEASE = "stub (fixed concepts of config/omop_mapping.yaml)"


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


def load_stub(conn: psycopg.Connection, spec: dict) -> dict:
    rows = stub_rows(spec)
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
        finish(conn, f"{STUB_RELEASE}|{len(rows)}", "stub")
    conn.commit()
    return {"release": STUB_RELEASE, "concepts": len(rows)}
