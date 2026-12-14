# Proof obligations for the GI-TBC panel

## Scope of the lift

We use [Appendix A and B](../unified_exact_round137/model_and_algorithm_appendices.md) with the current six-second shutdown reserve. Let $N$ exclude the depot, $b_i,C_i,D_i$ be initial inventory, capacity and positive target, and $\omega_i\ge0$. A route leaves empty. Each nonzero service has a single direction and a unique vehicle. Load remains in $[0,Q_k]$ at every prefix. No bicycle is handed between vehicles. For a vehicle with pickups $P_k$ and deliveries $D'_k$, depot unloading takes $t_d(P_k-D'_k)$. Total handling time is therefore $hP_k$ with $h=t_p+t_d\ge0$. The travel metric is planar Euclidean distance divided by 1.5. The horizon $T$ includes the return. Depot input stocks grant no initial load. All quantities are integral in a physical route. Even with continuous service columns, one-way assignment and integer $Y_i$ force any unique nonzero quantity to be integral.

For a physical fleet put $Y_i=b_i-\sum_k(p_{ki}-d_{ki})$, $r_i=Y_i/D_i$, $S=\sum r_i$, $A=\sum_{i<j}|r_i-r_j|$. Set $G=A/(nS)$ for positive $S$ and zero otherwise. On a true-G cell $[\alpha,\beta]$ and $F=G+\lambda\sum_i\omega_i|r_i-1|\le c$, use the original route arcs, visits, directions, prefix loads, ranks, connectivity flow and allowed permutations among equal capacities. Choose $s_{iy}=1[y=Y_i]$, $q_{iy}=G s_{iy}$, $Z_i=G Y_i$, $H_{ij}=|r_i-r_j|$, tight deviations and the exact SP product. This is the standard objective-preserving VD-P lift. The station rectangle intersects penalty necessity with one-visit reachability and capacity. Any hole introduced by a future domain procedure needs a separate validity proof. At $S=0$ the real point needs the cell containing zero and the original cutoff. The following claims concern physical points and their exact objective. They do not require preserving every possible excess epigraph assignment.

## Paid disjunction and proof time

Let parent $I$ have a previously proved unconditional floor $b$. Before any registration, AM uses the two actual child returns and the old $b,U$. With $d=\max(U-b,\epsilon,10^{-12})$, $v_j=[(\ell_j-b)/d]_0^1$, the score is $\min(v_0,v_1)(v_0+v_1)/2$. A finite pair requires $\min\ell_j>b+\epsilon$ for strict gain. The split comparison adds $\min(1,\max(\epsilon,32\epsilon_m\max(1,|b|,|\ell_0|,|\ell_1|,|U|))/d+32\epsilon_m)$ to the score, with $\epsilon_m=2^{-52}$. The threshold is .08. No strict gain leads to full solution. A qualified logical infeasibility invokes the original atomic replacement and Empty treatment.

For a retained strict gain, both closed halves have a shared boundary, exactly cover $I$ and refer to the same physical cutoff and objective. If $F\le c$, every covered fleet embeds in at least one of their relaxations, including one at the divider. Consequently $F\ge\min(\ell_0,\ell_1)$. If $F>c$, $c$ suffices. The new unconditional floor is
\[
 b'=\max\{b,\min(c,\ell_0,\ell_1)\}.
\]
This identity also holds if each return has already been clipped by its own $c$. $I$ stays in the cover. Recompute the minimum across every unreplaced covering piece, its cutoff complement and the omitted tail with $F\ge G$. An Empty region contributes its proved complement. No covered interval is silently removed. A missing, timed-out, nonoptimal, duplicate, stale or rejected member cannot support this registration. Distinct call, generation, epoch, SHA, endpoint and journal checks prevent circular use of inherited floors. Revocation abandons dependent proof and restores the full unresolved nonnegative domain. Exact zero is independently sufficient only for a physically valid fleet with equal ratios by integer cross products and exact targets at all positively weighted stations when $\lambda>0$.

The floor becomes usable after both sources return and qualify. S publishes at registration, fathoms if justified and reselects. It remembers retention only for that generation. B's intended target carries no proof by itself. E suppresses the target termination only at a qualifying child crossing on a sole schedulable region. In both, an intervening callback observation remains distinct from a qualified return. A strictly weaker live sibling takes priority after a parent LP. Only a qualified successful NEXT return spends its milestone. Tightening a cutoff retains a previously unconditional proof including its complement. It does not establish optimality or feasibility of the old primal under new bounds, selectors or rows. A changed column map may invalidate a Start even for a previously verified fleet. Eligibility must be checked again.

## G1. Inventory and incident dispersion

