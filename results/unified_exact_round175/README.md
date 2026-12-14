# Round175 evidence guide

Start with the [decision and results](final_report.md), [paper method and migration](method_and_evidence.md), [counterexamples](counterexamples.md) and [seven independent comparisons](V/result.md). **Use S with no R175 treatment.** The historical name B, the paper and bare-command defaults are preserved.

## Read back with zero solver calls

From the repository root on the delivered branch, using Python 3.12 with assertions enabled, Git history and HTTPS access, choose an unused E-drive restore directory. Here `python` denotes the interpreter, tested with CPython 3.12.16. Run one command in PowerShell.

```powershell
python -B scripts/round175_recover.py all --empty E:\codes\ExactEBRP-work\restore\round175-reader
```

The [recovery program](../../scripts/round175_recover.py) defaults to the commit first adding the public index. A reader can pin it with `--commit <40-hex-science-SHA>`. See the separate receipt on the delivered PR head for the exact SHA. A full-history Git checkout supplies expected tree identities. The source capsule, experiment inputs, matrices, report tables and all compressed evidence are obtained through public GitHub HTTPS. The raw data do not come from a local run directory. The transfer can be resumed with `--resume` and the same root. The individual steps are `fetch` and `review`. The second invokes the newly retrieved scripts. Allow space for over one million files, including 10.33 GB in raw contents plus filesystem allocation, source, compressed files and readback. No commercial runtime or license is needed for this step.

Read `download.json`, `raw_bindings.json` and `public_recovery.json` in that root. Each member has its own logical path and SHA. Repeated payloads are expanded to independent files. The recovery checks matrix bindings for all 196 positions and reconstructs the K B/S/P/E block, XC new-row diagnostics, the short PB C/N/A decisions and all 21 confirmation positions with their 21 comparisons. It compares against the archived outputs excluding the time of the new audit. Original solver processes are never restarted by this check. Experimental CRLFs on the two old hard-stress inputs are restored explicitly. The [exporter](../../scripts/round175_export.py) stores unique source blobs once. The index lists all version trees. Older measured source or launcher files that differ from the current tree are in `_versions/<commit>/` in the recovered copy.

## Launch a new paid reproduction

The [candidate manifest](candidate_lock.json) contains seven complete argv vectors, their block numbers, hashes, defaults and comparison decisions. For a fresh run on the original Windows installation, with the retained release IV executable, use an unused output folder.

```powershell
python -B scripts/round175_recipe.py --block 1 --new E:\codes\ExactEBRP-work\runs\reproduce175-X20 --execute
```

Block 1 is R163-X20-S, Native Seed 0, physical T 5,400 s and process cap 1,200 s. Select one block 1–7 per invocation. Omit `--execute` for an argument-only check. [The launcher](../../scripts/round175_recipe.py) moves only input, executable and output paths. It uses the recorded process supervision, verifies affinity 4, one thread, loaded library, timings and the original physical and proof readback. It refuses an existing destination and records the new command and executable hash. These new measurements are outside the frozen panel.

To rebuild separately, use the R175 source, CMake and Ninja, MSYS2 UCRT g++ 14.2 and an installed licensed Gurobi 13.0.2. The tool paths are parameters of the [build script](../../scripts/round175_build.ps1). Leave the measured builds untouched.

```powershell
pwsh -NoProfile -File scripts/round175_build.ps1 -Build E:\codes\ExactEBRP-work\build-cache\round175\reader
python -B scripts/round175_recipe.py --block 1 --pe E:\codes\ExactEBRP-work\build-cache\round175\reader\ExactEBRP.exe --new E:\codes\ExactEBRP-work\runs\reproduce175-rebuilt --execute
```

The reference supervisor expects the original D-drive UCRT and Gurobi installation paths and the recorded DLL SHA. A rebuilt executable can have a different PE hash. Its timing cannot be paired with an archived binary. No PE, proprietary library or license is redistributed. The original vectors are explicit ms2, M-binary, no breakpoint, no R169 startup, `--round174-am-parent s` and the inherited preset, resource and evidence options. The bare command is unchanged.

## What was frozen

[User contract](goal.md) · [entry and PR ancestry](entry.json) · [workspace scope](workspace_plan.md) · [budget](budget.json) · [design](research_design.md) · [physical inputs, Seed and order](physical.json) · [historical check](historical_review.md)

Each version directory has `matrix.json`, `commitment.json`, `build.json` and `production.json`. The matrix specifies ordered IDs, physical input, exact arguments and binding hashes. The production ledger contains prior debits as well. Use [all costs](all_costs.json) to avoid double counting. Builder commands, executable, DLL and source identities are in the respective build manifests. The measured C++ sources are dc5389905 for I, ed20866cb for II and III, e1872c2aa for the separate numerical LP program and bbc0efbe0 for IV–VI. Archived launchers belong to each matrix freeze. Do not resume historical production in a restored directory.

