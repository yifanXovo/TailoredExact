# Independent review I2.1 of the GI-TBC proof and implementation

**Conclusion.** I found no material proof, implementation or endpoint discrepancy in the measured GI arms under the inherited engineering-exact contract. I independently recovered 46 positive CERT, four exact-zero CERT and 102 OPEN outcomes. Every recovered bound, incumbent and status agreed with its run. A true-G lift survives G1 with positive return, a positive lower endpoint and an active cutoff. The retained-parent credit uses the two paid child LPs only after both qualify. The transferred vectors in the B reentry test supply a scheduling guard only.

I would keep three limits explicit in any paper claim. The optional native residuals for production LPs are unavailable. The projection proof for removing the three geometry families relies on uniform remaining H sums. G1 breaks that assumption. None of the 18 NEXT launches crossed its target. Deeper crossings and successful NEXT reentry have fixture evidence only. The audit does not establish a runtime ranking.

## Scope and reproduction

I reviewed [the adopted contract](../../goal.md), [proofs.md](../../proofs.md), the implementation and its archived measurements. The recorded source and measurement snapshot was `a97d4c9621d2eb9e92a32d34ec92aa3c2c8308f1`. Source links below point to the same implementation. I also checked the subsequent native-quality qualification in [final_report.md](../../final_report.md) and the variant-field clarification in [README.md](../../README.md). I used a separate review path, with no imports from the experiment or reporting code. I treated the run outputs and leaf ledger as claims to compare after deriving the endpoint. I used no performance, attribution or summary tables as evidence for the derivations.

Run from the restored repository root with Python 3.10 or later, standard library only. Use the default interpreter mode with assertions enabled. The command reads the tracked carriers in place and compares against [review_checks.json](review_checks.json). It requires neither the original Windows directories nor a solver installation.

```text
python -B results/unified_exact_round175/reviews/proof/verify.py
```

- [evidence.py](evidence.py) authenticates the index, stage matrix, selected tar blocks, payload aliases, run receipts, build IDs and input bytes. It reconstructs physical routes from node order and solves no optimization problem.
- [readback.py](readback.py) rebuilds the cover, AM actions and eligibility from original call streams. It checks NEJ1 journal receipts, native statuses, held LP objectives against individual native log entries, scoped model bytes and every recorded physical witness. Selected positions are listed explicitly in `SAMPLES`. This part covers all 152 GI arms, including root and flat. P, PS, charging, benchmark deduplication and performance adjudication lie outside this proof audit.
- [matrix.py](matrix.py) reads the actual text LPs, X and Pi files. It regenerates the sparse rows from the input and domains, audits removal and repair, constructs fleet lifts and checks 12 decimal LP lower certificates by rational arithmetic.
- [fixtures.py](fixtures.py) enumerates small fleets and checks unexposed cases and altered copies of records in memory. [verify.py](verify.py) combines these paths and scans the ordered-duration thresholds. The default run is read only. `--write` explicitly regenerates the local comparison file. That file holds full details of eight controllers in `replay.samples`, all `replay.endpoints`, the 40 models, 12 price certificates, 30 whole-model lifts, duration margins and finite tests. Internal provenance and interval equalities are exact. The final comparison of floating summaries allows small platform differences.

The pins in the stage build files matter. I compared source transitions and checked the source, PE and loaded DLL identities recorded in the runs. I did not rebuild or infer that two PEs with the same source must be identical.

| Measured series | Source prefix | PE SHA256 prefix | What the comparison needs |
|---|---|---|---|
| [I](../../I/build.json) | dc5389905c95 | f8a6f0aa1604 | Parent rules, corrected frontier and journaling |
| [II](../../II/build.json) | ed20866cb942 | 4e8b573d450f | Static generators, trim and fresh LP diagnostics |
| [IIdual](../../IIdual/build.json) | e1872c2aa398 | e9ee3c536a55 | Separate vector and price readback, matched by model SHA and fingerprint |
| [III](../../III/build.json), IIIx | ed20866cb942 | ceafcb5d8dd2 | Production build, distinct PE from II |
| [IV](../../IV/build.json) through [VI](../../VI/build.json), including follow-ups | bbc0efbe015b | a150905606c6 | Schedule, root and guarded reentry paths |

