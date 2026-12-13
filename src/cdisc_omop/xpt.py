"""Read SAS v5 transport (.xpt) files.

XPT has no encoding field. Most pilot files are ASCII; TS.xpt holds Windows-1252 typographic quotes
(byte 0x92), so files that are not valid UTF-8 are read as Windows-1252 and the encoding is reported.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pyreadstat


@dataclass
class XptData:
    df: pd.DataFrame
    labels: dict[str, str]
    file_label: str | None
    encoding: str


def read_xpt(path: Path, usecols: list[str] | None = None) -> XptData:
    for enc in ("UTF-8", "WINDOWS-1252"):
        try:
            df, meta = pyreadstat.read_xport(str(path), encoding=enc, usecols=usecols)
        except UnicodeDecodeError:
            continue
        return XptData(df=df, labels=dict(meta.column_names_to_labels), file_label=meta.file_label, encoding=enc)
    raise ValueError(f"{path}: neither UTF-8 nor Windows-1252")


def is_blank(s: pd.Series) -> pd.Series:
    """Missing in the SAS sense: NaN for numerics, empty string for characters."""
    if pd.api.types.is_numeric_dtype(s):
        return s.isna()
    return s.isna() | (s.astype("string").str.strip() == "")


def as_code_strings(s: pd.Series) -> pd.Series:
    """Values as they would appear as CodedValue in define.xml (1.0 -> '1')."""
    s = s[~is_blank(s)]
    if pd.api.types.is_numeric_dtype(s):
        return s.map(lambda x: f"{float(x):.10g}")
    return s.astype("string").str.strip()
