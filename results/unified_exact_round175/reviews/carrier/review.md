# Independent review 2 of Round175

**Disposition.** I found no unresolved discrepancy that changes eligibility, a benchmark entry, a directional verdict or the recommendation. The measured panel supports S as a simpler choice. It provides little evidence of faster proof or improved allocation of MIP effort across competing pieces. Late incumbent changes matter.

## Scope and independence

I started at 2026-12-14 17:34:50 UTC and made **zero solver calls**. I first used the 11 compressed carrier collections and their indexes, physical input files, frozen matrices, build identities, protocols and C++ contracts. I saved my derived records before opening the result tables and final report. My scripts use the Python standard library and local read-only Git object access. I did not import the experiment's readback code, build a binary, alter Git state or contact a remote. I checked the final benchmark at a5e18007f and the report through 62d9127f6.

[Compact counts](verified.json) and [all 21 V contrasts](confirmation.csv) accompany the code. With Python 3.11 or newer and local commit history, run from checkout root with a fresh scratch path.

```powershell
python -B results/unified_exact_round175/reviews/carrier/verify.py E:\codes\ExactEBRP-work\temp\round175\new-carrier-check
```

[Carrier reader](read_carrier.py) streams and hashes all members and keeps a compressed subset in scratch. [Derivation](derive.py) and [static analysis](snapshots.py) create the detailed tables. [Comparison](compare.py) then joins them to the publication and [benchmark check](benchmark_check.py) follows historical source links. Leave Python assertions enabled. This is a consistency and independent numerical review of the archived evidence. It cannot recover unrecorded processes, reconstruct Native's internal tree, or establish an exact rational proof for the production LPs.

## Accounting and eligibility

The 81 archives contained 951,017 stored payloads for 1,010,268 members, 10,329,405,406 original bytes and 498,491 journal events. I found no unmatched payload, index entry, journal call, return or paid position. Outer times below include shutdown. I kept the C++ exit timestamp separate and used process completion for official proof time.

| Stage | Paid positions | Cap sum / ceiling in seconds | Outer seconds | LP / MIP calls | CERT / OPEN |
|---|---:|---:|---:|---:|---:|
| I | 64 | 64,320 / 64,800 | 54,847.369 | 166 / 76 | 20 / 44 |
| II | 16 | 19,440 / 21,600 | 4,690.064 | 791 / 0 | diagnostic |
| III | 49 | 50,400 / 50,400 | 39,043.787 | 191 / 49 | 18 / 31 |
| IV | 42 | 41,400 / 43,200 | 36,002.794 | 246 / 46 | 9 / 33 |
| V | 21 | 27,000 / 36,000 | 21,887.638 | 53 / 27 | 7 / 14 |
| VI | 4 | 2,400 / 28,800 | 2,376.288 | 12 / 6 | 0 / 4 |
| Total including unused 7,200 s fault pool | 196 | 204,960 / 252,000 | 158,847.940 | 1,459 / 204 | 54 / 126 |

The frozen sequences ran serially with specified caps, six-second reserve, mask 4 and successful exits. I checked invocation, result, source, PE and loaded DLL identities, model hashes, one-thread and zero-gap settings and the source, status and return of calls. The 52 compact references and nine export receipts consumed zero Optimize calls. A [fixture rejection](../../I/fixture_issue.csv) preceded paid work. I see no paid failure or retry. The separate recorded verification times sum to 1,054.507 s.

I recomputed final routes and 4,213 journal witnesses from vehicle operations, node coordinates, speed 1.5, 60-second pickup and drop times, inventory and load constraints, including residual unloading at the depot. I used a sorted-ratio Gini identity and weighted absolute relative deviations. All six zero objectives had exact target inventory. For GI I reconstructed installed floors from LP evidence, qualified MIP returns and registered two-child covers, including Empty sources and final cover continuity. For compact runs I matched the original model and return. All 180 classifications agreed. The largest endpoint difference was 8.89 × 10⁻¹⁶ or less. Four signed gaps of −1.11 × 10⁻¹⁶ on X-20-S Seed 1 reflect evaluation roundoff. Producer U and L agree there and the displayed gap is zero.

The 155 paid H and 25 cold P runs yielded 155 submitted GI Starts, 21 interval-ineligible requests and three submitted PS Starts. All 158 submissions had acceptance evidence. Of 668 production LPs, 581 were optimal, 85 infeasible and two timed out. Optimal objectives matched local journals and Native logs within 10⁻⁸. Detailed Native LP solution quality was unavailable. Both timed-out D probes left partitioning incomplete and the result OPEN. MIP solution residuals covered 183 calls. The other 21 timed out without a Native solution.

### PS fingerprints

