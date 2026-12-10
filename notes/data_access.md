# Data access notes (T1.1–T1.3)

Checked on 2026-12-05 from this laptop, with no login, account or API token. Sizes are what the servers reported (1 MB = 10^6 bytes). No flywire.ai, Codex or CAVE service was contacted. `src/download_utils.py` refuses those hosts.

Each download script has three modes:

- `--list` prints sizes only.
- `--partial` fetches the first 1 MB of each file, to test that it is reachable.
- Full mode downloads each file and checks its size and MD5 checksum.

`data/raw/<dataset>/MANIFEST.tsv` logs every download, with its time, size, checksum status and URL.

## FlyWire v783: `src/get_flywire.py`

**Zenodo record 10676866** (doi:10.5281/zenodo.10676866, "FlyWire Whole-brain Connectome Connectivity Data", v783.0, CC BY 4.0, creator "FlyWire Consortium"). It is public, needs no login, and the API returns MD5 checksums.

| File | Size | Downloaded? |
|---|---|---|
| proofread_connections_783.feather | 852.0 MB | yes (edge list per pre/post/neuropil with NT averages) |
| proofread_root_ids_783.npy | 1.1 MB | yes (139,255 proofread neuron IDs) |
| per_neuron_neuropil_count_pre_783.feather | 16.9 MB | no (not needed) |
| per_neuron_neuropil_count_post_783.feather | 233.8 MB | no (not needed) |
| flywire_synapses_783.feather | 9,493.0 MB | **no**: 9.5 GB synapse-level table, not needed for the LIF model |

