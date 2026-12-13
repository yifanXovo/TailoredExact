# What changes the continuous relaxation?

The [proofs and counterexamples](proofs.md), [initial census](II/qualification.json), [protocol](II/protocol.md) and [supplementary numerical protocol](IIdual/protocol.md) precede the corresponding paid searches. Only the equations are shared. Every same-scope reoptimization begins with a fresh unstarted continuous model. No production controller reads these experimental vectors or prices.

## Which questions were actually observed?

All 40 mothers had byte-identical Stage I models and reproduced Stage I status. Each initial root vector also matched the original exported vector by SHA. There were eight initial roots, 14 initial trial children, 12 installed children and six refreshed domains. Five installed children were infeasible, three in UC and two in PB. They were independently rewritten and returned infeasible again. No activity is inferred on an absent optimum. The remaining 35 include seven installed children and 18 trial children counting the four refreshed halves. The updated root and both halves in XC and CR come from B. These six are counterfactual for S. No V-only configuration or new V Seed enters this table.

There were 40 mother solves, ten interventions at each of 35 optimal mothers and 239 triggered repeats, 629 Optimize calls in eight batches. Time was 3,731.887 s of process time including 3,251.817 s of solver Runtime, with 11,621.346 units of Work. Limits, status, vector SHA, effective parameters and numerical measures are in the [complete call ledger](II/tables/queries.csv). Every triggered cold rewrite reproduced the same status, SHA, objective and Work. Repetition did reproduce numerical bias as well. Keep [first-pass classifications](II/tables/diagnostics.csv) distinct from the [adjudicated ledger](lp_diagnostics.csv). The objective columns in both contain the actual reported values.

## Initial roots

Values are reported Native objectives rounded to eight places. The last column gives the G1, Q1, timed J2 and full filtered J2 violation counts at the same C point. Values close to one another need the residual and price checks below. The letters stand for the unchanged control and one family at a time.

| Role | C | G1 | Q1 | J2 | J2 full | Hits |
|---|---:|---:|---:|---:|---:|---|
| K-15-S | .16713688 | .23120912 | .16713688 | .16713688 | .16713688 | 15 / 0 / 0 / 0 |
| UC-B20-B | .47907642 | .49555983 | .47907642 | .47907642 | .47907642 | 9 / 1 / 0 / 0 |
| C50-S-C | .21918305 | .29400987 | .21918305 | .21918305 | .21918305 | 49 / 0 / 0 / 0 |
| X50-S-C | .16214384 | .19721252 | .16220254 | .16214384 | .16214384 | 40 / 2 / 0 / 0 |
| C50-S-R | .18773658 | .29852618 | .18773642 | .18773658 | .18773658 | 50 / 0 / 0 / 0 |
| X50-S-R | .37613926 | .47093998 | .37661854 | .37613926 | .37613926 | 45 / 2 / 0 / 1 |
| B50-S-C | .14298958 | .27144855 | .14298962 | .14298962 | .14298958 | 50 / 0 / 0 / 0 |
| PB-C50-S | .32540690 | .35461611 | .32540690 | .32540690 | .32540690 | 50 / 0 / 0 / 0 |

## Where the rows act

Across the 35 observed optimal points, raw violation above 1e−6 and normalized violation above 1e−8 give the same **timed counts**. Their denominators and signs are in the [row census](II/tables/static_rows.csv) and [violation records](II/tables/violations.csv). There were no exact full-row duplicates. The G1 family alone hit on 20 points, G1 and Q1 on 13, and all three timed families on two. Counts include two epochs on two configurations. They are not sample sizes for independent statistical inference.

| Family | Raw rows / nonzeros | After proof filters | Timed rows / nonzeros | Violated timed rows | Maximum raw / normalized over full family |
|---|---:|---:|---:|---:|---:|
| G1 | 1,465 / 162,130 | 1,384 | 1,384 / 157,966 | 1,198 | 628.91295 / .512242 |
| Q1 | 13,277 / 1,849,583 | 2,124 | 2,124 / 162,258 | 32 | 7.57942 / 1 |
| J2 | 104,585 / 4,505,318 | 19,251 | 4,086 / 114,009 | 4 | 1.99270 / .215738 |

