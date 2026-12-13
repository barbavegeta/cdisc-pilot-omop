from pathlib import Path

import pandas as pd
import pyreadstat
import pytest

from cdisc_omop.define_xml import parse_define
from cdisc_omop.inventory import (
    Inventory,
    arm_table,
    check_analysis_results,
    ct_usage,
    entity_level,
    epoch_table,
    load_vocab_table,
    n_duplicate_keys,
    placeholder_columns,
    population_table,
    run_inventory,
    se_elements_not_in_ta,
    split_keys,
    visit_table,
)
from cdisc_omop.report import md_table
from cdisc_omop.xpt import as_code_strings, read_xpt

FIX = Path(__file__).parent / "fixtures" / "define"


def test_split_keys_and_duplicates():
    assert split_keys(" STUDYID, USUBJID ,VISITNUM") == ["STUDYID", "USUBJID", "VISITNUM"]
    assert split_keys(None) == []
    df = pd.DataFrame({"A": [1, 1, 2], "B": ["x", "x", "y"]})
    assert n_duplicate_keys(df, ["A", "B"]) == 1
    assert n_duplicate_keys(df, ["A", "C"]) is None


def test_as_code_strings_formats_numbers_like_define():
    s = pd.Series([1.0, 1.2000000000000002, 101.0, float("nan")])
    assert as_code_strings(s).tolist() == ["1", "1.2", "101"]
    assert as_code_strings(pd.Series(["  Week 2", "", None])).tolist() == ["Week 2"]


def test_entity_level_sdtm_and_adam():
    vs = pd.DataFrame({"STUDYID": ["S"] * 3, "USUBJID": ["1", "1", "2"], "VSSEQ": [1, 1, 1],
                       "VISITNUM": [1.0, 2.0, 1.0], "VSTESTCD": ["SYSBP"] * 3})
    meta = pd.DataFrame({"variable": ["VSTESTCD", "VISITNUM"], "role": ["TOPIC", "TIMING"]})
    row = entity_level("sdtm", "VS", vs, {"domain_keys": "STUDYID, USUBJID, VSTESTCD, VISITNUM"}, meta)
    assert row["define_keys_duplicate_rows"] == 0
    assert row["usubjid_seq_duplicate_rows"] == 1
    assert row["topic_variable"] == "VSTESTCD"
    assert row["n_visitnum"] == 2
    adqs = pd.DataFrame({"USUBJID": ["1", "1"], "PARAMCD": ["T", "T"], "AVISIT": ["Week 8", "Week 8"],
                         "DTYPE": ["", "LOCF"], "ABLFL": ["", ""], "ANL01FL": ["Y", ""], "QSSEQ": [1, 2]})
    row = entity_level("adam", "ADQS", adqs, {"domain_keys": "USUBJID, PARAMCD, AVISIT"}, pd.DataFrame(
        columns=["variable", "role"]))
    assert row["define_keys_duplicate_rows"] == 1
    assert row["derived_rows_dtype"] == "LOCF 1"
    assert row["analysis_rows_anl01fl"] == 1
    assert row["source_seq_variable"] == "QSSEQ"


def test_ct_usage_flags_values_outside_codelist():
    d = parse_define(FIX / "sdtm_define_v1.xml")
    dm = pd.DataFrame({"STUDYID": ["T"] * 3, "USUBJID": ["1", "2", "3"], "SEX": ["F", "M", "U"]})
    rows = {r["variable"]: r for r in ct_usage("sdtm", "DM", dm, d)}
    assert rows["SEX"]["kind"] == "enumerated codelist"
    assert rows["SEX"]["n_values_not_in_codelist"] == 1  # 'M\xa0' in the fixture is stripped, so only U
    assert rows["SEX"]["values_not_in_codelist"] == "U"
    vs = pd.DataFrame({"VSDECOD": ["A", "B", ""]})
    rows = {r["variable"]: r for r in ct_usage("sdtm", "VS", vs, d)}
    assert rows["VSDECOD"]["kind"] == "external dictionary"
    assert rows["VSDECOD"]["dictionary"] == "MEDDRA 8.0"
    assert rows["VSDECOD"]["n_blank_rows"] == 1


def test_placeholder_columns():
    df = pd.DataFrame({"AEHLT": ["HLT_0617", "HLT_0001"], "AEDECOD": ["NAUSEA", "HEADACHE"],
                       "USUBJID": ["01-701-1015", "X_1234"]})
    out = placeholder_columns(df)
    assert out.startswith("AEHLT (100%")
    assert "AEDECOD" not in out and "USUBJID" not in out
    assert placeholder_columns(df[["AEDECOD"]]) is None


