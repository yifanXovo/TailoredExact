# E3 decision before the first extra solve

The fixed core at 6de378bce is closed. Keep G1 and Q1 **for one crossed experiment**. Neither is a recommendation. Keep the S control, with no change to V. Use the existing finite-panel scales in [the design](research_design.md). The first E3 route is not used for promotion because of repeated adverse changes. The second route permits tests even when favorable endpoints coexist with a material tradeoff. We disclose those tradeoffs below. Every certificate held. The qualifications, controller and PE remain fixed.

## Denominators and results

All 36 endpoints passed. There were 14 CERT and 22 OPEN, 152 LP and 36 MIP calls in 26,144.894 s of producer time against 34,800 s reserved. All 118 changed models were checked against matching base rows and domains. Every arm generated its own H. All 32 submitted Starts were accepted. Four PB child MIPs correctly omitted an out-of-scope Start. PB with G1 kept the parent and used the in-scope Start. An AM log entry labelled native-target is the legacy finite retain branch before S handles credit. Consult [actual calls](III/tables/native_calls.csv) and [decisions](III/tables/decisions.csv) for actual targets and returns.

| Change | Positions | Added rows / nonzeros over all builds | Triple of double-CERT time changes, K / UC / X20 in s | Double OPEN | Decision |
|---|---:|---:|---|---:|---|
| G1 | 8 | 1,121 / 120,980 | −11.754 / +.053 / −136.216 | 5 | 保留试验 |
| Q1 | 8 | 1,572 / 114,138 | +53.524 / −.016 / −4.949 | 5 | 保留试验 |
| J2 | 8 | 3,396 / 89,937 | −13.850 / −.017 / −2.152 | 5 | 有效但不采用 |
| trim | 4 | 65,675 deleted rows | −.313 / outside panel / +20.546 | 2 | 证据不足 |

The [28 contrasts](III/tables/factors.csv) give the actual raw and scaled changes, including the 17 double OPEN comparisons. Here each OPEN entry is ΔU / ΔL / Δabsolute gap, candidate minus C, rounded. A positive ΔU is adverse even if absolute gap decreases.

| Role | G1 | Q1 | J2 | trim |
|---|---|---|---|---|
| B50-S-C | +.000732 / +.006415 / −.005683 | −.021215 / −.022051 / +.000836 | 0 / +.001816 / −.001816 | outside |
| X50-S-C | +.007153 / +.004738 / +.002415 | −.025264 / +.005400 / −.030664 | +.016377 / −.001113 / +.017489 | −.008340 / +.004288 / −.012628 |
| X50-S-R | +.020963 / +.038891 / −.017928 | +.025376 / +.006127 / +.019249 | +.019541 / −.001396 / +.020937 | outside |
| C50-S-C | +.014080 / +.004668 / +.009412 | +.014610 / −.011753 / +.026363 | 0 / 0 / 0 | outside |
| PB-C50-S | −.000353 / +.007124 / −.007477 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / +.000288 / −.000288 |

**G1** leads on independent support and net effects. The [LP evidence](lp_report.md) supports 31/35 increases in eight configurations. K and X20 both save more than the time scale. Nodes fall by 11,029 and 36,739 and Work by 10.873 and 267.569. BC gained a registration, and PB actually changed from three splits and NEXT to two splits and registration at .362998, with a new incumbent at 480.7 s. All five OPEN proof floors improve materially. Four U losses exceed scale. XR makes just one post-H improvement by 169.1 s to .86466 while C continues to .84369. On CC and XC even the absolute gaps deteriorate. These repeated results preclude default adoption on the strength of the timing wins.

**Q1** qualifies on endpoint evidence for a complementary test. BC and XC both improve U well beyond scale. In BC, 199 extra root rows change the first presolved MIP from 472,136 nonzeros to 492,358. With almost no change to the continuous root optimum, Q1 explores 929 nodes against 528 and reaches .63212 by 475.1 s. Its proof floor is substantially worse. In XC, 134 added rows yield a modest +.0000587 LP shift. Despite 329 fewer nodes, a verified .62066 at 969.0 s beats C even after C's late improvement at 1,174.6 s. XR gains L but loses U. CC loses both. K incurs 25,531 extra nodes and 84.475 more Work. PB emits zero rows. Only XC is a clear joint net gain. The economic question is whether the threshold supply restriction can mitigate G1's repeated incumbent losses. The [conditional margins](lp_margins.csv) independently support further tightening over G1 in two configurations, XC d02/d05 and XR d01. This provides a distinct interaction to test.

**J2** has valid rows, no supported bound increase and no consistent same-domain marginal gain over G1. K saves 10,461 nodes and 16.925 Work. In BC presolve retains 300 extra rows and raises root processing from 7.77 to 12.21 s, with 89 more nodes overall and a better L at equal U. These two favorable outcomes meet the performance count. The simultaneous U and L losses on XC and XR and lack of complementary evidence block a second-factor slot. X20, CC and PB emit zero rows. Even where the full filtered census excludes a point there can be another equal-value optimum. Sparse zero hits and a failure to move a bound are separate findings.

**Trim** yields a real cost reduction at the same theoretical projection. XC build time falls from 2.424 to 1.352 s and presolved first MIP nonzeros from 367,632 to 277,570. PB LP time drops from 105.155 to 67.369 s but L improves only .000288, inside its .000372 scale. Both certificate times are close and both use more Work. With one clear endpoint gain in four blocks and no strengthening it fails E3. No assumption about its interaction with G1 is warranted.

## Supplemental commitment rule

Ranking starts with unchanged certification. G1 has three corroborated net gains counting PB and the two certificate wins. J2 has two, Q1 and trim each one when crossed outcomes are kept separate. G1 is the first factor. A second factor must also have a reason for joint testing. Only Q1 has direct conditional lower-bound support and a compensating physical direction on two of G1's adverse configurations. Restrict all further III work to that pair. The cross tests compare against both singles as well as C. Keep the negative outcomes regardless of the combination.

1. First repeat XR on Seed 1. It has the largest observed U loss for each factor and the largest nominal Q1 increment conditional on G1.
2. Repeat X20 on Seed 1 as the strongest certificate-time gain. Seed 1 is new for the static panel. It was used for untreated X20 and XC in I.
3. Complete XC Seed 0 using the three identical earlier cells. It has the largest joint Q1 endpoint win and adverse G1 U and absolute gap. Repeat its four cells on Seed 1 to distinguish a path effect from persistence. Neither BC's smaller crossed effect nor CC's joint adverse endpoints offer the same direct conditional LP support.

The three new 4-cell blocks and one missing combination require 13 new positions at 1,200 s each, exactly 15,600 s. No further III positions. Require the same release PE and DLL, physical configuration, H, cap and resources in every contrast. Reuse an earlier run by ID only for analysis. A repeated U loss, certificate reversal or joint cost unexplained by gains weighs against carrying a change to V. No test of a combined scheduling and cut change is authorized by this decision.

[Costs and presolve](III/tables/prices.csv) · [row and model checks](III/tables/row_audit.csv) · [checkpoints](III/tables/checkpoints.csv) · [qualification by block](III/block_reviews.json)
