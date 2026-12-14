# Independent follow-up on compact progress

**Pass.** The supplement recovers one progress CSV for every paid compact run. I found no missing run, extra invocation, changed endpoint or eligibility issue. The original I2.2 review stands. This follow-up began at 2026-12-14 19:39:39 UTC. I made zero solver calls.

I read the [compressed supplement](progress.tar.xz) and separately streamed the I and V packs, using the two original carrier manifest hashes at `0354fb59153f7ab860cd2b2d31baf466b6368683`. The [checker](check.py) derives the compact run set from the frozen matrices. It checks the invocation and completion receipts, the raw result hash, path after separator normalization, arm, position, callback and row counts, archive members and individual hashes. It also reads the original NEJ1 commit and event pairs. Run `python -B results/unified_exact_round175/compact_progress/check.py` with Python 3.11 or later from the checkout root.

| Cohort | Files | CSV data rows |
|---|---:|---:|
| I cold P | 18 | 96,204 |
| I paid PS | 3 | 17,391 |
| V cold P | 7 | 40,756 |
| Total | 28 | 154,351 |

The archive has 3,891,840 bytes, SHA256 `f5a98278635a05f659dd25eded9827a3ab780fe0dbf2ad7a850a6d6f060908ad`. Its 28 distinct source paths account for 17,712,873 bytes. The original result records identify paths and counts. The new member hashes attest to the recovered bytes from this point forward. I found no original per-file digest in those result records that could establish byte identity across the intervening period.

## What the rows measure

The two source revisions agree on the compact [callback clock](../../../src/GurobiBaseline.cpp#L1887), [sampling rule](../../../src/GurobiBaseline.cpp#L1942) and [final row](../../../src/GurobiBaseline.cpp#L5688). The 1,398,698 recorded MIP callback invocations produced 154,327 sampled MIP rows. Every sampled row met the initial observation, improvement or elapsed interval criterion. All sequences, elapsed values and Work were ordered. The first observed incumbent time and last bound improvement time agreed with every raw result. Unsampled callbacks cannot be individually reconstructed.

MIP seconds use a local steady clock starting with callback state construction. C++ appends a `solver_final` row using Native Runtime only if that value is later by more than 10⁻¹² s. All 24 such rows matched final Runtime, Work, nodes, solution count, ObjVal and ObjBoundC. The other four files end in MIP exactly as expected. In I_020, I_025 and I_060, the final sampled seconds exceeded Runtime by less than .001 s. I_003 ended at 595.924340 s on the local clock against Runtime 593.969000 s and process duration 596.122730 s. Its last sampled bound .529397976 was below returned ObjBoundC .529399239. I flagged the misleading initial time labels and checked the revised [manifest](manifest.json) fields `first_progress_s` and `last_progress_s` and its two-clock description.

Across all runs, 60,975 pre-return journal bound records reduced to 60,070 initial or improved values under the callback's scaled 10⁻¹² threshold. These exactly matched the sampled sequence in order. The 905 additional journal records are explained by that filter. A sampled incumbent is a Native objective. On I_028, for example, final ObjVal was .668988018905 and physically verified U was .668988193957. Every final physical U matched the lowest verified journal witness within 10⁻¹². These diagnostic rows give no basis for backdating returned bounds, substituting raw solver values for physical objectives or changing process proof times.

Completed at 2026-12-14 19:44:37 UTC with zero solver calls.
