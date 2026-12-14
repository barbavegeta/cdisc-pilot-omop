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
    print(f"specification valid: {len(cov.table)} SDTM variables accounted for; wrote {args.reports / 'step3_mapping_specification.md'}")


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
    s.set_defaults(func=_spec)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
