# Fixed interval panel

All 35 positions verified, 8 CERT and 27 OPEN. The [24 contrasts](tables/cumulative/factors.csv) share a single PE. The [18 OFF checks](tables/cumulative/off_prefix.csv) cover every coincident original C request sequence in I and III. Each has identical root bytes, H and matched native fingerprints. Six trajectories match through all returns. Twelve first differ at a return under deadline. There are 221 LP, 33 MIP and 29,929.804 process seconds against 34,800 reserved. No budget transferred from early closure.

## Full interval policy against one root

All nine pairs have identical H traces, fleets, cutoffs, objective, domain, serialized root (including order), settings, relaxed fingerprint and root LP value. The extra validation took 2.00–22.23 ms. All nine full-root Starts passed the row and column audit, equalled the additional validation vector and were accepted. A child MIP may exclude H, as on PB. Qualification includes the original physical replay even when the final Native bound and true objective differ slightly. See [root records](tables/cumulative/roots.csv) and [call receipts](tables/native_calls.csv).

| Seed 0 | Root LP seconds, single | Trial LP seconds, C | Activity in C | Single minus C at the end |
|---|---:|---:|---|---|
| K | .070 | .115 | register once | −.813 s CERT |
| UC | .015 | .153 | 3 logical splits, register once | −.671 s CERT |
| X20 | .152 | .218 | register once | −.998 s CERT |
| R171-B50-S-C | 12.181 | 11.644 | probe, no gain | equal U, ΔL +.000456 |
| R171-X50-S-C | 7.350 | 12.077 | register once | equal U and L |
| R171-X50-S-R | 4.939 | 7.730 | register once | equal U and L |
| R171-C50-S-C | 4.601 | 8.943 | register once | equal U and L |
| PB-C50-S | 8.145 | 96.908 | 2 logical, 1 finite split, 1 NEXT | ΔU −.001103, ΔL +.001032 |
| R171-C50-S-R | 9.537 | 11.480 | register once | equal U, ΔL +.000431 |

Every C first diverged after a common root LP, choosing a child LP while the single root entered MIP. Seven C cases registered, one only probed and one exposed competing targets. The single root had zero trial actions throughout. In both K and X20 the two MIPs have identical Work and node counts. On UC the smaller restricted MIP reduces Work from .705 to .499, but its three logical splits and the following probe cost more than the saving. All three CERT differences fall within the stated time scale. Only PB differs on the OPEN scale. Its root launched MIP at 15.930 s, improved U from .372342 to .371953 at 141.762 s and finally .371239 at 172.801 s. C's restricted MIP used no Start outside its interval and found no new U. Single-root performance is a serious challenge to attributing the advantage over P to partitioning. Its validation and closure rules remain part of that measurement.

## Real multi-piece credit and pursuit

On PB short Seed 0 the first two splits put infeasible upper halves aside. At [the third comparison](tables/cumulative/trial_pairs.csv) b=.333712619, U=.372341775 and child floors .341123809 and .358827842 give .080772525 and a finite split. C selected the first child. At 119.358 s it requested pursuit of the second child's floor. In 20 nodes and 1,270.429 MIP Work it reached .355873598 when time ran out. The last uninterrupted call was the only MIP. R made the same choice.

N and A assessed that weakest piece before MIP. The next child floors .346538315 and .353762 give a score about .050149. At 184.125 s A had completed a valid credit to .346538315, below the competing .358827842. Reselection kept the same piece and issued the deferred NEXT. N instead proceeded to a full terminal MIP. These two new trials cost 61.863 s in N and 62.595 s in A. The [300 s snapshot](tables/checkpoints.csv) gives an outer floor of .346538315 for N and A against C's .341123809, with provisional live journal values near .35584 for all three. C's later qualified return cannot be posted at 300 s. All four nonrecursive schedules eventually had the same U and L.

| PB episode | C / N / A / R final L | D final L | D partition outcome | C and D MIP nodes |
|---|---:|---:|---|---|
| 600 s Seed 0 | .355873598 | .346538315 | incomplete at 594.184 s, five live pieces | 20 / 0 |
| 600 s Seed 1 | .356109457 | .346538315 | incomplete at 594.182 s, four live pieces | 20 / 0 |
| 1,800 s Seed 0 | .357100680 | .356524845 | frozen at 827.200 s, three live pieces | 425 / 136 |

[All three episodes](tables/cumulative/phases.csv) retained .372341775 in every scheduled arm. The independent longer D run spent 784.191 s on 24 trial LPs. Its five logical and four finite replacements left [seven empty pieces and three active](tables/cumulative/partitions.csv). At 827.201 s it launched pursuit from .346538315 to .365307135. The other active floor was .370013761. Its sole MIP took 2,758.170 Work. Long C had 4,916.796 MIP Work available after its 119.208 s launch, obtaining .015976871 improvement from the pre-MIP floor. With no improved U, no subsequent cut-dependent split or prune could be attributed to early MIP. D loses L beyond scale in each PB episode. On K, UC and XC the fixed partition is effectively one live leaf and D finishes close to C. The other variants have no replicated endpoint gain. The 10 NEXT launches across the fixed panel had zero successful requeues. R never exercised a second pursuit.

All 15 multi-piece credits in this fixed panel occurred on PB under changed order. Six N/A credits led to reselection of the same piece. The nine D credits came during construction, where the next DFS visit is prescribed. No MIP-to-MIP switch, return trip or actual decision by repeated NEXT is present. Per-leaf shares are in [allocation](tables/cumulative/allocation.csv). Full MIP Work concentration alone does not establish that an earlier stop would be beneficial.

## Decision diagnostics

The [dispatch replay](tables/cumulative/dispatch.csv) checked all weakest choices, with no exact, epsilon or near tie among ordinary scheduler choices. DFS bypasses this ordering until its partition is frozen. All tested eligible widths and depths passed the inherited checks. An empty child can reach depth 8 without becoming a scheduling decision. Two probes in interrupted D constructions remained incomplete. Of the 92 completed pair decisions, 42 involved infeasibility. The 50 finite cases included 24 splits, 25 credits and one no-gain return. All 24 finite splits would retain at .16. Twelve credits would split at .04. All 36 changed prefix decisions come from PB, counting repeats and descendants that may no longer be reached after an earlier change. This cannot forecast a new threshold's endpoint. No repeated starvation on a plateau or evidence of a systematically misplaced cut warrants a tie or split rule. The commercial solver's Work unit depends on the actual version and settings. One shared case with no successful NEXT and no observed switching is too narrow a basis to install a Work quota or a new termination rule. See [historical controls](../historical_review.md).
