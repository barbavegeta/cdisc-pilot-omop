"""Step 5: information-loss audit of the OMOP build against CDISC's ADaM datasets.

Per SDTM domain: records carried into OMOP, records with a standard concept, and the fate of each SDTM variable
(step 3 coverage). Then two analyses, each run three ways:

  1. Treatment-emergent adverse event (TEAE) incidence by actual arm, safety population: ADAE; OMOP
     condition_occurrence by the actual-arm observation, as a researcher with only the CDM tables would query it;
     and OMOP with the ADaM rules re-applied to what the build kept (randomised arm as actual arm, AE start
     re-imputed from the original date string in the lineage table, D3).
  2. ADAS-Cog (11) change from baseline at week 24 by planned arm, efficacy population: ADQSADAS; OMOP
     measurements at the visit labelled WEEK 24 against the last value on or before the first dose; and OMOP
     with the SAP rules (study-day windows, closest to target, LOCF) re-applied to OMOP dates.

Every subject or record whose result differs from the ADaM gets a cause; an unassigned difference stops the audit,
as in steps 2 and 4. Writes reports/step5_information_loss.md and reports/step5/*.csv (aggregates) and
data/derived/audit/*.csv (record level, gitignored).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import psycopg

from .build_report import SDTM_RECORDS, query
from .spec import _md
from .xpt import read_xpt

ARMS = ["Placebo", "Xanomeline Low Dose", "Xanomeline High Dose"]
ACTOT_CONCEPT = 4157231

# SAP 8.2 windows on the ADaM study-day scale (day 1 = first dose), as R/adqsadas.R.
ADAS_WINDOWS = pd.DataFrame({
    "window": [0, 8, 16, 24],
    "lo": [-np.inf, 2, 85, 141],
    "hi": [1, 84, 140, np.inf],
    "target": [1, 56, 112, 168],
})

# Causes of differences from the ADaM. Each is a property of the OMOP data or of the analysis rules.
TEAE_CAUSES = {
    "arm": "actual arm differs: ADaM sets TRT01A = TRT01P (define.xml: no difference between actual and randomised "
           "treatment); OMOP's actual-arm observation carries SDTM ACTARM, Low Dose for subjects randomised to High "
           "Dose whose only exposure was the 54 mg titration dose",
    "partial_month": "AE start date without a month: ADaM leaves ASTDT missing, so the AE is not treatment-emergent; "
                     "OMOP completes the date to 1 January (C2) and it can fall on or after the first dose",
    "start_date": "AE start date completed differently from the ADaM imputation",
    "index": "first dose date differs (ADSL TRTSDT against the first trial-product drug_exposure)",
    "domain": "AE term mapped to a standard concept outside the Condition domain, so it is not in condition_occurrence",
    "population": "subject's safety-population membership differs",
}
ADAS_CAUSES = {
    "population": "subject's efficacy-population membership or planned arm differs",
    "locf": "no week 24 assessment: ADaM carries the last post-baseline value forward (LOCF); OMOP has no imputed "
            "record",
    "window_other_visit": "ADaM's Week 24 window (study day > 140, closest to day 168) takes an assessment from a "
                          "visit not labelled WEEK 24",
    "window_early": "the WEEK 24 visit falls on or before study day 140, inside ADaM's Week 16 window, so ADaM uses "
                    "LOCF for Week 24",
    "baseline": "baseline differs: ADaM uses the SDTM baseline flag (QSBLFL), which has no home in OMOP; OMOP uses "
                "the last value on or before the first dose",
}

OMOP_SUBJECTS = """
with idx as (
    select d.person_id, min(d.drug_exposure_start_date) as index_date
    from cdm.drug_exposure as d
    inner join cdm.concept as c on c.concept_id = d.drug_source_concept_id
    where c.vocabulary_id = 'CDISCPILOT01' and c.concept_class_id = 'Trial Product'
    group by d.person_id
),
pop as (
    select c.subject_id as person_id,
           bool_or(cd.cohort_definition_name = 'Safety Population') as safety,
           bool_or(cd.cohort_definition_name = 'Efficacy Population') as efficacy
    from results.cohort as c
    inner join results.cohort_definition as cd on cd.cohort_definition_id = c.cohort_definition_id
    group by c.subject_id
),
products as (
    select d.person_id, string_agg(distinct c.concept_name, '; ' order by c.concept_name) as products
    from cdm.drug_exposure as d
    inner join cdm.concept as c on c.concept_id = d.drug_source_concept_id
    where c.vocabulary_id = 'CDISCPILOT01' and c.concept_class_id = 'Trial Product'
    group by d.person_id
),
arm as (
    select person_id,
           max(value_as_string) filter (where qualifier_source_value = 'PLANNED') as planned_arm,
           max(value_as_string) filter (where qualifier_source_value = 'ACTUAL') as actual_arm
    from cdm.observation
    where observation_concept_id = 618771
    group by person_id
)
select p.person_id, p.person_source_value as usubjid, i.index_date,
       coalesce(pop.safety, false) as safety, coalesce(pop.efficacy, false) as efficacy,
       a.planned_arm, a.actual_arm, pr.products
