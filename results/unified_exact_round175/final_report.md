# Round175 · GI-TBC after a paid pair of trial relaxations

**Use the original S for the next paper method on this panel.** Keep the historical B label and existing executable defaults. The recommendation is for simpler proof accounting and fewer requested stops. There is no general speedup claim. On 18 development blocks and seven held-out comparisons S kept all ten B certificates, including all three exposed R132 X-20-S Seeds around 453–550 seconds. All ten proof-time differences were within scale. The paired verdicts against contemporary cold P survived in every block.

**Only one strategy went to confirmation.** C = S = F★, with every R175 switch off. On [the seven confirmation blocks](V/result.md) B and S each certified three, P one. Both controllers improved U and L over P on all four double-OPEN blocks. S improved both over B once, finishing level in the other three. The practical warning is **R171-X50-S-C Seed 2**. At 600 s S still had U=.737294, behind both B (.668447) and P (.728737). At 900 s S led on U but trailed on the available outer proof. Its final U=.622522 and L=.439965 beat both methods. The earlier development Seed 1 actually ended worse on U and gap. A user depending on intermediate performance faces a real risk.

**No extra component is ready to bundle.** The strongest static result is G1, with supported LP gains on 31/35 feasible scopes. It also repeatedly worsened U on one configuration. A single root was competitive in all nine comparisons. S proved a multi-piece bound under alternate schedules, but this never moved a running search to another piece. The tested epoch check saved work only on B's reentry. See the [paper text, 12-step procedure, method table and migration checklist](method_and_evidence.md) and [reproduction entry](README.md).

## 1. Decision design

The test is conditional on these exact data, builds and clocks. [Frozen design](research_design.md) → [controller choice](controller_decision.md) → [static decision](cut_decision.md) → [crossed result](IIIx/post.md) → [interval decision](interval_decision.md) → [candidate lock](candidate_lock.json) → [confirmation](V/result.md) → [sealed core](core_lock.json) → [exploratory protocol](extension_protocol.md). No component benefited from confirmation-guided reselection. The first four confirmation configurations were withheld this round. The last three use new Seeds. Two held-out roles share 17 and 15 station rows with UC and 16 with each other. [Exact overlaps](V/station_pairs.csv) rule out an interpretation as a fully unseen population.

| Arm | What it pays for and how it acts | Scope |
|---|---|---|
| B | Verified H, S2 pair-only VD-P, child target after strict retention | Prior paper controller |
| S | Same prefix, immediate qualified floor, prune and reselect | Recommended control and unique candidate |
| E | On one eligible piece mark the crossing and continue in the same call | 7 development controls |
| P / PS | Original compact, cold / own paid startup | 25 paired P and 3 PS controls |
| Static changes | S with G1, Q1, sparse J2, C.3 trim or G1 + Q1 | 49 runs including C |
| Root and scheduling | S2-root, matched flat check, NEXT suppression or deferral, recursion, repeated pursuit | 9 root pairs plus mechanism tests |
| Reuse | B with feasibility replay on a rebuilt epoch | 2 matched tests |

Every paired claim uses the same PE, DLL, input, operations, Seed, cap and prescribed settings. All production work, including feasible-route recovery, lift and Start checks, model building, LPs, MIPs and evidence qualification, ran in C++. One thread, affinity 4, automatic presolve, zero requested MIP gaps and a single clock with six seconds reserved. T is route time. The cap is process time. No solver answers, upper bounds or Starts moved between arms. Native observations, returned sources, outer floors and physical objectives have separate clocks. Only available proof enters a checkpoint. All reported deltas are candidate minus reference. For a double certificate we compare complete production times after checking the same optimum. The descriptive scale is max(2 s, 10% of reference proof time). For double OPEN we use max(10⁻⁶, .001 times the larger of |reference U| and 10⁻¹²). Lower U, higher L and smaller nonnegative absolute gap are desirable. A signed gap is still retained. OPEN never supplies a certificate time. No scale is a test of equivalence or a stopping criterion.

## 2. The original recipe

[All B/P](B-P.csv), [S/P](S-P.csv), [S/B](S-B.csv), [per-block migration](migration.csv) and [raw versus scaled directions](crosswalk/relative_to_P.csv) cover 25 blocks on 17 configurations. I alone uses 13 physical inputs and V seven. Within a stage there is one configuration per input. V repeats three inputs from I. Counts below are per matched block.

