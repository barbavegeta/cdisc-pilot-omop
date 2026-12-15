"""Step 4 report: the OMOP build, its dbt tests and the OHDSI DataQualityDashboard results (aggregates only).

Reads the database built by `cdisc-omop dbt build`, dbt's run_results.json and the DQD summary written by
R/run_dqd.R (data/derived/dqd/dqd_results.json), and writes reports/step4_build.md plus reports/step4/*.csv. Every failed DQD check must have an
entry in config/dqd_explanations.yaml (matched on check name, table, field and, where given, concept; '*' as a wildcard); an
unexplained failure stops the report, as an unexplained ADaM difference stops step 2.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import psycopg
import yaml

from .spec import _md

CDM_TABLES = [
    "person", "observation_period", "visit_occurrence", "condition_occurrence", "procedure_occurrence", "drug_exposure",
    "measurement", "observation", "death", "condition_era", "drug_era", "location", "care_site", "fact_relationship", "episode", "episode_event",
    "cdm_source", "metadata",
]

SDTM_RECORDS = """
with src as (
    select 'DM' as sdtm_domain, count(*) as source_records from sdtm.dm
    union all select 'SV', count(*) from sdtm.sv
    union all select 'AE', count(*) from sdtm.ae
    union all select 'MH', count(*) from sdtm.mh
    union all select 'CM', count(*) from sdtm.cm
    union all select 'EX', count(*) from sdtm.ex
    union all select 'LB', count(*) from sdtm.lb
    union all select 'VS', count(*) from sdtm.vs
    union all select 'QS', count(*) from sdtm.qs
    union all select 'SC', count(*) from sdtm.sc
    union all select 'DS', count(*) from sdtm.ds
    union all select 'SE', count(*) from sdtm.se
    union all select 'SUPPDS', count(*) from sdtm.suppds
),
loaded as (
    select sdtm_domain, count(distinct (usubjid, coalesce(seq, -1))) as records_loaded,
           count(*) as omop_rows,
           count(*) filter (where start_imputed) as rows_with_completed_start,
           count(*) filter (where end_imputed) as rows_with_completed_end
    from lineage.record_lineage
    group by sdtm_domain
)
select s.sdtm_domain, s.source_records, coalesce(l.records_loaded, 0) as records_loaded,
       coalesce(l.omop_rows, 0) as omop_rows, coalesce(l.rows_with_completed_start, 0) as rows_with_completed_start,
       coalesce(l.rows_with_completed_end, 0) as rows_with_completed_end
from src as s left join loaded as l using (sdtm_domain)
order by s.sdtm_domain
"""


# How the reviewed crosswalks reached their targets: terms and the records that use them (no term text).
CROSSWALK = """
with used as (
    select 'AE and MH terms (SNOMED)' as crosswalk, upper(aedecod) as term from sdtm.ae
    union all select 'AE and MH terms (SNOMED)', upper(coalesce(mhdecod, mhterm)) from sdtm.mh
    union all select 'CM drug names (RxNorm)', upper(coalesce(nullif(cmdecod, 'UNCODED'), cmtrt))
    from sdtm.cm where cmstdtc is not null
),
targets as (
    select 'AE and MH terms (SNOMED)' as crosswalk, upper(term) as term, method, note from ref.crosswalk_condition_terms
    union all select 'CM drug names (RxNorm)', upper(term), method, note from ref.crosswalk_drug_terms
)
select u.crosswalk,
       coalesce(t.method || case when t.note like 'broader%' then ', broader concept' else '' end, 'no crosswalk row') as method,
       count(distinct u.term) as terms, count(*) as records
