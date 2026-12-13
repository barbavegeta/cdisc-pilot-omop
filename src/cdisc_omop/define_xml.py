"""Parse a Define-XML v1.0 file (ODM 1.2) into a machine-readable data dictionary.

The CDISC Pilot 01 submission uses Define-XML 1.0.0 for both SDTM (SDTMIG 3.1.2) and ADaM (ADaM 2.1); the
ADaM file adds analysis results metadata in the draft namespace http://www.cdisc.org/ns/ADaMRes/DRAFT.
In v1.0, origin and comment are attributes of ItemDef, value-level metadata is a chain of def:ValueListDef
elements whose items are ItemDefs named after the value they apply to, and coding dictionaries are
ExternalCodeList elements. Other Define-XML versions are rejected rather than half-parsed.

Output: one pandas DataFrame per table (see DefineDictionary), written as CSV plus a JSON copy.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from pathlib import Path

import pandas as pd
from lxml import etree

NS = {
    "odm": "http://www.cdisc.org/ns/odm/v1.2",
    "def": "http://www.cdisc.org/ns/def/v1.0",
    "xlink": "http://www.w3.org/1999/xlink",
    "adamref": "http://www.cdisc.org/ns/ADaMRes/DRAFT",
}
SUPPORTED_DEFINE_VERSIONS = {"1.0.0"}


def _q(prefix: str, name: str) -> str:
    return f"{{{NS[prefix]}}}{name}"


def _clean(value: str | None) -> str | None:
    """Collapse whitespace; define.xml uses a single space as an 'empty' Comment."""
    if value is None:
        return None
    v = " ".join(value.split())
    return v or None


def _int(value: str | None) -> int | None:
    return int(value) if value not in (None, "") else None


@dataclass
class DefineDictionary:
    study: pd.DataFrame
    datasets: pd.DataFrame
    variables: pd.DataFrame
    value_level: pd.DataFrame
    codelists: pd.DataFrame
    codelist_items: pd.DataFrame
    computation_methods: pd.DataFrame
    documents: pd.DataFrame
    analysis_results: pd.DataFrame

    def tables(self) -> dict[str, pd.DataFrame]:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    def write(self, out_dir: Path) -> list[Path]:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        written = []
        payload = {}
        for name, df in self.tables().items():
            p = out_dir / f"{name}.csv"
            df.to_csv(p, index=False)
            written.append(p)
            payload[name] = json.loads(df.to_json(orient="records"))
        p = out_dir / "define_dictionary.json"
        p.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n")
        written.append(p)
        return written


def _item_def_record(item: etree._Element) -> dict:
    cl = item.find("odm:CodeListRef", NS)
    vl = item.find("def:ValueListRef", NS)
    return {
        "item_oid": item.get("OID"),
        "name": item.get("Name"),
        "label": _clean(item.get(_q("def", "Label"))),
        "data_type": item.get("DataType"),
        "length": _int(item.get("Length")),
        "significant_digits": _int(item.get("SignificantDigits")),
        "display_format": item.get(_q("def", "DisplayFormat")),
        "origin": _clean(item.get("Origin")),
        "comment": _clean(item.get("Comment")),
        "computation_method_oid": item.get(_q("def", "ComputationMethodOID")),
        "codelist_oid": cl.get("CodeListOID") if cl is not None else None,
        "value_list_oid": vl.get("ValueListOID") if vl is not None else None,
    }


def parse_define(path: Path) -> DefineDictionary:
    root = etree.parse(str(path)).getroot()
    if root.tag != _q("odm", "ODM"):
        raise ValueError(f"{path}: root element is not ODM 1.2")
    mdv = root.find("odm:Study/odm:MetaDataVersion", NS)
    if mdv is None:
        raise ValueError(f"{path}: no Study/MetaDataVersion")
    define_version = mdv.get(_q("def", "DefineVersion"))
    if define_version not in SUPPORTED_DEFINE_VERSIONS:
        raise ValueError(f"{path}: Define-XML version {define_version!r} not supported")

    study_el = root.find("odm:Study", NS)
    standard = mdv.get(_q("def", "StandardName"))
    study = pd.DataFrame(
        [
            {
                "study_oid": study_el.get("OID"),
                "study_name": _clean(study_el.findtext("odm:GlobalVariables/odm:StudyName", namespaces=NS)),
                "protocol_name": _clean(study_el.findtext("odm:GlobalVariables/odm:ProtocolName", namespaces=NS)),
                "metadata_version_oid": mdv.get("OID"),
                "standard_name": standard,
                "standard_version": mdv.get(_q("def", "StandardVersion")),
                "define_version": define_version,
                "odm_version": root.get("ODMVersion"),
                "creation_datetime": root.get("CreationDateTime"),
                "source_file": Path(path).name,
            }
        ]
    )

    leaves = {
        leaf.get("ID"): {
            "leaf_id": leaf.get("ID"),
            "href": leaf.get(_q("xlink", "href")),
            "title": _clean(leaf.findtext("def:title", namespaces=NS)),
        }
        for leaf in root.iter(_q("def", "leaf"))
    }
    documents = pd.DataFrame(list(leaves.values()), columns=["leaf_id", "href", "title"])

    item_defs = {it.get("OID"): _item_def_record(it) for it in mdv.findall("odm:ItemDef", NS)}

    ds_rows, var_rows = [], []
    for ig in mdv.findall("odm:ItemGroupDef", NS):
        refs = ig.findall("odm:ItemRef", NS)
        loc = leaves.get(ig.get(_q("def", "ArchiveLocationID")), {})
        ds_rows.append(
            {
                "dataset": ig.get("Name"),
                "label": _clean(ig.get(_q("def", "Label"))),
                "class": ig.get(_q("def", "Class")),
                "structure": _clean(ig.get(_q("def", "Structure"))),
                "domain_keys": _clean(ig.get(_q("def", "DomainKeys"))),
                "purpose": ig.get("Purpose"),
                "repeating": ig.get("Repeating"),
                "is_reference_data": ig.get("IsReferenceData"),
                "comment": _clean(ig.get("Comment")),
                "archive_file": loc.get("href"),
                "n_variables": len(refs),
            }
        )
        for ref in refs:
            oid = ref.get("ItemOID")
            if oid not in item_defs:
                raise ValueError(f"{path}: ItemRef {oid} in {ig.get('Name')} has no ItemDef")
            rec = item_defs[oid]
            var_rows.append(
                {
                    "dataset": ig.get("Name"),
                    "order": _int(ref.get("OrderNumber")),
                    "variable": rec["name"],
                    "mandatory": ref.get("Mandatory"),
                    "role": ref.get("Role"),
                    **{k: v for k, v in rec.items() if k != "name"},
                }
            )
    datasets = pd.DataFrame(ds_rows)
    variables = pd.DataFrame(var_rows)

    # value-level metadata: which ItemDef points at each value list (a variable or another value-level item)
    parent_of: dict[str, str] = {}
    for oid, rec in item_defs.items():
        if rec["value_list_oid"]:
            parent_of[rec["value_list_oid"]] = oid
    vl_rows = []
    for vl in mdv.findall("def:ValueListDef", NS):
        vl_oid = vl.get("OID")
        parent = parent_of.get(vl_oid)
        parent_rec = item_defs.get(parent, {})
        for ref in vl.findall("odm:ItemRef", NS):
            rec = item_defs.get(ref.get("ItemOID"))
            if rec is None:
                raise ValueError(f"{path}: value list {vl_oid} item {ref.get('ItemOID')} has no ItemDef")
            # the item's own fields first, so that its (usually empty) value_list_oid cannot overwrite the
            # list it belongs to; a nested list it points at is kept as nested_value_list_oid
            item = {k: v for k, v in rec.items() if k not in ("name", "value_list_oid")}
            vl_rows.append(
                {
                    "value_list_oid": vl_oid,
                    "parent_item_oid": parent,
                    "parent_name": parent_rec.get("name"),
                    "order": _int(ref.get("OrderNumber")),
                    "value": rec["name"],
                    **item,
                    "nested_value_list_oid": rec["value_list_oid"],
                }
            )
    value_level = pd.DataFrame(vl_rows)

    cl_rows, item_rows = [], []
    for cl in mdv.findall("odm:CodeList", NS):
        ext = cl.find("odm:ExternalCodeList", NS)
        items = cl.findall("odm:CodeListItem", NS)
        cl_rows.append(
            {
                "codelist_oid": cl.get("OID"),
                "name": cl.get("Name"),
                "data_type": cl.get("DataType"),
                "external_dictionary": ext.get("Dictionary") if ext is not None else None,
                "external_version": ext.get("Version") if ext is not None else None,
                "n_items": len(items),
            }
        )
        for it in items:
            raw_value = it.get("CodedValue") or ""
            item_rows.append(
                {
                    "codelist_oid": cl.get("OID"),
                    # str.strip() also removes non-breaking spaces, which pad some values in the pilot files
                    "coded_value": raw_value.strip(),
                    "coded_value_padded": raw_value != raw_value.strip(),
                    "decode": _clean(it.findtext("odm:Decode/odm:TranslatedText", namespaces=NS)),
                    "rank": _int(it.get(_q("def", "Rank"))),
                }
            )
    codelists = pd.DataFrame(cl_rows)
    codelist_items = pd.DataFrame(
        item_rows, columns=["codelist_oid", "coded_value", "coded_value_padded", "decode", "rank"]
    )

    # computation methods defined at MetaDataVersion level (analysis-results code is kept with the results)
    computation_methods = pd.DataFrame(
        [{"oid": m.get("OID"), "text": _clean(m.text)} for m in mdv.findall("def:ComputationMethod", NS)],
        columns=["oid", "text"],
    )

    ar_rows = []
    for disp in mdv.iter(_q("adamref", "ResultDisplay")):
        params = [
            p.get("ParamCD") for p in disp.iter(_q("adamref", "Parameter")) if p.get("ParamCD") is not None
        ]
        for res in disp.findall("adamref:AnalysisResults", NS):
            ds_refs, criteria = [], []
            for ad in res.findall("adamref:AnalysisDataset", NS):
                for igr in ad.findall("odm:ItemGroupRef", NS):
                    ds_refs.append(igr.get("ItemGroupOID"))
                for cm in ad.iter(_q("def", "ComputationMethod")):
                    criteria.append(_clean(cm.text))
            doc = res.find("adamref:Documentation", NS)
            code = res.find("adamref:ProgrammingCode/def:ComputationMethod", NS)
            ar_rows.append(
                {
                    "display_id": disp.get("DisplayIdentifier"),
                    "display_label": _clean(disp.get("DisplayLabel")),
                    "display_href": leaves.get(disp.get("leafID"), {}).get("href"),
                    "result_oid": res.get("OID"),
                    "reason": res.get("Reason"),
                    "parameters": "; ".join(params) or None,
                    "analysis_variables": "; ".join(
                        v.get("ItemOID") for v in res.findall("adamref:AnalysisVariable", NS)
                    ),
                    "analysis_datasets": "; ".join(ds_refs),
                    "selection_criteria": "; ".join(c for c in criteria if c) or None,
                    "documentation_ref": leaves.get(doc.get("leafID"), {}).get("href") if doc is not None else None,
                    "documentation": _clean(doc.findtext("odm:TranslatedText", namespaces=NS))
                    if doc is not None
                    else None,
                    "programming_code": code.text.strip() if code is not None and code.text else None,
                }
            )
    analysis_results = pd.DataFrame(
        ar_rows,
        columns=[
            "display_id", "display_label", "display_href", "result_oid", "reason", "parameters",
            "analysis_variables", "analysis_datasets", "selection_criteria", "documentation_ref",
            "documentation", "programming_code",
        ],
    )

    return DefineDictionary(
        study=study,
        datasets=datasets,
        variables=variables,
        value_level=value_level,
        codelists=codelists,
        codelist_items=codelist_items,
        computation_methods=computation_methods,
        documents=documents,
        analysis_results=analysis_results,
    )
