"""Independent sparse row audit, geometry extension and rational LP bound checks."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations
import json
import math
import re

from evidence import (bounds, csv_rows, digest, equation, instance, physical, point, read_packs,
                      residual, sections, terms, validate_primal)


def diff_name(a, b):
    return f"h_{min(a,b)}_{max(a,b)}"


def upper_sources(data, box, support, station, quantity, truck=None):
    """Reconstruct a necessary source roster from bounds and input metric."""
    buyers = range(data["m"]) if truck is None else [truck]
    sources = set()
    t = data["t"]
    for k in buyers:
        if data["Q"][k] < quantity:
            continue
        for i in range(1, data["n"]+1):
            if i == station or box[f"p_{k}_{i}"][1] <= 0:
                continue
            if not any(x < data["initial"][i] for x in support[i]):
                continue
            travel = math.fsum([t[0][i], t[i][station], t[station][0]])
            extra = travel+120*quantity-data["T"]
            # There is no tested eligibility change in the evaluator's extra band.
            assert not (1e-9 < extra <= 1.01e-7)
            if extra <= 1.01e-7:
                sources.add(f"p_{k}_{i}")
    return frozenset(sources)


def support_and_links(data, box, root_rows):
    """Check both column support and equations used to remove zero columns."""
    stations = range(1, data["n"]+1)
    domain = defaultdict(list)
    for k in box:
        if re.fullmatch(r"state_\d+_\d+", k):
            _, i, y = k.split("_")
            domain[int(i)].append(int(y))
            assert box[k] == (0., 1.)
    b, t = data["initial"], data["t"]
    links, compat = set(), set()
    for i in stations:
        lo, hi = box[f"Y_{i}"]
        assert sorted(domain[i]) == list(range(int(lo), int(hi)+1))
        assert hi-b[i] <= max(data["Q"])
        move = {f"state_{i}_{y}": -abs(b[i]-y) for y in domain[i] if b[i] != y}
        inventory = {f"Y_{i}": 1}
        for k, cap in enumerate(data["Q"]):
            p, d = f"p_{k}_{i}", f"d_{k}_{i}"
            assert box[p] == (0., min(cap, b[i]))
            assert box[d] == (0., min(cap, data["capacities"][i]-b[i]))
            move[p] = move[d] = inventory[p] = 1
            inventory[d] = -1
            roster = {f"p_{k}_{j}": -1 for j in stations if j != i and
                      t[0][j]+t[j][i]+t[i][0]+120 <= data["T"]+1e-9}
            roster[d] = 1
            compat.add(frozenset(roster.items()))
        select = {f"state_{i}_{y}": 1 for y in domain[i]}
        link = {f"state_{i}_{y}": -y for y in domain[i] if y}
        link[f"Y_{i}"] = 1
        for vec, rhs in ((inventory,b[i]), (move,0), (select,1), (link,0)):
            links.add((frozenset(vec.items()), rhs))
    for row in root_rows:
        if " = " in row and ("state_" in row or "Y_" in row or "p_" in row):
            _, expr, op, rhs = equation(row)
            links.discard((frozenset(expr.items()), rhs))
        elif "d_" in row and " <= 0" in row and "x_" not in row:
            _, expr, op, rhs = equation(row)
            if op == "<=" and rhs == 0:
                compat.discard(frozenset(expr.items()))
    assert not compat and not links, (len(compat), len(links))
    return domain


def expected_rows(data, box, domain):
    """Use exact ratios, equality classes of source sets, and pair unions."""
    n, m = data["n"], data["m"]
    stations = range(1, n+1)
    b, d = data["initial"], data["target"]
    B, D = sum(b[1:]), sum(d[1:])
    g, q, pairs, full = [], [], [], []
    q_thresholds = 0
    for i in stations:
        hinges = {y: F(D*y, d[i])-B for y in domain[i]}
        if min(hinges.values()) < 0 < max(hinges.values()):
            lhs = {f"Y_{j}": 1 for j in stations}
            lhs.update({diff_name(i, j): -d[j] for j in stations if j != i})
            lhs.update({f"state_{i}_{y}": abs(v) for y, v in hinges.items() if v})
            g.append((lhs, B))
        distinct = set()
        for cut in range(1, max(domain[i])-b[i]+1):
            sources = upper_sources(data, box, domain, i, cut)
            if cut > 1:
                q_thresholds += 1
            if cut > 1 and sources not in distinct:
                lhs = {f"state_{i}_{y}": y-b[i] for y in domain[i] if y-b[i] >= cut}
                lhs.update({k: -1 for k in sources})
                q.append((lhs, 0))
            distinct.add(sources)
    for k in range(m):
        available = {f"p_{k}_{i}" for i in stations if box[f"p_{k}_{i}"][1] > 0 and min(domain[i]) < b[i]}
        possible = [i for i in stations if max(domain[i]) > b[i] and box[f"d_{k}_{i}"][1] > 0]
        owners = {i: upper_sources(data, box, domain, i, 1, k) for i in possible}
        rank = []
        for i, j in combinations(possible, 2):
            union = owners[i] | owners[j]
            common = len(owners[i])+len(owners[j])-len(union)
            benefit = len(available-union)*common
            if not benefit:
                continue
            expr = {f"d_{k}_{i}": 1, f"d_{k}_{j}": 1}
            expr.update({name: -1 for name in union})
            rank.append(((-benefit, len(union), i, j), expr))
        rows = [(expr, 0) for _, expr in sorted(rank)]
        pairs.extend(rows[:2*n])
        full.extend(rows)
    assert len(pairs) <= 2*n*m
    assert sum(len(x[0]) for x in pairs) <= 2*m*n*(n+2)
    return {"G": g, "Q": q, "J": pairs, "Jfull": full}, q_thresholds


def compare_added(model, mother, expected, vector):
    obj, rows, tail = sections(model)
    assert obj == mother[0] and rows[:len(mother[1])] == mother[1] and tail == mother[2]
    added = rows[len(mother[1]):]
    assert len(added) == len(expected)
    rounding = max_viol = nnz = 0
    for row, (wanted, right) in zip(added, expected):
        _, expr, op, rhs = equation(row)
        assert op == "<=" and rhs == right and wanted.keys() == expr.keys()
        nnz += len(expr)
        for name, ideal in wanted.items():
            exact = F(ideal)
            real = F(expr[name])
            assert real <= exact
            if real != exact:
                assert name.startswith("state_") and ideal > 0
                assert float(real) == math.nextafter(float(exact), 0.)
                rounding = max(rounding, abs(expr[name]-float(exact)))
        max_viol = max(max_viol, residual(expr, op, rhs, vector))
    return dict(rows=len(added), nnz=nnz, max_at_C=max_viol, max_ulp_step=rounding)


def geometry(data, mother, box, trim=None, vector=None):
    """Check geometry row identities, H uses and interpolation into the full model."""
    n, targets, cap = data["n"], data["target"], data["capacities"]
    alpha, beta = box["G"]
    stations = range(1, n+1)
    names = {diff_name(i, j): (i, j) for i, j in combinations(stations, 2)}
    size = len(names)
    rounding, bumped = 0., 0
    for var, (i, j) in names.items():
        assert box[var] == (0., cap[i]/targets[i] + cap[j]/targets[j])
        a, b = box[f"r_{i}"][1], box[f"r_{j}"][1]
        assert a == cap[i]/targets[i] and b == cap[j]/targets[j]
        step = abs(F(a)+F(b)-F(box[var][1]))
        rounding = max(rounding, float(step))
        bumped += int(bool(step))
    assert not any(k.startswith("h_") for k in terms(mother[0]))
    # Reconstruct the five deleted rows per pair from the real domains.
    sbar = math.fsum(box[f"Y_{i}"][1]/targets[i] for i in stations)
    t = n*beta
    expected = []
    for var in names:
        expr = {f"r_{i}": -t for i in stations}
        expr[var] = n-1
        expected.append((expr, 0))
    for i, j in names.values():
        for sign in (1, -1):
            expected.append(({f"r_{i}": sign, f"r_{j}": -sign}, t*sbar/(n-1)))
    for i, j in names.values():
        for sign in (1, -1):
            expr = {f"r_{a}": -t for a in stations}
            expr[f"r_{i}"] += (n-1)*sign
            expr[f"r_{j}"] -= (n-1)*sign
            expected.append(({k:v for k,v in expr.items() if v}, 0))
    original = mother[1]
    for line, (wanted, right) in zip(original[2:2+5*size], expected):
        _, expr, op, rhs = equation(line)
        assert expr == wanted and op == "<=" and abs(rhs-right) < 1e-11
    keep = original[:2]+original[2+5*size:]
    absolute = {(var, sign) for var in names for sign in (-1,1)}
    uniform = 0
    for line in keep:
        if "h_" not in line:
            continue
        label, expr, op, rhs = equation(line)
        coeff = {k: a for k, a in expr.items() if k.startswith("h_")}
        if len(coeff) == 1:
            var, = coeff
            i, j = names[var]
            sign = expr[f"r_{i}"]
            assert op == ">=" and rhs == 0 and expr == {var: 1, f"r_{i}": sign, f"r_{j}": -sign}
            absolute.remove((var, sign))
            continue
        assert coeff.keys() == names.keys() and len(set(coeff.values())) == 1
        uniform += 1
        factor = next(iter(coeff.values()))
        if label in ("c1", "c2"):
            endpoint = beta if label == "c1" else alpha
            assert factor == 1 and op == ("<=" if label == "c1" else ">=") and rhs == 0
            assert all(expr.get(f"r_{i}", 0) == -n*endpoint for i in stations)
        else:
            assert (op == "<=" and factor > 0) or (op == ">=" and factor < 0)
            if "zprod_" in line:
                assert factor == -1 and all(expr[f"zprod_{i}"] == n/targets[i] for i in stations)
    assert not absolute and uniform == 5
    checked = dict(H=size, uniform=uniform, rounded_sums=bumped, max_box_delta=rounding)
    if trim is None:
        return checked
    obj, reduced, tail = sections(trim)
    assert len(keep) == len(reduced) and obj == mother[0] and tail == mother[2]
    assert all(x.split(":",1)[1] == y.split(":",1)[1] for x,y in zip(keep,reduced))
    # Construct an extension at fixed non-H values. Recheck *every* row.
    r = [0.] + [vector[f"r_{i}"] for i in stations]
    S = math.fsum(r)
    dist = {k: abs(r[i]-r[j]) for k, (i,j) in names.items()}
    up = {k: min(box[k][1], n*beta*S/(n-1)) for k in names}
    A, top = math.fsum(dist.values()), math.fsum(up.values())
    floor = n*alpha*S
    assert top+1e-7 >= max(A, floor)
    theta = min(1., max(0., (floor-A)/(top-A))) if top > A else 0.
    repaired = {**vector, **{k: dist[k]+theta*(up[k]-dist[k]) for k in names}}
    assert repaired.keys() == box.keys()
    worst = max(max(lo-repaired[k], repaired[k]-hi, 0) for k, (lo,hi) in box.items())
    for l in original:
        _, expr, op, rhs = equation(l)
        worst = max(worst, residual(expr, op, rhs, repaired))
    assert worst < 1e-6
    return dict(checked, removed=5*size, floor_minus_A=floor-A, theta=theta, repaired_residual=worst)


def lift(data, fleet, model):
    """A fresh exact-objective route lift. Inspect all serialized bounds, types and rows."""
    f = physical(data, fleet)
    box = bounds(sections(model)[2])
    x = dict.fromkeys(box, 0)
    x["G"] = f["G"]
    stations = range(1, data["n"]+1)
    for i in stations:
        y = x[f"Y_{i}"] = f["Y"][i-1]
        ratio = x[f"r_{i}"] = y/data["target"][i]
        x[f"state_{i}_{y}"] = 1
        x[f"state_g_{i}_{y}"] = x["G"]
        x[f"e_{i}"] = abs(ratio-1)
        x[f"zprod_{i}"] = y*x["G"]
    x["W_SP"] = math.fsum(x[f"r_{i}"] for i in stations)*f["P"]
    for i, j in combinations(stations, 2):
        x[diff_name(i,j)] = abs(x[f"r_{i}"]-x[f"r_{j}"])
    for r in fleet:
        k, nodes = r["vehicle"], r["nodes"]
        ops = {p["station"]: p for p in r["operations"]}
        load = 0
        for order, (a,b) in enumerate(zip(nodes, nodes[1:]), 1):
            x[f"x_{k}_{a}_{b}"] = 1
            x[f"conn_{k}_{a}_{b}"] = len(nodes)-1-order
            if b:
                p, d = ops[b]["pickup"], ops[b]["drop"]
                load += p-d
                for key, value in (("z",1), ("mode",int(p>0)), ("p",p), ("d",d), ("load",load), ("ord",order)):
                    x[f"{key}_{k}_{b}"] = value
    assert x.keys() == box.keys()
    checked = validate_primal(model, x)
    assert checked["residual"] < 1e-7 and abs(checked["objective"]-f["U"]) < 1e-12, checked
    kind = None
    for line in sections(model)[2]:
        if line in ("Generals", "Binaries", "End"):
            kind = line
        elif kind:
            for v in line.split():
                assert x[v] == int(x[v]) and (kind != "Binaries" or x[v] in (0,1))
    return checked


def dual(model, x_file, pi_file):
    """Read decimal tokens as rationals. Sign-project prices. Minimize the residual over the box."""
    obj, rows, tail = sections(model)
    box, reduced = bounds(tail, F), terms(obj, F)
    x, prices = point(x_file, F), point(pi_file, F)
    assert box.keys() == x.keys()
    primal = sum(x[k]*coef for k, coef in reduced.items())
    worst = max(max(0, lo-x[k], x[k]-hi) for k, (lo,hi) in box.items())
    certificate = F(0)
    projected = 0
    for line in rows:
        label, vector, op, rhs = equation(line, F)
        price = prices.pop(label)
        if (op == "<=" and price > 0) or (op == ">=" and price < 0):
            price = 0
            projected += 1
        certificate += price*rhs
        worst = max(worst, residual(vector, op, rhs, x, sum))
        if price:
            for var, a in vector.items():
                reduced[var] = reduced.get(var, 0)-price*a
    assert not prices
    certificate += sum(min(r*box[v][0], r*box[v][1]) for v, r in reduced.items())
    assert abs(primal-certificate) <= F("1e-7") and worst <= F("1e-7")
    return dict(rows=len(rows), columns=len(x), projected_prices=projected, max_residual=float(worst),
                exact_decimal_bound=str(certificate), bound=float(certificate), primal=float(primal),
                primal_minus_bound=float(primal-certificate), x_sha=digest(x_file), pi_sha=digest(pi_file))


def keep(rel):
    return rel in ("result.json", "completion.json", "invocation.json", "queries.csv") or bool(
        re.fullmatch(r"d\d\d_(C|G|Q|J|Jfull|trim)\.(lp|csv|pi\.csv|x\.csv)", rel))


def review_scope(rid, files, key, data, logs):
    mother = sections(files[key+"_C.lp"])
    box = bounds(mother[2])
    domain = support_and_links(data, box, mother[1])
    expected, thresholds = expected_rows(data, box, domain)
    assert digest(files[key+"_C.lp"]) == logs[key+"_C"]["model_sha"]
    record = dict(rid=rid, snapshot=key, low=box["G"][0], high=box["G"][1],
                  q_thresholds=thresholds, C_sha=logs[key+"_C"]["model_sha"])
    assert not int(logs[key+"_C"]["rc"])
    if logs[key+"_C"]["status"] == "3":
        assert key+"_C.csv" not in files
        return dict(record, geometry=geometry(data, mother, box), status="infeasible")
    assert logs[key+"_C"]["status"] == "2"
    vector = point(files[key+"_C.csv"])
    assert set(vector) == set(box)
    geom = geometry(data, mother, box, files[key+"_trim.lp"], point(files[key+"_trim.csv"]))
    for family, target in expected.items():
        label = key+"_"+family
        model = files[label+".lp"]
        assert digest(model) == logs[label]["model_sha"]
        assert logs[label]["IsMIP"] == logs[label]["NumStart"] == logs[label]["rc"] == "0"
        record[family] = compare_added(model, mother, target, vector)
        record[family]["model_sha"] = logs[label]["model_sha"]
    return dict(record, geometry=geom, status="optimal")


def run(controllers):
    proof = {"models": [], "UC_decimal_check": [], "UC_full_lifts": {}}
    _, fleet_files = next(read_packs("I", [5], lambda k: k in
                           ("result.json", "completion.json", "invocation.json", "fleet.json")))
    fleet = json.loads(fleet_files["fleet.json"])["routes"]
    _, prices = next(read_packs("IIdual", [3], keep))
    q2 = {r["key"]: r for r in csv_rows(prices["queries.csv"])}
    planned = {r["key"]: r for r in json.loads(prices["invocation.json"])["queries"]}
    for rid, files in read_packs("II", range(1,9), keep):
        data = instance(json.loads(files["invocation.json"]))
        logs = {r["key"]: r for r in csv_rows(files["queries.csv"])}
        for key in sorted(k[:3] for k in files if k.endswith("_C.lp")):
            proof["models"].append(review_scope(rid, files, key, data, logs))
        if "UC-B20-B" not in rid:
            continue
        t = data["t"]
        proof["UC_shortcut"] = t[0][12]+t[12][6]+t[6][0]
        assert proof["UC_shortcut"]+120 <= data["T"] < proof["UC_shortcut"]+240
        for snap in ("d01", "d02", "d05", "d06", "d08"):
            for family in ("C", "G", "Q", "J", "Jfull", "trim"):
                key = snap+"_"+family
                proof["UC_full_lifts"][key] = lift(data, fleet, files[key+".lp"])
        for family, prefix in (("C","I_005"), ("G","III_006"), ("Q","III_007"), ("J","III_008")):
            name, = (k for k in controllers if k.startswith(prefix))
            for snap in ("d06", "d08", "d09"):
                key = snap+"_"+family
                model = files[key+".lp"]
                row = logs[key]
                req, = (c for c in controllers[name]["requests"] if c["kind"] == "LP" and c["model"] == digest(model))
                assert digest(model) == row["model_sha"] == planned[key]["model_sha"]
                assert row["fingerprint"] == q2[key]["fingerprint"]
                assert row["rc"] == q2[key]["rc"] == "0" and row["status"] == q2[key]["status"] == "2"
                value = dual(model, prices[key+".x.csv"], prices[key+".pi.csv"])
                assert abs(value["bound"]-req["qualified"]) < 1e-7
                assert abs(value["primal"]-float(q2[key]["objective"])) < 1e-7
                proof["UC_decimal_check"].append(dict(value, key=key, model=digest(model), production=name,
                             production_call=req["call"], observed=req["qualified"],
                             II_call=int(row["call"]), IIdual_call=int(q2[key]["call"])))
    assert len(proof["models"]) == 40 and len(proof["UC_decimal_check"]) == 12
    return proof
