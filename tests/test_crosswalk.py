"""Unit tests for the crosswalk rules (no database, no CDISC data, invented terms)."""

import pandas as pd
import pytest

from cdisc_omop.crosswalk import CONCEPT_COLS, CrosswalkError, assemble, check_complete, choose, resolve_review
from cdisc_omop.vocab_stub import crosswalk_rows


def concept(cid, name, domain="Condition", cls="Disorder"):
    return dict(zip(CONCEPT_COLS, [cid, name, domain, "SNOMED", cls, "S", str(cid)]))


def matches(*rows):
    return pd.DataFrame([{"term": t, **c, "method": m} for t, c, m in rows])


def test_choose_prefers_domain_then_name():
    out = choose(matches(
        ("A", concept(1, "a", "Observation"), "name"), ("A", concept(2, "x"), "synonym"),
        ("B", concept(3, "b"), "synonym"), ("B", concept(4, "b"), "name"),
    ), ["Condition", "Observation"])
    assert dict(zip(out.term, out.concept_id)) == {"A": 2, "B": 4}


def test_choose_stops_on_a_tie():
    with pytest.raises(CrosswalkError, match="A"):
        choose(matches(("A", concept(1, "a"), "synonym"), ("A", concept(2, "a2"), "synonym")), ["Condition"])


def test_choose_accepts_one_concept_found_twice():
    c = concept(1, "a")
    assert len(choose(matches(("A", c, "synonym"), ("A", c, "synonym")))) == 1


def test_resolve_review_needs_a_valid_target():
    review = pd.DataFrame({"term": ["A", "B"], "concept_name": ["Pain", ""], "note": ["", "none fits"]})
    concepts = pd.DataFrame([concept(9, "Pain")])
    assert resolve_review(review, concepts).concept_id.tolist() == [9]
    with pytest.raises(CrosswalkError, match="A -> Pain"):
        resolve_review(review, concepts.assign(concept_name="Ache"))


def test_assemble_review_overrides_and_unmatched_get_zero():
    terms = pd.DataFrame({"term": ["A", "B", "C", "D"]})
    auto = matches(("A", concept(1, "a"), "name"), ("B", concept(2, "b"), "synonym"))
    review = pd.DataFrame({"term": ["B", "C"], "concept_name": ["Pain", ""], "note": ["broader", "none fits"]})
    out = assemble(terms, auto, review, resolve_review(review, pd.DataFrame([concept(9, "Pain")]))).set_index("term")
    assert out.concept_id.to_dict() == {"A": 1, "B": 9, "C": 0, "D": 0}
    assert out.method.to_dict() == {"A": "name", "B": "review", "C": "review: no concept fits", "D": "unmatched"}
    assert out.note["B"] == "broader"


def test_assemble_rejects_review_of_unknown_terms():
    review = pd.DataFrame({"term": ["Z"], "concept_name": [""], "note": [""]})
    with pytest.raises(CrosswalkError, match="Z"):
        assemble(pd.DataFrame({"term": ["A"]}), pd.DataFrame(), review, pd.DataFrame())


def test_check_complete_lists_the_gaps():
    have = pd.DataFrame({"unit": ["g/L"]})
    check_complete(have, pd.DataFrame({"unit": ["g/L"]}), ["unit"], "units")
    with pytest.raises(CrosswalkError, match="mol/L"):
        check_complete(have, pd.DataFrame({"unit": ["g/L", "mol/L"]}), ["unit"], "units")


def test_stub_takes_the_crosswalk_concepts(tmp_path):
    cols = ["term", *CONCEPT_COLS, "method", "note"]
    pd.DataFrame([{"term": "A", **concept(5, "Fall", "Observation"), "method": "name", "note": ""},
                  {"term": "B", "concept_id": 0, "method": "unmatched", "note": ""}], columns=cols).to_csv(
        tmp_path / "crosswalk_condition_terms.csv", index=False)
    (tmp_path / "crosswalk_drug_terms.csv").write_text("term,concept_id,method,note\n")  # header only
    rows = crosswalk_rows(tmp_path)
    assert [r[:7] for r in rows] == [(5, "Fall", "Observation", "SNOMED", "Disorder", "S", "5")]
