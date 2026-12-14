"""Unit tests for the step 4 Python modules (no database, no CDISC data)."""

import zipfile
from pathlib import Path

import pandas as pd
import pytest

from cdisc_omop.build_report import Explanation, explain_failures
from cdisc_omop.dbt_artifacts import cdm_fields_macro, fixed_concepts_seed, pg_type
from cdisc_omop.load_sdtm import prepare
from cdisc_omop.spec import load_cdm_fields, load_spec
from cdisc_omop.vocab import extract, present, release
from cdisc_omop.vocab_stub import stub_rows

REPO = Path(__file__).resolve().parents[1]
CDM_CSV = REPO / "config" / "omop" / "OMOP_CDMv5.4_Field_Level.csv"


def test_prepare_strips_text_and_blanks():
    df = pd.DataFrame({"USUBJID": [" 01-1 ", ""], "AESEQ": [1.0, float("nan")]})
    out, types = prepare(df)
    assert list(out.columns) == ["usubjid", "aeseq"]
    assert types == {"usubjid": "text", "aeseq": "double precision"}
    assert out.usubjid.tolist() == ["01-1", None]
    assert out.aeseq.tolist() == [1.0, None]


@pytest.mark.parametrize(
    "cdm, pg",
    [("integer", "integer"), ("Integer", "integer"), ("datetime", "timestamp"), ("float", "numeric"),
     ("varchar(MAX)", "text"), ("varchar(50)", "varchar(50)"), ("date", "date")],
)
def test_pg_type(cdm, pg):
    assert pg_type(cdm) == pg


def test_pg_type_unknown():
    with pytest.raises(ValueError):
        pg_type("blob")


def test_generated_dbt_files_are_current():
    """The committed macro and seed equal what `cdisc-omop spec` generates from the committed inputs."""
    macro = cdm_fields_macro(load_cdm_fields(CDM_CSV))
    assert (REPO / "dbt" / "macros" / "cdm_v54_fields.sql").read_text(encoding="utf-8") == macro
    assert '["offset", "varchar(50)", false]' in macro  # quoted in the OHDSI CSV, unquoted here
    seed = pd.read_csv(REPO / "dbt" / "seeds" / "fixed_concepts.csv", dtype=str, keep_default_na=False)
    expected = fixed_concepts_seed(load_spec(REPO / "config" / "omop_mapping.yaml")).astype(str)
    expected = expected.replace("None", "")
    pd.testing.assert_frame_equal(seed, expected.reset_index(drop=True), check_dtype=False)


def test_stub_rows_cover_fixed_concepts():
    spec = load_spec(REPO / "config" / "omop_mapping.yaml")
    rows = stub_rows(spec)
    assert len(rows) == len(spec["fixed_concepts"]) + 1  # plus concept 0
    assert rows[0][:2] == (0, "No matching concept")
    by_id = {r[0]: r for r in rows}
    assert by_id[8507][1:7] == ("MALE", "Gender", "Gender", "Gender", "S", "M")
    assert by_id[19][5] is None  # non-standard stays NULL, as in Athena


def _athena_zip(path: Path) -> None:
    tables = {
        "CONCEPT.csv": "concept_id\tconcept_name\n1\tx\n",
        "VOCABULARY.csv": "vocabulary_id\tvocabulary_name\tvocabulary_reference\tvocabulary_version\tvocabulary_concept_id\n"
                          "None\tOMOP\t\tv5.0 01-JAN-26\t0\n",
    }
    for name in ["DOMAIN", "CONCEPT_CLASS", "RELATIONSHIP", "CONCEPT_RELATIONSHIP", "CONCEPT_ANCESTOR", "CONCEPT_SYNONYM"]:
        tables[f"{name}.csv"] = "a\n"
    with zipfile.ZipFile(path, "w") as zf:
        for name, body in tables.items():
            zf.writestr(f"vocabulary_download/{name.lower()}", body)


def test_extract_and_release(tmp_path):
    z = tmp_path / "athena.zip"
    _athena_zip(z)
    d = extract(z, tmp_path / "vocab")
    assert (d / "CONCEPT.CSV").exists() or (d / "CONCEPT.csv").exists()
    for f in d.iterdir():
        f.rename(d / (f.stem.upper() + ".csv"))
    assert "drug_strength" not in present(d)  # optional
    assert release(d) == "v5.0 01-JAN-26"


def test_present_reports_missing(tmp_path):
    (tmp_path / "CONCEPT.csv").write_text("x\n")
    with pytest.raises(FileNotFoundError, match="VOCABULARY.csv"):
        present(tmp_path)


def test_explain_failures_wildcards():
    failed = pd.DataFrame([
        {"checkName": "plausibleDuringLife", "cdmTableName": "OBSERVATION", "cdmFieldName": "OBSERVATION_DATE",
         "conceptId": None, "numViolatedRows": 3, "pctViolatedRows": 0.01, "thresholdValue": 1},
        {"checkName": "fkDomain", "cdmTableName": "MEASUREMENT", "cdmFieldName": "VALUE_AS_CONCEPT_ID",
         "conceptId": None, "numViolatedRows": 1, "pctViolatedRows": 0.5, "thresholdValue": 0},
    ])
    out = explain_failures(failed, [Explanation("plausibleDuringLife", "*", "*", "source", "known")])
    assert out.status.tolist() == ["source", "UNEXPLAINED"]
    assert out.pct_violated.tolist() == [1.0, 50.0]