from cdm.person as p
left join idx as i on i.person_id = p.person_id
left join pop on pop.person_id = p.person_id
left join arm as a on a.person_id = p.person_id
left join products as pr on pr.person_id = p.person_id
"""

# AE records in OMOP: the table follows the domain of the term's standard concept (C5).
OMOP_AE = """
select 'condition_occurrence' as omop_table, l.usubjid, l.seq as aeseq, co.condition_start_date as start_date,
       co.condition_concept_id as concept_id, l.start_dtc
from cdm.condition_occurrence as co
inner join lineage.record_lineage as l
    on l.omop_table = 'condition_occurrence' and l.omop_id = co.condition_occurrence_id
union all
select 'observation', l.usubjid, l.seq, o.observation_date, o.observation_concept_id, l.start_dtc
from cdm.observation as o
inner join lineage.record_lineage as l on l.omop_table = 'observation' and l.omop_id = o.observation_id
where l.sdtm_domain = 'AE' and l.derived_from is null
union all
select 'procedure_occurrence', l.usubjid, l.seq, po.procedure_date, po.procedure_concept_id, l.start_dtc
from cdm.procedure_occurrence as po
inner join lineage.record_lineage as l
    on l.omop_table = 'procedure_occurrence' and l.omop_id = po.procedure_occurrence_id
where l.sdtm_domain = 'AE'
union all
select 'measurement', l.usubjid, l.seq, m.measurement_date, m.measurement_concept_id, l.start_dtc
from cdm.measurement as m
inner join lineage.record_lineage as l on l.omop_table = 'measurement' and l.omop_id = m.measurement_id
where l.sdtm_domain = 'AE'
"""

OMOP_ACTOT = f"""
select p.person_source_value as usubjid, m.measurement_date, m.value_as_number, v.visit_source_value,
       l.seq as qsseq
from cdm.measurement as m
inner join cdm.person as p on p.person_id = m.person_id
left join cdm.visit_occurrence as v on v.visit_occurrence_id = m.visit_occurrence_id
inner join lineage.record_lineage as l on l.omop_table = 'measurement' and l.omop_id = m.measurement_id
where m.measurement_concept_id = {ACTOT_CONCEPT}
"""

MAIN_CONCEPT = """
with main as (
    select 'condition_occurrence' as omop_table, condition_occurrence_id as omop_id,
           condition_concept_id as concept_id from cdm.condition_occurrence
    union all select 'death', person_id, cause_concept_id from cdm.death
    union all select 'drug_exposure', drug_exposure_id, drug_concept_id from cdm.drug_exposure
    union all select 'episode', episode_id, episode_concept_id from cdm.episode
    union all select 'measurement', measurement_id, measurement_concept_id from cdm.measurement
    -- medical history: the condition is in value_as_concept_id (observation_concept_id is 'Medical history')
    union all select 'observation', observation_id,
           case when observation_concept_id = 43054928 then value_as_concept_id else observation_concept_id end
    from cdm.observation
    union all select 'person', person_id, gender_concept_id from cdm.person
    union all select 'procedure_occurrence', procedure_occurrence_id, procedure_concept_id from cdm.procedure_occurrence
    union all select 'visit_occurrence', visit_occurrence_id, visit_concept_id from cdm.visit_occurrence
)
select l.sdtm_domain, l.omop_table, count(*) as omop_rows,
       count(*) filter (where c.standard_concept = 'S') as rows_with_standard_concept
