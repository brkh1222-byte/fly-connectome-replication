"""T1.3  Download BANC v888 (Bates et al.) from Harvard Dataverse.

Source: Harvard Dataverse dataset doi:10.7910/DVN/7WTH1N (CC BY 4.0), using the
public Dataverse API. No account or API token is needed for the files we use.
Some files in the dataset (the 277 "chunk_XXXX.parquet" influence shards) are
*restricted*: Dataverse answers HTTP 403 for them without an approved access
request. We do not need them.

The API's file list gives each file's size, MD5 checksum and whether it is
restricted, so ``--list --all`` prints the whole dataset inventory.

Usage:
    python src/get_banc.py --list [--all] | --partial | (full)
"""
from __future__ import annotations

import sys
from pathlib import Path

from download_utils import REPO_ROOT, RemoteFile, common_args, load_config, run_plan, session

BASE = "https://dataverse.harvard.edu"


def dataset_files(doi: str) -> list[dict]:
    r = session().get(f"{BASE}/api/datasets/:persistentId/", params={"persistentId": doi}, timeout=60)
    r.raise_for_status()
    return r.json()["data"]["latestVersion"]["files"]


def build_plan(cfg: dict, all_files: bool = False) -> list[RemoteFile]:
    c = cfg["datasets"]["banc"]
    entries = {f["dataFile"]["filename"]: f for f in dataset_files(c["dataverse_doi"])}
    names = sorted(entries) if all_files else c["files"]
    files = []
    for n in names:
        e = entries[n]
        df = e["dataFile"]
        md5 = df.get("md5") or (df.get("checksum", {}).get("value") if df.get("checksum", {}).get("type") == "MD5" else None)
        files.append(RemoteFile(n, f"{BASE}/api/access/datafile/{df['id']}", int(df["filesize"]), md5,
                                "RESTRICTED" if e.get("restricted") else "public"))
    return files


def main() -> int:
    p = common_args(__doc__.splitlines()[0])
    p.add_argument("--all", action="store_true", help="plan every file in the dataset")
    args = p.parse_args()
    cfg = load_config(args.config)
    out = Path(args.out) if args.out else REPO_ROOT / cfg["paths"]["raw"] / "banc"
    plan = build_plan(cfg, args.all)
    restricted = [f.name for f in plan if f.note == "RESTRICTED"]
    if restricted:
        print(f"{len(restricted)} restricted file(s) need a Dataverse access request: "
              f"{restricted[:3]}{' ...' if len(restricted) > 3 else ''}")
    return run_plan(plan, out, args, cfg)


if __name__ == "__main__":
    sys.exit(main())