def test_design_tables():
    dm = pd.DataFrame({"ARM": ["A", "A", "B", "Screen Failure"], "ACTARM": ["A", "B", "B", "Screen Failure"]})
    t = arm_table(dm)
    assert t.set_index("ARM (randomised)").loc["A", "B"] == 1
    assert t.set_index("ARM (randomised)").loc["Total", "Total"] == 4

    adsl = pd.DataFrame({"TRT01P": ["P", "P", "X"], "TRT01A": ["P", "X", "X"], "SAFFL": ["Y", "Y", "Y"],
                         "EFFFL": ["Y", "N", "Y"]})
    p = population_table(adsl).set_index("TRT01P")
    assert p.loc["P", "EFFFL"] == 1 and p.loc["Total", "SAFFL"] == 3 and p.loc["P", "TRT01A_differs"] == 1

    tv = pd.DataFrame({"VISITNUM": [1.0, 2.0], "VISIT": ["SCR", "WK2"], "VISITDY": [-7.0, 14.0],
                       "TVSTRL": ["a", "b"]})
    sv = pd.DataFrame({"USUBJID": ["1", "2", "1", "1"], "VISITNUM": [1.0, 1.0, 2.0, 2.1]})
    v = visit_table(tv, sv)
    assert v.subjects_with_visit.tolist() == [2, 1, 1]
    assert v.sv_records.tolist() == [2, 1, 1]
    assert v.VISIT.iloc[-1].startswith("UNSCHEDULED (1")

    ta = pd.DataFrame({"ARMCD": ["P", "P"], "ARM": ["Pbo", "Pbo"], "TAETORD": [1, 2], "EPOCH": ["Scr", "Trt"],
                       "ETCD": ["SCRN", "PBO"], "ELEMENT": ["Screen", "Placebo"], "TABRANCH": ["", ""]})
    te = pd.DataFrame({"ETCD": ["SCRN", "PBO", "FOLO"], "TESTRL": ["x", "y", "z"], "TEDUR": ["", "P2W", ""]})
    se = pd.DataFrame({"USUBJID": ["1", "1", "1"], "ETCD": ["SCRN", "PBO", "FOLO"],
                       "ELEMENT": ["Screen", "Placebo", "Follow_up"]})
    e = epoch_table(ta, te, se)
    assert e.subjects_in_SE.tolist() == [1, 1]
    assert se_elements_not_in_ta(ta, se).ETCD.tolist() == ["FOLO"]


def test_check_analysis_results_flags_missing_paramcd():
    adam = parse_define(FIX / "adam_define_v1.xml")
    inv = Inventory(*(pd.DataFrame() for _ in range(6)), defines={"adam": adam},
                    adam_values={"ADQS": {"PARAMCD": {"TOT"}}})
    assert check_analysis_results(inv).empty
    inv.adam_values = {"ADQS": {"PARAMCD": {"TOTAL"}}}
    issues = check_analysis_results(inv)
    assert set(issues["where"]) == {"selection criteria", "parameter list"}
    assert set(issues["value"]) == {"TOT"}


def test_load_vocab_table(tmp_path):
    cfg = tmp_path / "v.yaml"
    cfg.write_text(
        "vocabularies:\n"
        "  - {vocabulary: Gender, status: free, used_for: person, source_vars: [DM.SEX], notes: 'a\\n  b'}\n"
        "  - {vocabulary: MedDRA, status: licensed, used_for: ae, source_vars: [AE.AEDECOD]}\n"
    )
    counts = pd.DataFrame({"source_var": ["DM.SEX"], "rows": [3], "blank_rows": [0], "distinct_values": [2]})
    t = load_vocab_table(cfg, counts).set_index("vocabulary")
    assert t.loc["Gender", "source_distinct_values"] == "DM.SEX 2 values"
    assert t.loc["MedDRA", "status"] == "licensed"
    assert pd.isna(t.loc["MedDRA", "source_distinct_values"])


def test_md_table_formats_counts_and_escapes():
    df = pd.DataFrame({"a": [1191, 2.0, None], "b": ["x|y", "z", "w"]})
    out = md_table(df).splitlines()
    assert out[2] == "| 1,191 | x\\|y |"
    assert out[3] == "| 2 | z |"
    assert out[4] == "|  | w |"


def _write_xpt(df: pd.DataFrame, path: Path, name: str) -> None:
    pyreadstat.write_xport(df, str(path), file_format_version=5, table_name=name)


def test_read_xpt_falls_back_to_windows_1252(tmp_path):
    p = tmp_path / "ts.xpt"
    _write_xpt(pd.DataFrame({"TSVAL": ["Alzheimer@s disease"]}), p, "TS")
    raw = p.read_bytes()
    assert raw.count(b"@") == 1
    p.write_bytes(raw.replace(b"@", b"\x92"))
    x = read_xpt(p)
    assert x.encoding == "WINDOWS-1252"
    assert x.df.TSVAL.iloc[0] == "Alzheimer’s disease"


def test_run_inventory_end_to_end(tmp_path):
    raw = tmp_path / "raw"
    for std, fx in (("sdtm", "sdtm_define_v1.xml"), ("adam", "adam_define_v1.xml")):
        (raw / std).mkdir(parents=True)
        (raw / std / "define.xml").write_bytes((FIX / fx).read_bytes())
    _write_xpt(pd.DataFrame({"STUDYID": ["T"] * 2, "USUBJID": ["1", "2"], "SEX": ["F", "M"]}),
               raw / "sdtm" / "dm.xpt", "DM")
    _write_xpt(pd.DataFrame({"USUBJID": ["1", "1"], "VSTESTCD": ["SYSBP", "DIABP"], "VSDY": [1.0, 1.0],
                             "VSDECOD": ["", ""]}), raw / "sdtm" / "vs.xpt", "VS")
    _write_xpt(pd.DataFrame({"USUBJID": ["1"], "PARAMCD": ["TOT"], "CHG": [2.0]}), raw / "adam" / "adqs.xpt", "ADQS")
    inv = run_inventory(raw)
    ds = inv.datasets.set_index("dataset")
    assert ds.loc["DM", "rows"] == 2 and ds.loc["DM", "subjects"] == 2
    assert ds.loc["VS", "empty_columns"] == "VSDECOD"
    assert ds.loc["ADQS", "standard"] == "ADAM"
    assert ds[["columns_not_in_define", "define_variables_not_in_file"]].isna().all().all()
    assert inv.adam_values["ADQS"]["PARAMCD"] == {"TOT"}
    assert check_analysis_results(inv).empty
    assert "DM" in inv.kept


@pytest.mark.parametrize("name", ["sdtm_define_v1.xml", "adam_define_v1.xml"])
def test_fixtures_are_not_cdisc_files(name):
    assert "not CDISC data" in (FIX / name).read_text(encoding="latin-1")
