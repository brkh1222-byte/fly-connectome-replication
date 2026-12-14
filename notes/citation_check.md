# Citation check: the three references left [UNVERIFIED] on 2026-12-15 (resolved 2026-12-15)

Checked by the AI assistant on 2026-12-15 against primary sources. flywire.ai, Codex and CAVE were not used (CLAUDE.md). The student should still open each source once before submission.

## [9] Chen & Xi 2025 (bioRxiv): author order

| Source | Author order |
|---|---|
| Byline of the preprint PDF itself (bioRxiv, v1, posted 16 Dec 2025, doi:10.64898/2025.12.14.694122) | **Wei-Qiang Chen², Wenjie Xi¹˒²** |
| bioRxiv landing page (`citation_author` meta tags and the page's author list) | Wei-Qiang Chen, Wenjie Xi |
| bioRxiv API (`api.biorxiv.org/details/biorxiv/10.64898/2025.12.14.694122`) | "XI, W.; Chen, W." (Wenjie Xi is the corresponding author) |
| Crossref (`api.crossref.org/works/10.64898/2025.12.14.694122`) | Wenjie Xi (first), Weiqiang Chen |

**Resolution.** Cite the author order of the article's own byline: **Chen, W.-Q. & Xi, W.** The Crossref and bioRxiv-API records come from the submission metadata, which lists the corresponding author first. Reference managers that import from Crossref will put Xi first, so check this entry by hand. Title, year (2025), server (bioRxiv) and DOI agree in all four sources. The draft's entry [9] already had the byline order; only the [UNVERIFIED] note was removed.

## [D3] Male CNS v1.0 dataset: preferred citation

What was checked:
- male-cns.janelia.org: home page, download page, release notes. They say "The Male CNS dataset is licensed under CC-BY" (link to CC BY 4.0) and name the collaboration: FlyEM (HHMI Janelia), the University of Cambridge (Dept. of Zoology), the MRC Laboratory of Molecular Biology and Google Research. News item: "2026-06-08 – MaleCNS v1.0 released". The site links to the paper (Berg et al. 2026, *Cell*) and the bioRxiv preprint (doi:10.1101/2025.10.09.680999). **There is no "how to cite" section.**
- Janelia project page (janelia.org/project-team/flyem/male-cns-connectome): CC-BY statement and acknowledgements; no dataset citation.
- neuPrint dataset metadata (public endpoint `neuprint.janelia.org/api/dbmeta/datasets`, read without login): the `male-cns:v1.0` entry has a description and links but **no citation field** (some older datasets have one, e.g. fib19).
- DataCite search: no DOI for the male CNS dataset.
- Data availability section of the paper (bioRxiv v2 full text): "A static download of the primary data artefacts for the male CNS connectome is available in the google bucket gs://flyem-male-cns. A landing page … https://male-cns.janelia.org." The *Cell* version could not be read (publisher site refused automated access; not yet in PubMed Central). Crossref lists *Cell* 189, 5504–5526.e15 (2026), 111 authors, licence CC BY 4.0.

**Resolution.** No dataset DOI and no separate preferred citation exist. The paper's own data-availability statement points to the bucket and the landing page. So: cite Berg et al. 2026 [5] as the citation for the data, and list the dataset in the data references with version, release date, the exact bucket path, the landing page and the licence (CC BY 4.0). Updated entry [D3] in `paper/draft_paper_ai.md`.

## [D4] flywire_annotations: correct citable source and licence

What was checked (GitHub API and the README at the pinned commit; github.com is not one of the services excluded by CLAUDE.md):
- The pinned commit `a83b2776…` (2026-09-29, "incorporate Tastekin et al. (2026) annotations") **is the tag `v3.2.0`** (GitHub compare: identical).
- README, "How to cite?": "Version >= 3.2.0: Please cite Berg et al. (2026), Schlegel et al. (2024), Tastekin et al. (2026), Matsliah et al. (2024) and Dorkenwald et al. (2024) when using annotations from this repository." (For versions < 3.0.0 only Schlegel and Dorkenwald.)
- Licence: the GitHub API finds **no licence** (`/license` → 404); the repository has no LICENSE file and the README has no licence statement.
- The first version of these annotations was published as supplementary data of Schlegel et al. 2024, *Nature* 634, 139–152, an open-access article under CC BY 4.0 (Crossref licence field). The file used here (v3.2.0) is an updated version of that table and carries no explicit licence of its own.
- The two extra references, checked on Crossref:
  - Tastekin, I. et al. The complete gustatory connectome of adult *Drosophila* reveals how taste guides feeding, foraging, and social behavior. *Cell* 189, 5527–5551.e5 (2026). doi:10.1016/j.cell.2026.08.016
  - Matsliah, A. et al. Neuronal parts list and wiring diagram for a visual system. *Nature* 634, 166–180 (2024). doi:10.1038/s41586-024-07981-1

**Resolution.** Cite the annotations as the repository asks for v3.2.0: Berg 2026 [5], Schlegel 2024 [3], Dorkenwald 2024 [2], Tastekin 2026 and Matsliah 2024. Tastekin and Matsliah are given in full inside [D4], so the numbered list [1]–[10] did not have to change; the LaTeX version may move them into the numbered list. State the licence situation accurately: no licence on the repository; the original version is CC BY 4.0 as part of [3]; this project used the file only as input and does not redistribute it (`data/` is git-ignored). Only derived per-type labels (modality, counts) appear in committed result files.

Licence note for the student: "no licence" means that, strictly, copyright rules apply to the repository contents. Using the file for analysis and citing it as the authors ask is normal scientific practice. Do **not** copy the file into a public repository or data deposit. If the preprint's data deposit needs it, link to the tagged release instead.

## Changes made
- `paper/draft_paper_ai.md`: [9] (removed the [UNVERIFIED] note; author order unchanged), [D3] and [D4] rewritten. No other line of the draft was changed. The HTML/PDF renderings were **not** regenerated (another agent is building the LaTeX version from the Markdown).
- Text for the paper (including the two references to add if the LaTeX version numbers them): `paper/a4_text_for_paper.md`, section "Citation fixes".
