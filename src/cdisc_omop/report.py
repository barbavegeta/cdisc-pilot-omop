"""Write the step 1 inventory report (Markdown) and its aggregate tables (CSV)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from .inventory import (
    Inventory,
    arm_table,
    check_analysis_results,
    epoch_table,
    epoch_variable_presence,
    load_vocab_table,
    population_table,
    se_elements_not_in_ta,
    visit_table,
)


def _fmt(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if isinstance(v, int) and not isinstance(v, bool):
        return f"{v:,}"
    return str(v).replace("|", "\\|").replace("\n", " ")


def md_table(df: pd.DataFrame, cols: list[str] | None = None, rename: dict[str, str] | None = None) -> str:
    df = df[cols] if cols else df
    headers = [(rename or {}).get(c, c) for c in df.columns]
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(_fmt(v) for v in row) + " |")
    return "\n".join(lines)


def source_paths(sources_cfg: Path) -> pd.DataFrame:
    cfg = yaml.safe_load(Path(sources_cfg).read_text())
    rows = []
    for f in cfg["files"]:
        folder, _, name = f["path"].rpartition("/")
        rows.append({"kind": f["dest"].split("/")[0], "folder": folder or "(root)", "file": name})
    df = pd.DataFrame(rows)
    out = (
        df.groupby(["kind", "folder"])
        .agg(n_files=("file", "size"), files=("file", lambda s: ", ".join(sorted(s))))
        .reset_index()
    )
    return out, cfg["repository"], cfg["commit"]


def write_step1(inv: Inventory, vocab_cfg: Path, sources_cfg: Path, fixtures_cfg: Path, out_md: Path,
                csv_dir: Path) -> list[Path]:
    csv_dir.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    k = inv.kept
    arms = arm_table(k["DM"])
    pops = population_table(k["ADSL"])
    visits = visit_table(k["TV"], k["SV"])
    epochs = epoch_table(k["TA"], k["TE"], k["SE"])
    se_extra = se_elements_not_in_ta(k["TA"], k["SE"])
    epoch_vars = epoch_variable_presence(inv)
    ar_issues = check_analysis_results(inv)
    vocab = load_vocab_table(vocab_cfg, inv.vocab_counts)
    paths, repo, commit = source_paths(sources_cfg)
    fixtures = yaml.safe_load(Path(fixtures_cfg).read_text())
    ds = inv.datasets
    ent = inv.entity_levels
    ct = inv.ct_usage
    study = {s: d.study.iloc[0] for s, d in inv.defines.items()}

    tables = {
        "datasets": ds,
        "entity_levels": ent,
        "ct_usage": ct,
        "arms_dm": arms,
        "populations_adsl": pops,
        "visits": visits,
        "epochs_elements": epochs,
        "endpoints": inv.endpoints,
        "endpoint_visits_adam": inv.endpoint_visits,
        "qs_categories": inv.qs_categories,
        "analysis_results_issues": ar_issues,
        "vocabularies": vocab,
        "source_paths": paths,
    }
    written = []
    for name, df in tables.items():
        p = csv_dir / f"{name}.csv"
        df.to_csv(p, index=False)
        written.append(p)

    sdtm, adam = ds[ds.standard == "SDTM"], ds[ds.standard == "ADAM"]
    ct_enum = ct[ct.kind == "enumerated codelist"]
    ct_bad = ct_enum[ct_enum.n_values_not_in_codelist.fillna(0) > 0]
    padded = {
        s: sorted(d.codelist_items.loc[d.codelist_items.coded_value_padded, "codelist_oid"].unique())
        for s, d in inv.defines.items()
    }
    ext = ct[ct.kind == "external dictionary"]
    screen_fail = int((k["DM"].ARM == "Screen Failure").sum())
    n_dm = len(k["DM"])

    L = []
    L.append("# Step 1: inventory of the CDISC Pilot 01 SDTM and ADaM datasets\n")
    L.append(
        f"Source: [{repo}](https://github.com/{repo}) at commit `{commit[:12]}`, © CDISC, used under the CDISC "
        "Terms of Use. All figures below are computed by `cdisc-omop inventory` from the downloaded files; "
        "no subject-level data are shown.\n"
    )
    L.append(
        f"- SDTM: {study['sdtm'].standard_name} {study['sdtm'].standard_version}, Define-XML "
        f"{study['sdtm'].define_version} (ODM {study['sdtm'].odm_version}), created {study['sdtm'].creation_datetime}"
    )
    L.append(
        f"- ADaM: {study['adam'].standard_name} {study['adam'].standard_version}, Define-XML "
        f"{study['adam'].define_version} with draft analysis results metadata, created "
        f"{study['adam'].creation_datetime}\n"
    )

    L.append("## Source files in the CDISC repository\n")
    L.append(md_table(paths, rename={"kind": "local folder (data/raw/)", "folder": "repository folder"}))
    L.append(
        "\nNot fetched: Dataset-JSON copies of every dataset, define.html/XSL renderings, and "
        "`reference-ranges/lab1_0_1refrangesampledata.xpt`, which is an HTML '404 Not Found' page saved "
        "under an .xpt name.\n"
    )

    L.append("## 1. Datasets and row counts\n")
    for title, part in (("SDTM", sdtm), ("ADaM", adam)):
        L.append(f"### {title} ({len(part)} datasets, {int(part.rows.sum()):,} records)\n")
        merged = part.merge(ent[["dataset", "record_level"]], on="dataset", how="left")
        L.append(
            md_table(
                merged,
                ["dataset", "label", "class", "rows", "subjects", "columns", "record_level"],
                {"record_level": "record level (define.xml Structure)"},
            )
        )
        L.append("")
    enc = ds[ds.encoding != "UTF-8"]
    notes = []
    if len(enc):
        notes.append(
            "Files not valid UTF-8 (read as Windows-1252): " + ", ".join(enc.dataset) + "."
        )
    mismatch = ds[ds.columns_not_in_define.notna() | ds.define_variables_not_in_file.notna()]
    notes.append(
        "Every dataset's columns match its define.xml variable list."
        if mismatch.empty
        else "Datasets whose columns differ from define.xml: " + ", ".join(mismatch.dataset) + "."
    )
    L.append(" ".join(notes) + "\n")

    L.append("## 2. Subjects by arm\n")
    L.append(
        f"DM holds {n_dm} subjects, {screen_fail} of them screen failures; the {n_dm - screen_fail} randomised "
        "subjects form ADSL. Randomised arm (ARM, rows) against actual arm (ACTARM, columns):\n"
    )
    L.append(md_table(arms))
    dm = k["DM"]
    n_arm_diff = int(((dm.ARM != dm.ACTARM) & (dm.ARM != "Screen Failure")).sum())
    adsl_vars = inv.defines["adam"].variables
    trt01a = adsl_vars[(adsl_vars.dataset == "ADSL") & (adsl_vars.variable == "TRT01A")].comment
    n_trt_diff = int((k["ADSL"].TRT01A != k["ADSL"].TRT01P).sum())
    L.append(
        f"\n{n_arm_diff} randomised subjects have ACTARM different from ARM in DM. In ADSL, TRT01A differs from "
        f"TRT01P for {n_trt_diff} subjects; the ADaM define.xml comment on TRT01A reads: "
        f"\"{trt01a.iloc[0] if len(trt01a) else ''}\"\n"
    )
    L.append("ADSL populations by planned treatment (subjects with flag = Y):\n")
    L.append(md_table(pops))
    L.append("")

    L.append("## 3. Visits and epochs\n")
    L.append("Planned visits (TV) and the number of subjects with each visit in SV:\n")
    L.append(md_table(visits, rename={"subjects_with_visit": "subjects (SV)", "sv_records": "SV records"}))
    L.append("\nPlanned elements and epochs per arm (TA, TE) with subjects who had each element (SE):\n")
    L.append(md_table(epochs, rename={"subjects_in_SE": "subjects (SE)"}))
    if len(se_extra):
        L.append("\nSE elements not planned in TA:\n")
        L.append(md_table(se_extra))
    with_epoch = epoch_vars[epoch_vars.has_EPOCH]
    L.append(
        "\nEPOCH appears only in: "
        + (", ".join(f"{r.standard} {r.dataset}" for r in with_epoch.itertuples()) or "none")
        + ". No subject-level domain carries EPOCH; a record's epoch can only be inferred from its date "
        "against the subject's SE element dates.\n"
    )

    L.append("## 4. Entity levels\n")
    L.append("### SDTM\n")
    s_ent = ent[ent.standard == "SDTM"]
    L.append(
        md_table(
            s_ent,
            ["dataset", "define_keys", "define_keys_duplicate_rows", "identifiers", "topic_variable",
             "usubjid_seq_duplicate_rows", "n_visitnum"],
            {
                "define_keys": "define.xml keys",
                "define_keys_duplicate_rows": "rows duplicating a key",
                "usubjid_seq_duplicate_rows": "dup. USUBJID+--SEQ",
                "n_visitnum": "VISITNUM values",
            },
        )
    )
    L.append("\n### ADaM\n")
    a_ent = ent[ent.standard == "ADAM"]
    L.append(
        md_table(
            a_ent,
            ["dataset", "record_level", "define_keys", "define_keys_duplicate_rows", "n_paramcd", "n_avisit",
             "derived_rows_dtype", "baseline_rows_ablfl", "analysis_rows_anl01fl", "source_seq_variable"],
            {
                "record_level": "record level",
                "define_keys": "define.xml keys",
                "define_keys_duplicate_rows": "rows duplicating a key",
                "n_paramcd": "PARAMCD",
                "n_avisit": "AVISIT",
                "derived_rows_dtype": "derived rows (DTYPE)",
                "baseline_rows_ablfl": "ABLFL=Y",
                "analysis_rows_anl01fl": "ANL01FL=Y",
                "source_seq_variable": "link to SDTM",
            },
        )
    )
    L.append(
        "\nA blank cell under 'rows duplicating a key' means a define.xml key variable is not in the dataset.\n"
    )

    L.append("## 5. Controlled terminology and coding dictionaries\n")
    L.append(
        f"define.xml attaches a codelist or dictionary to {len(ct[ct.standard == 'SDTM'])} SDTM and "
        f"{len(ct[ct.standard == 'ADAM'])} ADaM variables. Define-XML 1.0 carries submission values only "
        "(no NCI C-codes), so links to CDISC Controlled Terminology are by value, not by code.\n"
    )
    L.append("External dictionaries:\n")
    L.append(
        md_table(
            ext,
            ["standard", "dataset", "variable", "dictionary", "n_observed_values", "n_blank_rows"],
            {"n_observed_values": "distinct values", "n_blank_rows": "blank rows"},
        )
    )
    masked = ds[ds.placeholder_columns.notna()]
    if len(masked):
        L.append(
            "\nMasked dictionary levels: "
            + "; ".join(f"{r.standard} {r.dataset} {r.placeholder_columns}" for r in masked.itertuples())
            + ". Only LLT, PT and SOC text are real MedDRA terms; HLT and HLGT are not available, and the "
            "MedDRA code variables are empty (section 7).\n"
        )
    L.append(
        f"\n{len(ct_enum)} variables use enumerated codelists; {len(ct_bad)} have data values outside their "
        "codelist (after trimming whitespace):\n"
    )
    L.append(
        md_table(
            ct_bad,
            ["standard", "dataset", "variable", "codelist", "n_codelist_items", "n_observed_values",
             "values_not_in_codelist"],
            {"n_codelist_items": "codelist items", "n_observed_values": "distinct values"},
        )
    )
    L.append("\nThe full per-variable table is `reports/inventory/ct_usage.csv`.\n")

    L.append("## 6. Endpoints\n")
    ep = inv.endpoints
    L.append(
        md_table(
            ep,
            ["endpoint", "role", "sdtm_qscat", "sdtm_tests", "sdtm_rows", "sdtm_subjects", "sdtm_total_testcd",
             "sdtm_total_rows", "sdtm_total_derived_flag_rows", "adam_dataset", "analysis_paramcd",
             "analysis_param_rows", "adam_avisits", "dtype_rows"],
            {
                "sdtm_qscat": "SDTM QS.QSCAT",
                "sdtm_tests": "QSTESTCD",
                "sdtm_rows": "QS rows",
                "sdtm_subjects": "subjects",
                "sdtm_total_testcd": "score in QS",
                "sdtm_total_rows": "score rows",
                "sdtm_total_derived_flag_rows": "QSDRVFL=Y",
                "adam_dataset": "ADaM",
                "analysis_paramcd": "PARAMCD",
                "analysis_param_rows": "PARAMCD rows",
                "adam_avisits": "AVISIT",
                "dtype_rows": "derived rows (DTYPE)",
            },
        )
    )
    L.append("\nAnalysis-parameter rows by analysis visit in ADaM:\n")
    L.append(md_table(inv.endpoint_visits))
    ar = inv.defines["adam"].analysis_results
    prim = ar[ar.display_id.isin(["Table_14-3.01", "Table_14-3.02", "Table_14-3.12"])].drop_duplicates("display_id")
    L.append("\nAnalysis results metadata (ADaM define.xml) for these displays:\n")
    L.append(md_table(prim, ["display_id", "display_label", "analysis_datasets", "selection_criteria"]))
    L.append("\nAll QS categories:\n")
    L.append(md_table(inv.qs_categories))
    L.append("")

    L.append("## 7. Inconsistencies between define.xml and the data\n")
    items = []
    for r in ar_issues.drop_duplicates(["display_id", "where", "value"]).itertuples():
        items.append(
            f"- {r.display_id}: {r.where} names {r.variable} '{r.value}', which {r.dataset} does not contain"
            + (f" (criteria `{r.criteria}`)" if isinstance(r.criteria, str) else "")
            + "."
        )
    for s, oids in padded.items():
        if oids:
            items.append(
                f"- {s.upper()} define.xml: codelist values padded with a non-breaking space in "
                + ", ".join(oids) + "."
            )
    for r in ds[ds.empty_columns.notna()].itertuples():
        items.append(f"- {r.standard} {r.dataset}: variables present but empty in every row: {r.empty_columns}.")
    for r in ds[ds.placeholder_columns.notna()].itertuples():
        items.append(f"- {r.standard} {r.dataset}: values replaced by masked tokens: {r.placeholder_columns}.")
    L.extend(items)
    L.append("")

    L.append("## 8. OMOP vocabularies needed and their licensing\n")
    L.append(
        "Status: **free** = Athena download with a free account; **licensed** = Athena releases it only to "
        "holders of a third-party licence; **not_in_omop** = no OMOP vocabulary exists. Distinct-value counts "
        "come from the SDTM data.\n"
    )
    L.append(
        md_table(vocab, ["vocabulary", "status", "used_for", "pilot_coding", "source_distinct_values", "notes"],
                 {"source_distinct_values": "source values"})
    )
    L.append("\nEvidence links per vocabulary are in `config/vocabularies.yaml` and `reports/inventory/vocabularies.csv`.\n")

    L.append("## 9. CI fixture sources\n")
    fx = pd.DataFrame(fixtures["packages"])
    fx["pilot_derived"] = fx["pilot_derived"].map(lambda v: ", ".join(v) if v else "none")
    L.append(md_table(fx, ["package", "version", "licence", "pilot_derived", "notes"]))
    L.append("")

    out_md.write_text("\n".join(L) + "\n")
    written.append(out_md)
    return written
