# Round174 — child-LP credit and parent MIP continuation

**Keep B as the mainline.** Two qualified child LPs that cover their parent at the same physical cutoff prove the regional floor `max(b,min(c,ℓ₀,ℓ₁))`. S registered this floor eight times and retained all three certificates earned by B. At equal budget S improved both U and L on X50-S-C, while on the prespecified C50-S-R check its feasible U worsened by **0.004105** even as L improved by **0.012587**. Evidence for replacing B is mixed. The benefit of changing leaves after registration remains unmeasured. [Proof and seven-line S algorithm](method_and_evidence.md) · [Paired results](pairs.csv)

On the single-leaf engineering comparison, continuous E took **0.855 s less** to certify K-15-S than B, within the 11.424 s descriptive scale. The two 1,200 s B/E pairs stayed OPEN. C50-S-C ended with the same U and a 0.000066 higher L under E. On X50-S-C, both callbacks had already verified a better U. B promoted it on return, rebuilt and repeated three LPs. E ended with a 0.014571 better U and a 0.003524 higher L. These are net effects of the measured stop and re-entry path. Its elapsed target phase includes productive search. [Return and restart records](stops.json)

## Paired measurements

Each difference is candidate minus this block's B. Lower U and absolute gap, and higher L, are favorable. The scale for all three is δ = max(10⁻⁶,0.001·max(|U_B|,10⁻¹²)). All 13 pairs match through their first policy difference or through the common requests on unexposed paths. The complete table includes both denominators, relative gaps, Work ratios, call counts and the fields used to check the common prefix. [Pairs](pairs.csv) · [Endpoints and costs per arm](arms.csv) · [Current and historical B identities](frozen_B_identity.json)

| Both CERT | Seed | Arm | B seconds | Arm seconds | Δ seconds | Arm/B | Time scale, s | Δ Work |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| K-15-S | 0 | E | 114.237 | 113.382 | −0.855 | 0.9925 | 11.424 | −0.465 |
| K-15-S | 0 | S | 114.237 | 112.393 | −1.844 | 0.9839 | 11.424 | −0.465 |
| UC-B20-B | 0 | S | 1.559 | 1.483 | −0.076 | 0.9513 | 2.000 | −0.118 |
| K-15-S | 1 | S | 112.112 | 111.977 | −0.135 | 0.9988 | 11.211 | −0.444 |

All four time differences are within max(2 s, 10% of the corresponding B time). Each of the three B/S certificates retained its physically verified U. UC's three splits each proved one sibling empty, followed by a retained-parent decision on its only schedulable leaf. [UC S certificate and full cover](audits/04.json)

| Both OPEN | Seed | Arm | U of B | L of B | δ | ΔU | ΔL | Δ absolute gap | Δ Work |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| C50-S-C | 0 | E | .536923 | .357168 | .000537 | 0 | +.000066 | −.000066 | −10.737 |
| C50-S-C | 0 | S | .536923 | .357168 | .000537 | 0 | +.000066 | −.000066 | −10.219 |
| X50-S-C | 0 | E | .660495 | .436240 | .000660 | −.014571 | +.003524 | −.018094 | +101.847 |
| X50-S-C | 0 | S | .660495 | .436240 | .000660 | −.014571 | +.003524 | −.018094 | +97.665 |
| C50-S-R | 0 | S | .541165 | .355390 | .000541 | +.004105 | +.012587 | −.008482 | −204.934 |
| X50-S-R | 0 | S | .843694 | .551354 | .000844 | 0 | 0 | 0 | −1.392 |
| B50-S-C | 0 | S | .653336 | .431785 | .000653 | 0 | 0 | 0 | −5.805 |
| PB-C50-S | 0 | S | .372342 | .355874 | .000372 | 0 | 0 | 0 | +0.889 |
| C50-S-C | 1 | S | .529735 | .343863 | .000530 | 0 | 0 | 0 | +6.646 |

The reported OPEN caps are 1,200 s, except 600 s for PB. The C50-S-R and X50-S-C coordinate changes exceed their predeclared scales. At seed 1 the C50-S-C difference disappeared. B50-S-C never requested a child target in either arm. Distinct seeds and arms share the same eight archived physical inputs. [Frozen order and caps](matrix_frozen.json) · [Producer-clock checkpoints](checkpoints.csv)

## Where search changed