from lineage.record_lineage as l
inner join main as m on m.omop_table = l.omop_table and m.omop_id = l.omop_id
left join cdm.concept as c on c.concept_id = m.concept_id
group by l.sdtm_domain, l.omop_table
order by l.sdtm_domain, l.omop_table
"""

CONCEPT_FIELD = {
    "condition_occurrence": "condition_concept_id", "death": "cause_concept_id", "drug_exposure": "drug_concept_id",
    "episode": "episode_concept_id", "measurement": "measurement_concept_id",
    "observation": "observation_concept_id (value_as_concept_id for medical history)", "person": "gender_concept_id",
    "procedure_occurrence": "procedure_concept_id", "visit_occurrence": "visit_concept_id",
}


def read_adam(repo: Path, name: str, cols: list[str], dates: tuple[str, ...] = ()) -> pd.DataFrame:
    df = read_xpt(repo / "data" / "raw" / "adam" / f"{name}.xpt", usecols=cols).df
    for c in df.columns:
        if df[c].dtype == object and c not in dates:
            df[c] = df[c].fillna("").astype(str).str.strip()
    for c in dates:
        df[c] = pd.to_datetime(df[c], errors="coerce")
    return df


def adam_ae_start(dtc) -> pd.Timestamp:
    """ADAE ASTDT rule (define.xml): a missing day is imputed as 01; a missing month is not imputed."""
    if not isinstance(dtc, str) or len(dtc) < 7:
        return pd.NaT
    return pd.Timestamp(dtc[:10] if len(dtc) >= 10 else dtc[:7] + "-01")


def same(a, b) -> bool:
    if pd.isna(a) and pd.isna(b):
        return True
    if pd.isna(a) or pd.isna(b):
        return False
    return abs(float(a) - float(b)) < 1e-9


# ---------------------------------------------------------------------------------------------------- TEAE


def teae_cause(r: pd.Series, te_col: str, start_col: str) -> str:
    """Cause of a record whose treatment-emergent flag differs from ADAE TRTEMFL."""
    if bool(r[te_col]) == bool(r.te_adam):
        return ""
    if not r.safety_ok:
        return "population"
    if r.omop_table != "condition_occurrence" and te_col == "te_omop":
        return "domain"
    if pd.isna(r.TRTSDT) or pd.isna(r.index_date) or r.TRTSDT != r.index_date:
        return "index"
    if pd.isna(r.ASTDT) and pd.notna(r[start_col]):
        return "partial_month"
    if r.ASTDT != r[start_col]:
        return "start_date"
    return "UNEXPLAINED"


def arm_cause(s: pd.Series, arm_col: str) -> str:
    """Cause of a subject whose arm differs from ADSL TRT01A."""
    if (s.SAFFL == "Y") != bool(s.safety):
        return "population"
    if (s.TRT01A == "Xanomeline High Dose" and s[arm_col] == "Xanomeline Low Dose"
            and s.products == "XANOMELINE 54 mg PATCH QD"):
        return "arm"
    return "UNEXPLAINED"


def incidence(subjects: pd.DataFrame, arm_col: str, records: pd.DataFrame, te_col: str, label: str) -> pd.DataFrame:
    te = records[records[te_col]]
    rows = []
    for arm in ARMS:
        ids = set(subjects.loc[subjects[arm_col] == arm, "USUBJID"])
        n_te = te.USUBJID.isin(ids)
        n_subj = te.loc[n_te, "USUBJID"].nunique()
        rows.append({"analysis": label, "arm": arm, "subjects": len(ids), "subjects_with_teae": n_subj,
                     "pct": round(100 * n_subj / len(ids), 1) if ids else None,
                     "teae_records": int(n_te.sum())})
    return pd.DataFrame(rows)


def teae_audit(adsl: pd.DataFrame, adae: pd.DataFrame, subj: pd.DataFrame, omop_ae: pd.DataFrame,
               broader: set[str] = frozenset()):
    rec = adae.merge(omop_ae, on=["USUBJID", "AESEQ"], how="outer", indicator=True)
    missing = rec[rec._merge != "both"]
    if len(missing):
        raise SystemExit(f"{len(missing)} AE records are in only one of ADAE and OMOP")
    rec = rec.merge(subj[["USUBJID", "index_date", "safety"]], on="USUBJID", how="left")
    rec = rec.merge(adsl[["USUBJID", "SAFFL"]], on="USUBJID", how="left")
    rec["safety_ok"] = rec.safety.fillna(False).astype(bool) == (rec.SAFFL == "Y")
    rec["te_adam"] = rec.TRTEMFL == "Y"
    on_treatment = rec.safety.fillna(False).astype(bool) & rec.index_date.notna()
    rec["te_omop"] = on_treatment & (rec.omop_table == "condition_occurrence") & (rec.start_date >= rec.index_date)
    rec["start_rules"] = rec.start_dtc.map(adam_ae_start)
    rec["te_rules"] = on_treatment & (rec.start_rules >= rec.index_date)
    rec["cause_omop"] = rec.apply(teae_cause, axis=1, te_col="te_omop", start_col="start_date")
    rec["cause_rules"] = rec.apply(teae_cause, axis=1, te_col="te_rules", start_col="start_rules")

    adam_subj = adsl[adsl.SAFFL == "Y"].rename(columns={"TRT01A": "arm"})
    omop_subj = subj[subj.safety]
    by_arm = pd.concat([
        incidence(adam_subj, "arm", rec, "te_adam", "ADaM (ADAE)"),
        incidence(omop_subj, "actual_arm", rec, "te_omop", "OMOP"),
        incidence(omop_subj, "planned_arm", rec, "te_rules", "OMOP + ADaM rules"),
    ], ignore_index=True)

    # Subjects whose arm or TEAE status differs from the ADaM, with the causes of each.
    subjects = adsl[["USUBJID", "SAFFL", "TRT01A"]].merge(
        subj[["USUBJID", "safety", "actual_arm", "planned_arm", "products"]], on="USUBJID", how="outer")
    subjects["safety"] = subjects.safety.fillna(False).astype(bool)
    te_adam = set(rec.loc[rec.te_adam, "USUBJID"])
    diffs = []
    for label, arm_col, te_col, cause_col in [("OMOP", "actual_arm", "te_omop", "cause_omop"),
                                              ("OMOP + ADaM rules", "planned_arm", "te_rules", "cause_rules")]:
        te_var = set(rec.loc[rec[te_col], "USUBJID"])
        found = []
        for _, s in subjects.iterrows():
            adam_arm = s.TRT01A if s.SAFFL == "Y" else None
            var_arm = s[arm_col] if s.safety else None
            causes = []
            if adam_arm != var_arm:
                causes.append(arm_cause(s, arm_col))
            if (s.USUBJID in te_adam) != (s.USUBJID in te_var):
                r = rec[(rec.USUBJID == s.USUBJID) & (rec[cause_col] != "")]
                causes += sorted(set(r[cause_col])) or ["UNEXPLAINED"]
            for c in causes:
                found.append({"cause": c, "USUBJID": s.USUBJID, "teae_adam": s.USUBJID in te_adam,
                              "teae_records": int(rec[(rec.USUBJID == s.USUBJID) & rec[te_col]].shape[0])})
        found = pd.DataFrame(found, columns=["cause", "USUBJID", "teae_adam", "teae_records"])
        for cause, g in found.groupby("cause"):
            diffs.append({
                "analysis": label, "cause": cause, "subjects": len(g),
                "subjects_with_teae": int(g.teae_adam.sum()), "teae_records": int(g.teae_records.sum()),
                "records_flag_differs": int((rec[cause_col] == cause).sum()),
                "explanation": TEAE_CAUSES.get(cause, "UNEXPLAINED"),
            })
    diffs = pd.DataFrame(diffs, columns=["analysis", "cause", "subjects", "subjects_with_teae", "teae_records",
                                         "records_flag_differs", "explanation"])
    flagged = rec[(rec.cause_omop != "") | (rec.cause_rules != "")]
    if len(flagged) and not set(flagged.cause_omop) | set(flagged.cause_rules) <= set(TEAE_CAUSES) | {""}:
        diffs.loc[len(diffs)] = ["", "UNEXPLAINED", 0, 0, 0, len(flagged), "record-level flag differences"]

    te_adam_rec = rec[rec.te_adam]
    te_omop_rec = rec[rec.te_omop]
    by_table = te_adam_rec.assign(
        site=te_adam_rec.AEDECOD.str.upper().str.startswith("APPLICATION SITE")).groupby("omop_table").agg(
        teae_records=("AESEQ", "size"), subjects=("USUBJID", "nunique"), preferred_terms=("AEDECOD", "nunique"),
        application_site_records=("site", "sum")).reset_index().sort_values("teae_records", ascending=False)
    to_broader = te_adam_rec.AEDECOD.str.upper().isin(broader)
    terms = pd.DataFrame([
        {"measure": "distinct preferred terms (AEDECOD) among ADaM TEAEs", "value": te_adam_rec.AEDECOD.nunique()},
        {"measure": "distinct standard concepts for them, all OMOP tables",
         "value": te_adam_rec.loc[te_adam_rec.concept_id != 0, "concept_id"].nunique()},
        {"measure": "ADaM TEAE records whose term maps to a broader concept (crosswalk review)",
         "value": int(to_broader.sum())},
        {"measure": "distinct standard concepts in condition_occurrence only",
         "value": te_omop_rec.loc[te_omop_rec.concept_id != 0, "concept_id"].nunique()},
        {"measure": "ADaM TEAE records on concept 0 (no standard concept)",
         "value": int((te_adam_rec.concept_id == 0).sum())},
    ])
    return rec, by_arm, diffs, terms, by_table


# ---------------------------------------------------------------------------------------------------- ADAS-Cog


def assign_window(ady: pd.Series) -> pd.Series:
    out = pd.Series(np.nan, index=ady.index)
    for _, w in ADAS_WINDOWS.iterrows():
        out[(ady >= w.lo) & (ady <= w.hi) & out.isna()] = w.window
    return out


def omop_adas(actot: pd.DataFrame, subj: pd.DataFrame) -> pd.DataFrame:
    """Per efficacy subject: the researcher's OMOP analysis and the OMOP analysis with the SAP rules."""
    eff = subj[subj.efficacy][["USUBJID", "index_date", "planned_arm"]]
    m = actot.merge(eff, on="USUBJID", how="inner")
    m["ady"] = (m.measurement_date - m.index_date).dt.days + 1
    rows = []
    for usubjid, g in m.groupby("USUBJID"):
        g = g.sort_values(["measurement_date", "qsseq"])
        pre = g[g.measurement_date <= g.index_date]
        w24 = g[g.visit_source_value == "WEEK 24"]
        r = {"USUBJID": usubjid, "base_omop": pre.value_as_number.iloc[-1] if len(pre) else np.nan,
             "w24_omop": w24.value_as_number.iloc[0] if len(w24) else np.nan,
             "w24_visit_omop": w24.visit_source_value.iloc[0] if len(w24) else ""}
        # SAP rules: one assessment per window, closest to the target day; on a tie the earlier one.
        g = g.assign(window=assign_window(g.ady)).dropna(subset=["window"])
        g = g.merge(ADAS_WINDOWS[["window", "target"]], on="window")
        g["dist"] = (g.target - g.ady).abs()
        chosen = g.sort_values(["window", "dist", "ady", "qsseq"]).groupby("window").head(1).set_index("window")
        r["base_rules"] = chosen.value_as_number.get(0, np.nan)
        if 24 in chosen.index:
            r["w24_rules"], r["w24_visit_rules"], r["dtype_rules"] = chosen.loc[24, "value_as_number"], chosen.loc[24, "visit_source_value"], ""
        else:
            last = chosen.index.max() if len(chosen) else None
            r["w24_rules"] = chosen.loc[last, "value_as_number"] if last is not None else np.nan
            r["w24_visit_rules"] = chosen.loc[last, "visit_source_value"] if last is not None else ""
            r["dtype_rules"] = "LOCF" if last is not None else ""
        rows.append(r)
    out = eff.merge(pd.DataFrame(rows), on="USUBJID", how="left")
    out["chg_omop"] = out.w24_omop - out.base_omop
    out["chg_rules"] = out.w24_rules - out.base_rules
    return out