| Stratum | Blocks | B and S CERT | P CERT | S minus B double-OPEN U gain / loss | L gain / loss | Gap gain / loss | Double-OPEN denominator |
|---|---:|---:|---:|---:|---:|---:|---:|
| I, all | 18 | 7 | 3 | 1 / 2 | 3 / 0 | 3 / 1 | 11 |
| I, exposed | 12 | 5 | 1 | 1 / 2 | 3 / 0 | 3 / 1 | 7 |
| V, all | 7 | 3 | 1 | 1 / 0 | 1 / 0 | 1 / 0 | 4 |
| V, exposed | 6 | 3 | 1 | 1 / 0 | 1 / 0 | 1 / 0 | 3 |

All unlisted directions are within scale. In I, each of B and S gained four certificates over P, two faster proof times and one close proof time. In V the corresponding counts are two, one and zero. X-15-B on both Seeds has an independently verified zero optimum. Its Seed 1 P time 1.706 s was slightly below B 1.874 and S 1.877 s. The matched S time was numerically longer than B and still beat P on X-15-B Seed 0, X-20-S Seed 1 and R163-B20-B. There was no lost B certificate, no lost B-over-P certificate advantage and no reversal of a scaled classification. The [alias table](crosswalk/candidate_references.csv) makes the two identity comparisons in V explicit without extra observations.

In I's 11 double OPENs, S and B each improved U on nine, L on 11 and absolute gap on ten versus P. In the seven exposed double OPENs this is 6/7, 7/7 and 7/7. On C50-S-C the exposed S finished at U=.536923 versus P=.523712 while L=.357234 exceeded .291957. On R163-C35-U P had U=.093319 versus .129566 and a smaller gap, with weaker proof (.008302 versus .019838). The latter did not expose the controller change. A strong P primal remains a concern. The earlier N-C20-U, R-B20-S-T1 and R-X20-S-T2 cases did not have a corresponding historical target. We draw no new exposure claim from them.

### An actual single-piece history

On [K, Seed 0](I/tables/native_calls.csv), U=.662361. B received parent .16713688 and child objectives .16771838 and .46742171 by .463693 s. At .463816 s the parent was retained. B requested the target at .463974 s. The crossing at .669088 s, Work .461916 and zero processed nodes triggered termination. The qualified return at .675955 s raised L to .16811704. B requested the same model at .676566 s. The terminal return came at 111.191872 s and the process certified at 111.497 s. S paid for its own pair, registered .16771838 at .462716 s, stayed on the parent and asked for the terminal MIP at .463334 s. It certified at 109.931 s. Both reached F=.5922648823. E observed .16811704 at .663555 s without termination and its actual return came at 110.450 s. The common prefix and marker are observable. Restoration of the entire native search tree is unproved.

Across I and V, 18/25 B blocks emitted child targets. All 18 crossed at zero processed nodes, with a qualified return and a subsequent real MIP. Zero missed targets and zero unreturned terminations. All 18 paid pairs could raise the contemporaneous outer floor. None could prune or reorder a live competitor. S actually registered 18 times and stayed on that leaf 18 times. The seven unexposed comparisons include two stock-zero blocks, R163-C35-U, B50-S-C, both PB Seeds and B50-S-R. A failed NEXT pursuit differs from a child target. Every one of the seven E shadow crossings continued. E versus B gave three close CERT times and the same scaled directions as S on their four OPEN cases. The [event join](crosswalk/actions.csv) lists raw source times, Model and Start hashes, active pieces, return U and the next selected cutoff. Four changes of cutoff required three LPs apiece and 21.135, 25.935, 22.752 and 24.466 seconds until the terminal request. The other 14 same-model requests followed in .55–1.77 ms. Counting the entire first MIP as lost time would ignore the floors and incumbent it returned. Deep-tree crossings are only covered by fixtures.

PS paid for and submitted its own accepted H Start in each of three blocks, all double OPEN against P. In X-20-S, XC and C50-S-C order the [PS minus P](I/tables/pairs.csv) differences in U/L were +.000411/+.004764, −.052973/+.000989 and +.033629/+.001400. Startup alone can change the path in either direction. The compact and GI comparisons also differ in domain and representation.

### The adverse trajectories

Each cell is B / S for U, rounded. The outer L column gives B / S throughout the three intermediate snapshots and separately at the end. XC means R171-X50-S-C, CR means R171-C50-S-R.

