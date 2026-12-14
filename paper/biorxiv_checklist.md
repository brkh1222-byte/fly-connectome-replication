# bioRxiv submission checklist

Prepared 2026-12-15 by the AI assistant; updated the same day after the `fixes` branch
(Amendment 4, citation check) was merged. The author submits; the agent does not.

bioRxiv's own submission pages refuse automated reading, so the requirements below come from
secondary guides and general knowledge of bioRxiv. **Check each item against the live bioRxiv
submission form before uploading.**

## What is ready

- `paper/main.pdf`: one self-contained PDF of about 0.3 MB (17 pages). It contains:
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
  2,780 characters. If the form has a lower limit, shorten the abstract in `main.tex` and re-run.
- **Statements:** data and code availability, ethics, pre-specification, software versions,
  author contributions, use of AI tools, competing interests and funding are all present.

## Done on 2026-12-15 (after merging `fixes`)

- **Citations resolved** (`notes/citation_check.md`): Chen & Xi 2025 keeps the byline order
  (Chen, W.-Q. first; Crossref lists Xi first, so re-check by hand if a reference manager
  re-imports it); male CNS v1.0 is cited as Berg et al. 2026 plus a data entry (version 1.0,
  released 8 June 2026, bucket path, landing page, CC BY 4.0, no DOI); `flywire_annotations`
  v3.2.0 is cited with the five works its README asks for (Berg 2026, Schlegel 2024, Tastekin
  2026, Matsliah 2024, Dorkenwald 2024), and the Data statement says that the repository has no
  licence file and that the file was used as input only, not redistributed. The two new entries
  (`tastekin2026`, `matsliah2024`) were checked against Crossref.
- **Amendment 4 text in the paper:** Methods 2.9 (A4.1/A4.2 calibration procedure; A4.3/A4.4
  post-hoc checks), Results 3.3 (dependence-aware checks, all numbers read by `fill_results.py`
  from `results/screen/a4_dependence_check.json`), Results 3.2/3.4 (calibration diagnosis from
  `results/sweep/a4_calibration_diagnosis.{json,csv}`; null (b) without unmatched shuffles),
  status table row, abstract, Discussion (RQ3, RQ4), Limitations (vi), (viii), (x), and the
  Pre-specification statement (full Amendment 4 sha256 from `notes/plan_changes.md` item 41).
  The first sweep's input-fraction results are now described as invalid tests, as Amendment 4
  requires.
- `fill_results.py` reads the real nested keys of `a4_dependence_check.json` (the old
  `A4_DEP_KEYS` guess was removed) and reads `results/sweep_a4/` in the layout that
  `src/sweep.py --calibration a4 --out results/sweep_a4` and `src/a4_report.py` write
  (`summary_replication.csv`, `summary_calibration.csv`, `summary_agreement.csv`,
  `summary_count_verification.csv`). The A4 `info.json` has no `matched` field, so the first-sweep
  table helper is not used for it. This path was tested on a throw-away copy with fake files
  (not committed).

## To do before uploading

1. **Amendment 4 sweep re-run (after the iMac run, `scripts/imac_a4_run.sh`).**
   - Commit `results/sweep_a4/` as the script leaves it, then re-run `python paper/fill_results.py`
     and recompile. The macros fill themselves (rule D/C per variant, R1 at the rule-C scales,
     passes per prediction, changed verdicts, male CNS > BANC per condition, count-scale
     verification, frozen FlyWire R1), and the Results 3.4 paragraph switches automatically from
     the "pending" sentence to the full text.
   - Then write the interpretation that replaces `\TBD{A4 pending: interpretation ...}` in
     Results 3.4, and revisit the sentences that say the input-fraction variants "are being
     re-run": abstract, Results 3.4 (first-run paragraph), Figure 4 and Table 4 captions,
     Discussion RQ4 and Limitations (vi). If FlyWire's input-fraction passes change, the
     abstract's sweep sentence must change too.
   - Optional: add `results/figures/fig7_sweep_a4.png` (made by `src/a4_report.py`) as a figure;
     it is not in the paper yet.
2. **Zenodo DOI.** Make a GitHub release of the repository, let Zenodo archive it, and put the
   DOI in the Data and code availability statement (`\TBD{Zenodo DOI}`).
3. **No red text may remain.** Run `grep -n "TBD" paper/main.tex paper/results_macros.tex
   paper/references.bib`; it should print only the `\newcommand{\TBD}` definition.
4. **Final read.** Recompile, then read the whole PDF once, including figure text (the figures
   are vector, so zoom in to check the small labels in Figures 1, 3 and 4).
5. **Data statement promise.** The statement now says that per-neuron rate files are available
   from the author on request. Keep them (including `results_local/` from the iMac run) so that
   this is true, or change the sentence.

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
