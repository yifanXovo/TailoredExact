"""Additional finite checks, counterexamples and fail-closed challenges. No native calls."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations, permutations, product
import json
import math

from evidence import EPS, digest, read_packs
from readback import Leaf, cover, decision, keep, live, replay


def enumerate_fleets():
    """Two trucks with capacities 1 and 2, four sites on a line, integral travel."""
    b = (0, 2, 1, 0, 2)
    targets = (0, 2, 1, 2, 1)
    capacities = (0, 4, 3, 2, 4)
    stations = tuple(range(1, 5))
    caps = (1, 2)
    counts = Counter()
    for h, T in ((0, 8), (2, 14)):
        def routes(Q):
            for n in range(5):
                for order in permutations(stations, n):
                    options = [[s for s in range(-Q, Q+1) if s and 0 <= b[i]-s <= capacities[i]]
                               for i in order]
                    for ops in product(*options):
                        load = peak = collected = 0
                        for s in ops:
                            load += s
                            peak = max(peak, load)
                            collected += max(0, s)
                            if not 0 <= load <= Q:
                                break
                        else:
                            nodes = (0,)+order+(0,)
                            duration = sum(abs(a-bb) for a, bb in zip(nodes,nodes[1:])) + h*collected
                            if duration <= T:
                                yield dict(zip(order,ops)), load, peak, duration, collected

        def roster(j, q):
            return {i for i in stations if i != j and i+abs(i-j)+j+h*q <= T}

        trucks = [list(routes(q)) for q in caps]
        for left, right in product(*trucks):
            if left[0].keys() & right[0].keys():
                continue
            counts["fleets"] += 1
            counts["zero_handling"] += h == 0
            counts["equality_T"] += any(x[3] == T for x in (left, right))
            counts["both_active"] += bool(left[0] and right[0])
            counts["pickup_over_capacity"] += any(r[4] > c for r,c in zip((left,right), caps))
            ops = left[0] | right[0]
            stock = {i: b[i]-ops.get(i,0) for i in stations}
            r = {i: F(stock[i], targets[i]) for i in stations}
            remaining = left[1]+right[1]
            counts["return_positive"] += remaining > 0
            assert remaining == sum(b)-sum(stock.values())
            for i in stations:
                star = sum(targets[j]*abs(r[i]-r[j]) for j in stations)
                rhs = abs(sum(targets)*r[i]-sum(b))
                assert star+remaining >= rhs
                counts["G1_rows"] += 1
                counts["omit_R_violations"] += star < rhs
            for j in stations:
                for q in (1, 2):
                    lhs = max(-ops.get(j,0), 0)
                    rhs = sum(max(0, row[0].get(i, 0)) for row,cap in zip((left,right),caps)
                              for i in roster(j, q) if cap >= q)
                    assert lhs < q or rhs >= lhs
                    counts["Q1_rows_including_q1"] += 1
                    if q == 2 and lhs >= 2:
                        counts["multiple_unit_drops"] += 1
                        prior = list(ops)[:list(ops).index(j)]
                        vehicle = left[0] if j in left[0] else right[0]
                        counts["multiple_sources_required"] += max(
                            (vehicle.get(i, 0) for i in prior), default=0) < lhs
            for row in (left, right):
                for a, z in combinations(stations, 2):
                    lhs = sum(max(0,-row[0].get(i,0)) for i in (a,z))
                    supply = roster(a, 1) | roster(z, 1)
                    rhs = sum(max(0,row[0].get(i,0)) for i in supply)
                    assert lhs <= rhs
                    counts["J2_rows"] += 1
                    counts["receiver_can_supply"] += lhs > rhs-sum(max(0,row[0].get(i,0)) for i in supply & {a,z})
    assert all(value > 0 for value in counts.values())
    return dict(counts)


def local_geometry():
    # Positive G, real cutoff equality, positive return. D=(1,1), b=(2,2), Y=(1,2).
    G, P, lam = F(1,6), F(1), F(3,20)
    alpha = G
    cutoff = G+lam*P
    assert 2*alpha*3 == 1 and cutoff == F(19,60)
    assert abs(2*1-4) == 1+1 > 1
    # S=0 has the true G value 0, regardless of other epigraph choices.
    def physical_g(r):
        total = sum(r)
        return sum(abs(a-b) for a,b in combinations(r,2))/(len(r)*total) if total else F(0)
    assert physical_g([F(1), F(2)]) == alpha
    empty = [F(0)]*2
    positive_box = F(3,10)
    assert physical_g(empty) < positive_box and 2*positive_box*sum(empty) == 0
    # Holes and an affine support. Expectations at a point do not prove a support property.
    hinge = lambda y: abs(2*y-20)
    assert (hinge(5)+hinge(15))/2 == 10 > hinge(10)
    assert (hinge(2)+hinge(8))/2 == hinge(5)
    # The standard cap from C.3 can violate a weighted G1 star.
    # This is an H/selector subsystem test only. D=b=(1,5,1).
    d, b = (1,5,1), (1,5,1)
    states = [(0,2), (4,6), (1,1)]
    ratios = [F(u+v, 2*den) for (u,v),den in zip(states,d)]
    assert ratios == [1,1,1]
    need = [sum(abs(F(sum(d)*y,di)-sum(b)) for y in ys)/2 for ys,di in zip(states,d)]
    assert need == [7,F(7,5),0]
    H = {(0,1):F(7,5), (0,2):F(0), (1,2):F(0)}
    alpha = beta = F(7,45)
    t = 3*beta*sum(ratios)/2
    assert sum(H.values()) == 3*alpha*sum(ratios)
    for i in range(3):
        assert sum(d[j]*H[tuple(sorted((i,j)))] for j in range(3) if i != j) >= need[i]
    assert (d[1]+d[2])*t == F(21,5) < need[0]
    # With no star, the same positive floor is reconcilable under spread.
    assert sum([F(7,15)]*3) == sum(H.values()) and F(7,15) < t
    # The q=1 rosters can be strictly wider than the q=2 rosters.
    depot, x, z, a, b = (0,0), (0,1), (0,-5), (-1,1), (1,1)
    def route(i,j):
        return math.dist(depot,i)+math.dist(i,j)+math.dist(j,depot)
    def roster(j,q,T,h=1):
        return {i for i in (x,z) if route(i,j)+q*h <= T}
    shortcut = route(z,a)
    assert z in roster(a,1,13.6) and z not in roster(a,2,13.6)
    assert roster(a,2,11,0) == roster(a,1,11,0)
    # An empty roster cuts off every positive triggered state.
    assert not roster(a,2,5) and 2 > sum(1 for _ in roster(a,2,5))
    # A single car with a unit at each source. Static pickup totals cover both
    # drops, and P5 holds separately, yet they use the same unit twice.
    supply, drops = {x:1, z:1}, {a:1, b:1}
    assert 2*math.dist(depot,z)+1 == 11
    assert all(s <= sum(supply[i] for i in roster(j,1,11)) for j,s in drops.items())
    assert sum(drops.values()) == sum(supply.values())
    union = roster(a,1,11) | roster(b,1,11)
    assert union == {x} and sum(drops.values()) > sum(supply[i] for i in union)
    # The q=1 outward band is wider than the inherited P5 allowance.
    near = 11+5e-8
    assert 11+1e-9 < near <= 11+1e-7+1e-9
    return {"return_at_positive_endpoint":str(G), "cutoff":str(cutoff),
            "star_demand":str(need[0]), "star_spread_cap":str((d[1]+d[2])*t),
            "ordered_shortcut":shortcut, "wider_than_P5_fixture":near}


def schedule():
    # One shared closed divider, a genuine switch, spent eligibility and third leaf.
    c = .70
    cells = {"I": Leaf(0.,.2,.20), "J": Leaf(.2,.3,.20), "K": Leaf(.3,.70,.30)}
    what, score = decision(.20,c,[.24,.44])
    assert what == "retain" and abs(score-.0224)<1e-16
    assert cover(cells,c,c) == .20 and cells["I"].hi == cells["J"].lo
    cells["I"].b = .24
    assert min(live(cells,c),key=live(cells,c).get) == "J"
    # One decision after a paid parent LP. Success is a qualified return, not a crossing.
    def next_action(cells, key, cap, spent=False, repeat=False, last=None, progress=0):
        levels = live(cells,cap)
        bound = levels[key]
        if min(levels.values())+EPS < bound:
            return "requeue"
        higher = min((v for v in levels.values() if v > bound+EPS),default=None)
        if higher is None or (spent and not repeat):
            return "fallback"
        if repeat and last is not None and (higher <= last+EPS or progress <= 0):
            return "fallback"
        return higher
    assert next_action(cells,"I",c,True) == "requeue"
    assert next_action(cells,"J",c) == .24
    assert next_action(cells,"J",c,True) == "fallback"
    def earned(nodes, seen, requested, returned, accepted, value, target):
        assert nodes >= 0
        return seen and requested and returned and accepted and value+EPS >= target
    assert not earned(13,True,True,False,False,.25,.24)
    assert not earned(13,True,True,True,False,.25,.24)
    assert not earned(13,True,True,True,True,.24-2*EPS,.24)
    assert earned(13,True,True,True,True,.24,.24)
    cells["J"].b = .24
    # Baseline trace bit remains spent. R's real guard permits a new distinct target.
    assert next_action(cells,"J",c,True) == "fallback"
    assert next_action(cells,"J",c,True,True,.24,.04) == .30
    assert next_action(cells,"J",c,True,True,.24,0) == "fallback"
    assert next_action(cells,"J",c,True,True,.30,.04) == "fallback"
    assert next_action(cells,"J",.28,True,True,.24,.04) == "fallback"
    assert next_action(cells,"J",.28,True) == "fallback"
    assert cover(cells,c,.28) == .24 and set(live(cells,.28)) == {"I","J"}
    # Limit/equality tests for gain and AM. Epsilon is distinct from score tolerance.
    assert decision(.2,.7,[.2+EPS,.45])[0] == "no gain"
    assert decision(.2,.7,[math.nextafter(.2+EPS,1.),.45])[0] == "retain"
    near = .2+.5*math.sqrt(.08-1e-7)
    assert decision(.2,.7,[near,near])[0] == "finite split"
    assert decision(.2,.7,[.24,.44])[0] == "retain"
    assert decision(.2,.7,[None,.44])[0] == "empty split"
    assert decision(.2,.7,[None,None])[0] == "empty split"
    # A raw restricted optimum need not cover the complement. Preserve an older unconditional floor.
    assert max(.18,min(.3,.4,.5)) == .30
    assert max(.34,min(.3,.4,.5)) == .34
    # Simulate source withdrawal. The former cover (including its Empty leaf) cannot be kept.
    cells["J"] = Leaf(.2,.3,.7,"empty")
    cells["I"].status = "closed"
    assert cover(cells,c,c) == .24
    reset = {"unresolved": Leaf(0.,.95,0.)}
    assert cover(reset,.95,c) == 0 and list(live(reset,c)) == ["unresolved"]
    # The mathematical floor can differ from a tolerance-based fathom marker.
    justified = c-EPS/2
    assert c-EPS <= justified < c
    return {"score":score, "ordinary_after_success":"fallback", "repeat_target":.30,
            "post_revocation_L":0., "tolerance_marker_minus_justified":c-justified}


def corruptions():
    """In-memory negative controls. No changes to the carrier or its hashes on disk."""
    rid, raw = next(read_packs("I", [5], keep))
    assert replay(rid,raw)["endpoint"] == "CERT"
    path = "external/round174_events.jsonl"
    actual = list(map(json.loads,raw[path].splitlines()))
    failed = []
    def reject(test, altered):
        try:
            replay(rid, altered)
        except (AssertionError, KeyError, ValueError, IndexError, StopIteration):
            failed.append(test)
            return
        raise AssertionError("Undetected mutation "+test)
    for test in ("stale_epoch", "changed_model", "changed_generation", "repeated_call", "bad_cutoff",
                 "one_ulp_gap", "inherited_floor", "stale_parent", "invalid_right", "time_limit",
                 "unknown", "lost_return", "early_credit", "spent_without_return"):
        events = deepcopy(actual)
        am, = (e for e in events if e["event"] == "am_retain")
        right = am["right"]
        ret, = (e for e in events if e["event"] == "return" and e["call"] == right["call"])
        if test == "stale_epoch": right["epoch"] += 1
        if test == "changed_model": right["sha"] = "0"*64
        if test == "changed_generation": right["generation"] += 1
        if test == "repeated_call": right["call"] = am["left"]["call"]
        if test == "bad_cutoff": right["cutoff"] = math.nextafter(right["cutoff"], 0.)
        if test == "one_ulp_gap": right["lo"] = math.nextafter(right["lo"], 1.)
        if test == "inherited_floor": right["qualified"] = am["before"]
        if test == "stale_parent": am["parent"]["generation"] += 1
        if test == "invalid_right": right["valid"] = 0
        if test in {"time_limit","unknown"}: ret["status"] = test.upper()
        if test == "lost_return": events.remove(ret)
        if test == "early_credit": am["process_s"] = ret["process_s"]-.001
        if test == "spent_without_return": am["next_used"] = 1
        reject(test, {**raw,path:b"\n".join(json.dumps(e).encode() for e in events)})
    bad = raw.copy()
    bad["journal/event_1.commit"] = bad["journal/event_1.commit"][:-6]+b"00000\n"
    reject("corrupt_receipt",bad)
    bad = raw.copy()
    for name, payload in raw.items():
        if name.startswith("journal/") and name.endswith(".json"):
            item = json.loads(payload)
            if item["kind"] == "bound" and item["call"] == 8:
                # Rehash the synthetic receipt too. This tests the semantic gate.
                item["local_available"] = 0
                bad[name] = json.dumps(item).encode()
                receipt = name.replace(".json",".commit")
                fields = raw[receipt].decode().split()
                bad[receipt] = " ".join(fields[:3]+[str(len(bad[name])),digest(bad[name])]).encode()
                break
    else:
        raise AssertionError("Missing source")
    reject("rehash_rejected_local",bad)
    return failed


def run():
    return dict(fleets=enumerate_fleets(), boundaries=local_geometry(), controller=schedule(),
                negative_controls=corruptions())