**Shiu et al. model repo** (github.com/philshiu/Drosophila_brain_model, MIT), pinned to commit `91bdd1e7dcf193f3e7ca5a8933497fcef63b7960` and fetched as raw files from GitHub. Files: `Completeness_783.csv` (3.3 MB, 138,639 neurons, the model's neuron order), `Connectivity_783.parquet` (100.8 MB, 15,091,983 signed edges), `model.py`, `utils.py`, `LICENSE`, `sez_neurons.pickle`. GitHub provides no checksums, so only the sizes are verified.

**FlyWire cell-type annotations** (github.com/flyconnectome/flywire_annotations, Schlegel et al. 2024 Nature doi:10.1038/s41586-024-07686-5), pinned to commit `a83b2776d60d5764cef36b927f5f9679c16c47a2`. File: `supplemental_files/Supplemental_file1_neuron_annotations.tsv` (31.7 MB). This commit is annotation release ≥ 3.0.0, which was updated with Berg et al.'s male CNS comparison. The repo has **no licence file**. The data accompany a CC BY 4.0 paper. The student should check this and cite Schlegel et al. 2024.

## Male CNS v1.0: `src/get_male_cns.py`

**Public GCS bucket `gs://flyem-male-cns/v1.0/connectome-data/flat-connectome/`**, read anonymously through the GCS JSON API over HTTPS (no gsutil, no Google login). The API returns MD5 checksums. Other folders in `v1.0/` hold meshes, segmentation, synapse precomputed volumes, NBLAST scores and a neuPrint database export; none of these were downloaded.

| File | Size | Downloaded? |
|---|---|---|
| body-annotations-male-cns-v1.0-minconf-0.5.feather | 14.5 MB | yes |
| body-neurotransmitters-male-cns-v1.0.feather | 43.3 MB | yes |
| connectome-weights-male-cns-v1.0-minconf-0.5.feather | 1,051.2 MB | yes |
| connectome-weights-...-significant-only.feather | 502.2 MB | no |
| connectome-weights-...-traced-only.feather | 508.0 MB | no (a smaller alternative) |
| body-stats-male-cns-v1.0-minconf-0.5.feather | 778.1 MB | no |
| syn-partners-... (3 variants) | 3.0 / 3.0 / 6.8 GB | no |
| syn-points-male-cns-v1.0-minconf-0.5.feather | 13.1 GB | no |
| tbar-neurotransmitters-male-cns-v1.0.feather | 2.7 GB | no |
| **folder total** | **31.3 GB** | |

## BANC v888: `src/get_banc.py`

**Harvard Dataverse doi:10.7910/DVN/7WTH1N**, dataset version 3.0 (released 2026-07-01), CC BY 4.0. Its publication link is "Distributed control circuits across a brain-and-cord connectome" (Bates et al. 2026, Nature, doi:10.1038/s41586-026-10735-w). The public files need **no login or API token**. Access goes through `https://dataverse.harvard.edu/api/access/datafile/<id>`, which redirects to a signed S3 URL. The API returns MD5 checksums.

- **Files: 397. Total size about 536 GB.**
- **277 files are restricted**: `chunk_0001.parquet` … `chunk_0277.parquet`, about 1.0–1.16 GB each, about 308 GB in total. These are the all-to-all "influence" tables, which this project does not need. Requesting one anonymously returns exactly: `{"status":"ERROR","code":403,"message":"Not authorized to access this object via this API endpoint. ..."}`. Getting them would need a Dataverse account and an access request.
- Some files named `.csv.gz` (e.g. `banc_malecns_reviewed_matches.csv.gz`, `banc_fafb_reviewed_matches.csv.gz`) arrive as **plain CSV text**. `standardise.py` detects this automatically.
- One file is named `codex_annotations.parquet` (74 MB). It is a static file on Dataverse, not the Codex service. It is **not** downloaded because we do not need it.

Downloaded (about 750 MB):

| File | Size | Notes |
|---|---|---|
| banc_888_meta.feather | 57.6 MB | 188,508 rows × 81 cols. Types, side, region, predicted/verified NT, matches to FAFB-FlyWire v783 / maleCNS v0.9 / MANC / hemibrain. IDs are stored as **text** |
| banc_888_edgelist_simple_v3.feather | 359.2 MB | 13,620,865 pre→post rows (`pre, post, count, norm, post_count, pre_count`). Synapses ≥10 voxels. The description says "v3 is preferred for new work" |
| banc_888_edgelist_simple_v2.feather | 305.3 MB | The version the BANC paper used for every figure. Kept for a sensitivity check |
| banc_888_neurotransmitter_prediction_v2.csv | 21.1 MB | per-neuron NT prediction details |
| banc_fafb_reviewed_matches.csv.gz | 6.6 MB | reviewed BANC↔FlyWire matches |
| banc_malecns_reviewed_matches.csv.gz | 0.2 MB | reviewed BANC↔male CNS v0.9 matches |

Large files **not** downloaded (all above the size gate or not needed): the synapse tables (`banc_888_synapses_v3_enriched.parquet` 19.7 GB, v2 17.1 GB, human-readable csv.gz 12–16 GB), `banc_nt_prediction_v3_w_sizethresh_10_05042026.parquet` 5.8 GB, `synapse_neuropil_lookup_v3` 2.4 GB, the `*_verified_png_matches.zip` files (up to 45.5 GB), skeleton zips (up to 16.6 GB), and NBLAST tables (0.1–2.1 GB).

The full file list with sizes and MD5s can be regenerated at any time with `python src/get_banc.py --list --all`.

## Download speed seen here

Roughly 0.5–1 MB/s per file from Zenodo, GCS and Dataverse on this connection. The roughly 2.9 GB we used took about 15–25 min with the three scripts running in parallel.

## Shiu et al. supplementary tables (added 2026-12-05)
- Source: `https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-024-07763-9/MediaObjects/41586_2024_7763_MOESM2_ESM.xlsx`. This is the Nature article's supplementary file (CC BY 4.0; the article is open access as PMC11446845). It is not flywire.ai, Codex or CAVE.
- Size 2,539,037 bytes, md5 bd7aef4041c514f07663b398832e6268. Stored at `data/raw/shiu_paper/` (git-ignored).