| Role and Seed | 300 s | 600 s | 900 s | Final U | Intermediate L | Final L |
|---|---|---|---|---|---|---|
| XC 0 | .728689 / .737294 | .680710 / .701357 | .662620 / .684641 | .660495 / .645925 | .274699 / .163892 | .436240 / .439764 |
| XC 1 | .685132 / .696068 | .671086 / .670279 | .648549 / .662554 | .648549 / .662364 | .276159 / .163892 | .436811 / .436395 |
| XC 2 | .698446 / .737294 | .668447 / .737294 | .668447 / .622522 | .631459 / .622522 | .273421 / .163892 | .436139 / .439965 |
| CR 0 | .549340 / .549451 | .541212 / .545272 | .541212 / .545270 | .541165 / .542272 | .324795 / .188440 | .355390 / .368096 |
| CR 1 | .538785 / .538785 | .533760 / .533760 | .533760 / .533760 | .533741 / .533741 | .322135 / .188440 | .356890 / .356890 |
| CR 2 | .550709 / .550709 | .535267 / .535267 | .534933 / .534913 | .534413 / .534413 | .322268 / .188440 | .354792 / .354792 |

[Paired snapshots](paired_checkpoints.csv) also show the pending Native journal and gaps. On XC 0 S improved three times in the last observed burst at 1,171.077–1,171.700 s, after B's final improvement at 1,145.335 s. On XC 1 S lost .013815 U and .014230 absolute gap. On CR 0 S's final improvement at 1,178.772 s still left a .001107 U loss against a .012706 L gain. XC 2 first crossed B's incumbent at 785.665 s and reached .622522 at 851.763 s. The [I witnesses](I/tables/witnesses.csv) and [V witnesses](V/tables/witnesses.csv) preserve every event. All three 300 s XC U results are unfavorable to S. Early termination and a fresh short-cap launch answer different questions. At full cap the XC sign reverses over Seeds, CR gives a tradeoff followed by two ties, and K-20-S gains .000997 L at equal U. The material endpoint losses lack a replicated uncompensated direction. This is why the finite-panel recommendation survives under H3.

## 3. Which static rows matter?

[All 40 scopes](II/tables/queries.csv) reproduce the original models and status. Five installed children were confirmed infeasible. The other 35 supply 35 original points and 35 same-domain cold reoptimizations per family. The table counts generated rows **across scopes** and fixed single-factor comparisons **across blocks**. It keeps violations, diagnostic bound increases and measured outcomes distinct.

| Family | Raw → timed rows | Timed violations, rows / points | Supported LP gains out of 35, roots out of 8 | Complete single-factor contrasts versus C | Added to V |
|---|---:|---:|---:|---|---:|
| G1 | 1,465 → 1,384 | 1,198 / 35 | 31, 8 | 8 pairs. K −11.754 s, X20 −136.216 s. L improved on 5/5 OPEN, U worse on 4/5. | 0 |
| Q1 | 13,277 → 2,124 | 32 / 15 | 6, 2 | 8 pairs. K +53.524 s. Two large U gains, one with a worse L. | 0 |
| J2 | 104,585 → 4,086 | 4 / 2 | 0, 0 | 8 pairs. K −13.850 s, B50-S-C ΔL +.001816. Both X50 blocks lost U and L. | 0 |

The [census](II/tables/static_rows.csv), [numerical adjudication](lp_diagnostics.csv), [activity decompositions](II/point_details.json) and [costs](lp_report.md) include every negative or empty case. The full filtered J2 family left 19,251 rows and seven violations at three points but no supported LP increase. Its sparse version misses the strongest pair. The full two-station lift tests the strict G1 example in a serialized model. With all other columns fixed, H-only repair succeeded on two XC snapshots. Both apparent increases of order 10⁻⁶ were rejected. At two UC snapshots another same-value optimum was available to scale. Price residuals also left four small Q1 increases on XC unresolved. The extra 162 LP calls verify numerical comparisons. They do not provide a production certificate. Four combination vectors with up to 7.50×10⁻⁷ absolute residual were excluded from the stricter witness set.

G1 actually changed PB's .080773 split into .043049 retention. A higher mother bound changes both the numerator and denominator of the score. Q1's stronger supply logic sometimes changes search with almost no root-bound shift. The [four crossed blocks](IIIx/post.md) show why these were kept for testing and then dropped. On X50-S-R G1 raised U by .020963 on each Seed. X-20-S Seed 1 cost +331.284 s with Q1, despite less than .04 s extra LP time. XC's Q1 U gain reversed under Seed 1. G1 + Q1 did not protect the adverse X50-S-R U and lost the favorable XC Seed 0 effect. The isolated [C.3 deletion](cut_decision.md) removed 65,675 rows over four arms. The projection survived on all 35 LP vectors within the numerical check. One XC improvement, two close proof times and one close PB endpoint do not establish a repeatable gain. The proof does not transfer to G1's nonuniform use of H. All V zeros mean absent from the locked candidate.

