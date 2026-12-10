"""T1.2  Download male CNS v1.0 (Berg et al.) from the public Janelia GCS bucket.

Source: gs://flyem-male-cns/v1.0/connectome-data/flat-connectome/ , read
anonymously over HTTPS through the Google Cloud Storage JSON API (no gsutil,
no Google account, no neuPrint token needed).

Files (see config/default.yaml):
  * body-annotations-...feather       one row per body (neuron/fragment): type, side, class...
  * body-neurotransmitters-...feather predicted neurotransmitter per body
  * connectome-weights-...feather     edge list: body_pre, body_post, weight (synapse count)

"minconf-0.5" means synapses were kept if the detector's confidence was >= 0.5.
The bucket also has larger synapse-level tables (up to 13 GB) that we do not need.

Usage:
    python src/get_male_cns.py --list | --partial | (full)
    python src/get_male_cns.py --list --all   # list every file in the folder
"""
from __future__ import annotations

import sys
import urllib.parse
from pathlib import Path

from download_utils import REPO_ROOT, RemoteFile, common_args, gcs_md5_to_hex, load_config, run_plan, session

API = "https://storage.googleapis.com/storage/v1/b/{bucket}/o"


def list_bucket(bucket: str, prefix: str) -> list[dict]:
    sess, items, token = session(), [], None
    while True:
        params = {"prefix": prefix, "maxResults": 1000}
        if token:
            params["pageToken"] = token
        r = sess.get(API.format(bucket=bucket), params=params, timeout=60)
        r.raise_for_status()
        d = r.json()
        items += d.get("items", [])
        token = d.get("nextPageToken")
        if not token:
            return items


def build_plan(cfg: dict, all_files: bool = False) -> list[RemoteFile]:
    c = cfg["datasets"]["male_cns"]
    items = {Path(o["name"]).name: o for o in list_bucket(c["bucket"], c["prefix"]) if not o["name"].endswith("/")}
    names = sorted(items) if all_files else c["files"]
    files = []
    for n in names:
        o = items[n]
        url = (f"https://storage.googleapis.com/download/storage/v1/b/{c['bucket']}/o/"
               f"{urllib.parse.quote(o['name'], safe='')}?alt=media")
        files.append(RemoteFile(n, url, int(o["size"]), gcs_md5_to_hex(o["md5Hash"]) if "md5Hash" in o else None, "gcs"))
    return files


def main() -> int:
    p = common_args(__doc__.splitlines()[0])
    p.add_argument("--all", action="store_true", help="plan every file in the folder, not just the config list")
    args = p.parse_args()
    cfg = load_config(args.config)
    out = Path(args.out) if args.out else REPO_ROOT / cfg["paths"]["raw"] / "male_cns"
    return run_plan(build_plan(cfg, args.all), out, args, cfg)


if __name__ == "__main__":
    sys.exit(main())
