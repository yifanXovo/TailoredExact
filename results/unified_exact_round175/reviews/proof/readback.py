"""Replay all measured GI controllers and verify their source material, without a solver."""
from collections import defaultdict
from dataclasses import dataclass
import json
import math
import re

from evidence import (EPS, csv_rows, digest, instance, physical, point, read_packs,
                      terms, validate_primal)

SAMPLES = dict(
    I=[1, 2, 4, 5, 7, 9, 11, 12, 13, 14, 15, 17, 19, 21, 22, 23, 24, 27, 29, 30, 31, 32,
       34, 35, 37, 38, 40, 41, 42, 44, 45, 47, 48, 50, 52, 54, 55, 56, 57, 59, 61, 63, 64],
    III=range(1, 37), IIIx=range(1, 14), IV=range(1, 36), IVguard=[1, 2, 3],
    IVfollow=[1, 2], IVscreen=[1, 2], V=[1, 2, 4, 6, 8, 9, 10, 11, 13, 14, 16, 18, 20, 21],
    VI=[1, 2, 3, 4])
STATUS = {2: "OPTIMAL", 3: "INFEASIBLE", 9: "TIME_LIMIT", 11: "INTERRUPTED"}


def keep(rel):
    return rel in {"invocation.json", "completion.json", "result.json", "fleet.json",
                   "external/round174_events.jsonl", "external/paper_leaf_ledger.csv",
                   "external/paper_optimize_ledger.csv"} or rel.startswith(
        ("journal/", "external/models/", "external/native_logs/"))


def journal(files, data, inv):
    events = []
    count = sum(s.startswith("journal/") and s.endswith(".json") for s in files)
    last = 0
    for i in range(1, count+1):
        stem = f"journal/event_{i}"
        raw = files[stem+".json"]
        tag, seq, stamp, size, sha = files[stem+".commit"].decode().split()
        assert tag == "NEJ1" and int(seq) == i and int(size) == len(raw) and sha == digest(raw)
        e = json.loads(raw)
        assert e["sequence"] == i and e["schema"] == 1
        assert last <= float(stamp) <= inv["cap"]
        last = e["t"] = float(stamp)
        events.append(e)
    h = events[0]
    assert h["kind"] == "identity" and h["input_sha256"] == inv["input_sha256"]
    assert (h["V"], h["M"], h["T"], h["lambda"]) == (data["n"], data["m"], data["T"], data["lam"])
    assert h["analytical_full_domain_lower_bound"] == 0
    witnesses, calls = [], defaultdict(list)
    for e in events[1:]:
        assert e["kind"] in {"witness", "call", "returned", "native_quality", "bound", "native_infeasible"}
        if e["kind"] == "witness":
            check = physical(data, e["routes"])
            for k in ["G", "P", "U"]:
                assert abs(check[k]-e["objective" if k == "U" else k]) < 2e-12
            witnesses.append(e)
        else:
            calls[e["call"]].append(e)
    assert witnesses[0]["call"] == 0 and witnesses[0]["source"] == "same_run_verified_startup"
    return calls, witnesses, count


@dataclass
class Leaf:
    lo: float
    hi: float
    b: float = 0.
    status: str = "open"


def live(cells, cutoff):
    return {k: x.b for k, x in cells.items() if x.status == "open" and
            max(x.lo, x.b) < cutoff-EPS}


def cover(cells, top, upper):
    """Complete dyadic cover, including Empty complements and the F >= G tail."""
    last, floor = 0., upper
    for x in sorted(cells.values(), key=lambda l: l.lo):
        assert x.lo == last and x.hi > x.lo
        last = x.hi
        floor = min(floor, x.b)
    assert last == top
    return floor


