# Repo licence: options (T0.2)

> **STATUS: decided: MIT (delegated by student, 2026-12-05).** The student handed this decision to the AI assistant. The message reached this agent through the coordinating agent, not from the student directly, so **the student should confirm it.** `LICENSE` (MIT, including Shiu's MIT notice) has been added.

## What a licence decides

A software licence tells other people what they may do with your code. Two families matter here:

- **Permissive (e.g. MIT).** People can reuse your code for anything, including closed-source products, as long as they keep your copyright notice. Simple, and common in science.
- **Copyleft (e.g. GPL).** People can reuse your code, but if they *distribute* a program built from it, they must release that program under the GPL too. So if *you* copy GPL code into your repo, your repo has to be GPL-compatible.

The data (FlyWire, BANC, male CNS) is CC BY 4.0 whatever you choose. That means you must **cite** the datasets. It does not limit the code licence.

## The two code sources involved

| Source | Licence (checked 2026-12-05) | Used how far? |
|---|---|---|
| Shiu et al., github.com/philshiu/Drosophila_brain_model | MIT ("Copyright (c) 2023 Philip Shiu and Nico Spiller") | Downloaded into `data/raw/flywire/shiu/` (git-ignored). Its `model.py` is run as-is for the Brian2 reference (T2.1). The parameter values are copied into `config/default.yaml`, with credit. |
| eonsystemspbc/fly-brain (existing GPU/PyTorch port) | GitHub's API reports **GPL-2.0**. CLAUDE.md says GPL-2.0+. Check the repo's LICENSE file and file headers yourself to see whether it says "or any later version". | **Not used.** No code has been looked at or copied from it. |

## Option A: MIT, and reimplement the PyTorch model ourselves (recommended)

- Write `src/lif_torch.py` from the equations in Shiu et al. (2024) and Shiu's MIT `model.py`. Do **not** look at or copy eonsystemspbc/fly-brain.
- Add a `LICENSE` file with the MIT text and your name. Keep Shiu's MIT notice wherever his code or parameters are reused. MIT only asks that the copyright notice is kept.
- Pros: simplest, compatible with Shiu's licence, and anyone can reuse it. You also understand every line of the simulator, which helps when you write the methods yourself.
- Cons: you must write and validate the GPU port yourself (T2.2). The LIF model is small (about 100 lines), so this is a reasonable amount of work.

## Option B: GPL-2.0-or-later, and reuse eonsystemspbc/fly-brain

- You may copy or adapt their PyTorch code. The whole repo must then be GPL. Keep their copyright notices and state what you changed.
- MIT code (Shiu's) can be included in a GPL project, so that part is fine.
- Pros: possibly faster to get a GPU simulator working.
- Cons: everything you release must stay GPL. You still have to **validate** their port against Brian2 (CLAUDE.md "validation first"). You also need to understand someone else's code well enough to describe it in your paper.
- Check first: is it "GPL-2.0-only" or "GPL-2.0-or-later"? That changes which GPL versions your repo can use.

## Recommendation

**Option A (MIT + own reimplementation).** The model is simple enough to reimplement. A reimplementation that is checked against Brian2 is itself a useful result to report. You also avoid any licence doubt. This is only a recommendation. **The decision is yours.**

## Decision

- Chosen licence: **MIT** (Option A). All simulator code is reimplemented from the Shiu et al. paper and Shiu's MIT `model.py`.
- Date / who decided: 2026-12-05. The student delegated the decision to the AI assistant (relayed through the coordinating agent), and the assistant chose Option A as recommended above. Student to confirm.
- Rule from now on: **never** copy or adapt code from eonsystemspbc/fly-brain.
