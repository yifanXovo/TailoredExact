# Static follow-up result

Keep the original static recipe for development and the candidate decision. The four crossed blocks have 16 cells, 13 new and three [reused comparisons](shared.json). All 13 new positions passed, including 13 own H and accepted Start chains, 39 LP and 13 MIP calls. Every new run registered once. The 4 CERT and 9 OPEN consumed 12,898.893 of 15,600 committed seconds. The combined III ledger has 49 positions, 191 LP, 49 MIP, 18 CERT and 31 OPEN in 39,043.787 of 50,400 s. The fixed 28 and additional 18 [contrasts](tables/factors.csv) include all 20 contrasts in the four crossed blocks. The two single versus C records for XC Seed 0 are in [the core](../III/tables/factors.csv). No further static extension.

The OPEN entries below show ΔU, ΔL, Δabsolute gap. Lower U, higher L and lower gap are preferable. X20 reports the actual difference in proof time in seconds at the same optimum .430103430976. All differences are candidate minus column reference.

| Block | G1 − C | Q1 − C | Both − C | Both − G1 | Both − Q1 |
|---|---|---|---|---|---|
| XR Seed 1 | +.020963, +.037165, −.016202 | +.016237, −.004697, +.020934 | +.018464, +.036838, −.018374 | −.002498, −.000327, −.002172 | +.002227, +.041535, −.039308 |
| X20 Seed 1 | −19.633 | +331.284 | +32.836 | +52.469 | −298.448 |
| XC Seed 0 | +.007153, +.004738, +.002415 | −.025264, +.005400, −.030664 | +.002482, +.003440, −.000958 | −.004671, −.001298, −.003373 | +.027746, −.001960, +.029706 |
| XC Seed 1 | −.008459, +.002813, −.011272 | +.022055, −.002354, +.024410 | −.011772, +.000940, −.012713 | −.003313, −.001872, −.001441 | −.033828, +.003295, −.037122 |

G1 repeatedly improves L on XR but also repeats the adverse U change. At X20 Seed 1 it took 432.227 s against C's 451.861 s, inside the scale, despite lowering Work from 881.21 to 806.10. Q1 took 783.145 s and 1,575.78 Work, with 88,199 versus 56,347 nodes. The .038 s additional LP time cannot explain this cost. Both together took 484.696 s with 914.86 Work, close to C and materially slower than G1. Q1's XC endpoint improvement reverses on the second Seed. Combining the two loses the favorable Q1 result on XC Seed 0, recovers performance on Seed 1, and leaves the adverse XR U. These results limit the recommendation even though the [LP diagnostics](../lp_report.md) show genuine tightening. Keep G1 for further mathematical study. No static change has a compelling end-to-end case for the single V slot. The [earlier decision](../cut_decision.md) still governs the other two changes and the precise scope of this expansion.