def check_view(cells, top, upper, event):
    trace = {x["id"]: x for x in event["leaves"]}
    assert cells.keys() == trace.keys()
    for k, x in cells.items():
        t = trace[k]
        assert (x.lo, x.hi, x.b, x.status, upper) == (t["lo"], t["hi"], t["b"], t["status"], t["c"])
    floor = cover(cells, top, upper)
    assert event["scheduler_L"] == floor
    if "complete_L" not in event:
        return
    assert event["complete_L"] == floor
    key = event["leaf"]
    b = cells[key].b if key in cells else None
    levels = live(cells, upper)
    other = [v for k, v in levels.items() if k != key]
    higher = min((v for v in other if b is not None and v > b+EPS), default=None)
    assert (event["selected_b"], event["other_min"], event["strict_higher"]) == (
        b, min(other, default=None), higher)
    nxt = higher if key in levels and not event["next_used"] and min(other, default=math.inf)+EPS >= b else None
    assert event["eligible_next"] == nxt


def scope(data, model, lo, hi, cutoff):
    obj = re.search(rb"(?m)^ obj: (.*)", model).group(1).decode().split()
    expected = {"G": 1, **{f"e_{i}": w*data["lam"] for i, w in
                           enumerate(data["weights"]) if i and w}}
    assert terms(obj) == expected
    box = re.search(rb"(?m)^ (\S+) <= G <= (\S+)", model).groups()
    assert (lo, hi) == tuple(map(float, box))
    rows = re.findall(rb"(?m)^ c\d+: (G \+ .+ e_\d+) <= (\S+)", model)
    assert any(float(rhs) == cutoff and terms(expr.decode().split()) == expected for expr, rhs in rows)


def decision(before, upper, values):
    if any(v is None for v in values):
        return "empty split", None
    gap = max(upper-before, EPS, 1e-12)
    a, b = [min(1., max(0., (v-before)/gap)) for v in values]
    score = min(a, b)*(a+b)*0.5
    scale = max(1., abs(upper), abs(before), *map(abs, values))
    tol = min(1., max(EPS, math.ldexp(scale, -47))/gap + 2**-47)
    if min(values) <= before+EPS:
        return "no gain", score
    return ("finite split" if score+tol >= .08 else "retain"), score


def get_source(group, req, ret, opt, cells, witnesses, inv, data):
    c = group[0]
    rc, = (e for e in group if e["kind"] == "returned")
    q, = (e for e in group if e["kind"] == "native_quality")
    assert c["kind"] == "call" and c["native_preconditions"] and not c["precondition_reason"]
    assert not c["full_original"] and c["gmax"] == (data["n"]-1)/data["n"]
    assert c["model_scope"] == "complete_original_compact_milp_intersected_with_static_gini_interval"
    assert (c["leaf"], c["lower_g"], c["upper_g"], c["cutoff"]) == (
        req["leaf"], req["lo"], req["hi"], req["cutoff"])
    assert c["model_sha256"] == opt["model_sha256"] == req["model_sha"]
    assert c["model_path"].endswith("\\"+req["model_file"])
    assert c["native_log_path"].endswith("\\"+req["log"])
    assert c["call"] == ret["call"] and req["process_s"] <= c["t"] <= rc["t"] <= q["t"] <= ret["process_s"]
    assert rc["return_code"] == q["optimize_return_code"] == q["native_status_read_return_code"] == 0
    assert q["solution_count_read_return_code"] == 0 and ret["status"] == STATUS[q["native_status"]]
    assert ret["attempted"] and ret["rc"] == 0 and ret["reason"] == "none"
    assert opt["native_status"] == ret["status"] and opt["optimize_return_code"] == "0"
    params = c["settings"]
    assert not params["read_return_code"] and not params["qualification_reason"]
    expected = dict(Threads=1, Seed=inv["seed"], Presolve=-1, MIPFocus=0, Cuts=-1, MIPGap=0,
                    MIPGapAbs=0, FeasibilityTol=1e-6, IntFeasTol=1e-5, OptimalityTol=1e-6)
    assert all(params[k] == params["expected"][k] == v for k, v in expected.items())
    if q["solution_count"]:
        for name in ("ConstrVio", "BoundVio", "IntVio", "DualVio"):
            if q[name] is not None:
                assert q[name] <= (1e-5 if name == "IntVio" else 1e-6)
    snapshot = {x["id"]: (x["lower_g"], x["upper_g"], x["lower"], x["cutoff"]) for x in c["cover"]}
    assert snapshot == {k: (x.lo, x.hi, x.b, req["cutoff"]) for k, x in cells.items()}
    relevant = [w["objective"] for w in witnesses if c["lower_g"] <= w["G"] <= c["upper_g"]
                and w["objective"] <= c["cutoff"]]
    bounds = [e for e in group if e["kind"] == "bound"]
    for b in bounds:
        assert b["local_available"] and not b["inconsistent"]
        assert b["local_bound"] == min(b["native_bound"], c["cutoff"])
        assert b["native_bound"] <= min(relevant, default=math.inf)+EPS
        if c["leaf"] not in cells:
            assert not b["global_available"]
    if req["kind"] == "LP":
        assert opt["integer_domain_restored"] == "1"
    empty = ret["status"] == "INFEASIBLE"
    if empty:
        proof, = (e for e in group if e["kind"] == "native_infeasible")
        assert proof["qualified"] and not relevant and not q["solution_count"]
        assert ret["qualified_return"] is None
        return None
    if req["kind"] == "LP":
        if q["native_status"] == 9:
            assert req["leaf"] not in cells and ret["lp_obj"] is None and not q["solution_count"]
            assert bounds[-1]["local_bound"] == ret["qualified_return"]
            return None
        assert q["native_status"] == 2 and q["solution_count"] > 0
        raw = ret["lp_obj"]
        assert bounds[-1]["native_bound"] == raw
    else:
        raw = q["ObjBoundC"]
        assert raw == ret["ObjBoundC"]
    assert math.isfinite(raw) and abs(raw) < 1e100 and raw <= min(relevant, default=math.inf)+EPS
    floor = min(raw, c["cutoff"])
    assert floor == ret["qualified_return"]
    return floor


