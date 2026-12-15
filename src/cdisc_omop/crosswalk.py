"""Crosswalks from SDTM terms to OMOP concepts (convention C5), written as dbt seeds.

Two inputs decide each target. Terms that equal a concept's name or synonym are matched by the code below; the
rest are decided by hand in config/crosswalk_review/*.csv, which hold target names or public codes, never OMOP
concept IDs. Every ID is looked up in the loaded vocabulary, so a review entry whose target is missing, invalid,
non-standard or ambiguous stops the run. A review entry overrides the automatic match; an entry with an empty
target records that no concept fits (concept 0). A term with neither also gets concept 0 and is listed.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import psycopg

ENGLISH = 4180186
CONCEPT_COLS = ["concept_id", "concept_name", "domain_id", "vocabulary_id", "concept_class_id", "standard_concept",
                "concept_code"]

# SNOMED classes that name something other than a finding, event or procedure: 'Skin ulcer' is also a morphology.
NOT_CLINICAL = ["Morph Abnormality", "Observable Entity", "Qualifier Value", "Body Structure", "Substance",
                "Physical Object", "Organism", "Staging / Scales", "Attribute", "Specimen"]
DOMAIN_ORDER = ["Condition", "Observation", "Procedure", "Measurement"]
RXNORM = ["RxNorm", "RxNorm Extension"]
DRUG_CLASSES = ["Ingredient", "Clinical Drug Form"]
BRAND_LINKS = ["Brand name of", "RxNorm has ing", "Maps to", "Form of"]
# CDISC codelist C66731 (Sex). The vocabulary also holds other concepts named M and F (metre, for example).
CDISC_SEX = {"M": "C20197", "F": "C16576"}

TERMS = {
    "condition": """select term, count(*) as records from (
        select upper(trim(aedecod)) as term from sdtm.ae union all select upper(trim(coalesce(mhdecod, mhterm))) from sdtm.mh) as t
        where term is not null group by term order by term""",
    "drug": """select upper(trim(coalesce(nullif(cmdecod, 'UNCODED'), cmtrt))) as term, count(*) as records
        from sdtm.cm where cmstdtc is not null group by 1 order by 1""",
    "lab": """select distinct coalesce(lbcat, '') as lbcat, lbtestcd, coalesce(lbstresu, '') as lbstresu
        from sdtm.lb order by 1, 2, 3""",
    "lab_values": """select distinct lbtestcd, lbstresc from sdtm.lb
        where lbstresn is null and lbstresc !~ '^(<=|>=|<|>)' order by 1, 2""",
    "cdisc": """select 'LBTESTCD' as codelist, lbtestcd as submission_value from sdtm.lb
        union select 'SEX', sex from sdtm.dm union select 'RACE', race from sdtm.dm
        union select 'ETHNIC', ethnic from sdtm.dm order by 1, 2""",
}

NAME_MATCH = f"""
select t.term, {', '.join('c.' + c for c in CONCEPT_COLS)}, m.method
from (select unnest(%(terms)s::text[]) as term) as t
inner join lateral (
    select k.concept_id, 'name' as method from vocab.concept as k where lower(k.concept_name) = lower(t.term)
    union all
    select s.concept_id, 'synonym' from vocab.concept_synonym as s
    where lower(s.concept_synonym_name) = lower(t.term) and s.language_concept_id = {ENGLISH}
) as m on true
inner join vocab.concept as c on c.concept_id = m.concept_id
where c.vocabulary_id = any(%(vocabularies)s) and c.standard_concept = 'S' and c.invalid_reason is null
"""

# A brand or salt name whose RxNorm links lead to exactly one standard ingredient.
BRAND_MATCH = f"""
select t.term, {', '.join('c.' + c for c in CONCEPT_COLS)}, 'brand or salt' as method
from (select unnest(%(terms)s::text[]) as term) as t
inner join vocab.concept as b
    on lower(b.concept_name) = lower(t.term) and b.vocabulary_id = any(%(vocabularies)s)
inner join vocab.concept_relationship as r
    on r.concept_id_1 = b.concept_id and r.relationship_id = any(%(links)s) and r.invalid_reason is null
