"""Download the CDISC Pilot 01 files listed in config/sources.yaml and verify them.

Each file is pinned to one commit of the CDISC repository and checked against its git blob SHA-1
and size, so a download is either byte-identical to that commit or rejected. Files already present
and valid are skipped, so the command can be re-run after an interruption.
"""

from __future__ import annotations

import hashlib
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import yaml

CHUNK = 1 << 20


@dataclass(frozen=True)
class SourceFile:
    dest: str
    path: str
    size: int
    git_blob_sha1: str


@dataclass(frozen=True)
class Sources:
    repository: str
    commit: str
    url_template: str
    dest_root: str
    files: tuple[SourceFile, ...]

    def url(self, f: SourceFile) -> str:
        return self.url_template.format(
            repository=self.repository,
            commit=self.commit,
            path=urllib.parse.quote(f.path),
        )


def load_sources(config: Path) -> Sources:
    raw = yaml.safe_load(Path(config).read_text())
    files = tuple(SourceFile(**f) for f in raw["files"])
    dests = [f.dest for f in files]
    if len(set(dests)) != len(dests):
        raise ValueError("duplicate dest paths in sources config")
    return Sources(
        repository=raw["repository"],
        commit=raw["commit"],
        url_template=raw["url_template"],
        dest_root=raw["dest_root"],
        files=files,
    )


def git_blob_sha1(path: Path) -> str:
    """SHA-1 of a file as git stores it: sha1(b'blob <size>\\0' + content)."""
    path = Path(path)
    h = hashlib.sha1(f"blob {path.stat().st_size}\0".encode())
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def is_valid(path: Path, f: SourceFile) -> bool:
    path = Path(path)
    return path.is_file() and path.stat().st_size == f.size and git_blob_sha1(path) == f.git_blob_sha1


def _download(url: str, out: Path, retries: int = 4) -> None:
    tmp = out.with_name(out.name + ".part")
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "cdisc-omop-fetch"})
            with urllib.request.urlopen(req, timeout=60) as resp, tmp.open("wb") as fh:
                for chunk in iter(lambda: resp.read(CHUNK), b""):
                    fh.write(chunk)
            tmp.replace(out)
            return
        except OSError:
            if attempt == retries:
                raise
            time.sleep(2**attempt)


def fetch(config: Path, root: Path, log=print) -> list[Path]:
    """Download every file in the config under root/dest_root; return the verified paths."""
    src = load_sources(config)
    base = Path(root) / src.dest_root
    done = []
    for f in src.files:
        out = base / f.dest
        out.parent.mkdir(parents=True, exist_ok=True)
        if is_valid(out, f):
            log(f"ok      {f.dest}")
        else:
            log(f"get     {f.dest} ({f.size / 1e6:.1f} MB)")
            _download(src.url(f), out)
            if not is_valid(out, f):
                out.unlink(missing_ok=True)
                raise RuntimeError(f"{f.dest}: size or git blob SHA-1 does not match commit {src.commit}")
        done.append(out)
    log(f"{len(done)} files verified against {src.repository}@{src.commit[:12]}")
    return done
