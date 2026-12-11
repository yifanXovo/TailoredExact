# Regional proof and native continuation

Let a physical route have objective F and true Gini value G. On a retained interval I=[a,b], the actual queried child intervals [a,m] and [m,b] must cover I with the same endpoint m. Each returned optimal LP relaxes its own physical routes with F≤c. For F≤c at least one of those LPs bounds the route from below, including a route exactly on m. For F>c the cutoff itself is a lower bound. If the previously earned parent floor is b₀, the applicable parent floor becomes **max(b₀,min(c,ℓ₀,ℓ₁))**. The larger side alone provides no such guarantee on the other side.

| Quantity | Source and time of use |
|---|---|
| Outer proved floor | The covering unit's earned scalar. S records the paid-cover contribution at the AM decision after both LPs returned. The complete global floor also needs every other unit and the excluded objective/Gini tails. |
| Native observation | A raw Gurobi MIP_OBJBND callback sample, or ObjBoundC on return. A completed optimal LP uses the returned LP objective. Each value has a call, domain, model and qualification status. |
| Requested target | B's controller threshold. E observes the identical crossing on an eligible single leaf. S records the counterfactual target only in its decision trace. |
| Qualified return | The actual solver return after its status, numerical settings, physical consistency and source checks. The bound on an objective-restricted regional model is completed with its own cutoff. |

The live implementation binds every contributing LP to a distinct native call, a physical interval, the current epoch, generation, model SHA and cutoff. It reads the returned LP scalar and rechecks that call against the journal. The inherited child floor in the covering ledger cannot serve as a paid LP. The AM decision precedes registration. A rejected identity or revoked source leaves no positive certificate from that state. A deadline before the second qualifying return leaves the parent authoritative. The original numerical policy, including its 1e−7 certificate tolerance, remains in effect.

A new verified U causes the original cache invalidation and model regeneration. A completed proof under an older cutoff already covers the discarded F>c complement and remains valid for its original region. Empty regions retain their proven cutoff complement. The omitted true-G tail has F≥G. An OPEN region still relevant to its current cutoff needs proof. A positive certificate requires the inherited coverage, closure, monotonicity, lifecycle and original-feasibility gates. A physically verified exact zero has its independent nonnegative-objective certificate. None of these rules assign a certificate to a historical callback time.

### Paper pseudocode for S

```text
Select the weakest relevant interval I using the current tie rule and merge its qualified parent LP.
Apply the existing requeue or unused strict NEXT rule first, if eligible.
If the current generation already retained I, or geometry precludes splitting, solve its parent MIP.
Otherwise evaluate both closed child LPs under the same cutoff c and score AM against the old floor.
Apply the existing infeasibility, accepted split or no-strict-gain action when it applies.
On a retained strict gain, register max(b[I], min(c, ℓ₀, ℓ₁)) and remember this AM decision.
Prune eligible regions and reselect under the common deadline, preserving each region's NEXT bit.
```

B and E warm-start the same partial-target model under the existing mapping rule. E changes the termination decision at the first qualifying MIP callback only when the parent is the single schedulable region. Its native TimeLimit and other stopping conditions still operate. The marker, Optimize return and later verified witness events identify a continuing native invocation. In S the parent terminal MIP can use the backend's retained model object; the object identity and a fresh or resumed integer tree are separate facts. The native log, model fingerprint, Start vector and call count delimit what can be observed.

### Reproduction

The source commit and hash of the measured PE are in [the build manifest](build_manifest.json). Rebuild on the declared Windows/GNU toolchain with the installed Gurobi 13.0.2 runtime using `scripts/round174_build.ps1`. The public repository contains the source and the lossless run evidence. The installed Gurobi runtime supplies its own binaries and license. The matrix records every actual argument including the distinct output paths. For a fresh reproduction, place the source and original archived inputs under the declared workspace path and use fresh raw and build destinations. The recorded PE hash identifies the measurement binary. For example, `python scripts/round174_run.py replay --position 1 --directory E:/codes/ExactEBRP-work/runs/replay174-K15-B` supervises one freshly paid process in a new directory with the archived input, cap, affinity, parameters and runtime checks. Its receipt identifies the reproduction executable; this command is separate from the 23 measurements.

```powershell
python scripts/round174_carrier.py unpack --raw E:/codes/ExactEBRP-work/restore/example174/raw
python scripts/round174_read.py --raw E:/codes/ExactEBRP-work/restore/example174/raw --out E:/codes/ExactEBRP-work/restore/example174/readback
```

Each JSON/NEJ1 receipt pair gives a producer-anchored publication clock. The reader validates the byte length, SHA and sequence, physically replays the complete H fleet and admitted witnesses, checks the serialized objective/true-G/cutoff rows, and checks each submitted Start vector and native readback. For each saved cover it uses only claims already returned by that time. Checkpoints distinguish qualified outer or returned-native bounds from live journal samples awaiting final native quality. The process ends before the independent reader runs.

The inherited AM ledger records the original decision, including the label `native-target`. The Round174 retain event shows whether it actually became a request or a cover registration. For E the callback marker is authoritative for crossing, including when the legacy target ledger later records a natural deadline. Per-arm audits retain actual parameters and origins. [C++ path](../../src/PaperExternalGiniTree.cpp) · [Callback](../../src/GurobiBaseline.cpp) · [Offline reader](../../scripts/round174_read.py)

For competitor evidence on a paid registration, use the active leaf and the other eligible leaf IDs and floors in the published event table. The measured legacy CSV wrote its global floor into the other-leaf minimum on each of the eight sole-leaf registration rows. The complete saved covering snapshots supply the actual competitors and preserve the original raw observations. The readback reports an empty minimum for an empty set. [Event table](events.csv) · [Legacy row reconciliation](credit_trace_reconciliation.csv)