The C++ delta from I to II/III adds the cut, deletion and diagnostic paths. The IV delta adds variant and reentry behavior. The implementation at the input snapshot agrees with the IV source under `src` and `include`. The measured DLL hash starts `9b5fccef8204`. The [option gates](../../../../src/main.cpp#L3869), [cut defaults](../../../../include/Round175Cuts.hpp#L15) and [schedule defaults](../../../../include/Round175Schedule.hpp#L9) keep the additions opt-in. In particular, the measured trim path is separate from G1. No inference about future arbitrary combinations follows from a single switch working.

## Independent replay

| Series | Arms | Requests | Positive CERT | Zero CERT | OPEN |
|---|---:|---:|---:|---:|---:|
| I | 43 | 221 | 13 | 4 | 26 |
| III | 36 | 188 | 14 | 0 | 22 |
| IIIx | 13 | 52 | 4 | 0 | 9 |
| IV | 35 | 254 | 8 | 0 | 27 |
| IVguard | 3 | 15 | 1 | 0 | 2 |
| IVfollow | 2 | 13 | 0 | 0 | 2 |
| IVscreen | 2 | 10 | 0 | 0 | 2 |
| V | 14 | 73 | 6 | 0 | 8 |
| VI | 4 | 18 | 0 | 0 | 4 |
| Total | 152 | 844 | 46 | 4 | 102 |

The reader processed 435,259 journal entries and recomputed 2,072 witness records. These are record counts and can include repeated routes. It recomputes G from exact integer stock ratios, uses the input weights and λ as binary64 numbers converted to rationals, checks directed nonzero operations, station and vehicle uniqueness, prefix loads, inventory limits and full duration including depot return. It also checks each obtained native bound against every same-run witness in the actual box and cutoff, including subsequent witnesses.

I found `0 ≤ U−L ≤ 4.276e−9` on CERT, within the stated `1e−7` tolerance. The largest difference is on `III_003_K-15-S_S0_Q1`. The four zeros are `I_021` through `I_024`, all X-15-B, each starting at 0.08166666666666667. I checked equality of every final ratio by integer cross-products and every nonzero-weight penalty term separately. Nonnegativity closes these cases directly. They are four runs of one input.

### Quality fields and numerical obligations

On 668 GI LP calls, restoration of the integer domain succeeded. There were 581 optimal calls with a positive solution count, 85 verified infeasibility returns and two D trial time limits with zero count. I matched all 581 preserved objectives to the ordered entries in their raw solver logs within `1e−9`. All 85 infeasibilities had their own qualified journal events and corresponding native log entries. No interrupted or timed-out side was turned into an Empty proof.

All 668 LP quality records lacked the later optional solution attributes. The [native LP objective](../../../../src/GurobiBaseline.cpp#L4018) is saved while available. The backend then [restores the integer types](../../../../src/GurobiBaseline.cpp#L4533) before the [optional quality read](../../../../src/GurobiBaseline.cpp#L4611). The status, solution-count return codes, retained objective where optimal, scope and qualification remain checkable. I found no basis for interpreting missing residuals as zero. Under the inherited [native evidence rules](../../../../src/NativeEvidenceJournal.cpp#L340) I accept these statuses with that limitation. The separate continuous checks below add evidence on specific models. They cannot establish the unavailable residuals of a production solve. If future work needs those fields, capture them before type restoration and retest that path.

Among the 176 GI MIP calls, 155 with a solution had constraint, bound and integrality residuals and passed the applicable limits. The other 21 had zero solution count. An objective field by itself never supplies a physical U. This denominator excludes the standalone baselines, which explains the smaller count here than in the all-solve paragraph of the final report. There were 125 terminal calls (47 OPTIMAL and 78 TIME_LIMIT) and 51 target calls (3 OPTIMAL, 26 INTERRUPTED and 22 TIME_LIMIT). This review accepts qualified native MIP evidence under the stated numerical contract. It does not reproduce the integer search or formally certify its floating-point arithmetic.

## Physical lift and static rows

I followed [the route evaluator](../../../../src/Evaluator.cpp#L49), [depot handling](../../../../src/CplexBaseline.cpp#L1951), [inventory](../../../../src/CplexBaseline.cpp#L2282), [the movement links](../../../../src/CplexBaseline.cpp#L3043), [the product epigraph](../../../../src/CplexBaseline.cpp#L3352) and [interval domains](../../../../src/IntervalRowFactory.cpp#L463). The assumptions needed here are positive station targets, nonnegative penalty coefficients, a metric, nonnegative handling times, one visit in a single direction, no transfer between vehicles, empty departure and a nonnegative return. A vehicle with total pickups p and deliveries d spends `t_p p + t_d d + t_d(p−d) = hp` on handling. Alternating services may give p above vehicle capacity.

Write $S_r=\sum_i r_i$ and $A=\sum_{i<j}|r_i-r_j|$. Given a physical fleet inside the current true-G box and satisfying $F\le c$, keep its arcs, prefixes and service quantities. Select the actual integer state, assign the tight deviations, set $H_{ij}=|r_i-r_j|$, set $G=A/(nS_r)$ if $S_r>0$ and zero otherwise, and use actual products $Gs_{iy}$, $GY_i$ and $S_rP$. Then the total H lower and upper conditions hold even at positive α and at equality in the cutoff. For $S_r=0$ only a cell containing the true zero is required. A zero product with an arbitrary epigraph G does not change the real cell. Proofs of these cuts require one objective-preserving lift per fleet.

### G1

Let $R=B_0-\sum_iY_i$. Prefix feasibility gives $R\ge0$ without requiring $R=0$. For each i,

\[
D_\Sigma r_i-B_0=\sum_{j\ne i}D_j(r_i-r_j)-R.
\]

Taking absolute values proves the star inequality with $+R$ on the left and the one selected hinge on the right. Substitution of the inventory balance yields the sparse $\sum Y$ form in [the generator](../../../../include/Round175Cuts.hpp#L67). The unordered pair name is shared. A support wholly on one side of the fold makes the hinge affine, so the same calculation at the LP mean with the two signed lower rows gives the omitted inequality. A point using only part of a straddling support gives no such permission. The 5/15 half-mixture at targets 10 gives means of 10 and needs $10H_{12}\ge10$. With the other products fixed at zero it has no H-only repair. Identical marginal distributions can couple at zero cost in a pair transport test. This distinction alone gives no universal dominance or improvement of the optimal objective.

The generator checks products against $2^{53}$ before forming the integer numerator. The positive nonintegral selector coefficients move one representable step toward zero after division. In the displayed ≤ orientation this weakens a nonnegative selector term. I compared exact rationals to the binary64 coefficients parsed from the LP. The largest step from nearest was $2.274\cdot10^{-13}$ or less. This bound concerns just the coefficient rounding step.

A small boundary case has $D=(1,1)$, $b=(2,2)$, $Y=(1,2)$, a single pickup and return of one unit. With unit weights and $\lambda=3/20$, take $\alpha=G=1/6$ and $c=F=19/60$. The first star needs 2 and has $1+R=2$. Omitting R fails. A full measured example with $R=6$ appears below.

### Q1

If the selected state at j gives a drop $d\ge q$, only one vehicle k makes that drop and its immediate prior load is at least d. Hence $Q_k\ge d$. Label the bikes delivered there and follow each back to a preceding pickup. The metric bounds the entire trip from below by the ordered shortcut $0,i,j,0$. Handling the whole trip costs at least $hq$ even if i supplied only a single bike. Thus every labeled pickup occurs in the qualifying roster. Summing all available amounts proves the triggered left side. Below q the left side is zero. This argument neither bounds the day's total pickups by capacity nor restricts each supplier to have provided q.

The inventory balance and absolute-movement link give $\sum_k d_{kj}=\sum_y(y-b_j)_+s_{jy}$ and the corresponding negative-part identity for pickups. Therefore [P5](../../../../src/CplexBaseline.cpp#L1765) summed over k implies the first threshold, including a conservatively enlarged roster. A pickup can be dropped from a list only on a structural zero. I checked actual column bounds and domains. The [implementation](../../../../include/Round175Cuts.hpp#L117) rejects over-capacity state maxima and compares successive lists of vehicle–station pairs. Identical lists allow suppression of the later, weaker left side. An empty right side may be decisive. At zero handling cost capacity can still change that list. The ordered UC-B20-B path $0,12,6,0$ takes 6975.627975485454 seconds. One unit adds 120 and two add 240, on opposite sides of 7200. This is an eligibility change, with no claim that the LP point violates the row.

The new shortcut test allows the evaluator's $10^{-7}$ seconds plus $10^{-9}$, while P5 uses $10^{-9}$. A hypothetical excess of $5\cdot10^{-8}$ lies between them. The wider set weakens the new condition. A future boundary input would also need the inherited P5 and physical semantics reconciled. I scanned all ordered station pairs for every $q=1,\ldots,\max Q$ on 19 distinct input-path and horizon combinations in the GI runs. The nearest was 0.0239367066 seconds from equality, on X50-S-R at $(37,43,25)$, so this difference did not change membership here.

### J2

On one vehicle label the delivered units at both receivers. The two label sets are disjoint and every supplying column belongs to the union of the two unit lists. A shared source is counted once. A receiver may itself be the source of the other receiver if it is collecting there on that route. Removing both receiver columns from the union is unsafe. Disjoint lists permit adding the two P5 rows. A union containing every available pickup follows from nonnegative return. Proven-zero delivery on one side reduces the condition to P5. The [ranked implementation](../../../../include/Round175Cuts.hpp#L153) uses decreasing overlap times number excluded, then increasing union size and station indices. I reconstructed this ranking against the full eligible family. Taking the first $2n$ per vehicle bounds the row count by $2mn$ and the nonzeros by $2mn(n+2)$.

The local geometry check uses a depot at the origin, unit pickup sources at $(0,1),(0,-5)$ and potential receivers at $(-1,1),(1,1)$. With $h=1,T=11$ the remote source is reachable alone. Only the near source is compatible with either receiver. Two unit deliveries pass individual supply and vehicle balance but require two units against a union supplying one. This is local separation, without a whole-model feasibility claim.

### Serialized rows and projection

I read all 40 II C models, including the five infeasible controls. Seventeen boxes had positive α. On the 35 models with an optimum I checked that the objective, original rows and column section were unchanged and regenerated every added term. Counts are per matched scope, including repeated domains. The last column uses my own raw, unscaled row excess at the C solution, solely to check activity.

| Family | Rows | Nonzeros | Nonempty scopes | Scopes with max excess above $10^{-7}$ |
|---|---:|---:|---:|---:|
| G1 | 1,384 | 157,966 | 35 | 35 |
| Q1 | 2,124 | 162,258 | 30 | 15 |
| J2 | 4,086 | 114,009 | 21 | 2 |
| Full filtered J2 | 19,251 | 564,180 | 21 | 3 |

For the [three deleted families](../../../../src/IntervalRowFactory.cpp#L613) I checked the spread bound and both signs of both ratio-difference bounds. Each of the 40 C matrices retained the individual [H boxes](../../../../src/CplexBaseline.cpp#L1000), two signed lower inequalities per pair and five uniform H-total rows. No H term enters the objective. I matched 166,525 removed rows across the 35 paired deletion files.

Here is an independent C.3 argument for the measured domains. Write $d_{ij}=|r_i-r_j|$, $U_{ij}=C_i/D_i+C_j/D_j$ and $t=n\beta S_r/(n-1)$. Assume $n\ge2$ and $\beta\le(n-1)/n$. The retained model gives $A\le \sum H\le n\beta S_r$. Summing triangle inequalities through every third station gives $(n-1)d_{ij}\le A$, so the signed difference bounds and $d_{ij}\le t$ follow. Also $d_{ij}\le U_{ij}$. For $S_r>0$, $t\le S_r$ and $r_i+r_j\le S_r$, giving

\[
\sum_{i<j}\min(U_{ij},t)
\ \ge\ \sum_{i<j}\frac{t}{S_r}(r_i+r_j)
\ =\ (n-1)t.
\]

The target total $T^*=\max(A,n\alpha S_r)$ is at most the former feasible total and at most $(n-1)t$. Interpolating from d to this capped vector reaches $T^*$, satisfying the uniform lower and upper limits with unchanged non-H columns. Use d directly for a degenerate interpolation and zero for $S_r=0$. Adding the three families back thus preserves the projection under these hypotheses. I rechecked every row and box after interpolation. Nine of 35 points required a positive adjustment above $10^{-7}$. On UC d09 the floor exceeded A by 6.66109066465 and the interpolation fraction was 0.00949801472. Worst repaired residual across the 35 was $1.292\cdot10^{-10}$ or less. Of 36,325 H boxes across all 40 controls, 17,437 binary64 upper bounds differ from the rational sum of the two binary64 ratio bounds by at most $4.441\cdot10^{-16}$. The projection theorem describes the ideal model. These numerical checks delimit its serialized use.

A negative control illustrates the G1 restriction on that argument. In an H/selector subsystem let $D=b=(1,5,1)$, place equal mass on each of $(0,2),(4,6),(1,1)$ at its station, and take $\alpha=\beta=7/45$. The mean ratios all equal one, $R=0$, the required total is $7/5$ and the star demands are $7,7/5,0$. Placing $7/5$ on pair 12 meets them. The restored spread cap $t=7/10$ limits the first weighted star to $(5+1)t=21/5<7$. A uniform-total repair alone cannot handle that row. This example tests the subsystem assumptions. It is not a counterexample to the full integer formulation.

## Controller, coverage and failure paths

### Paid sources and AM

At a verified incumbent $U=c$, the root covers $[0,\min(c,(n-1)/n)]$. The remaining tail, if any, has $F\ge G>c$. Consider a parent with an unconditional floor b. Let its two paid LP objectives on the actual closed halves be $\ell_0,\ell_1$. A physical point with $F\le c$ in the parent lifts into at least one LP, including either at the shared divider. For the complement $F>c$, c itself is a bound. Thus the unconditional parent claim is

\[
b'=\max\bigl(b,\min(c,\ell_0,\ell_1)\bigr).
\]

Clipping the two local observations separately at c gives the same result. Keeping b when it is stronger remains valid because b was unconditional. A raw restricted objective exceeding c would not by itself prove that larger number for the complement.

I followed [LP capture](../../../../src/PaperExternalGiniTree.cpp#L3888), [paid source checks](../../../../include/Round174ParentCredit.hpp#L20), [atomic replacement](../../../../src/PaperExternalGiniTree.cpp#L8377) and [S publication](../../../../src/PaperExternalGiniTree.cpp#L8470). Each publication matched the actual parent and two distinct child calls by leaf, epoch, generation, exact endpoints, common cutoff and model SHA. Each paid objective was checked against its own native evidence. An inherited bound cannot substitute for a second call. There is no endpoint tolerance in the retained cover test. The more general [split API](../../../../src/ControllingLeafScheduler.cpp#L205) permits some geometric tolerance. My replay independently required exactly adjacent dyadic boundaries at every split.

For finite levels the [AM test](../../../../src/PaperExternalGiniTree.cpp#L1035) uses the pre-credit b and U, $\Delta=\max(U-b,\epsilon,10^{-12})$, $v_j=[(\ell_j-b)/\Delta]_0^1$ and $\min(v)(v_0+v_1)/2$. The strict gain comparison is $\min\ell_j>b+\epsilon$. The separate score allowance is capped at one and equals $\max(\epsilon,32u\,\mathrm{scale})/\Delta+32u$ before capping, where $u=2^{-52}$. The scale includes 1 and the absolute magnitudes of U, b and the child levels. Equality after that allowance favors a split at 0.08.

I recovered 82 logical splits (79 with one Empty side and three with both), 32 finite splits, 20 non-gains and 120 retained pairs. Of the latter, 87 were outer registrations and 33 remained child-target opportunities under B, E or the B reuse test. A retained strict gain alone cannot normally trigger immediate threshold fathoming under these parameters. If a still-live parent with $\Delta>\epsilon$ had both levels at least $c-\epsilon$, its score plus allowance would be at least $(1-\epsilon/\Delta)^2+\epsilon/\Delta\ge 3/4$ or the allowance would already reach one. That would split. The defensive prune check remains appropriate.

The complete replay takes the minimum of U and all unreplaced piece floors, with an Empty side contributing its cutoff complement. An Empty label is scoped to the restricted solve. Closed pieces remain part of the coverage obligation. An uncommitted trial leaves the parent authoritative. A global floor need not move with a stronger regional floor. For example, six registrations during D construction had a lower floor elsewhere. In all measured cases the independently calculated complete floor matched the scheduler and the simultaneous frontier record. There is a numerical boundary to this statement. The [status update](../../../../src/ControllingLeafScheduler.cpp#L401) can promote a floor within $\epsilon$ of cutoff to a Fathomed marker at cutoff, and the [scheduler minimum](../../../../src/ControllingLeafScheduler.cpp#L614) only visits relevant final pieces. If a box is omitted as close to cutoff, $F\ge G$ also protects that comparison to tolerance. This does not prove exact equality in the last $10^{-7}$.

### Selection, stopping and reentry

[Frontier fields](../../../../include/Round175Frontier.hpp) separately describe the selected b, minimum other live bound, minimum strictly higher rival and complete floor. After the parent LP, a strictly weaker rival forces requeue. A tied rival alone supplies no target. On the weakest plateau the smallest strictly higher eligible bound supplies NEXT, subject to the spent bit. [Selection](../../../../src/ControllingLeafScheduler.cpp#L623) retains tie rotation. The reader checks weakest eligibility and actual levels. The tie rotation test specifically comes from the archived controller fixture.

The generic `eligible_next` field describes baseline eligibility. [N, A and R](../../../../include/Round175Schedule.hpp#L34) apply additional policy. N suppresses, A defers while a fresh AM probe is possible, R requires positive progress and a target strictly above the preceding one by the tolerance to repeat. The strict higher field, actual launch, target record and qualified return are decisive. The inherited AM label can describe the old opportunity even when S publishes externally. Treating it as an executed target would overcount. I checked the explicit explanation in the current README.

At [the callback](../../../../src/GurobiBaseline.cpp#L1962) E records the first qualifying child crossing on a sole schedulable piece and continues that Optimize. B requests termination. Native launch readbacks on target calls showed `BestBdStop=1e100`, `BestObjStop=−1e100` and `Cutoff=1e100`. The actual cutoff is a model constraint. The [return gate](../../../../src/PaperExternalGiniTree.cpp#L4964) requires the qualifying returned bound for a NEXT requeue. A callback observation alone cannot spend the milestone. Neither a child target nor a mere request consumes NEXT. I recovered 33 child crossings at node zero (24 B, two reuse and seven E), and zero crossings in the 18 NEXT calls. I found no measured example of a successful NEXT, a repeated R milestone or a deep child crossing.

A tighter verified U lowers the cutoff without invalidating established unconditional bounds. [Artifact regeneration](../../../../src/PaperExternalGiniTree.cpp#L4118) invalidates stale paid and retention state while preserving successful milestone history for the physical leaf. [Retention](../../../../src/PaperExternalGiniTree.cpp#L7049) needs the same generation, epoch and endpoints. D finishes the left-to-right LP partition before native MIP scheduling, freezes once and cannot regrow its partition after a cutoff change. The nine root arms and the flat check each kept one piece.

For the [B reentry test](../../../../src/PaperExternalGiniTree.cpp#L5220) I recalculated every bound, row and objective of six old vectors on the newly serialized models. A verified feasible vector gives an upper bound on the new LP minimum. Feasibility of both children rules out a logical split. If the parent vector and at least one child vector have objectives below the unconditional b with the [ten-epsilon margin](../../../../include/Round175Epoch.hpp#L106), a strict gain over b cannot be justified by that pair. The guard saves three solves without issuing any new LP credit. On `IVguard_003`, c changed from 0.7400719698862606 to 0.7380534570166208 at $b=0.2746989411224574$. On `IVfollow_001` it changed from 0.5651743435144083 to 0.5494941762114460 at $b=0.32479481066441485$. Maximum transferred residuals were $3.638\cdot10^{-11}$ and $2.729\cdot10^{-12}$ respectively. Their final U and L matched `IVguard_002` and `IVfollow_002`. A changed, incomplete or infeasible vector must disable this guard. Numerical feasibility here justifies a scheduling choice only.

### Incomplete partition and loss of trust

On `IV_021_PB-C50-S_S0_D` and `IV_030_PB-C50-S_S1_D` LP calls 22 and 24 returned TIME_LIMIT at 594.1843826 and 594.1822770 seconds. The local observations 0.06399624266 and 0.06981408291 were discarded for pair credit. The unsplit parents remained, five and four open cells respectively. Neither ran a MIP. I recovered OPEN floors 0.3465383148279316 and 0.3465383148279314. In contrast `IV_034_PB-C50-S_S0_D` completed 25 LP calls, froze at 827.2001194 seconds, pursued 0.3653071348734386 and ended OPEN at 0.35652484524276173.

Failure of an uncommitted side differs from withdrawal of a source used earlier. Under [native source revocation](../../../../src/PaperExternalGiniTree.cpp#L9886), the tree records abandoned state, calls [full-domain recovery](../../../../src/ControllingLeafScheduler.cpp#L19), clears runtime claims and sets hard failure. The new obligation is open on $[0,(n-1)/n]$ with analytical floor zero and the verified incumbent. Retaining old maxima, Empty pieces or contractions after revocation could be unsound. The [lifecycle conditions](../../../../src/PaperExternalGiniTree.cpp#L10063) also gate a normal certificate. I inspected this path and tested recovery semantics offline. No measured source was revoked.

## Three reconstructions from the carriers

Times below are process seconds from the recorded run. The point of distinguishing callback, journal and outer times is to avoid giving an early proof to an event which had no such status.

### Positive CERT with nonzero return

In `I_005_UC-B20-B_S0_S` the [original input](../../../unified_exact_round130/inputs/UC-B20-B.txt) has two vehicles of capacities 20 and 40. Under $T=7200,\lambda=0.15$ the node sequences are $(0,13,3,20,9,14,0)$ and $(0,6,15,17,0)$. Peak loads are 6 and 4, returns 2 and 4 and durations 5211.725385 and 7121.276243 seconds. Exact stock ratios give $G\approx0.17083306997029266$, $P=2.71$ and $F\approx0.5773330699702927$. The recorded verified $U=c=0.5773330699702928$ differs at the final bit.

- Root LP 1 gave 0.4790764218520756. Pairs 2/3, 4/5, 6/7 closed the right, left and right trial halves as Empty. The only live cell was `L0.0.1.0` on $[0.1443332674925732,0.2164999012388598]$ at $b=0.5268906315068820$.
- Calls 8 and 9 split the domain for testing at 0.1804165843657165. They returned 0.5269579311675191 and 0.5509165843657164 by 1.0436587 seconds. I obtain score 0.000318629634477, hence retention. At 1.0516294 S registered the weaker side as an unconditional floor. No child-target request followed.
- At 1.0519506 call 10 started the parent MIP on the original generation 6, with accepted own start. Journal event 52 showed global bound 0.5773330699702927 at 1.4373327. The native return receipt followed at 1.4385796, quality at 1.4444474 and the outer OPTIMAL return at 1.4455723. For endpoint reconstruction I used the qualified return. The other cells give c and the omitted tail gives at least c. The resulting complete lower floor is 0.5773330699702927.

On `III_006_UC-B20-B_S0_G1` the same true-G box survives. Its parent LP gave 0.5282007021557950. The two levels were 0.5305321927246678 and 0.5509165843657164, score 0.0120956847133. Publication occurred at 1.0911070 and the OPTIMAL outer return at 1.4643788 yielded 0.5773330699702925. I lifted the recorded fleet from I independently into d01, d02, d05, d06 and d08 for C, G1, Q1, J2, full filtered J2 and trim. These 30 models include positive lower endpoints, the actual cutoff and the nonzero return. Every serialized type, bound and all 177,485 rows passed. Maximum residual was $2.221\cdot10^{-16}$ or less.

### One real child and an independent decimal bound

Use [the I carrier](../../artifacts/I/manifest.json), run `I_005_UC-B20-B_S0_S`. Its request 8 selects `external/models/L0.0.1.0.0_epoch_0_generation_8.lp`, SHA256 `b6c08614071fd7835441c44a39d26bdf55acb2bafede3c852a77d05911818126`. The box is the left half at the same physical cutoff. The sibling is generation 9. In `journal/event_31` through `event_34` I found the paid request, native return, OPTIMAL quality and local bound. Event 34 has NEJ1 time 0.9394404, payload length 318 and SHA256 `9766089d6a4d1581cc42551b10701d601d5f236e195b80dab88fd6a0ebc09a05`. It is explicitly local because this trial is outside the frozen live cover. Its native log ends with the rounded objective `5.269579312e-01`. The sibling's local event is 38 at 1.0435501. Both outer returns and the later publication are needed for the retained parent.

The identical child bytes are d08_C in [II](../../artifacts/II/manifest.json), `II_002_UC-B20-B_LP` call 67. The matched [IIdual](../../artifacts/IIdual/manifest.json) run `IIdual_003_UC-B20-B_LP` call 17 supplies X and Pi with the same model hash in the query and matching fingerprint. I checked all 6,048 rows and 2,488 columns. For the printed decimal LP, take $\pi_i\ge0$ for ≥ rows, $\pi_i\le0$ for ≤ rows, and unrestricted equality prices. Project wrong signs to zero. With objective a, row matrix M and $r=a-M^\top\pi$, every feasible x has

\[
a^\top x\ \ge\ \pi^\top b+\sum_j\min(r_j l_j,r_j u_j).
\]

This follows from the signed constraints and independent interval bounds and requires no solver. I evaluated the right side with exact fractions of decimal tokens. Four prices needed projection on this child. The resulting lower certificate is approximately 0.5269579311675183. The printed X evaluates to 0.5269579311675191 with maximum residual $1.092\cdot10^{-14}$ or less.

| Family and scope | Production call | II call | IIdual call | Decimal lower bound, rounded | Production LP |
|---|---:|---:|---:|---:|---:|
| C parent d06 | 6 | 49 | 13 | 0.5268906315068818 | 0.5268906315068820 |
| C left d08 | 8 | 67 | 17 | 0.5269579311675183 | 0.5269579311675191 |
| C right d09 | 9 | 83 | 21 | 0.5509165843657166 | 0.5509165843657164 |
| G1 parent d06 | 6 | 50 | 14 | 0.5282007021557943 | 0.5282007021557950 |
| G1 left d08 | 8 | 69 | 19 | 0.5305321927246672 | 0.5305321927246678 |
| G1 right d09 | 9 | 84 | 22 | 0.5509165843657166 | 0.5509165843657164 |

The same check includes `III_007` Q1 and `III_008` J2. Over 12 models I projected 27 prices, found maximum X residual at most $2.302\cdot10^{-12}$ and maximum absolute difference between the X value and rational certificate below $9.79\cdot10^{-16}$. Some differences are slightly negative. X has small residuals and is not an exactly feasible rational upper certificate. The lower certificates apply to the decimal serialized relaxations. They corroborate these specific LP readings to scale and do not supply new production credit or a rational proof of the integer optimum.

### Multi-piece OPEN

For `IV_033_PB-C50-S_S0_A` the [input](../../../../reference/round122_paper_benchmark/PB-C50-S.txt) yielded $U=0.3723417754990474$ and $G\approx0.0501195841945186$. Two logical splits proved the upper halves Empty under the cutoff. Calls 6 and 7 raised the two remaining sides from $b=0.33371261877766056$ to 0.3411238085451108 and 0.3588278422929994. I obtain 0.080772524896, above the split threshold.

On the weakest left cell, A deferred NEXT. Calls 8 and 9 gave 0.3465383148279316 and 0.3537620149055077 by 184.2161683 seconds. Their score 0.050148979806 retained the parent. Its newly registered floor at 184.3215803 was still weaker than its rival. A reselected this same piece and requested NEXT at 184.3220179, target 0.3588278422929994. The incumbent G lay outside the left box, so no Start was submitted. The target was never reached. After 425 nodes the TIME_LIMIT return at 1794.0327373 supplied 0.3571006795866613.

| G interval | State | Unconditional contribution |
|---|---|---:|
| [0, 0.046542721937380925] | open | 0.3571006795866613 |
| [0.046542721937380925, 0.09308544387476185] | open | 0.3588278422929994 |
| [0.09308544387476185, 0.1861708877495237] | Empty at c | 0.3723417754990474 |
| [0.1861708877495237, 0.3723417754990474] | Empty at c | 0.3723417754990474 |
| Above c through 49/50 | $F\ge G$ | 0.3723417754990474 |

The minimum is 0.3571006795866613. The resulting signed gap 0.0152410959123861 is OPEN. Here the other live bound supplies the target. The complete floor is lower.

## Additional cases, findings and limits

The [new finite checks](fixtures.py) are independent of the producer's tests. I enumerated 625 feasible two-vehicle fleets with capacities 1 and 2 on four sites. Among them were 307 at zero handling cost, 348 at equality in a route horizon, 440 with nonzero return and 192 with a vehicle collecting more than capacity over time. All 2,500 G1 stars, 5,000 Q1 thresholds including q=1 and 7,500 vehicle-pair J2 rows held. Omitting R fails 859 stars. There were 134 triggered multi-unit drops, including 36 requiring more than one prior source, and 442 pair tests where excluding the receivers as possible suppliers would fail.

Additional checks cover zero S, an affine support and a straddling support with holes, the positive endpoint, empty roster, ordered quantity change, J2 overlap, a nonuniform star under spread, an epsilon-side gain, score tolerance, the 0.0224 retained example, a third competitor, a spent milestone, a changed cutoff, no progress and a qualifying synthetic return after 13 nodes. In-memory alterations of the real UC trace challenged receipt integrity, stale epochs, model and generation substitution, reuse of one call, a one-ULP cutoff difference and gap, inherited bounds, invalid or missing returns, premature publication and a locally rejected source with a recomputed receipt. All 16 altered copies failed the independent reader. These are tests of the review oracle. They do not inject faults into a running solver.

I also read the archived [controller tests](../../../../tests/round175_controller_tests.cpp), [schedule tests](../../../../tests/round175_schedule_tests.cpp) and recorded [I](../../I/fixtures.csv) and [IV](../../IV/fixtures.csv) fixture outcomes. These exercise the production predicates for ties, reentry, stale sources, an interrupted build, guard failure and synthetic deep crossing. I did not rerun compiled tests. No experiment exposed revoked proof sources or actual successful NEXT reentry. A proof of robust behavior under arbitrary process failure would require separate testing.

**Disposition.** The measured evidence supports the stated engineering-exact qualification with the numerical and exposure limits above. The native-quality and generic-field interpretation issues are explicitly documented in the final report and README. I found no measured decision or proof needing withdrawal or a new solve.

**Review accounting.** Started 2026-12-14 17:34:03 UTC. Completed 2026-12-14 18:05:10 UTC. Zero Optimize calls, zero builds and zero solver seconds. The independent replay used the tracked compressed carriers and local input files only.