G1 skipped 81 affine supports. Q1 skipped 11,153 identical right sides. Their left sides can differ. J2 eliminated 3,450 unsupported receiving pairs, 24 disjoint source lists and 81,860 complete unions before excluding 15,165 lower-ranked rows. Of 19,251 filtered pairs, both stations received positive quantities above 1e−7 on 4,401, one did on 8,614 and neither on 6,236. The full filtered family separated seven rows. The sparse rule missed all three occurrences of the strongest pair.

The [activity decompositions](II/point_details.json) include raw and normalized leaders and near-equality checks among positive demands. The [sparse and full examples](lp_examples.csv) give all active terms.

* **G1.** In CC d03 the final mean at station 29 was exactly the target 8, formed from masses 11/19 and 8/19 at 0 and 19. Here total stock was 671, total target 762, return zero. The hinge at the mean was 91. Averaging the hinges gives 867.94737. Weighted incident H was 239.03442 even though the absolute-difference lower envelope was only 138.40942. This accounts for the 628.91295 excess. The largest normalized excess instead occurs on K at the root. At XC d01 station 1 all mass was on inventory 1. Both hinges, weighted H and its absolute lower bound were 50. Domain generation was justified even though this row was tight.
* **Q1.** In XC d03 at receiver 46, initial 9, masses 2/7 at 9 and 5/7 at 30 put all 15 expected deliveries in the tail at q=21. The original 78 source columns sum to 64.68558. Six eligible columns remain with 7.42058. The gap of 7.57942 is a real supply deficiency at this point. In K d01 at station 11, q=17 also removes 24 of 28 sources, but four surviving columns still supply 6.09969 against a tail of 5.44094. At UC d01 a violation disappears on reoptimization at the same objective.
* **J2.** In XR d03 for vehicle 0 and stations 9,18 the deliveries were 3.62199 and 1.99270. Their six and two compatible columns have respective sums equal to these demands. The second set lies inside the first. Only 3.62199 units were available across the union, even with another 15.80217 units outside. This pair was outside the sparse selection. The largest selected hit there was .60874 on stations 9,48. In XC d02 the selected pair 31,43 on vehicle 0 needed 2.51249 and 2.19896. Its union supplied 5.85988, leaving 1.14843 slack. All actual J2 violations were in XR. Even the complete filtered family returned to the same LP objective there, within 4e−16.

## What the counterfactual actions mean

The [AM calculations](II/tables/am.csv) keep the original domains and incumbent. Of 15 parent decisions, five logical outcomes survive every intervention. For the ten finite comparisons the weaker side is always left. No additional interval becomes empty or reaches the physical cutoff. Q1, J2, full J2 and trim leave the AM branch unchanged. G1 and its combinations change two decisions.

* BC root had no strict gain. With G1 the nominal parent and weaker child objectives are .271449 and .304243. The score .019781 retains the parent with paid credit.
* PB at L0.0.0 had b=.333713 and children .341124, .358828 against c=.372342. AM .080773 cleared .08. With G1 the parent rises to .361467 and children to .362998, .366587. The score falls to .043049. Retaining and registering replaces splitting at .08. A stronger bound therefore can remove a source of later competition. The .04 and .16 sensitivities on this node are real. Only the production experiments test whether the altered choice is actually reached.

The six [refreshed domains](II/tables/reuse.csv) each changed 53 rows. The old optimal vectors remained feasible at 1e−7 on every new domain, with maximum independently recomputed violation below 4e−11. On XC the right LP objective dropped 3.52e−7 on re-solve. The safe opportunity concerns a search decision. The returned B floors .274699 on XC and .324795 on CR already exceed both the old parent and the feasible weaker child values by more than .11. If both children are still demonstrably nonempty and the parent and one child's feasible costs are below the inherited b, their minimum optimum cannot beat b. No further disjunction can pass this strict gain test. The controller can try the full new parent MIP directly without promoting any old optimum to a new proof. This observation covers six potential LP skips on Seed 0 in two episodes. XC Seed 1 had the same changed models but its own LP vectors. Count a further three only if actually checked. Rebuilding, verifying all rows and acquiring a valid Start cost time.

## Real costs and residuals

The following totals use the same 35 feasible scopes once per policy. Generation is inside construction. Repeats are outside this table.