Use one unordered difference column per pair. Let $D_\Sigma=\sum_i D_i$, $B_0=\sum_i b_i$ and $R=B_0-\sum_iY_i=\sum_k(P_k-D'_k)\ge0$. For each $i$,
\[
 D_\Sigma r_i-B_0=\sum_{j\ne i}D_j(r_i-r_j)-R .
\]
Triangle inequality and one-hot selection give
\[
 \sum_{j\ne i}D_jH_{ij}+R\ \ge\
 \sum_{y\in\mathcal Y_i}|D_\Sigma y/D_i-B_0|s_{iy}.
\]
A nonzero return is allowed. Deleting $R$ can be invalid even for identical final ratios below their initial mean. Substituting $B_0-\sum Y$ uses $n$ inventory columns in place of $2mn$ vehicle columns. The hinge numerator $|D_\Sigma y-B_0D_i|$ can be evaluated in checked integer arithmetic before division. If every possible state is on one side, the hinge is affine over the entire support. The mean identity, both absolute lower bounds and nonnegative aggregate return already imply it in the LP. A single solution supported on one side does not prove this domain property.

Two stations with targets 10, initial inventories 10 and a half mass each on 5 and 15 have mean ratios 1 and $R=0$. Each G1 row needs $10H_{12}\ge10$. The usual mean difference allows zero. With $G=0$, all $q$ zero and $Z_i=0$, the retained epigraph requires $H_{12}=0$, so no repair holding all other columns fixed is possible at that point. This local calculation alone would not show that the optimum moves. When checking a full model, one can use the half-sum of the opposite physical routes moving five units by a single vehicle, then set the Gini and state-product columns to zero. Feasibility of the resulting vector must be checked against every serialized row.

[Round88](../unified_exact_round88/ot_mathematics.md) and [Round89](../unified_exact_round89/method_delta.md) compare pairwise state distributions via cumulative differences. Identical marginals in the example can be coupled diagonally at zero cost. G1 instead uses total physical stock and a weighted star of differences. [Round146](../unified_exact_round146/mathematical_analysis.md) bounds normalized deviation using the ratio sum. [Round152](../unified_exact_round152/mathematical_analysis.md) considers joint integer inventory distributions and objective prices. No such pricing or pair transport variables are needed for this necessary condition. No general domination over all their rows follows.

## Q1. Total received quantity

For an integer $q\ge1$ write $C_{kj}(q)=\{i\ne j:\tau_{0i}+\tau_{ij}+\tau_{j0}+hq\le T\}$. An unserved or nonreceiving station has zero left side. Suppose the unique service vehicle drops $t\ge q$. Its arrival load is at least $t$, so $Q_k\ge t$. Label picked bicycles individually. Match each delivered unit to a distinct still-loaded earlier pickup. The prefix constraints imply such a match exists, and the route collected at least $t$ units before reaching $j$. For any supplying $i$, even one contributing only one unit, ordered shortcutting gives travel at least $\tau_{0i}+\tau_{ij}+\tau_{j0}$. Handling costs at least $hq$. Counting the matched units gives
\[
 \sum_{y\ge b_j+q}(y-b_j)s_{jy}\ \le\
 \sum_{k:Q_k\ge q}\ \sum_{i\in C_{kj}(q)}p_{ki}.
\]
Capacity limits one delivery. A vehicle may collect more than capacity over alternating services. The [historical transfer cap](../../docs/optimization_proofs.md#quantity-aware-pickup-drop-transfer-cap-flow) limits each source's own flow. Here an entire receiver state restricts all its sources.

On the current LP, subtract inventory balance from or add it to the movement link to obtain $\sum_k d_{kj}=\sum_y(y-b_j)_+s_{jy}$ and $\sum_k p_{ki}=\sum_y(b_i-y)_+s_{iy}$. Hence $q=1$ follows by summing P5 over $k$. The second identity and nonnegativity justify removing all pickups from a station whose support starts at or above $b_i$. Intersect with actual positive column bounds. At $q=2,\ldots,\min(\max Q_k,\max\mathcal Y_j-b_j)$, compare the actual set of $(k,i)$ to its predecessor. Equal right sides permit only the earliest threshold because the left side is nonincreasing. An empty right side can be essential. Reachability already excludes delivery above $\max Q_k$ in this model. Assert that property before omitting those thresholds. Preserve equality in the travel test, including the P5 outward allowance of $10^{-9}$ s. The formula also covers $h=0$.

For UC-B20-B the ordered shortcut 0→12→6→0 takes 6975.627975485454 s with serialized points. Adding 120 s is within 7200 s, adding 240 s exceeds it. This demonstrates a change in eligibility, without implying a violated inequality.

## J2. Two receivers share finite pickups

On a single vehicle count the disjoint matches to $a$ and $b$. A collected unit cannot reach two different final receivers. Each supplying station is in the union of the two $q=1$ lists. This gives
\[
 d_{ka}+d_{kb}\le\sum_{i\in C_{ka}(1)\cup C_{kb}(1)}p_{ki}.
\]
Allow $a$ itself to supply $b$, and the converse on another feasible route. The argument requires neither to be a receiver. This is a two-sink projection of [vehicle-indexed transfer balance](../../docs/optimization_proofs.md#vehicle-indexed-pickup-drop-transfer-flow). With two unit pickups, two unit demands and just one pickup eligible for either demand, both individual P5 rows and fleet balance pass, while J2 requires $2\le1$. This is a local strictness example.

Filter out proven-zero columns only. For disjoint lists, summing P5 proves the row. If their union contains every possible source on the vehicle, total delivery at most total pickup proves it. A zero-capacity receiver reduces to one P5 row. The full enumeration has $O(mn^2)$ rows and $O(mn^3)$ nonzeros. The timed subset keeps at most $2n$ per vehicle by the precommitted overlap times excluded count, smaller union and increasing indices. Thus at most $2mn$ rows and $2mn(n+2)$ nonzeros are possible. A fractional zero is never a permanent exclusion.

## Projection after deleting precisely the three geometry families

Use [C.3](../unified_exact_round137/supplement.md#c3-projection-of-the-three-geometry-row-families). Keep selector products, epigraph, cutoff, domains, all total bounds, individual upper bounds and both signed absolute lower bounds. Write $d_{ij}=|r_i-r_j|$. The product rows imply $Z_i\le\beta Y_i$, hence $A\le H_\Sigma\le n\beta S$. The pair and the two incident distances to every other station imply $(n-1)d_{ij}\le A$. Both centering families follow, since $S\le\bar S$. At zero lower endpoint set every $H=d$. This decreases all uniform upper activities without violating the floor.

For $\alpha>0$ set $t=n\beta S/(n-1)$, $L=n\alpha S$, $T^*=\max(A,L)$, $c_i=C_i/D_i$, $U_{ij}=c_i+c_j$. The deletion model ensures $T^*$ is below every uniform total upper limit and $\sum U_{ij}$. We have $d_{ij}\le\min(t,U_{ij})$. For $C=\sum_i c_i>0$, the concave function $\sum_{i<j}\min(c_i+c_j,t)$ on the simplex of sum $C$ is bounded below by the weighted average of its vertex values, $(n-1)\min(C,t)=\min(\sum U_{ij},n\beta S)\ge T^*$. If $C=0$ the zero vector suffices. Interpolate between $d$ and the capped vector to reach exactly $T^*$, taking $d$ directly if the interval degenerates. The repaired point satisfies spread and all retained rows, preserves every non-H column and has identical objective. Reverse containment is immediate. This ideal projection argument assumes $n\ge2$, the stated individual bounds and no other nonuniform H terms. G1 breaks the last hypothesis. Joint deletion with G1 has no lossless claim here.

The numerical contract distinguishes exact lifting from binary64 residual checks. LP qualification, fixed-column feasibility, free reoptimization, solver presolve behavior and end-to-end performance are separate observations.


## Numerical implementation and strictness test

The [C++ emitter](../../include/Round175Cuts.hpp) uses the same Euclidean distance matrix as P5. The new necessary test allows the evaluator's 1e−7 s duration slack plus 1e−9 s. This is conservative relative to the original P5 allowance of 1e−9 s. Even for $q=1$ a larger right-hand set is implied by P5. Across the 40 reconstructed scopes no membership fell in this extra band. For the measured scale the forward error of the three-term shortcut is smaller than 1e−9 s. A future data set of different scale needs the metric and numerical assumptions checked again. Q1 compares actual eligible column pairs. The selector reconstruction justifies deletion of a structurally zero delivery or pickup. J2 keeps the direction in which either receiver can itself supply the other.

Use a checked $2^{53}$ product bound before forming the G1 numerator. Divide once and round potentially inexact positive coefficients toward zero by one representable step. On the observed panel the largest coefficient difference from the nearest exact rational evaluation is $2.28\cdot10^{-13}$ or less. Serialized support and exact sparse column sets are independently checked. Policy comments are part of model SHA and row signature even if no rows are added. No cached model crosses processes.

The [two-station model](II_two_stations.txt) with $Q=5$, $T=3600$, $\lambda=.15$, $[\alpha,\beta]=[0,.5]$ and $c=.6$ gives the [full vector](II/qualification.json). All 141 original rows and 81 column bounds pass with zero maximum residual in the independent reader. Each new inequality has excess 10. The epigraph forces zero H with the other columns fixed. The fractional objective is .15. This establishes strict separation in the complete relaxation without implying an optimal-value increase. Independent lifting of 33 final fleets from I into 111 matching scopes, including 43 positive-return checks, found no excluded fleet. The counts include repeated scopes and Seeds. The [finite inventory and route census](finite_lifts.json) is separate.
