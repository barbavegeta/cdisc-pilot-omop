"""Unit tests for the step 5 audit rules (hand-made data; no CDISC data, no database)."""

import numpy as np
import pandas as pd

from cdisc_omop.audit import adam_ae_start, adas_cause, arm_cause, assign_window, omop_adas, teae_cause


def test_adam_ae_start_imputes_day_not_month():
    assert adam_ae_start("2013-05-17") == pd.Timestamp("2013-05-17")
    assert adam_ae_start("2013-05-17T10:00") == pd.Timestamp("2013-05-17")
    assert adam_ae_start("2013-05") == pd.Timestamp("2013-05-01")
    assert pd.isna(adam_ae_start("2013"))
    assert pd.isna(adam_ae_start(None))


def test_assign_window_sap_8_2():
    ady = pd.Series([-5, 1, 2, 84, 85, 140, 141, 300])
    assert assign_window(ady).tolist() == [0, 0, 8, 8, 16, 16, 24, 24]


def _subj(**kw):
    base = {"USUBJID": "S1", "index_date": pd.Timestamp("2013-01-10"), "efficacy": True, "planned_arm": "Placebo"}
    return pd.DataFrame([{**base, **kw}])


def _actot(rows):
    return pd.DataFrame(rows, columns=["USUBJID", "measurement_date", "value_as_number", "visit_source_value",
                                       "qsseq"]).assign(measurement_date=lambda d: pd.to_datetime(d.measurement_date))


def test_omop_adas_visit_label_and_sap_rules():
    # day 1 = 2013-01-10. Baseline on day -2; WEEK 8 on day 57; RETRIEVAL on day 170 (Week 24 window).
    actot = _actot([("S1", "2013-01-08", 20.0, "BASELINE", 1), ("S1", "2013-03-07", 22.0, "WEEK 8", 2),
                    ("S1", "2013-06-27", 25.0, "RETRIEVAL", 3)])
    r = omop_adas(actot, _subj()).iloc[0]
    assert r.base_omop == 20.0 and np.isnan(r.w24_omop)  # no visit labelled WEEK 24
    assert r.base_rules == 20.0 and r.w24_rules == 25.0 and r.dtype_rules == "" and r.chg_rules == 5.0


def test_omop_adas_locf_and_closest_to_target():
    # No Week 16 or Week 24 record: Week 24 carries the Week 8 window forward. That window holds days 50 and 60;
    # day 60 is closer to the target day 56 (4 days against 6), so its value 23 is the one carried.
    actot = _actot([("S1", "2013-01-10", 20.0, "BASELINE", 1), ("S1", "2013-02-28", 21.0, "WEEK 6", 2),
                    ("S1", "2013-03-10", 23.0, "WEEK 8", 3)])
    r = omop_adas(actot, _subj()).iloc[0]
    assert r.w24_rules == 23.0 and r.dtype_rules == "LOCF" and r.chg_rules == 3.0


def test_teae_cause():
    r = pd.Series({"te_adam": False, "te_omop": True, "safety_ok": True, "omop_table": "condition_occurrence",
                   "TRTSDT": pd.Timestamp("2013-01-10"), "index_date": pd.Timestamp("2013-01-10"),
                   "ASTDT": pd.NaT, "start_date": pd.Timestamp("2013-01-01")})
    assert teae_cause(r, "te_omop", "start_date") == "partial_month"
    agree = r.copy()
    agree["te_omop"] = False
    assert teae_cause(agree, "te_omop", "start_date") == ""
    obs = r.copy()
    obs["omop_table"], obs["te_adam"], obs["te_omop"] = "observation", True, False
    assert teae_cause(obs, "te_omop", "start_date") == "domain"


def test_arm_cause_requires_54mg_only():
    s = pd.Series({"SAFFL": "Y", "safety": True, "TRT01A": "Xanomeline High Dose",
                   "actual_arm": "Xanomeline Low Dose", "products": "XANOMELINE 54 mg PATCH QD"})
    assert arm_cause(s, "actual_arm") == "arm"
    s["products"] = "XANOMELINE 54 mg PATCH QD; XANOMELINE 81 mg PATCH QD"
    assert arm_cause(s, "actual_arm") == "UNEXPLAINED"


def test_adas_cause():
    r = pd.Series({"CHG": 3.0, "AVAL": 23.0, "BASE": 20.0, "DTYPE": "LOCF", "VISIT": "WEEK 8", "pop_ok": True,
                   "chg_omop": np.nan, "w24_omop": np.nan, "base_omop": 20.0, "w24_visit_omop": ""})
    assert adas_cause(r, "omop") == "locf"
    r2 = r.copy()
    r2["DTYPE"], r2["VISIT"] = "", "RETRIEVAL"
    assert adas_cause(r2, "omop") == "window_other_visit"
    r3 = r.copy()
    r3["chg_omop"], r3["w24_omop"], r3["base_omop"], r3["DTYPE"], r3["VISIT"] = 3.0, 23.0, 20.0, "", "WEEK 24"
    assert adas_cause(r3, "omop") == ""