## 4. What can be attributed to intervals?

All nine [matched root comparisons](IV/tables/cumulative/roots.csv) agree on H, full root domain and model bytes, LP fingerprint and effective settings. The root pays an extra 2.00–22.23 ms validation. On K the ordinary-Start flat variant, historical root and C took 108.426, 108.294 and 109.107 s. Across nine C runs seven registered a strict retained gain, one probed without a gain, and PB exposed competition. UC had three logical splits before retention. All three proof-time differences were close. Among six OPEN pairs only PB changed beyond scale. Single root minus C gave ΔU −.001103 and ΔL +.001032. It entered MIP at 15.930 s, with improvements at 141.762 and 172.801 s. The interval method offers a valid mechanism but little evidence of net improvement over this strengthened single root.

**Actual competing pieces.** On PB-C50-S Seed 0, cap 600, two logical exclusions preceded the decision with b=.333713, U=.372342, left .341124, right .358828. C split, then at 119.358 s launched NEXT from the lower piece toward the other. After 20 nodes and 1,270.429 MIP Work its qualified return only reached .355874. A probed before pursuit. The resulting .050149 score retained the piece. At 184.125 s it registered .346538 and reselected the same piece below .358828, then launched the deferred NEXT. N registered as well and ran a terminal MIP. The measured 300 s outer levels favored early credit. C, N, A and R all ended level. The [full trace](IV/fixed_results.md) distinguishes the pre-terminal live solver samples.

D exhausted both 600 s PB deadlines during the LP-only phase. In the separate 1,800 s block its construction ended at 827.200 s with seven empty and three live pieces. It launched at 827.201 s from .346538 toward .365307, with another piece at .370014. Its 2,758.170 MIP Work yielded L=.356525 versus C's 4,916.796 and .357101. No scheduled PB arm improved U. Earlier incumbent discovery did not change later pruning in these cases. D was close on the three single-live-piece checks. Among 15 multi-piece registrations, six N/A decisions retained the same piece and nine D credits were made in fixed construction order. All ten actual NEXT calls failed to requeue successfully. There was no second R pursuit or observed MIP-to-MIP switch.

There were no eligible ties on the specified platforms. The [completed fixed decisions](IV/tables/cumulative/trial_pairs.csv) included 42 logical and 50 finite probes. Under a .16 sensitivity check 24 finite splits would retain. At .04, 12 credits would split. These 36 changes were on PB, with one extra .04 change on D13 in the screen. This prefix exercise cannot predict the descendant path. Repeated pursuit, alternative cut points, enlarged tie platforms and Work or incumbent interruption lack the requisite evidence. [Earlier dynamic separation, support and startup findings](historical_review.md) were reviewed without opening a new tuning panel.

**Engineering.** The fresh-row guard established feasibility of six transferred trial vectors to residual ≤3.64×10⁻¹¹ on XC and CR. It removed three LP calls on each B reentry. Terminal MIP started 18.017 and 19.199 s earlier. Neither final U nor L changed. A feasible old vector limits an LP optimum from above. It can help disprove a strict-gain opportunity when combined with a retained unconditional floor and verified nonempty children. It cannot certify the new optimum. The [test and limits](interval_decision.md) apply to B. S avoids the triggering stop altogether.

## 5. Exploratory follow-up

After [freezing I–V](core_lock.json) we asked whether a larger immediate credit protects S's lead during the remaining single-piece search. B can overshoot its target at its first qualified return. The integral of the two measured outer floors, aligned on their paid retain decisions, reversed in all 18 exposed core cases. Even in the new D13 pair an immediate 24.718% closure of the original gap was offset after 11.977 s. D14 took .751 s. The area calculation includes no live samples. Neither fresh matched pair changed an endpoint beyond scale. These were two B-screened archive cases, with new runs on both methods, outside the confirmation panel. [Protocol and derivation](extension_protocol.md) · [Results and counterexamples](VI/result.md) · [Every window](VI/outer_windows.csv).

## 6. Costs, evidence and exceptions

