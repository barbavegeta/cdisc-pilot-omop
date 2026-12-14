"""Tests for the OMOP mapping-specification validator (hand-written toy spec; no CDISC data)."""

import copy
from pathlib import Path

import pandas as pd
import pytest

from cdisc_omop.spec import (
    classify_variables,
    coverage_summary,
    custom_concept_counts,
    load_cdm_fields,
    load_spec,
    validate_structure,
)

REPO = Path(__file__).resolve().parents[1]
CDM_CSV = REPO / "config" / "omop" / "OMOP_CDMv5.4_Field_Level.csv"


@pytest.fixture
def cdm():
    return pd.DataFrame(
        {
            "cdmTableName": ["person", "person", "person", "death", "death"],
            "cdmFieldName": ["person_id", "gender_concept_id", "person_source_value", "person_id", "death_date"],
            "required": [True, True, False, True, True],
        }
    )


@pytest.fixture
def spec():
    return {
        "fixed_concepts": [{"concept_id": 8507}, {"concept_id": 8532}],
        "mappings": [
            {
                "table": "person",
                "source": "DM",
                "fields": [
                    {"field": "person_id", "from": ["DM.USUBJID"]},
                    {"field": "gender_concept_id", "from": ["DM.SEX"], "concepts": [8507, 8532]},
                    {"field": "person_source_value", "from": ["DM.USUBJID"]},
                ],
            }
        ],
        "no_home": [{"item": "Study day", "sources": ["*.*DY"]}, {"item": "Arms", "sources": ["DM.ARM"]}],
        "dropped": [{"sources": ["*.DOMAIN", "*.*DY"], "reason": "r"}, {"sources": ["DM.AGEU"], "reason": "years"}],
    }


@pytest.fixture
def variables():
    return pd.DataFrame(
        {
            "dataset": ["DM"] * 6 + ["AE"] * 2,
            "variable": ["USUBJID", "SEX", "DOMAIN", "DMDY", "ARM", "AGEU", "DOMAIN", "AESTDY"],
        }
    )


def test_valid_structure(spec, cdm):
    assert validate_structure(spec, cdm) == []


def test_unknown_field_and_missing_required(spec, cdm):
    bad = copy.deepcopy(spec)
    bad["mappings"][0]["fields"][1]["field"] = "sex_concept_id"
    errors = validate_structure(bad, cdm)
    assert any("person.sex_concept_id' is not in CDM" in e for e in errors)
    assert any("required fields not specified: ['gender_concept_id']" in e for e in errors)


def test_concept_must_be_fixed(spec, cdm):
    bad = copy.deepcopy(spec)
    bad["mappings"][0]["fields"][1]["concepts"].append(123)
    assert any("concept 123" in e for e in validate_structure(bad, cdm))


def test_duplicate_fixed_concept(spec, cdm):
    bad = copy.deepcopy(spec)
    bad["fixed_concepts"].append({"concept_id": 8507})
    assert any("more than once" in e for e in validate_structure(bad, cdm))


def test_coverage_precedence(spec, variables):
    cov = classify_variables(spec, variables)
    assert cov.errors == []
    status = cov.table.set_index(["dataset", "variable"]).status
    assert status["DM", "USUBJID"] == "mapped"
    assert status["DM", "ARM"] == "no home"
    assert status["DM", "AGEU"] == "dropped"
    # a no_home pattern wins over a dropped pattern
    assert status["DM", "DMDY"] == "no home"
    assert status["AE", "AESTDY"] == "no home"
    assert status["AE", "DOMAIN"] == "dropped"


def test_mapped_with_loss(spec, variables):
    s = copy.deepcopy(spec)
    s["no_home"].append({"item": "Sex terminology", "sources": ["DM.SEX"]})
    cov = classify_variables(s, variables)
    assert cov.table.set_index("variable").loc["SEX", "status"] == "mapped with loss"


def test_coverage_errors(spec, variables):
    s = copy.deepcopy(spec)
    s["dropped"].append({"sources": ["DM.SEX", "DM.SXE", "XX.*"], "reason": "r"})
    errors = classify_variables(s, variables).errors
    assert "'DM.SEX' is both mapped and dropped" in errors
    assert "'DM.SXE' is not a variable in the SDTM define.xml" in errors
    assert "pattern 'XX.*' matches no SDTM variable" in errors


def test_unaccounted_variable(spec, variables):
    more = pd.concat([variables, pd.DataFrame({"dataset": ["DM"], "variable": ["RACE"]})])
    cov = classify_variables(spec, more)
    assert "'DM.RACE' is not mapped, under no_home or dropped" in cov.errors
    assert coverage_summary(cov.table).set_index("dataset").loc["all", "unaccounted"] == 1


def test_custom_concept_counts():
    spec = {
        "custom_concepts": [
            {"group": "arms", "distinct": ["DM", ["ARMCD"]], "where": "ARMCD != 'Scrnfail'", "used_in": "x"},
            {"group": "attrs", "fixed": ["A", "B"], "used_in": "y"},
        ]
    }
    dm = pd.DataFrame({"ARMCD": ["Pbo", "Pbo", "Xan_Hi", "Scrnfail"]})
    counts = custom_concept_counts(spec, lambda ds: dm)
    assert counts.concepts.tolist() == [2, 2]


def test_project_spec_matches_cdm_v54():
    """The committed specification is valid against the official CDM v5.4 field list."""
    spec = load_spec(REPO / "config" / "omop_mapping.yaml")
    assert validate_structure(spec, load_cdm_fields(CDM_CSV)) == []
