"""Independent Round174 paired review. Reads archived producers without native software."""
import argparse
import ast
import csv
import hashlib
import io
import json
import math
import re
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/unified_exact_round174"
TOL = 1e-7


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def events(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def instance(path):
    header, *fields = path.read_text(encoding="utf-8-sig").splitlines()
    v, m, caps = header.split(maxsplit=2)
    ins = {"V": int(v), "M": int(m), "Q": ast.literal_eval(caps)}
    for field in fields:
        if "=" in field:
            name, value = field.split("=", 1)
            ins[name.strip()] = ast.literal_eval(value)
    return ins


def fleet_cost(routes, ins, limit, weight):
    """Replay route operations, then use the sorted-ratio form of the Gini coefficient."""
    n = ins["V"]
    inventory = list(ins["initial"])
    assert sorted(r["vehicle"] for r in routes) == list(range(ins["M"]))
    visited = set()
    for route in routes:
        nodes = route["nodes"]
        mid = nodes[1:-1]
        assert nodes[0] == nodes[-1] == 0 and len(set(mid)) == len(mid)
        assert all(1 <= s <= n and s not in visited for s in mid)
        visited.update(mid)
        ops = {x["station"]: x for x in route["operations"]}
        assert len(ops) == len(route["operations"]) and set(ops) == set(mid)
        duration = math.fsum(math.dist(ins["points"][i], ins["points"][j]) / 1.5 for i, j in zip(nodes, nodes[1:]))
        load = 0
        for station in mid:
            pickup, drop = ops[station]["pickup"], ops[station]["drop"]
            assert type(pickup) is type(drop) is int and min(pickup, drop) == 0 and pickup + drop > 0
            load += pickup - drop
            assert 0 <= load <= ins["Q"][route["vehicle"]]
            inventory[station] += drop - pickup
            duration += 60 * (pickup + drop)
        assert duration + 60 * load <= limit + TOL
    assert all(0 <= inventory[i] <= ins["capacities"][i] for i in range(1, n+1))
    ratio = [x/y for x, y in zip(inventory[1:], ins["target"][1:])]
    s = math.fsum(ratio)
    gini = math.fsum((2*i - n - 1)*r for i, r in enumerate(sorted(ratio), 1)) / (n*s) if s else 0
    penalty = math.fsum(w*abs(1-r) for w, r in zip(ins["weights"][1:], ratio))
    return gini + weight*penalty


def one(d, role, p):
    inv, rc = read(d/"invocation.json"), read(d/"completion.json")
    assert inv["run_id"] == d.name == p["run_id"] and p["argv"] == inv["argv"]
    args = dict(zip(inv["argv"][1::2], inv["argv"][2::2]))
    assert args["--threads"] == args["--mip-threads"] == "1"
    assert int(args["--gurobi-seed"]) == p["seed"] and int(args["--time-limit"]) + 6 == p["cap"]
    assert int(args["--process-wall-time-limit"]) == p["cap"] and int(args["--process-shutdown-margin"]) == 6
    assert args["--round127-mode"] == "ms2" and args["--round174-am-parent"] == p["arm"].lower()
    assert rc["rc"] == 0 and not rc["wrapper_killed"] and rc["mask_readback"] == 4
    assert abs(rc["ended_epoch"] - rc["started_epoch"] - rc["outer_s"]) < 0.01
    assert rc["outer_s"] <= p["cap"] and digest(d/"result.json") == rc["result_sha"]
    src = ROOT / role["input_path"]
    assert digest(src) == p["input_sha256"] and args["--input"].replace("\\", "/").endswith(role["input_path"])
    ins = instance(src)
    limit, weight = int(args["--T"]), float(args["--lambda"])
    assert ins["Q"] == role["Q_vector"] and ins["V"] == role["V"] and ins["M"] == role["M"]
    assert limit == role["T_seconds"] and weight == role["lambda"]
    u = fleet_cost(read(d/"fleet.json")["routes"], ins, limit, weight)
    h = fleet_cost(read(d/"primal/base/fleet.json")["routes"], ins, limit, weight)
    res = read(d/"result.json")
    assert abs(res["upper_bound"]-u) < 1e-12 and abs(h-res["initial_heuristic_UB"]) < 1e-12
    ext = d/"external"
    pieces = [r for r in rows(ext/"paper_leaf_ledger.csv") if r["status"] != "replaced"]
    end = 0.
    for piece in sorted(pieces, key=lambda v: float(v["gamma_L"])):
        assert float(piece["gamma_L"]) <= end
        end = max(end, float(piece["gamma_U"]))
    assert end >= min(u, (ins["V"]-1)/ins["V"]) - TOL
    floor = min([u] + [float(r["lower_bound"]) for r in pieces])
    active = [r for r in pieces if r["status"] == "open" and min(u-float(r["gamma_L"]), u-float(r["lower_bound"])) > TOL]
    cert = not active and abs(u-floor) <= TOL
    assert cert == res["strict_certified_original_problem"] and abs(floor-res["lower_bound"]) < 1e-12
    log = rows(ext/"paper_optimize_ledger.csv")
    obs = events(ext/"round174_events.jsonl")
    req = [e for e in obs if e["event"] == "request"]
    ret = [e for e in obs if e["event"] == "return"]
    assert len(req) == len(ret) == len(log)
    calls, cursors = [], Counter()
    for i, (q, r, opt) in enumerate(zip(req, ret, log), 1):
        assert i == r["call"] and r["Work"] == float(opt["work"]) and opt["native_status"] == r["status"]
        assert digest(ext/"models"/q["model_file"]) == opt["model_sha256"] == q["model_sha"]
        native = ext/"native_logs"/q["log"]
        fingerprints = re.findall(r"Model fingerprint: (0x[0-9a-f]+)", native.read_text(encoding="utf-8"))
        fp = fingerprints[cursors[native]]
        cursors[native] += 1
        vector = None
        if q["kind"] != "LP":
            start = read(native.with_name(native.name+".round68.start.json"))
            assert start["model_sha256"] == q["model_sha"] and start["submitted"] == bool(r["start_submitted"])
            if start["submitted"]:
                csv_file = native.with_name(native.name+".round68.start.values.csv")
                assert start["readback_valid"] and start["rows_valid"] and start["objective_valid"]
                assert all(float(x["value"]) == float(x["readback"]) for x in rows(csv_file))
                vector = digest(csv_file)
        calls.append(dict(q=q, r=r, fp=fp, vector=vector))
    child = []
    for trace in (ext/"native_logs").glob("*.round174.jsonl"):
        launch, *cross = events(trace)
        assert launch["read_rc"] == 0 and launch["BestBdStop"] >= 1e100 and launch["BestObjStop"] <= -1e100 and launch["Cutoff"] >= 1e100
        child.append((launch, cross[0] if cross else {}))
    regs = [e for e in obs if e["event"] == "am_retain"]
    global_trace = rows(ext/"global_bound_trace.csv")
    return dict(position=p["position"], group=p["block"], arm=p["arm"], role=p["role"], seed=p["seed"], cap=p["cap"],
        start=rc["started_epoch"], end=rc["ended_epoch"], sec=rc["outer_s"], U=u, L=floor, cert=cert,
        work=sum(float(x["work"]) for x in log), nodes=sum(int(float(x["nodes"])) for x in log),
        n_lp=sum(x["solve_kind"]=="LP" for x in log), n_mip=sum(x["solve_kind"]!="LP" for x in log),
        lp_s=sum(float(x["solver_runtime"]) for x in log if x["solve_kind"]=="LP"),
        mip_s=sum(float(x["solver_runtime"]) for x in log if x["solve_kind"]!="LP"),
        h=h, H_fleet=digest(d/"primal/base/fleet.json"), H_orders=digest(d/"primal/base/initial_random_orders.txt"),
        calls=calls, reg=regs, child=child, targets=rows(ext/"native_target_ledger.csv"),
        peak=max(int(r["open_relevant_leaf_count"]) for r in global_trace), n_active=len(active))


def signature(c):
    q = c["q"]
    return (q["leaf"], q["epoch"], q["lo"], q["hi"], q["cutoff"], q["model_sha"], c["fp"], c["vector"])


def paired(b, x):
    assert b["h"] == x["h"] and b["H_fleet"] == x["H_fleet"] and b["H_orders"] == x["H_orders"]
    assert b["cap"] == x["cap"] and b["seed"] == x["seed"] and len(b["reg"]) == len(x["reg"])
    if x["reg"]:
        br, xr = b["reg"][0], x["reg"][0]
        for key in ("parent", "left", "right", "leaf", "U", "old_target", "before", "next_used", "score"):
            assert xr[key] == br[key]
        k = sum(c["q"]["process_s"] < xr["process_s"] for c in x["calls"])
        assert signature(b["calls"][k]) == signature(x["calls"][k])
    else:
        k = len(b["calls"])
        assert k == len(x["calls"])
    for bc, xc in zip(b["calls"][:k], x["calls"][:k]):
        assert signature(bc) == signature(xc) and bc["q"]["kind"] == xc["q"]["kind"]
        if "TIME_LIMIT" not in (bc["r"]["status"], xc["r"]["status"]):
            assert (bc["r"]["status"], bc["r"]["lp_obj"], bc["r"]["Work"]) == (
                xc["r"]["status"], xc["r"]["lp_obj"], xc["r"]["Work"])
    if x["arm"] == "E":
        (bl, bm), = b["child"]
        (xl, xm), = x["child"]
        assert bl["target"] == xl["target"] and bl["shadow"] == 0 and xl["shadow"] == 1
        for key in ("qualified_bound", "raw_bound", "Work", "nodes", "solution_count", "native_U", "physical_U"):
            assert bm[key] == xm[key]
        assert bm["termination_requested"] == 1 and xm["termination_requested"] == 0
    d_u, d_l = x["U"]-b["U"], x["L"]-b["L"]
    return dict(B=b["position"], X=x["position"], role=x["role"], seed=x["seed"], arm=x["arm"],
        d_U=d_u, d_L=d_l, d_gap=d_u-d_l, d_Work=x["work"]-b["work"],
        d_cert_s=x["sec"]-b["sec"] if x["cert"] and b["cert"] else None)


def reconstruct(raw):
    matrix = read(OUT/"matrix_frozen.json")
    arms = [one(raw/p["run_id"], matrix["inputs"][p["role"]], p) for p in matrix["positions"]]
    assert all(prev["end"] <= nxt["start"] for prev, nxt in zip(arms, arms[1:]))
    pairs = [paired(b, x) for b in arms if b["arm"] == "B" for x in arms if x["group"] == b["group"] and x["arm"] != "B"]
    totals = {k: sum(r[k] for r in arms) for k in ("cap","sec","n_lp","n_mip","lp_s","mip_s","nodes","work","cert")}
    assert len(arms) == 23 and len(pairs) == 13
    return arms, pairs, totals


def compare_delivery(arms, pairs, totals):
    stored = {(r["role"],int(r["seed"]),r["comparison"][0]):r for r in rows(OUT/"pairs.csv")}
    assert len(stored) == len(pairs)
    for p in pairs:
        other = stored[p["role"],p["seed"],p["arm"]]
        for a,b in (("d_U","d_U"),("d_L","d_L"),("d_gap","d_abs_gap"),("d_Work","d_Work"),("d_cert_s","d_T")):
            if p[a] is None:
                assert other[b] == ""
            else:
                assert abs(p[a]-float(other[b])) < 1e-10
        assert other["prefix_equal"] == "True"
    table = rows(OUT/"arms.csv")
    assert len(table) == len(arms)
    for x, r in zip(arms, table):
        assert (r["state"] == "CERT") == x["cert"]
        assert abs(x["U"]-float(r["U"])) < 1e-12 and abs(x["L"]-float(r["L"])) < 1e-12
        assert x["peak"] == int(r["peak_schedulable"])
    costs = read(OUT/"costs.json")["formal"]
    for a,b in (("sec","outer_s"),("cap","cap"),("n_lp","LP"),("n_mip","MIP"),("lp_s","LP_s"),
                ("mip_s","MIP_s"),("nodes","nodes"),("work","Work"),("cert","CERT")):
        assert abs(totals[a]-costs[b]) < 1e-8


def compare_master(arms):
    base = "2008ac321bf38bb6f221810f498af67648a6ba29"
    path = "results/benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv"
    def previous(filename):
        return subprocess.check_output(["git","show",base+":"+filename], cwd=ROOT)
    old_bytes = previous(path)
    assert hashlib.sha256(old_bytes).hexdigest() == "0487ebaf90274f85a7cd94358215a701825f328c954a8de235fd5e58633989dc"
    new_bytes = (ROOT/path).read_bytes()
    assert new_bytes.startswith(old_bytes)
    parse = lambda b: list(csv.reader(io.StringIO(b.decode("utf-8-sig"))))
    old, new = parse(old_bytes), parse(new_bytes)
    assert len(old)==133 and len(new)==136 and {len(r) for r in new}=={28}
    matrix = read(OUT/"matrix_frozen.json")
    appended = []
    for b in (a for a in arms if a["arm"] == "B"):
        cfg = matrix["inputs"][b["role"]]
        key = (cfg["V"],cfg["M"],cfg["T_seconds"],cfg["lambda"],b["seed"],1,b["cap"])
        def same_config(r):
            return (int(r[1]),int(r[2]),int(r[7]),float(r[8]),int(r[10]),int(r[11]),int(r[13])) == key
        by_physical_hash = []
        for r in filter(same_config, old[1:]):
            provenance = r[27].split("/results/")[1]
            roles = json.loads(previous("results/"+provenance))["roles"]
            origin = next(h for h in roles if h["id"] == r[0])
            if origin["input_sha256"] == cfg["input_sha256"]:
                assert origin["Q_vector"] == cfg["Q_vector"]
                by_physical_hash.append(r[0])
        if by_physical_hash:
            assert by_physical_hash == [b["role"]]
            continue
        r, = [r for r in new[len(old):] if same_config(r) and r[0] == b["role"]]
        assert r[11:13] == ["1","174"] and r[20:24] == ["","","",""] and r[24] == "N/A" and "N/A-P" in r[25]
        assert abs(float(r[17])-b["L"]) < 1e-12 and abs(float(r[18])-b["U"]) < 1e-12
        if b["cert"]:
            assert abs(float(r[15])-b["sec"]) < 1e-12 and r[16] == ""
        else:
            assert r[15] == "" and abs(float(r[16])-100*(b["U"]-b["L"])/b["U"]) < 1e-11
        appended.append(b["position"])
    assert appended == [5,19,23]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--master", action="store_true", help="Also verify the master against its R173 Git base")
    args = parser.parse_args()
    runs, comparisons, counts = reconstruct(args.raw)
    print(json.dumps({"costs":counts,"pairs":comparisons},indent=2))
    compare_delivery(runs,comparisons,counts)
    if args.master:
        compare_master(runs)
    print("Independent endpoint, common-prefix, pair and cost reconstruction passed.")
