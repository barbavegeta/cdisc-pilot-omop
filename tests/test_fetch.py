import hashlib
import subprocess
from pathlib import Path

import pytest
import yaml

from cdisc_omop.fetch import SourceFile, git_blob_sha1, is_valid, load_sources

REPO = Path(__file__).resolve().parents[1]


def test_git_blob_sha1_matches_git(tmp_path):
    p = tmp_path / "x.txt"
    p.write_bytes(b"hello world\n")
    # value from `git hash-object` for the same bytes
    assert git_blob_sha1(p) == "3b18e512dba79e4c8300dd08aeb37f8e728b8dad"
    try:
        out = subprocess.run(["git", "hash-object", str(p)], capture_output=True, text=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        pytest.skip("git not available")
    assert git_blob_sha1(p) == out.stdout.strip()


def test_is_valid_rejects_wrong_size_and_content(tmp_path):
    p = tmp_path / "f.bin"
    p.write_bytes(b"abc")
    sha = hashlib.sha1(b"blob 3\0abc").hexdigest()
    assert is_valid(p, SourceFile("f.bin", "f.bin", 3, sha))
    assert not is_valid(p, SourceFile("f.bin", "f.bin", 4, sha))
    p.write_bytes(b"abd")
    assert not is_valid(p, SourceFile("f.bin", "f.bin", 3, sha))
    assert not is_valid(tmp_path / "missing", SourceFile("m", "m", 3, sha))


def test_sources_config_is_pinned_and_complete():
    src = load_sources(REPO / "config" / "sources.yaml")
    assert len(src.commit) == 40
    dests = {f.dest for f in src.files}
    for d in ("dm", "ae", "ex", "ds", "sv", "qs", "lb", "vs", "cm", "mh", "ta", "te", "tv", "se"):
        assert f"sdtm/{d}.xpt" in dests
    for d in ("adsl", "adae", "adqsadas", "adqscibc", "adqsnpix"):
        assert f"adam/{d}.xpt" in dests
    assert {"sdtm/define.xml", "adam/define.xml"} <= dests
    assert all(len(f.git_blob_sha1) == 40 and f.size > 0 for f in src.files)
    url = src.url(next(f for f in src.files if " " in f.path))
    assert " " not in url and src.commit in url


def test_load_sources_rejects_duplicate_dest(tmp_path):
    cfg = yaml.safe_load((REPO / "config" / "sources.yaml").read_text())
    cfg["files"].append(dict(cfg["files"][0]))
    p = tmp_path / "s.yaml"
    p.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError):
        load_sources(p)
