"""Command-line entry point: cdisc-omop <command>."""

from __future__ import annotations

import argparse
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _fetch(args: argparse.Namespace) -> None:
    from .fetch import fetch

    fetch(args.config, args.root)


def _define(args: argparse.Namespace) -> None:
    from .define_xml import parse_define

    for std in ("sdtm", "adam"):
        d = parse_define(args.raw / std / "define.xml")
        out = args.out / std
        d.write(out)
        sizes = ", ".join(f"{k} {len(v)}" for k, v in d.tables().items() if k != "study")
        print(f"{std}: {sizes} -> {out}")


def _inventory(args: argparse.Namespace) -> None:
    from .inventory import run_inventory
    from .report import write_step1

    cfg = args.config_dir
    inv = run_inventory(args.raw, cfg / "vocabularies.yaml")
    written = write_step1(
        inv, cfg / "vocabularies.yaml", cfg / "sources.yaml", cfg / "fixture_sources.yaml",
        args.reports / "step1_inventory.md", args.reports / "inventory",
    )
    print(f"wrote {len(written)} files under {args.reports}")


def _spec(args: argparse.Namespace) -> None:
    import sys

    import pandas as pd

    from .spec import classify_variables, custom_concept_counts, load_cdm_fields, load_spec, render, validate_structure
    from .xpt import read_xpt

    spec = load_spec(args.spec)
    cdm = load_cdm_fields(args.config_dir / "omop" / "OMOP_CDMv5.4_Field_Level.csv")
    errors = validate_structure(spec, cdm)
    variables = pd.read_csv(args.define / "variables.csv", dtype=str)
    cov = classify_variables(spec, variables)
    errors += cov.errors

    def load(ds: str) -> pd.DataFrame:
        df = read_xpt(args.raw / f"{ds.lower()}.xpt").df
        return df.apply(lambda s: s.str.strip() if s.dtype == object else s)

    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(f"{len(errors)} problems in {args.spec}")
    counts = custom_concept_counts(spec, load)
    render(spec, cdm, cov, counts, args.reports / "step3_mapping_specification.md", args.reports / "step3")
    from .dbt_artifacts import cdm_fields_macro, fixed_concepts_seed

    (args.dbt / "macros" / "cdm_v54_fields.sql").write_text(cdm_fields_macro(cdm), encoding="utf-8")
    fixed_concepts_seed(spec).to_csv(args.dbt / "seeds" / "fixed_concepts.csv", index=False)
    print(f"specification valid: {len(cov.table)} SDTM variables accounted for; wrote {args.reports / 'step3_mapping_specification.md'}")
    print(f"wrote {args.dbt / 'macros' / 'cdm_v54_fields.sql'} and {args.dbt / 'seeds' / 'fixed_concepts.csv'}")


def _load_sdtm(args: argparse.Namespace) -> None:
    from .db import connect
    from .load_sdtm import load_sdtm

    with connect() as conn:
        counts = load_sdtm(conn, args.raw)
    print(f"loaded {len(counts)} SDTM datasets into schema sdtm: " + ", ".join(f"{k} {v:,}" for k, v in counts.items()))


def _vocab(args: argparse.Namespace) -> None:
    from .db import connect
    from .vocab import extract_all, load

    if args.zip:
        extract_all(args.zip, args.dir)
        print(f"extracted {len(args.zip)} Athena zip(s) -> {args.dir}")
    with connect() as conn:
        info = load(conn, args.dir, force=args.force)
    if info["skipped"]:
        print(f"vocabulary {info['release']} already loaded (same files); use --force to reload")
    else:
        print(f"loaded vocabulary {info['release']} from {info['bundles']} bundle(s): " + ", ".join(f"{k} {v:,}" for k, v in info["rows"].items()))


def _vocab_stub(args: argparse.Namespace) -> None:
    from .db import connect
    from .spec import load_spec
    from .vocab_stub import load_stub

    with connect() as conn:
        info = load_stub(conn, load_spec(args.spec), REPO / "dbt" / "seeds")
    print(f"loaded stub vocabulary: {info['concepts']} concepts (specification and crosswalk seeds)")


def _crosswalk(args: argparse.Namespace) -> None:
    from .crosswalk import build, write_seeds
    from .db import connect

    with connect() as conn:
        seeds = build(conn, args.review)
    write_seeds(seeds, args.seeds)
    for name, df in seeds.items():
        print(f"{name}: {len(df)} rows, {int((df.concept_id != 0).sum())} with a concept")
        if "method" in df.columns:
            print("  " + ", ".join(f"{k} {v}" for k, v in df.method.value_counts().items()))
            for term in df.loc[df.method == "unmatched", "term"]:
                print(f"  needs a review entry: {term}")