def adas_cause(r: pd.Series, variant: str) -> str:
    if same(r.CHG, r[f"chg_{variant}"]):
        return ""
    if not r.pop_ok:
        return "population"
    causes = []
    a_locf = r.DTYPE == "LOCF"
    o_w24, o_dtype = r[f"w24_{variant}"], (r.get(f"dtype_{variant}") or "")
    if not same(r.AVAL, o_w24) or a_locf != (o_dtype == "LOCF"):
        if variant == "omop" and a_locf and pd.isna(o_w24):
            causes.append("locf")
        elif variant == "omop" and a_locf:
            causes.append("window_early")
        elif variant == "omop" and r.VISIT != r.w24_visit_omop:
            causes.append("window_other_visit")
        else:
            causes.append("UNEXPLAINED")
    if not same(r.BASE, r[f"base_{variant}"]):
        causes.append("baseline")
    return "+".join(causes) if causes else "UNEXPLAINED"


def summarise_adas(df: pd.DataFrame, label: str, arm: str, base: str, w24: str, chg: str) -> pd.DataFrame:
    rows = []
    for a in ARMS:
        g = df[(df[arm] == a) & df[chg].notna()]
        rows.append({"analysis": label, "arm": a, "n": len(g), "mean_baseline": round(g[base].mean(), 2),
                     "mean_week24": round(g[w24].mean(), 2), "mean_change": round(g[chg].mean(), 2),
                     "sd_change": round(g[chg].std(), 2)})
    return pd.DataFrame(rows)