| Policy | Build s | Generation s | LP Runtime s | Work |
|---|---:|---:|---:|---:|
| C | 22.572 | 0 | 220.546 | 794.295 |
| G1 | 22.576 | .020 | 195.497 | 702.681 |
| Q1 | 22.576 | .031 | 221.526 | 792.717 |
| J2 | 22.591 | .017 | 224.476 | 808.341 |
| J2 full | 22.744 | .062 | 229.560 | 827.655 |
| trim | 12.903 | 0 | 164.049 | 468.262 |
| G1 + Q1 | 22.668 | .050 | 198.246 | 715.586 |
| G1 + J2 | 22.660 | .037 | 192.858 | 697.936 |
| Q1 + J2 | 22.645 | .048 | 218.304 | 788.364 |
| G1 + Q1 + J2 | 22.790 | .068 | 192.233 | 698.692 |

The C.3 repair passed on all 35 trimmed vectors, including positive lower endpoints. Largest absolute objective shift was 3.26e−7 or less. The 35 G1 repairs with every non-H column fixed returned infeasible 33 times. Only XC d03 and d06 were repairable. Apparent G1 increases of 3.392e−6 and 4.164e−6 on these two scopes vanish at the repaired vector. Single-family G1 residuals never exceeded 6e−9. The only four full-vector residuals above 1e−7 concern GQ and GQJ on CR d02 and d05. They were 7.49616e−7 on the original absolute lower bound for H(33,46), with H(35,46) below zero by 3.74808e−7. These values agree with Native readback, fall inside its 1e−6 feasibility tolerance and recur on the cold repeats. Exclude those vectors from the tighter feasible comparison pool. No standalone controller receives these observations or uses them to prune.


## Adjudication before full solves

The [independent C++ batch](IIdual/matrix.json) made 162 fresh calls. All were optimal returns, with 937.899 s of Runtime and 3,430.621 Work. Each [price calculation](IIdual/dual_floors.csv) projects multiplier signs into the legal cone and accounts for the entire box correction, using exact integer arithmetic on the serialized binary64 data. Downward rounding is used only at output. The upper comparison is still a numerical feasible vector under the 1e−7 independent check. These diagnostics support an increase above the design scale, without identifying the last digits of the symbolic optimum. In particular, the corrected lower bound can be weaker than the nominal mother value. That leaves a small candidate increase unresolved.

| Source | Optimal mothers | G1 supported | Q1 supported | J2 sparse / full supported |
|---|---:|---:|---:|---:|
| Initial root | 8 | 8 | 2 | 0 / 0 |
| Initial trial child | 14 | 12 | 3 | 0 / 0 |
| Initial installed child | 7 | 6 | 0 | 0 / 0 |
| Refreshed root | 2 | 2 | 1 | 0 / 0 |
| Refreshed trial child | 4 | 3 | 0 | 0 / 0 |
| All | 35 | 31 | 6 | 0 / 0 |

G1 cuts an optimum in all 35 cases. In UC d05 and d09 another same-value point exists at the design scale even though H-only repair failed. The other two cases without a resolved increase were the successful XC repairs. On CC and BC roots, corrected floors exceeded the original point by .074559 and .128456 respectively, even after accounting for nominal discrepancies. The large increases survive.

Q1 emits nothing on five scopes, emits satisfied rows on 15, excludes a point without a resolved increase on five, and has four further nominal increases on XC d02, d03, d05 and d06 whose corrected floors are insufficient. Six supported increases occur on K d03, XC d01 and d04 and all three XR scopes. The XR right-child shift .00172706 was the largest. J2 has 14 zero-row scopes and 19 with rows but no separation, plus two point-only changes. Its full filtered version has 14, 18 and three respectively. See [scope census](lp_census.csv).

The [combination table](lp_margins.csv) subtracts each proper one-factor predecessor on the same domain. Against G1, adding Q1 produced five nominal gains above scale free of cross-witness conflicts and three additional price-supported changes on XC d02, d05 and XR d01. The largest nominal shift was .00213605 on XR d03. Supplemental combinations were selected by numerical warning, so lack of a price check on a clean combination carries no negative implication. Adding sparse J2 to G1, Q1 or their combination had zero consistent increases over scale. Do not promote interactions on that basis alone.

All 40 required scopes, 35 fixed-column tests and independent confirmation of the flagged numerical effects were covered within 19,440 s committed and 4,690.064 s actual. The remaining 2,160 s are unused. The numerical qualifications above do not remove any fixed single-factor arm. Whether altered trajectories repay the additional work is left to the [matched production protocol](III/protocol.md).