def _build_report(args: argparse.Namespace) -> None:
    from .build_report import build_report
    from .db import connect

    with connect() as conn:
        out = build_report(conn, REPO)
    print(f"wrote {out}")


def _audit(args: argparse.Namespace) -> None:
    from .audit import run_audit
    from .db import connect

    with connect() as conn:
        out = run_audit(conn, REPO)
    print(f"wrote {out}")


def _dbt(args: argparse.Namespace) -> None:
    import subprocess
    import sys

    from .db import load_env

    load_env()
    dbt = Path(sys.executable).parent / "dbt"
    cmd = [str(dbt), *args.dbt_args, "--project-dir", str(REPO / "dbt"), "--profiles-dir", str(REPO / "dbt")]
    sys.exit(subprocess.call(cmd))


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="cdisc-omop")
    sub = p.add_subparsers(dest="command", required=True)

    f = sub.add_parser("fetch", help="download and verify the CDISC Pilot 01 files")
    f.add_argument("--config", type=Path, default=REPO / "config" / "sources.yaml")
    f.add_argument("--root", type=Path, default=REPO)
    f.set_defaults(func=_fetch)

    d = sub.add_parser("define", help="parse SDTM and ADaM define.xml into a data dictionary")
    d.add_argument("--raw", type=Path, default=REPO / "data" / "raw")
    d.add_argument("--out", type=Path, default=REPO / "data" / "derived" / "define")
    d.set_defaults(func=_define)

    i = sub.add_parser("inventory", help="step 1 inventory report (aggregate counts only)")
    i.add_argument("--raw", type=Path, default=REPO / "data" / "raw")
    i.add_argument("--config-dir", type=Path, default=REPO / "config")
    i.add_argument("--reports", type=Path, default=REPO / "reports")
    i.set_defaults(func=_inventory)

    s = sub.add_parser("spec", help="validate the OMOP mapping specification and write the step 3 report")
    s.add_argument("--spec", type=Path, default=REPO / "config" / "omop_mapping.yaml")
    s.add_argument("--config-dir", type=Path, default=REPO / "config")
    s.add_argument("--define", type=Path, default=REPO / "data" / "derived" / "define" / "sdtm")
    s.add_argument("--raw", type=Path, default=REPO / "data" / "raw" / "sdtm")
    s.add_argument("--reports", type=Path, default=REPO / "reports")
    s.add_argument("--dbt", type=Path, default=REPO / "dbt")
    s.set_defaults(func=_spec)

    ls = sub.add_parser("load-sdtm", help="step 4: load the SDTM .xpt files into PostgreSQL schema sdtm")
    ls.add_argument("--raw", type=Path, default=REPO / "data" / "raw" / "sdtm")
    ls.set_defaults(func=_load_sdtm)

    v = sub.add_parser("vocab", help="step 4: load the Athena vocabulary (zip or folder) into schema vocab")
    v.add_argument("--zip", type=Path, nargs="+",
                   help="Athena download(s) of one release (.zip); extracted into --dir first")
    v.add_argument("--dir", type=Path, default=REPO / "data" / "vocab")
    v.add_argument("--force", action="store_true", help="reload even if the same release is loaded")
    v.set_defaults(func=_vocab)

    vs = sub.add_parser("vocab-stub", help="load a stub vocabulary of the spec's fixed concepts (CI)")
    vs.add_argument("--spec", type=Path, default=REPO / "config" / "omop_mapping.yaml")
    vs.set_defaults(func=_vocab_stub)

    x = sub.add_parser("crosswalk", help="step 4: match AE, MH, CM and LB terms to concepts; writes the dbt crosswalk seeds")
    x.add_argument("--review", type=Path, default=REPO / "config" / "crosswalk_review")
    x.add_argument("--seeds", type=Path, default=REPO / "dbt" / "seeds")
    x.set_defaults(func=_crosswalk)

    r = sub.add_parser("build-report", help="step 4 report: build counts, coverage, date checks, dbt tests, DQD")
    r.set_defaults(func=_build_report)

    a = sub.add_parser("audit", help="step 5 information-loss audit: ADaM against OMOP")
    a.set_defaults(func=_audit)

    b = sub.add_parser("dbt", help="run dbt on dbt/ with the .env connection, e.g. 'cdisc-omop dbt build'")
    b.add_argument("dbt_args", nargs=argparse.REMAINDER)
    b.set_defaults(func=_dbt)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