def adas_audit(adsl: pd.DataFrame, adq: pd.DataFrame, subj: pd.DataFrame, actot: pd.DataFrame):
    a = adq[(adq.PARAMCD == "ACTOT") & (adq.AVISIT == "Week 24") & (adq.ANL01FL == "Y") & (adq.EFFFL == "Y")]
    if a.USUBJID.duplicated().any():
        raise SystemExit("ADQSADAS has more than one analysed Week 24 ACTOT record per subject")
    o = omop_adas(actot, subj)
    eff = adsl[adsl.EFFFL == "Y"][["USUBJID", "TRT01P"]]
    cmp = eff.merge(a[["USUBJID", "TRTP", "BASE", "AVAL", "CHG", "DTYPE", "VISIT"]], on="USUBJID", how="left")
    cmp = cmp.merge(o, on="USUBJID", how="outer", indicator=True)
    cmp["pop_ok"] = (cmp._merge == "both") & (cmp.TRT01P == cmp.planned_arm)
    cmp["cause_omop"] = cmp.apply(adas_cause, axis=1, variant="omop")
    cmp["cause_rules"] = cmp.apply(adas_cause, axis=1, variant="rules")

    by_arm = pd.concat([
        summarise_adas(cmp, "ADaM (ADQSADAS, LOCF)", "TRT01P", "BASE", "AVAL", "CHG"),
        summarise_adas(cmp[cmp.DTYPE != "LOCF"], "ADaM, observed cases only", "TRT01P", "BASE", "AVAL", "CHG"),
        summarise_adas(cmp, "OMOP", "planned_arm", "base_omop", "w24_omop", "chg_omop"),
        summarise_adas(cmp, "OMOP + SAP rules", "planned_arm", "base_rules", "w24_rules", "chg_rules"),
    ], ignore_index=True)

    diffs = []
    for label, col, chg in [("OMOP", "cause_omop", "chg_omop"), ("OMOP + SAP rules", "cause_rules", "chg_rules")]:
        d = cmp[cmp[col] != ""]
        for cause, g in d.groupby(col):
            parts = cause.split("+")
            diffs.append({
                "analysis": label, "cause": cause, "subjects": len(g),
                "subjects_missing_in_omop": int(g[chg].isna().sum()),
                "explanation": "; ".join(ADAS_CAUSES.get(p, "UNEXPLAINED") for p in parts),
            })
    diffs = pd.DataFrame(diffs, columns=["analysis", "cause", "subjects", "subjects_missing_in_omop", "explanation"])
    return cmp, by_arm, diffs


