"""Step 1 inventory of the CDISC Pilot 01 SDTM and ADaM datasets.

One pass over the .xpt files, one dataset in memory at a time. Every output is aggregate (counts, variable
names, controlled-terminology values); nothing is written at subject level.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import yaml

from .define_xml import DefineDictionary, parse_define
from .xpt import as_code_strings, is_blank, read_xpt

STANDARDS = ("sdtm", "adam")
# small datasets kept whole for the design, arm and visit tables
KEEP = {"sdtm": {"DM", "TA", "TE", "TV", "SE", "SV", "TS"}, "adam": {"ADSL"}}
POPULATION_FLAGS = ["SAFFL", "ITTFL", "EFFFL", "COMP8FL", "COMP16FL", "COMP24FL"]

# The three efficacy endpoints: where each lives in SDTM QS and in ADaM.
ENDPOINTS = [
    {
        "endpoint": "ADAS-Cog (11)",
        "role": "primary efficacy",
        "qscat": "ALZHEIMER'S DISEASE ASSESSMENT SCALE",
        "sdtm_total": "ACTOT",
        "adam": "ADQSADAS",
        "analysis_paramcd": "ACTOT",
    },
    {
        "endpoint": "CIBIC+",
        "role": "primary efficacy",
        "qscat": "CLINICIAN'S INTERVIEW-BASED IMPRESSION OF CHANGE (CIBIC+)",
        "sdtm_total": "CIBIC",
        "adam": "ADQSCIBC",
        "analysis_paramcd": "CIBICVAL",
    },
    {
        "endpoint": "NPI-X",
        "role": "secondary efficacy",
        "qscat": "NEUROPSYCHIATRIC INVENTORY - REVISED (NPI-X)",
        "sdtm_total": "NPTOT",
        "adam": "ADQSNPIX",
        "analysis_paramcd": "NPTOTMN",
    },
]


def split_keys(domain_keys: str | None) -> list[str]:
    return [k.strip() for k in (domain_keys or "").split(",") if k.strip()]


def n_duplicate_keys(df: pd.DataFrame, keys: list[str]) -> int | None:
    """Rows sharing their key with an earlier row; None if a key variable is absent."""
    if not keys or any(k not in df.columns for k in keys):
        return None
    return int(df.duplicated(subset=keys).sum())


def seq_variable(df: pd.DataFrame, domain: str) -> str | None:
    v = f"{domain}SEQ"
    return v if v in df.columns else None


def entity_level(std: str, name: str, df: pd.DataFrame, ds_meta: dict, var_meta: pd.DataFrame) -> dict:
    keys = split_keys(ds_meta.get("domain_keys"))
    row = {
        "standard": std.upper(),
        "dataset": name,
        "record_level": ds_meta.get("structure"),
        "define_keys": ", ".join(keys),
        "define_keys_duplicate_rows": n_duplicate_keys(df, keys),
    }
    if std == "sdtm":
        seq = seq_variable(df, name)
        ids = [v for v in ("STUDYID", "DOMAIN", "RDOMAIN", "USUBJID", "VISITNUM") if v in df.columns]
        row.update(
            {
                "identifiers": ", ".join(ids + ([seq] if seq else [])),
                "topic_variable": ", ".join(var_meta.loc[var_meta.role == "TOPIC", "variable"]) or None,
                "timing_variables": ", ".join(var_meta.loc[var_meta.role == "TIMING", "variable"]) or None,
                "usubjid_seq_duplicate_rows": n_duplicate_keys(df, ["USUBJID", seq]) if seq else None,
                "n_visitnum": int(df["VISITNUM"].nunique()) if "VISITNUM" in df.columns else None,
            }
        )
    else:
        row.update(
            {
                "n_paramcd": int(df["PARAMCD"].nunique()) if "PARAMCD" in df.columns else None,
                "n_avisit": int(df["AVISIT"].nunique()) if "AVISIT" in df.columns else None,
                "derived_rows_dtype": _value_counts_str(df["DTYPE"]) if "DTYPE" in df.columns else None,
                "baseline_rows_ablfl": int((df["ABLFL"] == "Y").sum()) if "ABLFL" in df.columns else None,
                "analysis_rows_anl01fl": int((df["ANL01FL"] == "Y").sum()) if "ANL01FL" in df.columns else None,
                "source_seq_variable": next((v for v in df.columns if v.endswith("SEQ")), None),
            }
        )
    return row


PLACEHOLDER = re.compile(r"^[A-Z]+_\d{3,}$")


def placeholder_columns(df: pd.DataFrame) -> str | None:
    """Character columns whose every non-blank value is a masked token such as HLT_0617 or VERBATIM_0135."""
    out = []
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_numeric_dtype(s) or c in ("USUBJID", "SUBJID"):
            continue
        v = as_code_strings(s)
        if len(v) and v.str.fullmatch(PLACEHOLDER.pattern).mean() > 0.5:
            share = v.str.fullmatch(PLACEHOLDER.pattern).mean()
            out.append(f"{c} ({share:.0%} of non-blank, e.g. {v[v.str.fullmatch(PLACEHOLDER.pattern)].iloc[0]})")
    return "; ".join(out) or None


def _value_counts_str(s: pd.Series) -> str | None:
    vc = as_code_strings(s).value_counts()
    return "; ".join(f"{k} {v}" for k, v in vc.items()) or None


def ct_usage(std: str, name: str, df: pd.DataFrame, d: DefineDictionary) -> list[dict]:
    """Per variable with a codelist: the codelist or dictionary, and observed values outside it."""
    vars_ = d.variables[(d.variables.dataset == name) & d.variables.codelist_oid.notna()]
    cls = d.codelists.set_index("codelist_oid")
    rows = []
    for _, v in vars_.iterrows():
        cl = cls.loc[v.codelist_oid] if v.codelist_oid in cls.index else None
        row = {
            "standard": std.upper(),
            "dataset": name,
            "variable": v.variable,
            "codelist": v.codelist_oid,
            "codelist_name": None if cl is None else cl["name"],
            "kind": None,
            "dictionary": None,
            "n_codelist_items": None,
            "n_observed_values": None,
            "n_blank_rows": None,
            "n_values_not_in_codelist": None,
            "values_not_in_codelist": None,
        }
        if cl is None:
            row["kind"] = "codelist missing from define.xml"
        elif pd.notna(cl["external_dictionary"]):
            row["kind"] = "external dictionary"
            row["dictionary"] = f"{cl['external_dictionary']} {cl['external_version']}"
        else:
            row["kind"] = "enumerated codelist"
            row["n_codelist_items"] = int(cl["n_items"])
        if v.variable in df.columns:
            obs = as_code_strings(df[v.variable])
            row["n_observed_values"] = int(obs.nunique())
            row["n_blank_rows"] = int(is_blank(df[v.variable]).sum())
            if row["kind"] == "enumerated codelist":
                allowed = set(d.codelist_items.loc[d.codelist_items.codelist_oid == v.codelist_oid, "coded_value"])
                extra = sorted(set(obs.unique()) - allowed)
                row["n_values_not_in_codelist"] = len(extra)
                row["values_not_in_codelist"] = "; ".join(extra[:8]) + (" ..." if len(extra) > 8 else "") or None
        rows.append(row)
    return rows


@dataclass
class Inventory:
    datasets: pd.DataFrame
    entity_levels: pd.DataFrame
    ct_usage: pd.DataFrame
    vocab_counts: pd.DataFrame
    endpoints: pd.DataFrame
    endpoint_visits: pd.DataFrame
    kept: dict[str, pd.DataFrame] = field(default_factory=dict)
    defines: dict[str, DefineDictionary] = field(default_factory=dict)
    qs_categories: pd.DataFrame | None = None
    # distinct values of selection variables per ADaM dataset, to check analysis results metadata
    adam_values: dict[str, dict[str, set[str]]] = field(default_factory=dict)


def _vocab_vars(vocab_cfg: Path | None) -> dict[str, set[str]]:
    if vocab_cfg is None:
        return {}
    cfg = yaml.safe_load(Path(vocab_cfg).read_text())
    want: dict[str, set[str]] = {}
    for v in cfg["vocabularies"]:
        for sv in v.get("source_vars") or []:
            ds, var = sv.split(".")
            want.setdefault(ds, set()).add(var)
    return want


def run_inventory(raw: Path, vocab_cfg: Path | None = None) -> Inventory:
    raw = Path(raw)
    vocab_want = _vocab_vars(vocab_cfg)
    ds_rows, ent_rows, ct_rows, voc_rows = [], [], [], []
    kept: dict[str, pd.DataFrame] = {}
    defines: dict[str, DefineDictionary] = {}
    ep_rows, ep_visits = [], []
    qs_categories = None
    adam_values: dict[str, dict[str, set[str]]] = {}
    for std in STANDARDS:
        d = parse_define(raw / std / "define.xml")
        defines[std] = d
        meta = d.datasets.set_index("dataset")
        files = {p.stem.upper(): p for p in sorted((raw / std).glob("*.xpt"))}
        for name in list(meta.index) + sorted(set(files) - set(meta.index)):
            ds_meta = meta.loc[name].to_dict() if name in meta.index else {}
            var_meta = d.variables[d.variables.dataset == name]
            if name not in files:
                ds_rows.append({"standard": std.upper(), "dataset": name, "label": ds_meta.get("label"),
                                "file_present": False})
                continue
            x = read_xpt(files[name])
            df = x.df
            cols, dvars = list(df.columns), list(var_meta.variable)
            ds_rows.append(
                {
                    "standard": std.upper(),
                    "dataset": name,
                    "label": ds_meta.get("label") or x.file_label,
                    "class": ds_meta.get("class"),
                    "file_present": True,
                    "rows": len(df),
                    "columns": len(cols),
                    "subjects": int(df["USUBJID"].nunique()) if "USUBJID" in cols else None,
                    "define_variables": len(dvars),
                    "columns_not_in_define": "; ".join(c for c in cols if c not in dvars) or None,
                    "define_variables_not_in_file": "; ".join(v for v in dvars if v not in cols) or None,
                    "encoding": x.encoding,
                    "in_define": name in meta.index,
                    "empty_columns": "; ".join(c for c in cols if is_blank(df[c]).all()) or None,
                    "placeholder_columns": placeholder_columns(df),
                }
            )
            ent_rows.append(entity_level(std, name, df, ds_meta, var_meta))
            ct_rows.extend(ct_usage(std, name, df, d))
            if std == "sdtm":
                for var in sorted(vocab_want.get(name, ())):
                    if var in cols:
                        s = df[var]
                        voc_rows.append(
                            {
                                "source_var": f"{name}.{var}",
                                "rows": len(df),
                                "blank_rows": int(is_blank(s).sum()),
                                "distinct_values": int(as_code_strings(s).nunique()),
                            }
                        )
            if name in KEEP[std]:
                kept[name] = df
            if std == "sdtm" and name == "QS":
                qs_categories = (
                    df.groupby("QSCAT")
                    .agg(rows=("QSSEQ", "size"), tests=("QSTESTCD", "nunique"), subjects=("USUBJID", "nunique"),
                         visits=("VISITNUM", "nunique"))
                    .reset_index()
                )
                for ep in ENDPOINTS:
                    q = df[df.QSCAT == ep["qscat"]]
                    tot = q[q.QSTESTCD == ep["sdtm_total"]]
                    ep_rows.append(
                        {
                            "endpoint": ep["endpoint"],
                            "role": ep["role"],
                            "sdtm_qscat": ep["qscat"],
                            "sdtm_rows": len(q),
                            "sdtm_tests": int(q.QSTESTCD.nunique()),
                            "sdtm_subjects": int(q.USUBJID.nunique()),
                            "sdtm_visits": "; ".join(q.drop_duplicates("VISITNUM").sort_values("VISITNUM").VISIT),
                            "sdtm_total_testcd": ep["sdtm_total"],
                            "sdtm_total_rows": len(tot),
                            "sdtm_total_derived_flag_rows": int((tot.QSDRVFL == "Y").sum()),
                            "sdtm_baseline_flag_rows": int((q.QSBLFL == "Y").sum()),
                        }
                    )
            if std == "adam":
                adam_values[name] = {
                    v: set(as_code_strings(df[v]).unique()) for v in ("PARAMCD", "AVISIT") if v in cols
                }
                for i, ep in enumerate(ENDPOINTS):
                    if name != ep["adam"]:
                        continue
                    a = df[df.PARAMCD == ep["analysis_paramcd"]]
                    ep_rows_adam = {
                        "adam_dataset": name,
                        "adam_rows": len(df),
                        "adam_paramcds": int(df.PARAMCD.nunique()),
                        "analysis_paramcd": ep["analysis_paramcd"],
                        "analysis_param": a.PARAM.iloc[0] if len(a) else None,
                        "analysis_param_rows": len(a),
                        "adam_avisits": "; ".join(
                            a.drop_duplicates("AVISITN").sort_values("AVISITN").AVISIT.str.strip()
                        ),
                        "dtype_rows": _value_counts_str(df["DTYPE"]) if "DTYPE" in df.columns else None,
                    }
                    ep_visits.extend(
                        {"endpoint": ep["endpoint"], "adam_dataset": name, "avisitn": float(k[0]),
                         "avisit": str(k[1]).strip(),
                         "rows": int(len(g)), "anl01fl_rows": int((g.ANL01FL == "Y").sum()),
                         "dtype_rows": _value_counts_str(g["DTYPE"]) if "DTYPE" in g.columns else None}
                        for k, g in a.groupby(["AVISITN", "AVISIT"])
                    )
                    ep_rows[i].update(ep_rows_adam)
            del df, x
    vocab_counts = pd.DataFrame(voc_rows, columns=["source_var", "rows", "blank_rows", "distinct_values"])
    return Inventory(
        datasets=pd.DataFrame(ds_rows),
        entity_levels=pd.DataFrame(ent_rows),
        ct_usage=pd.DataFrame(ct_rows),
        vocab_counts=vocab_counts,
        endpoints=pd.DataFrame(ep_rows),
        endpoint_visits=pd.DataFrame(ep_visits),
        kept=kept,
        defines=defines,
        qs_categories=qs_categories,
        adam_values=adam_values,
    )


def _str(x) -> str:
    return "" if x is None or (isinstance(x, float) and pd.isna(x)) else str(x)


_CRIT_VALUE = re.compile(r'\b(PARAMCD|AVISIT)\s*(?:=\s*"([^"]*)"|in\s*\(([^)]*)\))', re.I)


def check_analysis_results(inv: Inventory) -> pd.DataFrame:
    """Selection criteria in the ADaM analysis results metadata that name a PARAMCD or AVISIT absent from the
    dataset they select from; also listed PARAMCDs (ParameterList) absent from the data."""
    ar = inv.defines["adam"].analysis_results
    rows = []
    for _, r in ar.iterrows():
        datasets = [d for d in _str(r.analysis_datasets).split("; ") if d]
        crits = _str(r.selection_criteria).split("; ")
        for ds, crit in zip(datasets, crits):
            have = inv.adam_values.get(ds, {})
            for m in _CRIT_VALUE.finditer(crit or ""):
                var = m.group(1).upper()
                vals = [m.group(2)] if m.group(2) is not None else re.findall(r'"([^"]*)"', m.group(3))
                for val in vals:
                    if var in have and val not in have[var]:
                        rows.append({"display_id": r.display_id, "result_oid": r.result_oid, "dataset": ds,
                                     "where": "selection criteria", "variable": var, "value": val,
                                     "criteria": crit})
        if _str(r.parameters):
            all_params = set().union(*(inv.adam_values.get(d, {}).get("PARAMCD", set()) for d in datasets))
            for p in sorted(set(r.parameters.split("; "))):
                if all_params and p not in all_params:
                    rows.append({"display_id": r.display_id, "result_oid": r.result_oid,
                                 "dataset": ", ".join(datasets), "where": "parameter list", "variable": "PARAMCD",
                                 "value": p, "criteria": None})
    return pd.DataFrame(rows, columns=["display_id", "result_oid", "dataset", "where", "variable", "value", "criteria"])


# ---- design tables -------------------------------------------------------------------------------------------


def arm_table(dm: pd.DataFrame) -> pd.DataFrame:
    """Randomised arm (ARM) against actual arm (ACTARM), subject counts."""
    t = pd.crosstab(dm["ARM"], dm["ACTARM"], margins=True, margins_name="Total")
    t.index.name, t.columns.name = "ARM (randomised)", None
    return t.reset_index()


def population_table(adsl: pd.DataFrame) -> pd.DataFrame:
    flags = [f for f in POPULATION_FLAGS if f in adsl.columns]
    g = adsl.groupby("TRT01P")
    t = pd.DataFrame({"subjects": g.size()})
    for f in flags:
        t[f] = g[f].apply(lambda s: int((s == "Y").sum()))
    if "TRT01A" in adsl.columns:
        t["TRT01A_differs"] = (adsl["TRT01A"] != adsl["TRT01P"]).groupby(adsl["TRT01P"]).sum().astype(int)
    t.loc["Total"] = t.sum()
    return t.reset_index().rename(columns={"index": "TRT01P"})


def visit_table(tv: pd.DataFrame, sv: pd.DataFrame) -> pd.DataFrame:
    """Planned visits (TV) with the number of subjects who had each (SV); unscheduled visits pooled."""
    planned = tv[["VISITNUM", "VISIT", "VISITDY", "TVSTRL"]].drop_duplicates("VISITNUM")
    att = sv.groupby("VISITNUM").USUBJID.nunique().rename("subjects_with_visit")
    t = planned.merge(att, left_on="VISITNUM", right_index=True, how="left")
    t["subjects_with_visit"] = t["subjects_with_visit"].fillna(0).astype(int)
    unplanned = sv[~sv.VISITNUM.isin(planned.VISITNUM)]
    extra = pd.DataFrame(
        [{
            "VISITNUM": None,
            "VISIT": f"UNSCHEDULED ({unplanned.VISITNUM.nunique()} VISITNUM values)",
            "VISITDY": None,
            "TVSTRL": "not in TV",
            "subjects_with_visit": int(unplanned.USUBJID.nunique()),
        }]
    )
    t = pd.concat([t, extra], ignore_index=True)
    t["sv_records"] = list(planned.VISITNUM.map(sv.VISITNUM.value_counts()).fillna(0).astype(int)) + [len(unplanned)]
    return t


def epoch_table(ta: pd.DataFrame, te: pd.DataFrame, se: pd.DataFrame) -> pd.DataFrame:
    """Planned elements per arm and epoch (TA, TE) with subjects who had each element (SE)."""
    t = ta[["ARMCD", "ARM", "TAETORD", "EPOCH", "ETCD", "ELEMENT", "TABRANCH"]].merge(
        te[["ETCD", "TESTRL", "TEDUR"]], on="ETCD", how="left"
    )
    n = se.groupby("ETCD").USUBJID.nunique().rename("subjects_in_SE")
    t = t.merge(n, left_on="ETCD", right_index=True, how="left")
    return t.sort_values(["ARMCD", "TAETORD"]).reset_index(drop=True)


def se_elements_not_in_ta(ta: pd.DataFrame, se: pd.DataFrame) -> pd.DataFrame:
    extra = se[~se.ETCD.isin(ta.ETCD)]
    return (
        extra.groupby(["ETCD", "ELEMENT"], dropna=False).USUBJID.nunique().rename("subjects").reset_index()
    )


def epoch_variable_presence(inv: Inventory) -> pd.DataFrame:
    rows = []
    for std, d in inv.defines.items():
        for name in d.datasets.dataset:
            vars_ = set(d.variables.loc[d.variables.dataset == name, "variable"])
            rows.append({"standard": std.upper(), "dataset": name, "has_EPOCH": "EPOCH" in vars_})
    return pd.DataFrame(rows)


def load_vocab_table(vocab_cfg: Path, counts: pd.DataFrame) -> pd.DataFrame:
    cfg = yaml.safe_load(Path(vocab_cfg).read_text())
    c = counts.set_index("source_var")
    rows = []
    for v in cfg["vocabularies"]:
        parts = []
        for sv in v.get("source_vars") or []:
            if sv in c.index:
                parts.append(f"{sv} {c.loc[sv, 'distinct_values']} values")
        rows.append(
            {
                "vocabulary": v["vocabulary"],
                "status": v["status"],
                "used_for": v["used_for"],
                "pilot_coding": v.get("pilot_coding"),
                "source_distinct_values": "; ".join(parts) or None,
                "licence_holder": v.get("licence_holder"),
                "notes": " ".join(str(v.get("notes", "")).split()),
                "evidence": " ".join(v.get("evidence") or []) or None,
            }
        )
    return pd.DataFrame(rows)
