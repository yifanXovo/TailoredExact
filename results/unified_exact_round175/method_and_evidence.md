# A retained-interval lower bound for GI-TBC

## Proposed paper text

We retain the verified feasible startup, the pair-only VD-P formulation and the weakest-interval scheduler. The change concerns a parent whose two trial relaxations yield a strict common improvement but do not justify subdivision under the fixed adaptive-mass criterion. Both relaxations have already been solved and qualified. Their common lower bound can therefore be entered directly in the regional proof ledger. The parent remains in the cover. We apply the usual pruning and scheduling tests to the updated ledger, keeping the retention decision for the current model generation. This removes a child-bound stopping target from the parent MIP. The separate opportunity to catch a stronger competing interval remains available subject to its original single-success limit.

**Proposition.** Let the qualified unconditional floor on a true-Gini interval \(I\) be \(b\). Two closed child intervals cover \(I\), meet at the chosen divider and share the objective and physical cutoff \(F\le c\). Suppose their source-validated relaxation bounds are \(\ell_0,\ell_1\) and every physical fleet in each restricted domain has an objective-preserving lift. Then
\[
 b'=\max(b,\min(c,\ell_0,\ell_1))
\]
is an unconditional floor on \(I\). Indeed every fleet with \(F\le c\) belongs to at least one of the two restrictions, including fleets on the divider. A fleet with \(F>c\) satisfies the alternative lower bound \(c\). Taking the weaker case and preserving \(b\) proves the assertion. Replacing this one floor in a complete cover and taking the minimum preserves a global lower bound. Empty restricted regions still contribute their cutoff complements, and an omitted upper Gini tail uses \(F\ge G\).

This is a disjunctive lower-bound argument. The operational contribution is the combination of an already paid closed pair, explicit cutoff complements, time-stamped proof support and a retained decision at the level of the parent. It calls for neither a new separation oracle nor a claim of priority. The new inventory inequality uses a target-weighted sum of incident differences and aggregate return load. The receiver-quantity test restricts every potential supplier by a necessary route time. The two-receiver inequality projects a shared flow constraint. Their proofs, links to earlier transportation and state inequalities, and limitations appear in [the derivations](proofs.md). They are separate from the controller in this proposition.

### Recommended algorithm

```text
 1  Pay for H, verify its fleet and objective U, and initialize the root and tail cover.
 2  Prune by qualified bounds. While time and relevant pieces remain, select a weakest piece I.
 3  Establish the parent LP if needed, merge qualified evidence and handle closure or failure.
 4  Requeue if another active piece is now strictly weaker.
 5  If eligible, pursue the smallest strictly higher floor by NEXT, process the return and reselect.
 6  If no valid retained decision and probing is eligible, solve both closed halves at the same cutoff.
 7  On qualified logical exclusion apply atomic replacement. On incomplete evidence keep the parent.
 8  For two finite bounds compute strict gain and the AM score from the old b and U.
 9  If the split test passes, install both children and reselect.
10  On retained strict gain enter b′, remember the generation, prune and reselect.
11  Otherwise run the full parent MIP. Verify the return, update U and the cover, then reselect.
12  Emit the qualified proof or report the remaining gap under the single deadline.
```

