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

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