| Version | Matrix first committed | Protocol or admission | Evidence and reason to stop |
|---|---|---|---|
| [I](I/matrix.json) | a9bac47cd | [design](research_design.md), [fixtures](I/fixtures.csv) | [controller choice](controller_decision.md), [OFF equivalence](I/off_equivalence.json), [epoch differences](I/epoch_comparison.csv) |
| [II](II/matrix.json) | 8cbc627f5 | [LP protocol](II/protocol.md), [domain check](II/qualification.json), [proofs](proofs.md) | [LP report](lp_report.md), [point checks](II/point_details.json), [fresh calls](II/tables/queries.csv) |
| [IIdual](IIdual/matrix.json) | 60787f3a0 | [price checks](IIdual/protocol.md) | [dual floors](IIdual/dual_floors.csv), [adjudicated rows](lp_diagnostics.csv), [conditional margins](lp_margins.csv) |
| [III](III/matrix.json) | 91de5b2cb | [one-factor design](III/protocol.md) | [28 contrasts](III/tables/factors.csv), [decision](cut_decision.md) |
| [IIIx](IIIx/matrix.json) | 3324d603c | [crossed design](IIIx/protocol.md), [shared references](IIIx/shared.json) | [adverse tests](IIIx/post.md), [remaining contrasts](IIIx/tables/factors.csv) |
| [IV](IV/matrix.json) | 4fa016a27 | [scheduler rules](IV/protocol.md) | [root and PB controls](IV/fixed_results.md) |
| [IVscreen](IVscreen/matrix.json) | 101a7ef04 | [archive screen](IVscreen/protocol.md) | [conditional queue](IVscreen/queue.json) |
| [IVguard](IVguard/matrix.json) | fee5165df | [single-root and reuse checks](IVguard/protocol.md) | [build and event costs](IVguard/tables/cumulative/prices.csv) |
| [IVfollow](IVfollow/matrix.json) | d1e1fa92f | [second reuse test](IVfollow/protocol.md) | [all scheduling tables](IVfollow/tables/cumulative/), [decision](interval_decision.md) |
| [V](V/matrix.json) | 16b215c93 | [held-out identity](V/identity.csv), [protocol](V/protocol.md), [lock](candidate_lock.json) | [every outcome](V/result.md), [F★ aliases](crosswalk/candidate_references.csv) |
| [VI](VI/matrix.json) | 27b7880c8 | [sealed core](core_lock.json), [separate protocol](extension_protocol.md) | [post-credit ledger](VI/outer_windows.csv), [result](VI/result.md) |

## How to interpret event names

The shared fields in the [frontier snapshot](../../include/Round175Frontier.hpp) describe the original one-success NEXT rule before any variant acts. In particular `strict_higher` is the smallest strictly higher active rival. The baseline `eligible_next` also tests weaker rivals and whether the milestone is spent. N may suppress it, A may defer it and R can pursue a fresh higher target after an earlier successful return even though this baseline field stays null. For the variant's action use [competition](IVfollow/tables/cumulative/competition.csv) with `launch`, `defer`, successes and previous targets, then the actual request, marker and qualified return. The [reader](../../scripts/round175_read.py#L396) and [policy replay](../../scripts/round175_schedule.py#L105) check these separately. No R repeat occurred in the measured runs. Likewise the inherited AM decision label naming a native target identifies the old opportunity. The actual S credit is in `am_retain`, with no child-target launch.

## Follow a claim back to its source

* [Core positions](positions.csv) and [VI positions](VI/positions.csv) identify the version, source, PE and DLL, model input, freeze, invocation, completion and result hashes, audit, original raw prefix, pack and member index. Each [carrier](artifacts/) contains a manifest, `members.csv.gz` and block archives. The two uncompressed paths in a member row identify its original name and its block-local stored payload. This storage equivalence never authorizes sharing solver state.
* [Arms](arms.csv), [pairs](pairs.csv), [checkpoints](checkpoints.csv), [paired checkpoints](paired_checkpoints.csv), [migration](migration.csv) and [costs](costs.json) are sealed I–V. VI has [arms](VI/tables/arms.csv), [pairs](VI/tables/pairs.csv), [points](VI/tables/checkpoints.csv) and [paired points](VI/paired_checkpoints.csv) separately. There are 180 full solves and 16 diagnostic batches overall. [Cross-stage event join](crosswalk/actions.csv) includes both live crossings and qualified returns. Follow each run to `<version>/tables/audits/<run>.json` for coverage, physical replay, H and Start, model shapes and presolve, call genealogy, validated time and witnesses. Raw invocation, console, result, original logs, models, routes, receipts and journal remain authoritative.
* [Single-factor model checks](III/tables/row_audit.csv), [prices](III/tables/prices.csv), [LP examples](lp_examples.csv), [scope census](lp_census.csv), [full static counts](II/tables/static_rows.csv) and the [finite lifts](finite_lifts.json) separate generation, point exclusion, repair and proof. [Schedule allocation](IVfollow/tables/cumulative/allocation.csv), [trials](IVfollow/tables/cumulative/trial_pairs.csv), [dispatch](IVfollow/tables/cumulative/dispatch.csv) and [epochs](IVfollow/tables/cumulative/epoch_checks.csv) retain the unexposed cases.
* [Input manifest](benchmark_inputs.json), [baseline keys](benchmark_baseline.json), [adjudications](benchmark_reconciliation.json), [B/P](B-P.csv) and [S/P](S-P.csv) reconcile the [benchmark master](../benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv). The public result links in its new rows point to the immutable data commit a97d4c962. The role-keyed metadata links use 26df770df.
* The independent [proof review](reviews/proof/review.md) and [raw-carrier review](reviews/carrier/review.md) have their own methods and results. The PR head carries the public recovery and cleanup receipts separately from the science snapshot.