from used as u left join targets as t using (crosswalk, term)
group by 1, 2 order by 1, records desc
"""


# Why source records have no OMOP row (counts come from the query; rules from config/omop_mapping.yaml).
NOT_LOADED = {
    "CM": "no start date (CMSTDTC empty)",
    "DS": "DSCAT OTHER EVENT: protocol milestones already present as visits",
    "SE": "screening, follow-up and unplanned elements: episodes cover treatment elements only",
    "SV": "none: two SV records share USUBJID and VISITNUM, and both are visits",
    "VS": "VSSTAT NOT DONE (no result)",
}


@dataclass
class Explanation:
    check: str
    table: str
    field: str
    status: str
    text: str
    concept_id: int | None = None

    def matches(self, row: pd.Series) -> bool:
        def ok(pattern: str, value) -> bool:
            return pattern == "*" or str(pattern).lower() == str("" if pd.isna(value) else value).lower()

        return ok(self.check, row.checkName) and ok(self.table, row.cdmTableName) and ok(self.field, row.cdmFieldName) and (
            self.concept_id is None or (not pd.isna(row.get("conceptId")) and int(row.conceptId) == self.concept_id))


def load_explanations(path: Path) -> list[Explanation]:
    if not path.exists():
        return []
    entries = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    return [Explanation(e["check"], e.get("table", "*"), e.get("field", "*"), e["status"],
                        " ".join(e["explanation"].split()), e.get("concept_id")) for e in entries]


def explain_failures(failed: pd.DataFrame, explanations: list[Explanation]) -> pd.DataFrame:
    rows = []
    for _, r in failed.iterrows():
        e = next((x for x in explanations if x.matches(r)), None)
        rows.append({
            "check": r.checkName, "table": r.cdmTableName, "field": "" if pd.isna(r.cdmFieldName) else r.cdmFieldName,
            "concept_id": "" if pd.isna(r.get("conceptId")) else int(r.conceptId),
            "violated_rows": int(r.numViolatedRows) if not pd.isna(r.numViolatedRows) else None,
            "pct_violated": round(100 * float(r.pctViolatedRows), 2) if not pd.isna(r.pctViolatedRows) else None,
            "threshold_pct": r.thresholdValue,
            "status": e.status if e else "UNEXPLAINED",
            "explanation": e.text if e else "",
        })
    return pd.DataFrame(rows)


def query(conn: psycopg.Connection, sql: str) -> pd.DataFrame:
    cur = conn.execute(sql)
    return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])


def dbt_test_summary(run_results: Path) -> pd.DataFrame:
    if not run_results.exists():
        return pd.DataFrame(columns=["resource", "status", "count"])
    res = json.loads(run_results.read_text())["results"]
    df = pd.DataFrame([{"resource": r["unique_id"].split(".")[0], "status": r["status"]} for r in res])
    return df.groupby(["resource", "status"]).size().reset_index(name="count")


DQD_COLUMNS = [
    "checkId", "checkName", "checkLevel", "category", "subcategory", "context", "cdmTableName", "cdmFieldName",
    "conceptId", "unitConceptId", "numViolatedRows", "pctViolatedRows", "numDenominatorRows", "thresholdValue",
    "failed", "passed", "isError", "notApplicable", "notApplicableReason", "error",
]


def dqd_checks(json_path: Path) -> pd.DataFrame:
    """One row per executed DQD check (aggregate counts; the SQL text is left out)."""
    if not json_path.exists():
        return pd.DataFrame()
    results = json.loads(json_path.read_text(encoding="utf-8"))["CheckResults"]
    df = pd.DataFrame(results)
    for c in DQD_COLUMNS:
        if c not in df.columns:
            df[c] = None
    df = df[DQD_COLUMNS].copy()
    df["error"] = df["error"].fillna("").astype(str).str.replace(r"\s+", " ", regex=True).str[:300]
    for c in ["failed", "passed", "isError", "notApplicable"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    return df.sort_values("checkId").reset_index(drop=True)


def build_report(conn: psycopg.Connection, repo: Path) -> Path:
    out_dir = repo / "reports" / "step4"
    out_dir.mkdir(parents=True, exist_ok=True)

    vocab = query(conn, "select source, signature from vocab.load_info")
    vocab_source = vocab.source.iloc[0] if len(vocab) else "none"
    vocab_release = query(conn, "select vocabulary_version from cdm.vocabulary where vocabulary_id = 'None'")
    release = vocab_release.vocabulary_version.iloc[0] if len(vocab_release) else ""

    counts = query(conn, " union all ".join(
        f"select '{t}' as omop_table, count(*) as omop_rows from cdm.{t}" for t in CDM_TABLES
    ) + " union all select 'cohort', count(*) from results.cohort"
        + " union all select 'cohort_definition', count(*) from results.cohort_definition")
    records = query(conn, SDTM_RECORDS)
    records["not_loaded"] = records.source_records - records.records_loaded
    records["reason_not_loaded"] = [
        NOT_LOADED.get(d, "") if n else "" for d, n in zip(records.sdtm_domain, records.not_loaded)
    ]
    unknown = records[(records.not_loaded != 0) & (records.reason_not_loaded == "")]
    if len(unknown):
        raise SystemExit(f"SDTM records not loaded without a documented reason: {', '.join(unknown.sdtm_domain)}")
    coverage = query(conn, "select * from dq.dq_mapping_coverage order by omop_table, concept_field, sdtm_source")
    crosswalk = query(conn, CROSSWALK)
    violations = query(conn, "select * from dq.dq_violation_summary order by severity, check_name, omop_table, sdtm_source")
    unmapped = query(conn, "select * from dq.dq_unmapped_source_values order by omop_table, sdtm_source, records desc")
    tests = dbt_test_summary(repo / "dbt" / "target" / "run_results.json")

    counts.to_csv(out_dir / "table_counts.csv", index=False)
    records.to_csv(out_dir / "sdtm_records.csv", index=False)
    coverage.to_csv(out_dir / "mapping_coverage.csv", index=False)
    crosswalk.to_csv(out_dir / "crosswalk_methods.csv", index=False)
    violations.to_csv(out_dir / "date_checks.csv", index=False)
    tests.to_csv(out_dir / "dbt_tests.csv", index=False)
    unmapped_summary = unmapped.groupby(["omop_table", "sdtm_source"]).agg(
        distinct_values=("source_value", "nunique"), records=("records", "sum")).reset_index()
    unmapped_summary.to_csv(out_dir / "unmapped_summary.csv", index=False)

    dqd = dqd_checks(repo / "data" / "derived" / "dqd" / "dqd_results.json")
    if len(dqd):
        dqd.to_csv(out_dir / "dqd_checks.csv", index=False)
    failures = pd.DataFrame()
    unexplained = 0
    if len(dqd):
        failed = dqd[(dqd.failed == 1) | (dqd.get("isError", 0) == 1)]
        failures = explain_failures(failed, load_explanations(repo / "config" / "dqd_explanations.yaml"))
        failures.to_csv(out_dir / "dqd_failures.csv", index=False)
        unexplained = int((failures.status == "UNEXPLAINED").sum()) if len(failures) else 0

    lines = [
        "# Step 4: OMOP CDM build and data quality",
        "",
        "Generated by `uv run cdisc-omop build-report` from the database built by `uv run cdisc-omop dbt build` and",
        "the DataQualityDashboard run of `Rscript R/run_dqd.R`. Aggregate counts only.",
        "",
        f"- Vocabulary: {vocab_source} ({release})",
    ]
    if vocab_source == "stub":
        lines += [
            "- **Stub vocabulary**: only the fixed concepts of the specification are loaded, so AE, MH, CM and LB "
            "terms cannot be matched and stay on concept 0. Coverage and concept-level DQD results are not final.",
        ]
    lines += [
        "",
        "## 1. SDTM records carried into OMOP",
        "",
        "`records_loaded`: distinct SDTM records with at least one OMOP row (lineage table); `omop_rows` can exceed",
        "it where one record yields several rows (AE attributes, MH severity and onset, arms). Every record not",
        "loaded follows a rule of the mapping specification.",
        "",
        *_md(records, commas=True),
        "",
        "## 2. OMOP tables",
        "",
        *_md(counts, commas=True),
        "",
        "## 3. dbt build and tests",
        "",
        *_md(tests, commas=True),
        "",
        "## 4. Mapping coverage",
        "",
        "`pct_mapped`: records with a non-zero concept among records with a value in the field.",
        "",
        *_md(coverage, commas=True),
        "",
        "How the terms mapped by text reached their concepts (C5). `review`: target chosen by hand.",
        "",
        *_md(crosswalk, commas=True),
        "",
        "Unmapped source values by table and source (full list in the database, dq.dq_unmapped_source_values):",
        "",
        *_md(unmapped_summary, commas=True),
        "",
        "## 5. Date-logic checks",
        "",
        "Errors fail the dbt build; warnings are documented properties of the source or of conventions D2 and D4.",
        "",
        *(_md(violations, commas=True) if len(violations) else ["No violations."]),
        "",
        "## 6. OHDSI DataQualityDashboard",
        "",
    ]
    if len(dqd):
        n = len(dqd)
        na = int((dqd.notApplicable == 1).sum())
        failed_n = int((dqd.failed == 1).sum())
        err = int((dqd.get("isError", pd.Series(0)) == 1).sum())
        lines += [
            f"{n:,} checks executed: {n - na - failed_n - err:,} passed, {failed_n:,} failed, {na:,} not applicable, "
            f"{err:,} SQL errors. " + (f"**{unexplained} failures have no explanation yet.**" if unexplained else
                                        "Every failure is explained in `config/dqd_explanations.yaml`."),
            "",
            *(_md(failures, commas=True) if len(failures) else ["No failed checks."]),
            "",
        ]
    else:
        lines += ["Not run yet (`Rscript R/run_dqd.R`).", ""]
    out = repo / "reports" / "step4_build.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    if unexplained:
        raise SystemExit(f"{unexplained} failed DQD checks have no entry in config/dqd_explanations.yaml "
                         f"(see {out_dir / 'dqd_failures.csv'})")
    return out