Each PS original LP was byte-identical to its zero-Optimize reference and its **pre-submission** fingerprint matched. C++ [reads the fingerprint](../../../../src/GurobiBaseline.cpp#L5325) before [submitting the paid Start](../../../../src/GurobiBaseline.cpp#L5471). The later Optimize log differs on all three. Matrix snapshots taken before and after submission match byte for byte within each run. Each Start had a single submission, zero maximum row violation on readback and an exact vector match in MIPSOL. The fingerprint observations occur at distinct stages. This difference supplies no reason to disqualify PS.

| Run | Original LP SHA256 prefix | Matched pre-Start | Optimize log | Equal before/after matrix SHA256 prefix |
|---|---|---|---|---|
| I_010 X-20-S | 46c4e31939afe1 | 405f925b | ccc6d79c | ef993535683cb2 |
| I_028 R171-X50-S-C | cf82acede35924 | 1031998e | 7958d7fa | 245b60b9718505 |
| I_043 R171-C50-S-C | ae4cab81860fcc | c61c4b60 | 08fbd14f | 48eb7241dc2e32 |

## Static inequalities

I traced 40 source LPs by model, interval, epoch and call, including five repeated infeasible mothers. The other 35 domains yielded 350 interventions. With 239 primary repeats this gives 629 calls across eight initial batches. Eight supplemental batches add 162. I enumerated stock supports, positive eligible pickup columns, travel and capacity tests, shared supply unions and sparse ordering. I checked added rows against these families, unchanged original rows, objective and domains across the four single-family tests per feasible mother, and evaluated rows on the vectors. Raw counts below refer to the candidate sets in this reconstruction.

| Family | Raw candidates | Emitted | Hits / points | Nominal gain above 10⁻⁶ | Supported |
|---|---:|---:|---:|---:|---:|
| G1 | 1,465 | 1,384 | 1,198 / 35 | 33 | 31 |
| Q1 | 13,277 | 2,124 | 32 / 15 | 10 | 6 |
| J2 sparse | 104,585 | 4,086 | 4 / 2 | 0 | 0 |
| J2 filtered full | same pairs | 19,251 | 7 / 3 | 0 | 0 |

* **G1** reached excess 628.912948 at R171-C50-S-C d03 c47840 station 29. States 0 and 19 contributed 867.947368 against weighted H 239.034421 with R zero. No feasible point had zero hits. UC-B20-B d05 and d09 had nine hits each without material lift. On R171-X50-S-C (XC) d03 and d06, apparent gains of 3.392 × 10⁻⁶ and 4.164 × 10⁻⁶ conflicted with repairs at the original objective. Non-H entries stayed fixed. With integer-scaled rows and boxes the maximum violations were 6.19 × 10⁻¹³ and 1.68 × 10⁻¹². I agree with both exclusions.
* **Q1** at XC d03 c46259 station 46 required 15 against 7.420579 from stations 8, 20 and 37 and vehicles 1 and 2. This gave the largest excess, 7.579421. Four small increases at XC d02, d03, d05 and d06 remained unresolved after dual correction. The largest supported gain was .001727058 on R171-X50-S-R d03. K-15-S d01 had 53 rows without a hit. All five feasible PB points had zero rows.
* **J2** was strongest on R171-X50-S-R d03 c45864, vehicle 0 and stations 9 and 18, with demand 5.614687 against 3.621988. Sparse selection instead peaked at c45667, stations 9 and 48, excess .608741. Neither raised the reoptimized bound. K-15-S d01 had 22 rows without a hit. Fourteen points had empty families.

I recomputed 133 mother and single-family corrected dual floors and checked all 162 supplemental call records. I did not independently recompute combination and trim floors. The four combination residuals reaching 7.50 × 10⁻⁷ remain outside the stricter witness set. In III's eight fixed blocks G1 improved L on five OPEN outcomes and worsened U on four. The X50-S-R U loss repeated on Seed 1. Q1 slowed proofs on K and X-20-S Seed 1. J2 lost on both U and L on the two X50 roles. Four trim arms removed 65,675 rows. The data do not justify carrying a static component forward.

## Controller, counterexamples and scheduling

Of 204 MIP calls, **51 carried targets**. The 33 child calls comprise 26 actual terminations with qualified returns and reentry, and seven E shadows. All crossed at zero processed nodes. The 18 NEXT calls (four I, four III, ten IV) all hit time limits without successful requeue. In I the seven E calls matched B's target, U, Work and nodes at the marker, then continued. In I and V together, B had child exposure on 18/25 blocks (12/18 and 6/7). S registered 18 times and retained the same leaf each time. Fourteen B reentries requested the same model .55–1.77 ms after return. Four tightened the cutoff, requiring three LPs each and 21.135, 25.935, 22.752 and 24.466 s until the next MIP request.

On K-15-S I_001 the target .16771838 triggered a stop at .669088 s. The .675955 s qualified return gave .16811704. B requested reentry at .676566 s. E I_004 marked .663555 s and returned at 110.449806 s on the same call. S I_002 registered .16771838 at .462716 s. Nothing here establishes Native tree restoration.

In I both B and S certified 7/18, P 3/18. All seven B/S times were close. Against P, B and S each added four certificates, beat two proof times and stayed close on one. Over 11 double OPENs each improved U nine times, L eleven and gap ten. On C50-S-C S had U .536923 against P .523712 despite stronger L .357234 against .291957. Without exposure on R163-C35-U, S had U .129566 against .093319, a worse gap and a stronger L. PS changed U in both directions across its three double OPEN comparisons to P.

On XC Seed 0 S beat B's final .660495 only at 1,171.061 s with .654508. Further improvements at 1,171.077, 1,171.197 and 1,171.700 s reached .645925. On Seed 1 S lost .013815 U and .014230 gap. On R171-C50-S-R Seed 0 S lost .001107 U and gained .012706 L. These late effects limit claims for shorter budgets.

All nine root matches shared H and the initial LP model and fingerprint. The single root paid 2.00–22.23 ms extra validation. Request 2 first diverged, with C trying a child LP and root entering MIP. Only PB moved materially (root minus C, U −.001103 and L +.001032). Its three improvements occurred at 141.762, 172.659 and 172.801 s. On K, flat minus C and flat minus root proof times were −.681 and +.132 s, both close.

Across three PB schedule blocks the first seven LP requests agreed. At request 8 C and R pursued .358828 from .341124 on short Seed 0. R never retried. N, A and D probed the left piece. At request 10 N ran terminal MIP and A deferred NEXT until after the credit to .346538. A registered at 184.1245075 s and requested at 184.1252965 s. D remained in LP construction through the short deadlines (22 and 24 requests). At the long cap D froze at 827.2001194 s and made request 26 at 827.200556 s toward .365307. Its final L .356525 trailed C .357101. All three D results on PB lost L beyond scale.

Of 15 competing registrations, six under N/A kept the same piece and nine under D occurred during construction. I saw no MIP-to-MIP switch. Among completed fixed probes I found 42 logical and 50 finite decisions. Thresholds .04 and .16 change 12 and 24 observed decisions respectively. Each of the two reentry guards saved three LPs without a final endpoint change. On all 20 exposed B/S common windows, including two exploratory VI pairs, B's subsequent overshoot outweighed S's early outer credit on the integrated measure. Neither VI pair changed materially at the endpoint.

## Pair reconciliation and confirmation

My first enumeration gave 160 pairs. It included flat/C and omitted the second flat/root comparison. Adding that control and rerunning from the carrier recovered the four extended IV comparisons (two flat, two reuse), **159 core plus two VI pairs**, 720 individual checkpoints and 644 paired checkpoints. I kept live samples separate from available outer L. I also flagged timestamp ambiguity in the initial narrative. I checked the revised XC and PB improvement times, separate A credit and request, full target denominator and solution-quality caveats against the carrier. No verdict changed.

I matched the seven locked V argument vectors to actual launches. The 21 positions give seven S/B, seven B/P and seven S/P contrasts. C = S = F★ accounts for 14 identity rows among 28 reference rows and consumes no extra positions. In [the full contrasts](confirmation.csv), deltas are candidate minus reference, `douter` is the official proof-time delta and `dprod` uses the internal clock. OPEN signs in U, L and gap order denote favorable (+), adverse (−) or within scale (=).

B and S each certified three, P one. Against P both added two certificates, beat one proof time and improved all three endpoints in the four double OPEN blocks. S/B yielded three close proof times, three OPEN ties and one gain on XC Seed 2 (U −.008938 and L +.003825). At 600 s S .737294 trailed B .668447 and P .728737. S crossed B at 785.665 s and reached .622522 at 851.763 s. At 900 s available L was .163892 for S against .273421 for B despite stronger provisional S credit. All three XC Seeds favored B on U at 300 s. Two V roles overlap UC on 17 and 15 source stations and one another on 16. They do not give independent station populations.

## Master CSV and source links

I verified all 84,038 prefix bytes inherited from c8461e466, SHA256 `84b20fb687e30c4658ac9449ef84feae39990d4e341eb64f85e188e3b35c6b2d`. For the 135 historical records I followed metadata back to physical data, anchoring six old branch links to the inherited revision. Identity uses ordered payloads including coordinates, stock, targets, capacities and weights, handling times, speed, T, lambda, Seed, cap and repeat. Two hard_stress inputs require CRLF restoration from LF Git blobs to match the measured hashes.

Of 31 eligible B runs, 18 repeated an identity including one within this round. Thirteen entered, 12 with contemporary P. Only one physical input and configuration was new. D13 high_imbalance_seed3201 matches line 49. The moderate_seed3301 case entered without P. Newly observed P counterparts for earlier unpaired records remain separate. I verified all 19 role mappings at 26df770df and linked results at a97d4c962, including status, clock or gap, U and L for the appended records. The final 148 data rows preserve the 28-column schema. This verifies local source resolution. The round's public recovery check is separate.

Review completed at 2026-12-14 18:06:34 UTC with zero solver calls.
