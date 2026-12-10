"""T1.1  Download FlyWire v783 (Zenodo) + Shiu et al. model inputs (GitHub).

Sources (no flywire.ai, Codex or CAVE):
  * Zenodo record 10676866, doi:10.5281/zenodo.10676866, "FlyWire Whole-brain
    Connectome Connectivity Data", version 783.0, CC BY 4.0.
  * github.com/philshiu/Drosophila_brain_model (MIT): Completeness_783.csv
    (the neuron list / index order the model uses) and Connectivity_783.parquet
    (pre index, post index, signed synapse count), plus model.py/utils.py.
  * github.com/flyconnectome/flywire_annotations (Schlegel et al. 2024):
    per-neuron cell types, side, super_class and top neurotransmitter for v783.

Sizes are asked from the servers at run time; see notes/data_access.md.

Usage:
    python src/get_flywire.py --list       # sizes only
    python src/get_flywire.py --partial    # test URLs with ~1 MB each
    python src/get_flywire.py              # full download into data/raw/flywire
"""
from __future__ import annotations

import sys
from pathlib import Path

from download_utils import REPO_ROOT, RemoteFile, common_args, head_size, load_config, run_plan, session


def build_plan(cfg: dict) -> list[RemoteFile]:
    c = cfg["datasets"]["flywire"]
    sess = session()
    files: list[RemoteFile] = []

    # 1) Zenodo: the API gives size + md5 for every file in the record
    rec = sess.get(f"https://zenodo.org/api/records/{c['zenodo_record']}", timeout=60)
    rec.raise_for_status()
    zen = {f["key"]: f for f in rec.json()["files"]}
    for name in c["zenodo_files"]:
        f = zen[name]
        md5 = f["checksum"].split(":", 1)[1] if f["checksum"].startswith("md5:") else None
        files.append(RemoteFile(name, f["links"]["self"], int(f["size"]), md5, "zenodo"))

    # 2) GitHub raw files, pinned to a commit so results are reproducible
    for repo, commit, names, sub in [
        (c["shiu_repo"], c["shiu_commit"], c["shiu_files"], "shiu"),
        (c["annotations_repo"], c["annotations_commit"], c["annotations_files"], "annotations"),
    ]:
        for name in names:
            url = f"https://raw.githubusercontent.com/{repo}/{commit}/{name}"
            files.append(RemoteFile(f"{sub}/{Path(name).name}", url, head_size(url, sess), None, "github"))
    return files


def main() -> int:
    args = common_args(__doc__.splitlines()[0]).parse_args()
    cfg = load_config(args.config)
    out = Path(args.out) if args.out else REPO_ROOT / cfg["paths"]["raw"] / "flywire"
    for sub in ("shiu", "annotations"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    return run_plan(build_plan(cfg), out, args, cfg)


if __name__ == "__main__":
    sys.exit(main())
