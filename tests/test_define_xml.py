import json
from pathlib import Path

import pytest

from cdisc_omop.define_xml import parse_define

FIX = Path(__file__).parent / "fixtures" / "define"


@pytest.fixture(scope="module")
def sdtm():
    return parse_define(FIX / "sdtm_define_v1.xml")


@pytest.fixture(scope="module")
def adam():
    return parse_define(FIX / "adam_define_v1.xml")


def test_study_level(sdtm, adam):
    s = sdtm.study.iloc[0]
    assert (s.study_oid, s.standard_name, s.standard_version, s.define_version) == (
        "TOY01", "CDISC SDTM", "3.1.2", "1.0.0",
    )
    assert adam.study.iloc[0].standard_name == "CDISC ADaM"


def test_datasets_keys_and_archive_file(sdtm):
    ds = sdtm.datasets.set_index("dataset")
    assert list(ds.index) == ["DM", "VS"]
    assert ds.loc["VS", "domain_keys"] == "STUDYID, USUBJID, VSTESTCD, VISITNUM"
    assert ds.loc["DM", "archive_file"] == "dm.xpt"
    assert ds.loc["DM", "n_variables"] == 3
    assert ds.loc["VS", "class"] == "Findings"


def test_variables_resolve_itemdefs_and_blank_comment(sdtm):
    v = sdtm.variables.set_index(["dataset", "variable"])
    assert v.loc[("DM", "SEX"), "codelist_oid"] == "SEX"
    assert v.loc[("DM", "SEX"), "origin"] == "CRF Page 5"
    assert v.loc[("DM", "USUBJID"), "comment"] is None  # Comment=" " means empty
    assert v.loc[("VS", "VSDY"), "computation_method_oid"] == "CM.DY"
    assert v.loc[("VS", "VSTESTCD"), "value_list_oid"] == "VL.VS.VSTESTCD"
    assert v.loc[("VS", "VSTESTCD"), "role"] == "TOPIC"
    # same variable name in two datasets keeps both definitions
    assert len(sdtm.variables[sdtm.variables.variable == "USUBJID"]) == 2


def test_value_level_links_to_parent(sdtm):
    vl = sdtm.value_level
    assert list(vl.value) == ["SYSBP", "DIABP"]
    assert set(vl.parent_item_oid) == {"VS.VSTESTCD"}
    # the list id survives (the leaf items' own empty value_list_oid must not overwrite it)
    assert set(vl.value_list_oid) == {"VL.VS.VSTESTCD"}
    assert vl.nested_value_list_oid.isna().all()
    assert vl.set_index("value").loc["DIABP", "display_format"] == "3."


def test_codelists_external_dictionary(sdtm):
    cl = sdtm.codelists.set_index("codelist_oid")
    assert cl.loc["AEDICT", "external_dictionary"] == "MEDDRA"
    assert cl.loc["AEDICT", "external_version"] == "8.0"
    assert cl.loc["SEX", "n_items"] == 2
    items = sdtm.codelist_items
    sex = items[items.codelist_oid == "SEX"]
    assert sex.decode.tolist() == ["Female", "Male"]
    # a trailing non-breaking space is stripped from the value and flagged
    assert sex.coded_value.tolist() == ["F", "M"]
    assert sex.coded_value_padded.tolist() == [False, True]


def test_computation_method_whitespace_collapsed(sdtm):
    assert sdtm.computation_methods.iloc[0].text == "--DTC minus RFSTDTC, plus 1 if on or after"


def test_analysis_results(adam):
    ar = adam.analysis_results
    assert len(ar) == 1
    r = ar.iloc[0]
    assert r.display_href == "csr.pdf#page=4"
    assert r.parameters == "TOT"
    assert r.analysis_variables == "ADQS.CHG"
    assert r.analysis_datasets == "ADQS"
    assert r.selection_criteria == '[ PARAMCD="TOT" ]'
    assert r.documentation == "ANCOVA of change from baseline"
    assert r.documentation_ref == "sap.pdf#page=9"
    assert r.programming_code == "proc glm; run;"


def test_rejects_other_define_versions(tmp_path):
    text = (FIX / "sdtm_define_v1.xml").read_text().replace('def:DefineVersion="1.0.0"', 'def:DefineVersion="2.0.0"')
    p = tmp_path / "d.xml"
    p.write_text(text)
    with pytest.raises(ValueError, match="not supported"):
        parse_define(p)


def test_rejects_dangling_itemref(tmp_path):
    text = (FIX / "sdtm_define_v1.xml").read_text().replace('ItemOID="DM.SEX"', 'ItemOID="DM.NOPE"')
    p = tmp_path / "d.xml"
    p.write_text(text)
    with pytest.raises(ValueError, match="no ItemDef"):
        parse_define(p)


def test_write_csv_and_json(sdtm, tmp_path):
    paths = sdtm.write(tmp_path)
    names = {p.name for p in paths}
    assert {"datasets.csv", "variables.csv", "define_dictionary.json"} <= names
    payload = json.loads((tmp_path / "define_dictionary.json").read_text())
    assert len(payload["variables"]) == 7