- **C50-S-C, seed 0.** Parent LP 0.219183 and child LPs 0.228332 / 0.406154 used cutoff 0.567418 and three distinct model SHAs. The closed children meet at true G = 0.283709. Their AM score was 0.007398, below 0.08. At process second 18.491, S registered 0.228332 on the sole parent and issued its full MIP. B and E both crossed 0.310838 at Work 42.701951, zero nodes and one solution. B requested termination at 34.946 s, returned at 34.964 s, and requested the same parent and model 0.00458 s later with the same U and Start. E marked at 35.030 s and continued in that Optimize through 15 subsequent verified improvements. At 300 s all three held U = 0.537277. The available qualified L was 0.310838 for B, 0.219183 for E, and 0.228332 for S. Each then had a live native journal observation of 0.344281, separately recorded pending final qualification. [B](audits/08.json) · [E](audits/06.json) · [S](audits/07.json)
- **X50-S-C, seed 0.** B and E saw the same two solutions and Work 49.059560 at the crossing. Both had already verified U = 0.738053 from 0.740072. B promoted it on return and regenerated the parent and children at epoch 1. It requested the next full MIP at 64.654 s. E continued on epoch 0 with 15 later verified improvements in that call. The K-15-S and C50-S-C B logs instead show retained model objects and a previous-solve Start message. These logs establish which Optimize calls and models were used. Integer-tree retention across B's calls is unknown. [X B](audits/10.json) · [X E](audits/11.json) · [Native ledger](native_calls.csv)
- **PB-C50-S.** S and B qualified one empty sibling at each of their first two splits, then accepted a split with two finite child bounds. The weaker sibling (L = 0.341124) was selected with a real competitor (L = 0.358828). S requested the original NEXT at 120.530 s and returned L = 0.355874 at the deadline. Both arms ended before NEXT reached 0.358828. Both PB Starts were ineligible because the verified incumbent lay outside the selected static Gini interval. The other 29 MIP Starts across the panel were accepted by the native logs. The right sibling remained eligible. No policy-induced transfer between siblings was observed. In all eight actual S registrations the next native call stayed on the same leaf. [PB S](audits/18.json) · [PB B](audits/19.json) · [All retained-parent events](events.csv)

All eight B child-target requests crossed and returned, as did all three E shadow crossings in their continuing calls. No child target remained unreached or termination pending at exit. The two pending-until-deadline NEXT requests were on PB. Effective BestBdStop was +10¹⁰⁰, BestObjStop −10¹⁰⁰ and Cutoff +10¹⁰⁰ at every observed child-target launch. The physical objective cutoff was enforced by the saved model. The LP scalar was captured before restoring integer types. Later LP quality fields were unavailable. Each paid optimum was checked against its native log and committed local bound under the frozen numerical tolerances. Fourteen controller checks and the separate terminal, independent-zero and 59 journal checks exercised the cover, stale-source and recovery cases without Optimize. [Controller fixtures](controller_checks.csv) · [Additional proof fixtures](proof_fixtures.json) · [Source and build](build_manifest.json)

## Costs and disposition

The serial panel paid **18,472.600 process seconds** against 21,240 nominal seconds. It produced 7 CERT and 16 OPEN in 23 positions, with zero failed positions and zero extra solver starts. B/E/S took 7,986.527 / 2,501.587 / 7,984.487 s. There were 95 LPs (497.548 native s) and 31 MIPs (17,881.165 native s), 50,791.011 total Work and 241,322 nodes. Own H initialization totaled 23.615 s, Start mapping 0.516 s, model build 54.518 s and model reads 8.120 s. Nested components overlap. The offline endpoint replay took 45.554 s. [Cost ledger](costs.json) · [Lossless raw carrier](raw_manifest.json)

The measured C++ legacy trace duplicated the global L in its “other open leaf minimum” column on the eight S registration rows. The contemporaneous full leaf snapshots have zero competitors at each. The published event table reconstructs eligible competitors from those snapshots and leaves the minimum empty in these eight cases. All eight legacy global floors matched the reconstructed cover. [Eight-row reconciliation](credit_trace_reconciliation.csv) · [Event table](events.csv)

The supervisor recognized the normal global-deadline OPEN status before position 2. During readback, repeated LP filenames on a new epoch required matching each Gurobi log section to its individual Optimize. Both checks used the original producer files. [Supervisor](../../scripts/round174_run.py) · [Readback](../../scripts/round174_read.py)

The authoritative table preserved its 132 previous records byte for byte and added three qualified B configurations with N/A-P, giving 135 records and 28 columns. The new entries are UC-B20-B at 120 s, PB-C50-S at 600 s, and C50-S-C at seed 1 and 1,200 s. The new physical input and P counts are both zero. Round174 defaults to off. The paper B configuration remains explicit S2/ms2, and the bare CLI retains its inherited preset. [CSV reconciliation](CSV_reconciliation.json) · [Authoritative table](../benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv)

Two independent reviews checked the source and raw evidence. One reconstructed 24 paid LP records and both an OPEN endpoint and a positive certificate. The other reconstructed all 23 endpoints, 13 pairs, serial costs and the master keys. The trace-column correction and X50-S-C incumbent timing are reflected above. [Proof review](review_proof.md) · [Pair and cost review](review_pairs.md) · [Science clock](science_close.json)