Steps 5–11 are alternatives. A deadline leaves the unresolved parent intact. A rejected source withdraws dependent proof and invokes the original recovery path. An unavailable probe or a finite pair without strict gain cannot earn a credit. A successful NEXT requires a qualified return. A callback crossing alone leaves the milestone unspent. A changed cutoff invalidates model-dependent artifacts, while unconditional floors and the spent NEXT bit remain. Use midpoint bisection, depth 8, minimum width \(10^{-4}\), AM .08 and [the numerical score test](proofs.md#paid-disjunction-and-proof-time). Equal weakest pieces follow the persistent rotation over decreasing width then increasing endpoints and ID. The actual minimum over the entire cover is independent of this tie order.

Positive closure requires verified original feasibility, qualified native support and complete cover closure within \(10^{-7}\), including the source and lifecycle gates. A physically verified exact stock-zero outcome has a separate proof by nonnegativity and integer ratio cross-products. Solver feasibility and optimality tolerances are \(10^{-6}\), integrality \(10^{-5}\), with zero requested relative and absolute MIP gaps. All are distinct from comparison scales. A live callback bound cannot be backdated into the proof. For a single active piece even a stronger early outer floor can be overtaken by a qualified target return. The [time integral](extension_protocol.md) explains how to quantify this distinction.

## Which executable method was measured?

| Name | Model and startup | Decision that identifies it |
|---|---|---|
| Historical full M-B | M-binary, full support policy | May issue three-station rows. Retains its original archive identity. |
| B, existing GI-TBC | ms2, pair-only, own verified H and Start | Explicit b. On a retained strict gain request the child-disjunction target in a parent MIP. |
| S = C = F★ | Same as B | Explicit s. Apply the proposition, reselect and suppress a same-generation reprobe. |
| E | Same as B | Explicit e. At an eligible sole-leaf crossing make a shadow mark and continue that Optimize. |
| P | Original compact with no GI cutoff | Cold, plain baseline, no H or Start. Per-input zero-Optimize reference. |
| PS | Original compact with paid H | Separate R112 startup path, physical verification and submitted Start. |
| Single root | S2-root with the full initial interval | One LP, one full MIP in these positive cases. Includes its own additional Start validation. |
| Flat | S with lookahead disabled | Controls the extra S2-root validation on K. |
| N / A / D / R | Original S rows and startup | Suppress NEXT / probe first / LP-only fixed partition first / allow later distinct successful pursuits. |
| Reuse | B with fresh epoch-row checks | Old vectors are tested as feasible upper witnesses for a no-gain decision. No new LP lower bound is inferred. |
| G1 / Q1 / J2 / trim | S with isolated static change | Inventory star / quantity support / sparse joint supply / delete the three geometry families of C.3. |

The [CLI and validation](../../src/main.cpp#L3868) preserve the bare preset. [Round127](../../include/Round127Research.hpp#L38) and the [model factory](../../src/CplexBaseline.cpp#L2135) gate triples. The latter writes the formulation passed to the [Gurobi entry](../../src/GurobiBaseline.cpp#L4014). The baseline writer's filename does not identify the optimizer. The [active selection](../../src/ControllingLeafScheduler.cpp#L673), [NEXT branch](../../src/PaperExternalGiniTree.cpp#L7049), [retention](../../src/PaperExternalGiniTree.cpp#L8470) and [two-source check](../../include/Round174ParentCredit.hpp) implement the decision. The [frontier snapshot](../../include/Round175Frontier.hpp) separates the selected floor, other minimum, smallest strictly higher floor and global cover. Absent rivals and targets are null. [K's matched legacy calls](I/off_equivalence.json) and the [release-IV matched prefixes](IV/tables/cumulative/off_prefix.csv) delimit the OFF checks. See [generation](../../include/Round175Cuts.hpp), [schedules](../../include/Round175Schedule.hpp), [epoch replay](../../include/Round175Epoch.hpp) and [the actual reuse gate](../../src/PaperExternalGiniTree.cpp#L5223) for the research switches. Each defaults to off. The paper's original G1–G4 row labels differ from the local R175 family names.

## Evidence boundary and migration

On the original 18 development and seven locked confirmation blocks, S kept every B certificate and the scaled classification of every paired comparison against contemporary cold P. The 25 observations cover 17 physical inputs and 17 configurations, with 18 actual retained-gain exposures on 12 inputs. The result supports a simpler controller on this finite panel. It establishes neither statistical equivalence nor general acceleration. It gives no estimate of benefit from reallocating MIP work after a multi-piece credit. The independent confirmation includes repeat physical inputs at new Seeds and overlapping station samples. See [identity](V/identity.csv), [migration](migration.csv), [exposures](S-B.csv) and [counterexamples](counterexamples.md).

Preserve the [R137 manuscript](../unified_exact_round137/manuscript.md), its [supplement](../unified_exact_round137/supplement.md), [arm dictionary](../unified_exact_round137/reports/arms.json) and all historical rows. If a future edition labels S as its measured main method, the following changes are needed.

| Location | Migration work |
|---|---|
| Main algorithm, Appendix B.0–B.5 and teaching examples | Change the retained-parent action, proof, trace and re-entry accounting together. Preserve the original H, physical model, Appendix A and unrelated B.6–B.11 procedures. |
| Table 1 and Tables 2–3 | Restate protocol, rebuild the full main-panel matrix and rerun the named methods on matched releases. Recompute certificate counts, eligible double-CERT denominators, times and ratios. |
| Tables 4–6, §4.5, S167 and S171 | Keep historical confirmations identified. For new S comparisons rerun the complete relevant configuration/Seed panels, matched P, root, representation, continuation and startup controls. The R175 subsets cannot fill missing cells. |
| Tables 7–8 and resource figures | Table 7's input-only design can stand. For guarantees attributed to new S runs recompute the T-specific qualified bounds and fleet intervals in Table 8 from fresh endpoints. |
| Tables 9–10 and weight figures | Regenerate the sampled-weight runs and their archive corrections, hulls and guarantees before attributing them to S. Previously verified physical fleets retain their historical interpretation. |
| Benchmark master, supplement, reproducer | Keep B and its original row keys. Publish S/P separately with the new eligibility, timings and release identity. Do not overwrite the historical solver label. |

No automatic default, paper or historical data migration is part of this delivery.