# ---------------------------------------------------------------------------------------------------- report


def field_fate(repo: Path) -> pd.DataFrame:
    cov = pd.read_csv(repo / "reports" / "step3" / "variable_coverage.csv")
    t = cov.pivot_table(index="dataset", columns="status", values="variable", aggfunc="count", fill_value=0)
    t = t.reindex(columns=["mapped", "mapped with loss", "dropped", "no home"], fill_value=0)
    t["variables"] = t.sum(axis=1)
    return t.reset_index()[["dataset", "variables", "mapped", "mapped with loss", "dropped", "no home"]]


def run_audit(conn: psycopg.Connection, repo: Path) -> Path:
    out_dir = repo / "reports" / "step5"
    rec_dir = repo / "data" / "derived" / "audit"
    out_dir.mkdir(parents=True, exist_ok=True)
    rec_dir.mkdir(parents=True, exist_ok=True)

    vocab_source = query(conn, "select source from vocab.load_info").source.iloc[0]

    records = query(conn, SDTM_RECORDS)[["sdtm_domain", "source_records", "records_loaded"]]
    concepts = query(conn, MAIN_CONCEPT)
    concepts["concept_field"] = concepts.omop_table.map(CONCEPT_FIELD)
    concepts["pct_standard"] = (100 * concepts.rows_with_standard_concept / concepts.omop_rows).round(1)
    concepts = concepts[["sdtm_domain", "omop_table", "concept_field", "omop_rows", "rows_with_standard_concept",
                         "pct_standard"]]
    fields = field_fate(repo)

    subj = query(conn, OMOP_SUBJECTS).rename(columns={"usubjid": "USUBJID"})
    subj["index_date"] = pd.to_datetime(subj.index_date)
    omop_ae = query(conn, OMOP_AE).rename(columns={"usubjid": "USUBJID", "aeseq": "AESEQ"})
    omop_ae["start_date"] = pd.to_datetime(omop_ae.start_date)
    omop_ae["AESEQ"] = omop_ae.AESEQ.astype(float)
    actot = query(conn, OMOP_ACTOT).rename(columns={"usubjid": "USUBJID"})
    actot["measurement_date"] = pd.to_datetime(actot.measurement_date)
    actot["value_as_number"] = actot.value_as_number.astype(float)
    actot["qsseq"] = actot.qsseq.astype(float)

    adsl = read_adam(repo, "adsl", ["USUBJID", "SAFFL", "EFFFL", "TRT01A", "TRT01P", "TRTSDT"], dates=("TRTSDT",))
    adae = read_adam(repo, "adae", ["USUBJID", "AESEQ", "TRTEMFL", "ASTDT", "ASTDTF", "TRTSDT", "AEDECOD"],
                     dates=("ASTDT", "TRTSDT"))
    adq = read_adam(repo, "adqsadas", ["USUBJID", "PARAMCD", "AVISIT", "ANL01FL", "EFFFL", "DTYPE", "TRTP", "AVAL",
                                       "BASE", "CHG", "VISIT"])

    broader = set(query(conn, "select upper(term) as term from ref.crosswalk_condition_terms "
                              "where note like 'broader%'").term)
    ae_rec, teae_by_arm, teae_diffs, teae_terms, teae_tables = teae_audit(adsl, adae, subj, omop_ae, broader)
    adas_cmp, adas_by_arm, adas_diffs = adas_audit(adsl, adq, subj, actot)

    records.to_csv(out_dir / "records_by_domain.csv", index=False)
    concepts.to_csv(out_dir / "standard_concepts_by_domain.csv", index=False)
    fields.to_csv(out_dir / "variables_by_dataset.csv", index=False)
    teae_by_arm.to_csv(out_dir / "teae_by_arm.csv", index=False)
    teae_diffs.to_csv(out_dir / "teae_differences.csv", index=False)
    teae_terms.to_csv(out_dir / "teae_terms.csv", index=False)
    teae_tables.to_csv(out_dir / "teae_by_omop_table.csv", index=False)
    adas_by_arm.to_csv(out_dir / "adas_week24_by_arm.csv", index=False)
    adas_diffs.to_csv(out_dir / "adas_differences.csv", index=False)
    ae_rec.drop(columns=["_merge"]).to_csv(rec_dir / "teae_records.csv", index=False)
    adas_cmp.drop(columns=["_merge"]).to_csv(rec_dir / "adas_subjects.csv", index=False)

    unexplained = int(teae_diffs.cause.str.contains("UNEXPLAINED").sum() + adas_diffs.cause.str.contains("UNEXPLAINED").sum())

    lines = report_lines(vocab_source, records, concepts, fields, teae_by_arm, teae_diffs, teae_terms, teae_tables,
                         adas_by_arm, adas_diffs)
    lines += conclusion(fields, teae_by_arm, teae_diffs, teae_tables, adas_by_arm, adas_diffs, adas_cmp)
    out = repo / "reports" / "step5_information_loss.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    if unexplained:
        raise SystemExit(f"unexplained differences: see {out_dir / 'teae_differences.csv'} and "
                         f"{out_dir / 'adas_differences.csv'}; record level in {rec_dir}")
    return out