| Stage | Paid positions | LP / MIP calls | CERT / OPEN | Committed / ceiling, s | Process seconds |
|---|---:|---:|---:|---:|---:|
| I | 64 | 166 / 76 | 20 / 44 | 64,320 / 64,800 | 54,847.369 |
| II | 16 batches | 791 / 0 | diagnostic only | 19,440 / 21,600 | 4,690.064 |
| III | 49 | 191 / 49 | 18 / 31 | 50,400 / 50,400 | 39,043.787 |
| IV | 42 | 246 / 46 | 9 / 33 | 41,400 / 43,200 | 36,002.794 |
| V | 21 | 53 / 27 | 7 / 14 | 27,000 / 36,000 | 21,887.638 |
| VI | 4 | 12 / 6 | 0 / 4 | 2,400 / 28,800 | 2,376.288 |
| Qualification or failures | 0 | 0 / 0 | — | 0 / 7,200 | 0 |
| Total | 196 | 1,459 / 204 | 54 / 126 | 204,960 / 252,000 | 158,847.940 |

[All charges](all_costs.json) count advance caps even on early proof. The 16 diagnostic batches comprise 629 and 162 calls. The 180 full solves include 155 independent H runs, 25 cold P runs without H, and 158 submitted Starts with 158 Native acceptances across all calls. Some restricted calls have no in-scope Start. Every position returned zero with the supervised mask and matching producer and loaded DLL hashes. The sum of recorded per-arm offline readback times is 1,054.507 s. This excludes other analysis. It is not added to production time. Nested model and solver clocks likewise stay separate. The [initial fixture error](I/fixture_issue.csv) involved zero Optimize calls. No paid crash or retry occurred. The two interrupted D partitions remain OPEN. [Numerical exceptions](lp_report.md) and [negative or unexposed findings](counterexamples.md) are retained. Preregistered conditional IV offers were not earned on the two B-only screens. V reused the exact S vector once per block. No unspent reserve was transferred.

The science clock runs from 2026-12-12 20:18 UTC. The first paid process started at 20:29:51 UTC. The last ended 2026-12-14 17:30:32 UTC. The separate closeout receipt records the science cutoff, measured transfers, recovery and final PR identity. All work through analysis and reviews is charged conservatively by elapsed time, including overlapped Git operations once only. The [frozen core](costs.json) has 192 positions, 159 paired contrasts and 704 checkpoints. VI adds four positions, two contrasts and 16 checkpoints in its own directory. The eleven [carrier manifests](artifacts/) cover 1,010,268 members and 10,329,405,406 original file bytes with independent member hashes.

**Limits of the native quality record.** In the full solves 581 LPs were optimal, 85 infeasible and two reached the time limit during D construction. The [inherited native path](../../src/GurobiBaseline.cpp#L4533) restores integrality before reading the [optional solution attributes](../../src/GurobiBaseline.cpp#L4611). Those later residual fields are null for all 668 production LP calls. Null means unavailable. Each optimal LP still has a successful status and count read, its preserved objective, a matching paid journal entry and the native log objective within 10⁻⁸ as [checked here](../../scripts/round175_read.py#L117). Neither incomplete D trial earned a new credit. The separate II continuous models supply the detailed LP residual and repair measurements. All 183 MIP calls with a solution had constraint, bound and integrality residuals. The other 21 timed out without a native solution. These observations delimit the numerical evidence under the inherited qualification contract.

**Benchmark.** The [master](../benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv) preserves the entire 84,038-byte R174 prefix. Of 31 original B positions, 18 repeat a key and 13 add rows, giving 148 records in 28 columns. One input and one configuration are newly represented. Twelve new rows have contemporary P. The thirteenth, moderate_seed3301, is N/A-P. The physically identical historical D13 was matched despite the filename. The new R163-C35-U Seed 0, PB Seed 0 and R163-X20-S Seed 0 P runs with earlier missing P stay in [the independent same-round table](B-P.csv). See [all decisions](benchmark_reconciliation.json). S, PS, static changes and schedules are absent from the historical B/P table.

## 7. Next research priority

The main unresolved question is whether a paid floor ever causes a productive transfer of search between **genuinely competing** pieces. Seek a predeclared panel with successful competitive returns, then test the allocation at matched caps against the same full root. Next, investigate why G1's lower bound gains coincide with missed feasible improvements and whether they survive more independent inputs. Any paper migration requires the [specified historical reruns](method_and_evidence.md#evidence-boundary-and-migration). These are future questions. The present panel and candidate are closed.
