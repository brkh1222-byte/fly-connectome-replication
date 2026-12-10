"""Shared helpers for the download scripts (get_flywire.py, get_male_cns.py, get_banc.py).

What this does, in plain language
---------------------------------
Each download script first builds a *plan*: a list of files, each with a URL,
its size in bytes (asked from the server before downloading anything) and,
where the server provides one, a checksum (an MD5 "fingerprint" of the file).

Then you choose one of three modes:

* ``--list``     only print the plan (file names + sizes). Nothing is downloaded.
* ``--partial``  download only the first ~1 MB of every file (an HTTP "Range"
                 request). This tests that the URL works and needs no login,
                 without spending time or disk on huge files.
* (default)      download the full files, refusing if the total is bigger than
                 ``download.max_total_gb`` in config/default.yaml unless you
                 pass ``--force``.

Full downloads go to a ``.part`` file first and are renamed only when complete,
so a half-finished download is never mistaken for a good one. If a checksum is
known, the finished file is checked against it. Every run appends a line per
file to ``data/raw/<dataset>/MANIFEST.tsv`` so you can see later exactly what
was downloaded, when, from where, and whether the checksum matched.

Allowed sources only: Zenodo, the Janelia Google Cloud bucket, Harvard Dataverse
and GitHub (for Shiu's MIT-licensed model inputs). No flywire.ai / Codex / CAVE.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path

import requests
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_HOSTS = ("flywire.ai", "codex.flywire.ai", "cave", "global.daf-apis.com")
USER_AGENT = "fly-connectome-replication-downloader/0.1"


@dataclass
class RemoteFile:
    name: str            # file name to save as
    url: str             # direct download URL
    size: int | None     # bytes, as reported by the server (None if unknown)
    md5_hex: str | None = None  # expected MD5 checksum, hex string
    note: str = ""


def load_config(path: str | Path | None = None) -> dict:
    path = Path(path) if path else REPO_ROOT / "config" / "default.yaml"
    with open(path) as f:
        return yaml.safe_load(f)


def check_url_allowed(url: str) -> None:
    """Stop immediately if a URL points at a service we must not use."""
    low = url.lower()
    for bad in FORBIDDEN_HOSTS:
        if bad in low.split("/")[2]:
            raise RuntimeError(f"Refusing to contact {url}: {bad} is not allowed (see CLAUDE.md).")


def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    # ask for the raw bytes, not a gzip-compressed transfer, so that sizes and
    # checksums refer to the file itself
    s.headers["Accept-Encoding"] = "identity"
    return s


def head_size(url: str, sess: requests.Session) -> int | None:
    """Ask the server for a file's size without downloading it."""
    check_url_allowed(url)
    r = sess.head(url, allow_redirects=True, timeout=60)
    if r.status_code == 200 and "Content-Length" in r.headers:
        return int(r.headers["Content-Length"])
    # some servers do not answer HEAD properly: ask for 1 byte instead
    r = sess.get(url, headers={"Range": "bytes=0-0"}, stream=True, timeout=60)
    r.close()
    cr = r.headers.get("Content-Range", "")
    if "/" in cr:
        return int(cr.split("/")[-1])
    return None


def gcs_md5_to_hex(b64: str) -> str:
    """Google Cloud gives MD5 as base64; convert to the usual hex form."""
    return base64.b64decode(b64).hex()


def human(n: int | None) -> str:
    if n is None:
        return "?"
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if n < 1000:
            return f"{n:.1f} {unit}"
        n /= 1000
    return f"{n:.1f} PB"


def print_plan(files: list[RemoteFile]) -> int:
    total = 0
    print(f"{'file':60s} {'size':>10s}  md5")
    for f in files:
        print(f"{f.name:60s} {human(f.size):>10s}  {f.md5_hex or '-'}")
        total += f.size or 0
    print(f"{'TOTAL':60s} {human(total):>10s}")
    return total


def md5_of(path: Path, chunk: int = 1 << 22) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def _manifest(outdir: Path, f: RemoteFile, mode: str, nbytes: int, status: str) -> None:
    mpath = outdir / "MANIFEST.tsv"
    new = not mpath.exists()
    with open(mpath, "a") as fh:
        if new:
            fh.write("utc_time\tmode\tfile\tbytes_on_disk\tremote_size\tmd5_expected\tstatus\turl\n")
        fh.write(
            f"{dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}\t{mode}\t{f.name}\t"
            f"{nbytes}\t{f.size}\t{f.md5_hex or ''}\t{status}\t{f.url}\n"
        )


