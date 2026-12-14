# bioRxiv submission checklist

Prepared 2026-12-15 by the AI assistant. The author submits; the agent does not.

bioRxiv's own submission pages refuse automated reading, so the requirements below come from
secondary guides and general knowledge of bioRxiv. **Check each item against the live bioRxiv
submission form before uploading.**

## What is ready

- `paper/main.pdf`: one self-contained PDF of about 0.3 MB (15 pages). It contains:
  - the title, author block, abstract, keywords, body, embedded figures (vector PDF) and tables,
    statements and references;
  - continuous line numbers;
  - a running head and page numbers.

  bioRxiv does not take LaTeX source. Upload the PDF.
- **Build** (from the repository root; needs pandas and matplotlib, e.g. the project `.venv`):
  ```bash
  python paper/fill_results.py          # results/ -> paper/results_macros.tex + biorxiv_abstract.txt
  python paper/make_paper_figures.py    # src/make_figures.py -> paper/figures/*.pdf (vector)
  cd paper && tectonic -X compile main.tex
  ```
- **Every result number is a macro.** `fill_results.py` reads only committed files under
  `results/` (and a few set-up facts in `notes/`); each macro in `results_macros.tex` names its
  source file. Do not type numbers into `main.tex`.
- `paper/biorxiv_abstract.txt`: a plain-text abstract to paste into the form. It is generated
  from the abstract in `main.tex` by `fill_results.py`, so the two cannot drift apart. About
  2,480 characters. If the form has a lower limit, shorten the abstract in `main.tex` and re-run.
- **Statements:** data and code availability, ethics, pre-specification, software versions,
  author contributions, use of AI tools, competing interests and funding are all present.

## To do before uploading

1. **Amendment 4 numbers (after the iMac run).**
   - Copy the re-run sweep into `results/sweep_a4/` (same layout as `results/sweep/`:
     `summary_replication.csv` and `<variant>/info.json`) and the dependence-aware re-check
     into `results/screen/a4_dependence_check.json`.
   - Check that the JSON keys match `A4_DEP_KEYS` in `fill_results.py` (method, n, median
     difference, CI, p). If a key is missing the script prints a WARNING and the PDF shows
     `[TBD: A4 key …]`; adjust `A4_DEP_KEYS`, then re-run.
   - Add the Amendment 4 sha256 line to `notes/plan_changes.md` in the same form as
     Amendments 1–3 ("sha256 … after Amendment 4: `…`"); `fill_results.py` picks it up.
   - Replace the three `\TBD{A4 pending: …}` sentences in `main.tex` (Methods 2.9, Results 3.3
     and 3.4, status table row) with the text from `paper/a4_text_for_paper.md`, and revisit the
     abstract, Discussion (RQ3, RQ4) and Limitations (vi), (viii) in the light of the numbers.
     If the fixed calibration converges and FlyWire's input-fraction passes change, the abstract's
     sweep sentence must change too.
2. **Citation fixes** (each is marked `[TBD: citation check]` in the PDF and in
   `references.bib`):
   - Chen & Xi 2025: author order (bioRxiv page vs Crossref).
   - Male CNS v1.0 dataset: preferred citation format (no DOI found).
   - `flywire_annotations` repository: no licence file; decide whether to cite it or only
     Schlegel et al. 2024.
3. **Zenodo DOI.** Make a GitHub release of the repository, let Zenodo archive it, and put the
   DOI in the Data and code availability statement (`\TBD{Zenodo DOI}`).
4. **No red text may remain.** Run `grep -n "TBD" paper/main.tex paper/results_macros.tex
   paper/references.bib`; it should print only the `\newcommand{\TBD}` definition.
5. **Final read.** Recompile, then read the whole PDF once, including figure text (the figures
   are vector, so zoom in to check the small labels in Figures 1, 3 and 4).

## Points for the author to decide

- **AI-use statement and authorship of the text.** The project rules (`CLAUDE.md`) say the
  student must understand and write the paper personally, and the manuscript text was prepared
  by the AI assistant from the AI-drafted `paper/draft_paper_ai.md`. The statement says the
  assistant "helped prepare the manuscript text". Make sure this matches how you will have
  produced the final text, and that you can explain and defend every sentence. bioRxiv
  (openRxiv) allows AI assistance, but named human authors must take responsibility; AI tools
  cannot be authors.
- **Personal details.** The draft explained the data-access restriction by the author's age.
  The preprint states only that no account-based services were used. Add the reason back if
  you want it public.
- **Competing interests / funding.** The Hologemma wording is copied from the EEG preprint.
  Confirm that it applies to this project (the simulations ran on an 8-core iMac).

## Choices on the submission form

- **Server:** bioRxiv. **Subject area:** Neuroscience. **Article type:** New Results.
- **Licence:** choose one, e.g. CC BY 4.0, which allows the widest reuse and matches the data
  licences. It cannot be made more restrictive after posting.
- **Pre-specification:** cite the frozen plan (`notes/calibration.md`, sha256 4ad51776…) and
  its amendments in the cover note, if the form offers one.
- **Supplementary files:** none are needed. Code, result tables and logs are in the repository.
- **Journal:** if you plan to submit to a journal at the same time, check that it accepts
  preprints.