def report_lines(vocab_source, records, concepts, fields, teae_by_arm, teae_diffs, teae_terms, teae_tables,
                 adas_by_arm, adas_diffs) -> list[str]:
    lines = [
        "# Step 5: information-loss audit",
        "",
        "Generated by `uv run cdisc-omop audit` from the OMOP database and CDISC's ADaM datasets (ADSL, ADAE,",
        "ADQSADAS). Aggregate counts only; subject-level comparisons stay in data/derived/audit.",
        "",
    ]
    if vocab_source == "stub":
        lines += [
            "**Stub vocabulary**: AE, CM and LB terms are not yet matched to standard concepts, so the standard-concept",
            "counts and the term-level TEAE measures are not final. Incidence by arm and the ADAS-Cog analysis do not",
            "depend on the vocabulary.",
            "",
        ]
    lines += [
        "## 1. Records carried over",
        "",
        "Reasons for records not loaded are in reports/step4_build.md, section 1.",
        "",
        *_md(records, commas=True),
        "",
        "## 2. Records mapped to standard concepts",
        "",
        "OMOP rows per SDTM domain whose main concept field holds a standard concept.",
        "",
        *_md(concepts, commas=True),
        "",
        "## 3. Variables by fate (step 3 specification)",
        "",
        "`dropped`: redundant in OMOP (for example DOMAIN, or a label carried by its code). `no home`: information",
        "with no place in the CDM; the specification lists each one with its reason.",
        "",
        *_md(fields, commas=True),
        "",
        "## 4. Treatment-emergent adverse events by arm",
        "",
        "Safety population, actual arm. ADaM: ADAE TRTEMFL = Y (start on or after the first dose; a start date",
        "without a month is not imputed), arm TRT01A. OMOP: condition_occurrence rows starting on or after the",
        "person's first trial-product drug_exposure, arm from the actual-arm observation. OMOP + ADaM rules: the",
        "randomised arm as actual arm, and the AE start re-imputed from the original date string kept in the",
        "lineage table.",
        "",
        *_md(teae_by_arm, commas=True),
        "",
        "Subjects whose arm or TEAE status differs from the ADaM, by cause (`records_flag_differs`: AE records",
        "whose treatment-emergent flag differs):",
        "",
        *(_md(teae_diffs, commas=True) if len(teae_diffs) else ["None."]),
        "",
        "Where the ADaM's treatment-emergent records are in OMOP (the table follows the domain of the concept):",
        "",
        *_md(teae_tables, commas=True),
        "",
        "Term level:",
        "",
        *_md(teae_terms, commas=True),
        "",
        "## 5. ADAS-Cog (11) change from baseline at week 24 by arm",
        "",
        "Efficacy population, planned arm. ADaM: ADQSADAS ACTOT, AVISIT Week 24, ANL01FL = Y (SAP windows, LOCF).",
        "OMOP: measurement 4157231 at the visit labelled WEEK 24 minus the last value on or before the first dose.",
        "OMOP + SAP rules: study-day windows from the first dose, the assessment closest to the target day, LOCF.",
        "",
        *_md(adas_by_arm, commas=True),
        "",
        "Differences from the ADaM, by cause (subjects):",
        "",
        *(_md(adas_diffs, commas=True) if len(adas_diffs) else ["None."]),
        "",
    ]
    return lines


def _same_rows(by_arm: pd.DataFrame, a: str, b: str, cols: list[str]) -> bool:
    x = by_arm[by_arm.analysis == a][cols].reset_index(drop=True)
    y = by_arm[by_arm.analysis == b][cols].reset_index(drop=True)
    return x.equals(y)