def replay(rid, files):
    inv = json.loads(files["invocation.json"])
    data = instance(inv)
    assert inv["seed"] in (0, 1, 2)
    arm = inv["arm"]
    calls, witnesses, count = journal(files, data, inv)
    initial = upper = witnesses[0]["objective"]
    top = min((data["n"]-1)/data["n"], upper)
    cells = {"L0": Leaf(0., top)}
    parent = inv["argv"][inv["argv"].index("--round174-am-parent")+1]
    assert parent == ("b" if arm in ("B", "reuse") else "e" if arm == "E" else "off" if arm == "root" else "s")
    opt = list(csv_rows(files["external/paper_optimize_ledger.csv"]))
    stream = list(map(json.loads, files["external/round174_events.jsonl"].splitlines()))
    requests, proofs, staged = {}, {}, {}
    history, actions, checks = [], [], []
    frozen, epoch, stamp, active = False, 0, 0., None
    terminal, spent, retained = set(), set(), set()
    log_index = defaultdict(int)
    pending = None
    for e in stream:
        kind, key = e["event"], e.get("leaf")
        assert stamp <= e["process_s"] <= inv["cap"]
        stamp = e["process_s"]
        if kind == "am_retain":
            assert pending and pending["leaf"] == key
            assert e["registered"] == (parent == "s")
            assert e["before"] == cells[key].b and e["score"] == pending["score"]
            for role, suffix in (("parent", ""), ("left", ".0"), ("right", ".1")):
                source = e[role]
                assert proofs[key+suffix] == source and source["epoch"] == epoch and source["valid"]
                assert source["cutoff"] == upper
            a, b, c = e["parent"], e["left"], e["right"]
            assert len({p["call"] for p in (a,b,c)}) == 3
            assert b["lo"] == a["lo"] < b["hi"] == c["lo"] < c["hi"] == a["hi"]
            assert e["old_target"] == min(b["qualified"], c["qualified"])
            if parent == "s":
                cells[key].b = max(cells[key].b, min(upper, b["qualified"], c["qualified"]))
                retained.add((key, epoch))
                pending = None
            assert e["floor"] == cells[key].b
            actions[-1].update(published_s=stamp if parent == "s" else None, registered=bool(e["registered"]),
                               complete_L=cover(cells, top, upper))
        if "leaves" in e:
            check_view(cells, top, upper, e)
        if "epoch" in e:
            assert e["epoch"] == epoch
        if "next_used" in e:
            assert e["next_used"] == (key in spent)
        if kind in {"select", "frontier", "am_retain"}:
            assert e["U"] == upper
            levels = live(cells, upper)
            if arm == "D" and not frozen:
                if kind == "select":
                    assert key == min(k for k in levels if k not in terminal)
            elif kind == "select":
                assert levels[key] <= min(levels.values())+EPS
            if kind == "select":
                active = key
            continue
        if kind == "partition_incomplete":
            assert e["deadline"] and not e["failure"] and history[-1]["status"] == "TIME_LIMIT"
            assert history[-1]["kind"] == "LP" and arm == "D" and not frozen
            assert all(r["kind"] == "LP" for r in history) and active in cells
            assert history[-1]["leaf"] not in cells
            continue
        if kind == "partition_frozen":
            assert arm == "D" and not frozen and not (live(cells, upper).keys() - terminal)
            frozen = stamp
            continue
        if kind == "competition":
            rivals = live(cells, upper)
            b = rivals[key]
            assert e["target"] == min(v for v in rivals.values() if v > b+EPS)
            assert min(rivals.values())+EPS >= b
            fresh = ((key, epoch) not in retained and not frozen and key.count(".") < 8 and
                     cells[key].hi-cells[key].lo > 1e-4+1e-12)
            assert bool(e["can_probe"]) == bool(fresh)
            assert bool(e["defer"]) == (arm == "A" and fresh)
            assert bool(e["launch"]) == (arm != "N" and not e["defer"])
            continue
        if kind == "primal_check":
            prev = requests[e["old_call"]]
            assert arm == "reuse" and prev["epoch"]+1 == epoch and upper < prev["cutoff"]
            assert prev["leaf"] == key and e["c"] == upper
            model = files["external/models/"+e["new_file"]]
            x = files["external/models/"+prev["model_file"]+".r175x.csv"]
            assert (digest(x), digest(model)) == (e["point_sha"], e["new_sha"])
            scope(data, model, prev["lo"], prev["hi"], upper)
            check = validate_primal(model, point(x))
            assert check["rows"] == e["rows"] and check["columns"] == e["columns"]
            assert e["ok"] and check["residual"] <= EPS
            assert abs(check["objective"]-proofs[key]["raw"]) <= EPS
            checks.append(dict(check, old_call=e["old_call"], new_sha=e["new_sha"]))
            continue
        if kind == "epoch_check":
            assert e["trusted"] and e["skip"] and len(checks) == 3 and cells[key].b == e["b"]
            a, b, c = [item["objective"] for item in checks]
            assert max(a, min(b, c)) + 10*EPS < cells[key].b
            continue
        if kind == "request":
            call = len(requests)+1
            assert e["cutoff"] == e["U"] == upper
            req = requests[call] = e
            label = req["model_file"]
            parts = re.fullmatch(r"(.+)_epoch_(\d+)_generation_(\d+)\.lp", label)
            assert parts[1] == key and int(parts[2]) == epoch
            model = files["external/models/"+label]
            assert digest(model) == req["model_sha"]
            scope(data, model, req["lo"], req["hi"], upper)
            if key not in cells:
                assert not frozen and key in (active+".0", active+".1") and req["kind"] == "LP"
                x = cells[active]
                mid = (x.lo+x.hi)/2
                assert (req["lo"], req["hi"]) == ((x.lo, mid) if key.endswith(".0") else (mid, x.hi))
                assert (active, epoch) not in retained and active.count(".") < 8 and x.hi-x.lo > 1e-4+1e-12
            else:
                assert key == active and (req["lo"], req["hi"]) == (cells[key].lo, cells[key].hi)
            log = "external/native_logs/"+req["log"]
            assert log in files
            if req["kind"] != "LP":
                assert arm != "D" or frozen
            if req["kind"] == "target":
                target_role = "child" if pending else "next"
                if pending:
                    assert parent in ("b", "e") and e["target"] == min(pending["values"])
                    pending = None
                else:
                    assert arm != "N" and key not in spent
                    assert e["target"] == min(x for x in live(cells, upper).values() if x > cells[key].b+EPS)
                target_trace = list(map(json.loads, files[log+".round174.jsonl"].splitlines()))
                launch = target_trace[0]
                assert launch["call"] == call and launch["target"] == req["target"]
                assert launch["shadow"] == (arm == "E" and len(live(cells, upper)) == 1)
                assert (launch["read_rc"], launch["BestBdStop"], launch["BestObjStop"], launch["Cutoff"]) == (
                    0, 1e100, -1e100, 1e100)
            continue
        assert kind == "return" and key == req["leaf"] and e["call"] == call
        value = get_source(calls[call], req, e, opt[call-1], cells, witnesses, inv, data)
        gen = int(parts[3])
        row = dict(call=call, leaf=key, model=req["model_sha"], epoch=epoch, gen=gen,
                   kind=req["kind"], request_s=req["process_s"], return_s=stamp, status=e["status"],
                   qualified=value)
        quality, = (r for r in calls[call] if r["kind"] == "native_quality")
        row["sol_count"] = quality["solution_count"]
        row["reported"] = [k for k in ("ObjVal","ObjBoundC","ConstrVio","BoundVio","IntVio","DualVio")
                           if quality[k] is not None]
        row["nodes"] = float(opt[call-1]["nodes"])
        history.append(row)
        if req["kind"] == "LP":
            if e["status"] == "TIME_LIMIT":
                assert arm == "D" and call == len(calls) and key not in cells
                row.update(discarded_local=e["qualified_return"], preserved_parent=active)
                continue
            matches = re.findall(rb"Optimal objective\s+([0-9.eE+-]+)|(Infeasible model)", files[log])
            result = matches[log_index[log]]
            log_index[log] += 1
            if value is not None:
                assert abs(float(result[0])-e["lp_obj"]) < 1e-9
            else:
                assert result[1]
            proofs[key] = dict(leaf=key, call=call, sha=req["model_sha"], epoch=epoch, generation=gen,
                               lo=req["lo"], hi=req["hi"], cutoff=upper, raw=e["lp_obj"],
                               qualified=value, valid=int(value is not None))
            if key in cells:
                assert value is not None
                cells[key].b = max(cells[key].b, value)
                continue
            staged[key] = value
            if key.endswith(".0"):
                continue
            pair = [active+".0", active+".1"]
            values = [staged.pop(k) for k in pair]
            x = cells[active]
            what, score = decision(x.b, upper, values)
            action = dict(leaf=active, pair=[proofs[k]["call"] for k in pair], before=x.b,
                          values=values, score=score, decision=what, both_returned_s=stamp)
            actions.append(action)
            if what.endswith("split"):
                del cells[active]
                for k, v in zip(pair, values):
                    p = proofs[k]
                    cells[k] = Leaf(p["lo"], p["hi"], upper if v is None else max(x.b, v),
                                    "empty" if v is None else "open")
            elif what == "retain":
                pending = action
                terminal.add(active)
            else:
                terminal.add(active)
            continue
        x = cells[key]
        if req["kind"] == "target":
            assert bool(e["target_seen"]) == (len(target_trace) > 1)
            if e["target_seen"]:
                crossing = target_trace[1]
                assert crossing["qualified_bound"]+EPS >= req["target"]
                assert bool(crossing["termination_requested"]) == bool(e["termination_requested"]) == (arm != "E")
                assert crossing["process_s"] <= stamp
                row["crossing_s"] = crossing["process_s"]
                row["crossing_nodes"] = crossing["nodes"]
            row["target_role"] = target_role
            if target_role == "next" and e["target_seen"] and e["termination_requested"] and e["status"] != "OPTIMAL":
                assert value+EPS >= req["target"]
                spent.add(key)
            row["target"] = req["target"]
        current_start = next(w for w in witnesses if w["objective"] == upper)
        inside = x.lo <= current_start["G"] <= x.hi
        assert bool(e["start_submitted"]) == inside
        if inside:
            assert e["start_readback"] and e["rows_valid"] and e["objective_valid"]
            assert e["start"] == "accepted_by_native_log"
        x.b = max(x.b, value)
        if e["status"] == "OPTIMAL":
            x.status = "closed"
        new = e["verified_return_U"]
        if new is not None:
            assert any(abs(w["objective"]-new) < 1e-12 for w in witnesses if w["call"] <= call)
            if new < upper-1e-9:
                upper = new
                epoch += 1
        row.update(physical_U=upper, start=e["start"], L=cover(cells, top, upper))
    assert not staged and not pending and len(calls) == len(opt) == len(requests)
    final = physical(data, json.loads(files["fleet.json"])["routes"])
    assert abs(final["U"]-upper) < 2e-12 and abs(upper-min(w["objective"] for w in witnesses)) < 2e-12
    floor = cover(cells, top, upper)
    cert = not live(cells, upper) and abs(upper-floor) <= EPS
    result = json.loads(files["result.json"])
    zero = upper == 0
    if zero:
        y, d = final["Y"], data["target"][1:]
        assert all(v*d[0] == y[0]*s for v, s in zip(y,d))
        assert all(data["lam"]*w == 0 or v == s for v,s,w in zip(y,d,data["weights"][1:]))
        assert result["status"] == "independent_zero_optimal"
    assert cert == (result["status"] in ("optimal", "independent_zero_optimal"))
    assert result["lower_bound"] == floor and result["upper_bound"] == upper
    assert result["external_gini_tree_certificate_tolerance"] == EPS
    assert all(result["external_gini_tree_"+k] for k in
               ("global_bound_monotone", "leaf_bounds_monotone", "parent_child_coverage_valid",
                "backend_parameter_roundtrip_valid", "all_leaf_bounds_valid", "root_coverage_valid",
                "lifecycle_complete", "feasibility_consistency_gate"))
    assert result["external_gini_tree_all_relevant_leaves_closed"] == cert
    if cert:
        assert result["strict_certificate_rejection_reason"] == "none"
        assert result["strict_certificate_class"] == ("independent_zero_nonnegative_floor" if zero else
                                                     "engineering_exact_original_problem_optimal")
    ledger = [l for l in csv_rows(files["external/paper_leaf_ledger.csv"]) if l["status"] != "replaced"]
    assert len(ledger) == len(cells)
    for l in ledger:
        x = cells[l["leaf_id"]]
        assert (float(l["gamma_L"]), float(l["gamma_U"]), float(l["lower_bound"]), l["status"]) == (
            x.lo, x.hi, x.b, x.status)
        assert int(l["c6_frontier_milestone_reached"]) == (l["leaf_id"] in spent)
    return dict(arm=arm, independent_zero=zero, input=data["rel"], input_sha=inv["input_sha256"], source=inv["source"],
                PE=inv["pe_sha"], journal_entries=count, witnesses=len(witnesses), startup_U=initial,
                final=final, U=upper, L=floor, signed=upper-floor, endpoint="CERT" if cert else "OPEN",
                cells={k: vars(x) for k, x in sorted(cells.items())}, actions=actions,
                requests=history, frozen_s=frozen or None, epoch_guard=checks)


def run():
    result = {}
    for stage, selected in SAMPLES.items():
        for rid, files in read_packs(stage, selected, keep):
            result[rid] = replay(rid, files)
    assert len(result) == sum(map(len, SAMPLES.values()))
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
