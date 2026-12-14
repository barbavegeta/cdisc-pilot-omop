"""OMOP mapping specification (config/omop_mapping.yaml): validation and rendering.

Checks:
- every target table.field exists in the OMOP CDM v5.4 field list, and every required field of a target table
  is specified in each mapping block for that table;
- every concept_id named in a mapping is listed in fixed_concepts (which the build checks against Athena);
- every SDTM variable in define.xml is accounted for: mapped, with no home in OMOP (and how that is handled),
  or dropped with a reason. A variable may be both mapped and listed under no_home ("mapped with loss"), but
  never both mapped and dropped.

Variable references are DATASET.VARIABLE. In no_home and dropped, shell-style patterns (fnmatch) apply only to
variables no explicit entry names; a no_home pattern takes precedence over a dropped pattern.
"""

from __future__ import annotations

import fnmatch
import numbers
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import yaml

PATTERN_CHARS = re.compile(r"[*?\[]")


def is_pattern(ref: str) -> bool:
    return bool(PATTERN_CHARS.search(ref))


def load_spec(path: Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_cdm_fields(path: Path) -> pd.DataFrame:
    cdm = pd.read_csv(path, dtype=str)
    cdm["cdmTableName"] = cdm["cdmTableName"].str.lower()
    cdm["cdmFieldName"] = cdm["cdmFieldName"].str.lower()
    cdm["required"] = cdm["isRequired"].str.upper().eq("TRUE")
    return cdm


def spec_rows(spec: dict) -> pd.DataFrame:
    """One row per (mapping block, OMOP field)."""
    rows = []
    for block_no, block in enumerate(spec["mappings"], start=1):
        for f in block["fields"]:
            rows.append(
                {
                    "block": block_no,
                    "table": block["table"],
                    "block_source": block["source"],
                    "field": f["field"],
                    "source_variables": ", ".join(f.get("from", [])),
                    "vocabulary": f.get("vocabulary", ""),
                    "concepts": ", ".join(str(c) for c in f.get("concepts", [])),
                    "rule": " ".join(str(f.get("rule", "")).split()),
                }
            )
    return pd.DataFrame(rows)


def validate_structure(spec: dict, cdm: pd.DataFrame) -> list[str]:
    """Target fields exist, required fields are present, concepts are listed and fixed concepts are unique."""
    errors = []
    known = set(zip(cdm.cdmTableName, cdm.cdmFieldName))
    required = cdm[cdm.required].groupby("cdmTableName").cdmFieldName.apply(set).to_dict()
    fixed_ids = [c["concept_id"] for c in spec.get("fixed_concepts", [])]
    dup = sorted({c for c in fixed_ids if fixed_ids.count(c) > 1})
    if dup:
        errors.append(f"fixed_concepts lists these concept_ids more than once: {dup}")
    fixed = set(fixed_ids)
    for block_no, block in enumerate(spec["mappings"], start=1):
        table = block["table"]
        label = f"mapping {block_no} ({table} <- {block['source']})"
        if table not in required and not any(t == table for t, _ in known):
            errors.append(f"{label}: table '{table}' is not in CDM v5.4")
            continue
        fields = [f["field"] for f in block["fields"]]
        for name in fields:
            if (table, name) not in known:
                errors.append(f"{label}: field '{table}.{name}' is not in CDM v5.4")
        dups = sorted({n for n in fields if fields.count(n) > 1})
        if dups:
            errors.append(f"{label}: fields specified twice: {dups}")
        missing = sorted(required.get(table, set()) - set(fields))
        if missing:
            errors.append(f"{label}: required fields not specified: {missing}")
        for f in block["fields"]:
            for c in f.get("concepts", []):
                if c not in fixed:
                    errors.append(f"{label}: {table}.{f['field']} uses concept {c}, which is not in fixed_concepts")
    return errors


def _refs(entries: list[dict], key: str) -> list[str]:
    return [r for e in entries for r in e.get(key, [])]


@dataclass
class Coverage:
    table: pd.DataFrame
    errors: list[str] = field(default_factory=list)


def classify_variables(spec: dict, variables: pd.DataFrame) -> Coverage:
    """variables: columns dataset, variable (from the define dictionary)."""
    names = (variables["dataset"].str.upper() + "." + variables["variable"].str.upper()).tolist()
    name_set = set(names)
    errors = []

    mapped = {r for b in spec["mappings"] for f in b["fields"] for r in f.get("from", [])}
    no_home_refs = _refs(spec.get("no_home", []), "sources")
    dropped_refs = _refs(spec.get("dropped", []), "sources")
    no_home_item = {}
    for e in spec.get("no_home", []):
        for r in e.get("sources", []):
            no_home_item.setdefault(r, e["item"])
    dropped_reason = {r: e["reason"] for e in spec.get("dropped", []) for r in e.get("sources", [])}

    explicit_no_home = {r for r in no_home_refs if not is_pattern(r)}
    explicit_dropped = {r for r in dropped_refs if not is_pattern(r)}
    for ref in sorted(mapped | explicit_no_home | explicit_dropped):
        if is_pattern(ref):
            errors.append(f"pattern '{ref}' is only allowed in no_home and dropped")
        elif ref not in name_set:
            errors.append(f"'{ref}' is not a variable in the SDTM define.xml")
    for ref in sorted(r for r in no_home_refs + dropped_refs if is_pattern(r)):
        if not fnmatch.filter(names, ref):
            errors.append(f"pattern '{ref}' matches no SDTM variable")
    for ref in sorted(mapped & explicit_dropped):
        errors.append(f"'{ref}' is both mapped and dropped")
    for ref in sorted(explicit_no_home & explicit_dropped):
        errors.append(f"'{ref}' is both under no_home and dropped")

    rows = []
    for name in names:
        ds, var = name.split(".", 1)
        how = ""
        if name in mapped and name in explicit_no_home:
            status, how = "mapped with loss", no_home_item[name]
        elif name in mapped:
            status = "mapped"
        elif name in explicit_no_home:
            status, how = "no home", no_home_item[name]
        elif name in explicit_dropped:
            status, how = "dropped", dropped_reason[name]
        else:
            nh = [p for p in no_home_refs if is_pattern(p) and fnmatch.fnmatch(name, p)]
            dr = [p for p in dropped_refs if is_pattern(p) and fnmatch.fnmatch(name, p)]
            if nh:
                status, how = "no home", no_home_item[nh[0]]
            elif dr:
                status, how = "dropped", dropped_reason[dr[0]]
            else:
                status = "unaccounted"
                errors.append(f"'{name}' is not mapped, under no_home or dropped")
        rows.append({"dataset": ds, "variable": var, "status": status, "detail": how})
    return Coverage(pd.DataFrame(rows), errors)


def custom_concept_counts(spec: dict, load) -> pd.DataFrame:
    """load(dataset_name) -> DataFrame with stripped strings. Counts the concepts each custom group creates."""
    rows = []
    for g in spec.get("custom_concepts", []):
        if "fixed" in g:
            n = len(g["fixed"])
        else:
            ds, cols = g["distinct"]
            df = load(ds)
            if g.get("where"):
                df = df.query(g["where"])
            n = len(df[cols].drop_duplicates())
        rows.append({"group": g["group"], "concepts": n, "used_in": g["used_in"]})
    return pd.DataFrame(rows)


def _md(df: pd.DataFrame, commas: bool = False) -> list[str]:
    """Markdown table; `commas` formats integers with thousands separators (counts, not concept IDs)."""

    def cell(x) -> str:
        if commas and isinstance(x, numbers.Integral) and not isinstance(x, bool):
            return f"{x:,}"
        return "" if pd.isna(x) else str(x).replace("|", "\\|").replace("\n", " ")

    out = ["| " + " | ".join(df.columns) + " |", "|" + "|".join("---" for _ in df.columns) + "|"]
    for row in df.itertuples(index=False):
        out.append("| " + " | ".join(cell(v) for v in row) + " |")
    return out


def coverage_summary(cov: pd.DataFrame) -> pd.DataFrame:
    order = ["mapped", "mapped with loss", "no home", "dropped", "unaccounted"]
    s = cov.pivot_table(index="dataset", columns="status", values="variable", aggfunc="count", fill_value=0)
    s = s.reindex(columns=[c for c in order if c != "unaccounted" or c in s.columns], fill_value=0)
    s.insert(0, "variables", s.sum(axis=1))
    s = s.reset_index()
    total = s.drop(columns="dataset").sum()
    s.loc[len(s)] = ["all", *total.tolist()]
    return s


def render(spec: dict, cdm: pd.DataFrame, cov: Coverage, counts: pd.DataFrame, out_md: Path, csv_dir: Path) -> None:
    rows = spec_rows(spec)
    summary = coverage_summary(cov.table)
    csv_dir.mkdir(parents=True, exist_ok=True)
    rows.to_csv(csv_dir / "mapping_specification.csv", index=False)
    cov.table.to_csv(csv_dir / "variable_coverage.csv", index=False)
    counts.to_csv(csv_dir / "custom_concepts.csv", index=False)
    pd.DataFrame(spec["fixed_concepts"]).to_csv(csv_dir / "fixed_concepts.csv", index=False)

    meta = spec["meta"]
    n_fields = len(rows)
    n_tables = rows.table.nunique()
    lines = [
        "# Step 3: OMOP CDM v5.4 mapping specification",
        "",
        "Generated by `uv run cdisc-omop spec` from `config/omop_mapping.yaml`. The run checks that every target",
        f"field exists in CDM v{meta['cdm_version']} and every required field is specified, that every concept ID",
        "used is in the fixed-concept list, and that every SDTM variable in define.xml is mapped, has no home in",
        "OMOP (with its handling), or is dropped with a reason.",
        "",
        f"- CDM field list: {' '.join(meta['cdm_field_list_source'].split())}",
        f"- Concepts: {' '.join(meta['concepts_checked'].split())}",
        f"- Custom concepts: vocabulary `{meta['custom_vocabulary']['vocabulary_id']}`, IDs from "
        f"{meta['custom_vocabulary']['first_concept_id']:,}. {' '.join(meta['custom_vocabulary']['rule'].split())}",
        f"- Result: {n_fields} field mappings into {n_tables} OMOP tables; "
        f"{len(cov.table):,} SDTM variables accounted for; {len(spec['fixed_concepts'])} fixed concepts.",
        "- ADaM datasets are not mapped: the OMOP build reads SDTM only, and step 5 compares analyses run both ways.",
        "",
        f"## 1. Decisions (approved {meta['decisions_approved']})",
        "",
        *_md(pd.DataFrame(
            [{"id": d["id"], "question": d["question"], "approved": " ".join(d["approved"].split()),
              "alternative not taken": " ".join(d["alternative"].split())} for d in spec["decisions"]])),
        "",
        "## 2. Conventions",
        "",
        *_md(pd.DataFrame([{"id": c["id"], "topic": c["topic"], "rule": " ".join(c["rule"].split())}
                           for c in spec["conventions"]])),
        "",
        "## 3. Mappings by OMOP table",
        "",
    ]
    for block_no, block in enumerate(spec["mappings"], start=1):
        b = rows[rows.block == block_no]
        lines += [
            f"### 3.{block_no} {block['table']} <- {block['source']}",
            "",
            f"Records: {' '.join(str(block['records']).split())}",
            "",
            *_md(b[["field", "source_variables", "vocabulary", "rule"]].rename(
                columns={"field": "OMOP field", "source_variables": "source", "rule": "rule"})),
            "",
        ]
    lines += [
        "## 4. No home in OMOP, and how each is handled",
        "",
        *_md(pd.DataFrame([{"item": e["item"], "source": ", ".join(e["sources"]), "handling": e["handling"],
                            "detail": " ".join(e["detail"].split())} for e in spec["no_home"]])),
        "",
        "## 5. Dropped variables",
        "",
        *_md(pd.DataFrame([{"source": ", ".join(e["sources"]), "reason": e["reason"]} for e in spec["dropped"]])),
        "",
        "## 6. Coverage of the SDTM variables",
        "",
        "`mapped with loss`: mapped, and also listed in section 4. Per-variable list: `reports/step3/variable_coverage.csv`.",
        "",
        *_md(summary, commas=True),
        "",
        "## 7. Custom concepts",
        "",
        *_md(counts, commas=True),
        "",
        "## 8. Fixed concepts",
        "",
        *_md(pd.DataFrame(spec["fixed_concepts"])),
        "",
    ]
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines), encoding="utf-8")