def fetch(f: RemoteFile, outdir: Path, sess: requests.Session, partial_bytes: int | None = None) -> str:
    """Download one file (or only its first ``partial_bytes``). Returns a status string."""
    check_url_allowed(f.url)
    outdir.mkdir(parents=True, exist_ok=True)
    if partial_bytes:
        dest = outdir / "_partial" / (f.name + f".first{partial_bytes}B")
        dest.parent.mkdir(parents=True, exist_ok=True)
        r = sess.get(f.url, headers={"Range": f"bytes=0-{partial_bytes - 1}"}, stream=True,
                     timeout=120, allow_redirects=True)
        if r.status_code not in (200, 206):
            status = f"HTTP {r.status_code}: {r.text[:300]!r}"
            _manifest(outdir, f, "partial", 0, status)
            return status
        n = 0
        with open(dest, "wb") as fh:
            for block in r.iter_content(1 << 16):
                fh.write(block[: partial_bytes - n])
                n += len(block)
                if n >= partial_bytes:
                    break
        r.close()
        status = f"ok (HTTP {r.status_code}, {min(n, partial_bytes)} bytes, no login needed)"
        _manifest(outdir, f, "partial", dest.stat().st_size, status)
        return status

    dest = outdir / f.name
    if dest.exists() and f.size is not None and dest.stat().st_size == f.size:
        status = "already present (size matches)"
        _manifest(outdir, f, "full", dest.stat().st_size, status)
        return status
    tmp = dest.with_suffix(dest.suffix + ".part")
    have = tmp.stat().st_size if tmp.exists() else 0
    headers = {"Range": f"bytes={have}-"} if have else {}
    r = sess.get(f.url, headers=headers, stream=True, timeout=300, allow_redirects=True)
    if r.status_code not in (200, 206):
        status = f"HTTP {r.status_code}: {r.text[:300]!r}"
        _manifest(outdir, f, "full", 0, status)
        return status
    mode = "ab" if r.status_code == 206 else "wb"
    try:
        from tqdm import tqdm
        bar = tqdm(total=f.size, initial=have if mode == "ab" else 0, unit="B", unit_scale=True, desc=f.name)
    except ImportError:  # pragma: no cover
        bar = None
    with open(tmp, mode) as fh:
        for block in r.iter_content(1 << 20):
            fh.write(block)
            if bar:
                bar.update(len(block))
    if bar:
        bar.close()
    size = tmp.stat().st_size
    if f.size is not None and size != f.size:
        status = f"INCOMPLETE: {size} of {f.size} bytes (rerun to resume)"
        _manifest(outdir, f, "full", size, status)
        return status
    if f.md5_hex:
        got = md5_of(tmp)
        if got != f.md5_hex:
            status = f"CHECKSUM MISMATCH: expected {f.md5_hex}, got {got}"
            _manifest(outdir, f, "full", size, status)
            return status
        status = "ok (md5 verified)"
    else:
        status = "ok (size verified, no checksum available)"
    tmp.rename(dest)
    _manifest(outdir, f, "full", size, status)
    return status


def common_args(description: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--config", default=None, help="config YAML (default: config/default.yaml)")
    p.add_argument("--out", default=None, help="output folder (default: data/raw/<dataset>)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--list", action="store_true", help="only list files and sizes")
    g.add_argument("--partial", action="store_true", help="download only the first ~1 MB of each file")
    p.add_argument("--force", action="store_true", help="allow downloads above download.max_total_gb")
    p.add_argument("--only", nargs="*", default=None, help="only these file names")
    # every script in this repo takes --device; downloads do not use it
    p.add_argument("--device", default="cpu", choices=["cpu", "cuda"], help=argparse.SUPPRESS)
    return p


def run_plan(files: list[RemoteFile], outdir: Path, args, cfg: dict) -> int:
    """Shared main loop. Returns a process exit code."""
    if args.only:
        files = [f for f in files if f.name in set(args.only)]
    total = print_plan(files)
    if args.list:
        return 0
    sess = session()
    if args.partial:
        nbytes = int(cfg["download"]["partial_test_bytes"])
        bad = 0
        for f in files:
            s = fetch(f, outdir, sess, partial_bytes=nbytes)
            print(f"[partial] {f.name}: {s}")
            bad += not s.startswith("ok")
        return 1 if bad else 0
    limit = float(cfg["download"]["max_total_gb"]) * 1e9
    if total > limit and not args.force:
        print(f"Total {human(total)} is above the {human(int(limit))} limit; use --force or --only.",
              file=sys.stderr)
        return 2
    bad = 0
    for f in files:
        s = fetch(f, outdir, sess)
        print(f"[full] {f.name}: {s}")
        bad += not s.startswith(("ok", "already"))
    return 1 if bad else 0