def conclusion(fields, teae_by_arm, teae_diffs, teae_tables, adas_by_arm, adas_diffs, adas_cmp) -> list[str]:
    """Section 6, written from the result tables so that every number in it comes from this run."""
    def diff(df, analysis, cause, col="subjects"):
        r = df[(df.analysis == analysis) & (df.cause == cause)]
        return int(r[col].sum())

    # Exact: no subject differs (difference tables) and the per-arm results are identical.
    teae_exact = not (teae_diffs.analysis == "OMOP + ADaM rules").any() and _same_rows(
        teae_by_arm, "ADaM (ADAE)", "OMOP + ADaM rules", ["arm", "subjects", "subjects_with_teae", "teae_records"])
    adas_exact = not (adas_diffs.analysis == "OMOP + SAP rules").any() and _same_rows(
        adas_by_arm, "ADaM (ADQSADAS, LOCF)", "OMOP + SAP rules",
        ["arm", "n", "mean_baseline", "mean_week24", "mean_change", "sd_change"])
    moved = diff(teae_diffs, "OMOP", "arm")
    moved_te = diff(teae_diffs, "OMOP", "arm", "subjects_with_teae")
    adam = adas_by_arm[adas_by_arm.analysis == "ADaM (ADQSADAS, LOCF)"].set_index("arm")
    omop = adas_by_arm[adas_by_arm.analysis == "OMOP"].set_index("arm")
    locf = diff(adas_diffs, "OMOP", "locf")
    window = diff(adas_diffs, "OMOP", "window_other_visit")
    retrieval = int((adas_cmp.loc[adas_cmp.cause_omop == "window_other_visit", "VISIT"] == "RETRIEVAL").sum())
    no_home = int(fields["no home"].sum())
    ns = lambda d: ", ".join(f"{int(d.loc[a, 'n'])}" for a in ARMS)  # noqa: E731
    low = "Xanomeline Low Dose"
    outside = teae_tables[teae_tables.omop_table != "condition_occurrence"]
    out_n, all_n, site_n = int(outside.teae_records.sum()), int(teae_tables.teae_records.sum()), int(outside.application_site_records.sum())
    te = {a: teae_by_arm[teae_by_arm.analysis == a].set_index("arm") for a in ("ADaM (ADAE)", "OMOP")}
    pcts = lambda a: ", ".join(f"{te[a].loc[x, 'pct']:.1f}%" for x in ARMS)  # noqa: E731
    domain = [] if not out_n else [
        "OMOP files a record under the domain of its standard concept, and SNOMED in OMOP puts many complaints "
        f"outside the Condition domain. Of the {all_n:,} treatment-emergent records, {out_n} are in other tables "
        f"({site_n} of them application site reactions, the events a skin patch is expected to cause). A query of "
        f"condition_occurrence alone misses them, and with the arm change below it reports incidences of {pcts('OMOP')} "
        f"(placebo, low dose, high dose) against {pcts('ADaM (ADAE)')} in the ADaM.",
        "",
    ]

    if teae_exact and adas_exact:
        reproduced = ("With the ADaM rules re-applied to OMOP data, both analyses reproduce the ADaM subject for "
                      "subject, so every per-arm figure in sections 4 and 5 matches. The data needed for the "
                      "pre-specified analyses survive the conversion.")
    else:
        reproduced = ("With the ADaM rules re-applied to OMOP data, the analyses do not fully reproduce the ADaM; "
                      "the differences are listed in sections 4 and 5.")
    return [
        "## 6. What a researcher can trust",
        "",
        "Records survive the conversion almost whole. The records left out follow written rules (section 1), and "
        "the dates and results behind both analyses are intact. " + reproduced,
        "",
        *domain,
        "The analysis metadata does not travel. A researcher who queries OMOP the obvious way gets different "
        f"answers. For the treatment arms, the actual-arm observation carries SDTM ACTARM, which places {moved} subjects "
        f"randomised to High Dose ({moved_te} of them with a TEAE) in Low Dose because they only received the 54 mg "
        "titration dose; the ADaM keeps every subject in the randomised arm by definition. For ADAS-Cog, the visit "
        f"labelled WEEK 24 holds a result for {int(omop.n.sum())} of the {int(adam.n.sum())} efficacy subjects. "
        f"The ADaM reaches {int(adam.n.sum())} by taking {window} values from other visits inside the SAP window "
        f"({retrieval} from the retrieval visit) and by carrying the last value forward for {locf} subjects. The "
        "obvious OMOP query is therefore an observed-case analysis at a nominal visit, with "
        f"{ns(omop)} subjects per arm (placebo, low dose, high dose) against {ns(adam)}, and its Low Dose mean "
        "change is "
        f"{omop.loc[low, 'mean_change']:.2f} against {adam.loc[low, 'mean_change']:.2f} in the ADaM.",
        "",
        "A researcher can rely on the OMOP version for who took part and for what was recorded about them, with "
        "its dates and values. It cannot deliver the pre-specified results unless the analysis rules travel "
        "with it: the list of tables that hold adverse events, the arm definition (randomised or received), the treatment-emergent rule and its date imputation, "
        "the visit windows with their target days, the baseline definition and the handling of missing visits. "
        "The build keeps part of it: populations become cohorts, and the lineage table holds the original date "
        "strings. The windows and the arm convention are written down in the SAP and the define.xml, outside the "
        f"CDM. Beyond the analyses, {no_home} SDTM variables have no home in the CDM (section 3), among them the "
        "MedDRA hierarchy and the trial design datasets.",
        "",
    ]