inner join vocab.concept as c on c.concept_id = r.concept_id_2
where c.concept_class_id = 'Ingredient' and c.standard_concept = 'S' and c.invalid_reason is null
"""


class CrosswalkError(ValueError):
    pass


def _query(conn: psycopg.Connection, sql: str, params: dict | None = None) -> pd.DataFrame:
    cur = conn.execute(sql, params)
    return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])


def read_review(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def choose(matches: pd.DataFrame, domain_order: list[str] | None = None) -> pd.DataFrame:
    """One match per term: domain in the given order, then name before synonym. A tie is an error."""
    if matches.empty:
        return matches
    m = matches.copy()
    order = {d: i for i, d in enumerate(domain_order or [])}
    m["rank"] = m.domain_id.map(lambda d: order.get(d, len(order))) * 10 + (m.method != "name").astype(int)
    m = m[m["rank"] == m.groupby("term")["rank"].transform("min")].drop_duplicates(["term", "concept_id"])
    tied = sorted(m.loc[m.term.duplicated(), "term"].unique())
    if tied:
        raise CrosswalkError(f"ambiguous automatic match, add a review entry: {', '.join(tied)}")
    return m.drop(columns="rank")


def resolve_review(review: pd.DataFrame, concepts: pd.DataFrame, domain_order: list[str] | None = None) -> pd.DataFrame:
    """Review entries with a target name, joined to the concept of that exact name."""
    r = review[review.concept_name != ""]
    m = r.merge(concepts, on="concept_name", how="left")
    missing = m[m.concept_id.isna()]
    if len(missing):
        raise CrosswalkError("review targets not in the vocabulary as valid standard concepts: "
                             + "; ".join(f"{a} -> {b}" for a, b in zip(missing.term, missing.concept_name)))
    m["method"] = "name"
    m = choose(m, domain_order)
    return m.assign(method="review", concept_id=m.concept_id.astype(int))


def assemble(terms: pd.DataFrame, auto: pd.DataFrame, review: pd.DataFrame, reviewed: pd.DataFrame) -> pd.DataFrame:
    """Every term once: review target, else automatic match, else concept 0."""
    unknown = sorted(set(review.term) - set(terms.term))
    if unknown:
        raise CrosswalkError(f"review entries for terms that are not in the data: {', '.join(unknown)}")
    auto = auto[~auto.term.isin(review.term)] if len(auto) else auto
    hit = pd.concat([reviewed, auto], ignore_index=True).reindex(columns=["term", *CONCEPT_COLS, "method"])
    out = terms[["term"]].merge(hit, on="term", how="left").merge(review[["term", "note"]], on="term", how="left")
    none = out.concept_id.isna()
    out.loc[none, "concept_id"] = 0
    out.loc[none, "method"] = ["review: no concept fits" if t in set(review.term) else "unmatched" for t in out.term[none]]
    out["concept_id"] = out.concept_id.astype(int)
    return out.fillna("")[["term", *CONCEPT_COLS, "method", "note"]]


def condition_terms(conn: psycopg.Connection, review: pd.DataFrame) -> pd.DataFrame:
    terms = _query(conn, TERMS["condition"])
    auto = _query(conn, NAME_MATCH, {"terms": terms.term.tolist(), "vocabularies": ["SNOMED"]})
    auto = auto[~auto.concept_class_id.isin(NOT_CLINICAL) & ~auto.term.isin(review.term)]
    names = _query(conn, f"""select {', '.join(CONCEPT_COLS)} from vocab.concept
        where vocabulary_id = 'SNOMED' and standard_concept = 'S' and invalid_reason is null
          and concept_name = any(%(n)s) and not concept_class_id = any(%(bad)s)""",
                   {"n": review.concept_name.tolist(), "bad": NOT_CLINICAL})
    return assemble(terms, choose(auto, DOMAIN_ORDER), review, resolve_review(review, names, DOMAIN_ORDER))


def drug_terms(conn: psycopg.Connection, review: pd.DataFrame) -> pd.DataFrame:
    terms = _query(conn, TERMS["drug"])
    todo = [t for t in terms.term if t not in set(review.term)]
    auto = _query(conn, NAME_MATCH, {"terms": todo, "vocabularies": RXNORM})
    auto = choose(auto[auto.concept_class_id == "Ingredient"])
    left = [t for t in todo if t not in set(auto.term)]
    brand = _query(conn, BRAND_MATCH, {"terms": left, "vocabularies": RXNORM, "links": BRAND_LINKS})
    brand = brand.drop_duplicates(["term", "concept_id"])
    brand = brand[~brand.term.duplicated(keep=False)]  # several ingredients: a combination, left to the review
    names = _query(conn, f"""select {', '.join(CONCEPT_COLS)} from vocab.concept
        where vocabulary_id = any(%(v)s) and standard_concept = 'S' and invalid_reason is null
          and concept_class_id = any(%(k)s) and concept_name = any(%(n)s)""",
                   {"v": RXNORM, "k": DRUG_CLASSES, "n": review.concept_name.tolist()})
    return assemble(terms, pd.concat([auto, brand], ignore_index=True), review, resolve_review(review, names))


def by_code(conn: psycopg.Connection, review: pd.DataFrame, code: str, vocabulary: str | pd.Series) -> pd.DataFrame:
    """Review entries that name their target by vocabulary code (LOINC, UCUM, SNOMED)."""
    r = review.assign(concept_code=review[code], vocabulary_id=vocabulary)
    found = _query(conn, f"""select {', '.join(CONCEPT_COLS)} from vocab.concept
        where standard_concept = 'S' and invalid_reason is null and vocabulary_id = any(%(v)s)
          and concept_code = any(%(c)s)""",
                   {"v": sorted(set(r.vocabulary_id)), "c": r.concept_code.tolist()})
    m = r.merge(found, on=["vocabulary_id", "concept_code"], how="left")
    missing = m[m.concept_id.isna()]
    if len(missing):
        raise CrosswalkError("codes not in the vocabulary as valid standard concepts: "
                             + ", ".join(missing.vocabulary_id + " " + missing.concept_code))
    return m.assign(concept_id=m.concept_id.astype(int))


def check_complete(have: pd.DataFrame, need: pd.DataFrame, keys: list[str], what: str) -> None:
    m = need[keys].merge(have[keys].drop_duplicates(), on=keys, how="left", indicator=True)
    gaps = m[m._merge == "left_only"]
    if len(gaps):
        raise CrosswalkError(f"{what} without a review entry: "
                             + "; ".join(" / ".join(map(str, r)) for r in gaps[keys].itertuples(index=False)))


def cdisc_terms(conn: psycopg.Connection) -> pd.DataFrame:
    """Non-standard CDISC vocabulary concepts of submission values, for *_source_concept_id fields."""
    need = _query(conn, TERMS["cdisc"]).dropna()
    concepts = _query(conn, f"select {', '.join(CONCEPT_COLS)} from vocab.concept where vocabulary_id = 'CDISC' "
                            "and invalid_reason is null")
    rows = []
    for codelist, value in need.itertuples(index=False):
        if codelist == "LBTESTCD":  # code 'C64431-ALB': NCI code, then the submission value
            hit = concepts[(concepts.domain_id == "Measurement") & (concepts.concept_code.str.split("-", n=1).str[1] == value)]
            if len(hit) > 1:  # MCH is also an organism test code
                lbtest = conn.execute("select min(lbtest) from sdtm.lb where lbtestcd = %s", (value,)).fetchone()[0]
                hit = hit[hit.concept_name.str.lower() == lbtest.lower()]
        elif codelist == "SEX":
            hit = concepts[concepts.concept_code == CDISC_SEX.get(value, "")]
        else:
            hit = concepts[(concepts.concept_class_id == "Social Context") & (concepts.concept_name.str.upper() == value)]
        c = hit.iloc[0] if len(hit) == 1 else None
        row = {"codelist": codelist, "submission_value": value, "concept_id": 0 if c is None else int(c.concept_id)}
        row |= {k: "" if c is None else (c[k] or "") for k in CONCEPT_COLS[1:]}
        rows.append({**row, "note": "not in the CDISC vocabulary" if c is None else ""})
    return pd.DataFrame(rows)


def build(conn: psycopg.Connection, review_dir: Path) -> dict[str, pd.DataFrame]:
    review = {p.stem: read_review(p) for p in sorted(review_dir.glob("*.csv"))}
    lab = by_code(conn, review["lab_tests"], "loinc_code", "LOINC")
    need = _query(conn, TERMS["lab"])
    check_complete(lab, need, ["lbcat", "lbtestcd", "lbstresu"], "lab tests")
    units = by_code(conn, review["lab_units"], "ucum_code", "UCUM")
    check_complete(units, need[need.lbstresu != ""].rename(columns={"lbstresu": "unit"}), ["unit"], "lab units")
    values = by_code(conn, review["lab_values"], "concept_code", review["lab_values"].vocabulary_id)
    check_complete(values, _query(conn, TERMS["lab_values"]), ["lbtestcd", "lbstresc"], "categorical lab results")
    return {
        "crosswalk_condition_terms": condition_terms(conn, review["condition_terms"]),
        "crosswalk_drug_terms": drug_terms(conn, review["drug_terms"]),
        "crosswalk_lab_tests": lab[["lbcat", "lbtestcd", "lbstresu", *CONCEPT_COLS, "note"]],
        "crosswalk_lab_units": units[["unit", *CONCEPT_COLS, "note"]],
        "crosswalk_lab_values": values[["lbtestcd", "lbstresc", *CONCEPT_COLS, "note"]],
        "crosswalk_cdisc_terms": cdisc_terms(conn),
    }


def write_seeds(seeds: dict[str, pd.DataFrame], seed_dir: Path) -> None:
    for name, df in seeds.items():
        df.to_csv(seed_dir / f"{name}.csv", index=False, lineterminator="\n")
