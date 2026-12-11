"""Independently replay the Round174 proof review from restored native files."""
import argparse
import ast
import csv
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/unified_exact_round174"
TOL = 1e-7
QUALITY_FIELDS = ("ObjBoundC", "ObjVal", "ConstrVio", "BoundVio", "IntVio", "DualVio")
NUMBER = r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
TERM = re.compile(r"([+-]?)\s*(?:(" + NUMBER + r")\s+)?([A-Za-z_]\w*)")


def read(path):
    return json.loads(path.read_bytes())


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def json_lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def journal(directory, limit=math.inf):
    records = []
    for sequence in itertools.count(1):
        receipt = directory / "journal" / f"event_{sequence}.commit"
        if not receipt.exists():
            break
        schema, serial, at, size, expected = receipt.read_text("ascii").split()
        now = float(at)
        if now > limit:
            break
        data = receipt.with_suffix(".json").read_bytes()
        event = json.loads(data)
        assert schema == "NEJ1" and int(serial) == sequence == event["sequence"]
        assert len(data) == int(size) and digest(data) == expected
        assert not records or records[-1]["t"] <= now
        assert event["kind"] not in ("failure", "source_rejected", "not_started")
        records.append(dict(event, t=now))
    return records


def input_data(role):
    relative = Path(role["input_path"])
    path = (ROOT / relative).resolve()
    assert not relative.is_absolute() and path.is_relative_to(ROOT)
    data = path.read_bytes()
    assert digest(data) == role["input_sha256"]
    header, *body = data.decode("utf-8-sig").splitlines()
    stations, vehicles, capacities = header.split(maxsplit=2)
    assert int(stations) == role["V"] and int(vehicles) == role["M"]
    assert ast.literal_eval(capacities) == role["Q_vector"]
    values = {}
    for line in body:
        name, _, value = line.partition("=")
        if name.strip() in ("initial", "target", "capacities", "points", "weights"):
            values[name.strip()] = ast.literal_eval(value.strip())
    if abs(max(values["weights"][1:]) - 10) < 1e-6:
        values["weights"] = [w / 10 for w in values["weights"]]
    return dict(role, **values)


def terms(expression):
    coefficients = {}
    end = 0
    for match in TERM.finditer(expression):
        assert not expression[end:match.start()].strip()
        sign, value, variable = match.groups()
        assert variable not in coefficients
        coefficients[variable] = (-1 if sign == "-" else 1) * float(value or 1)
        end = match.end()
    assert not expression[end:].strip()
    return coefficients


def check_saved_model(path, request, instance):
    v = instance["V"]
    lo, hi = request["lo"], request["hi"]
    objective = {"G": 1.0}
    for i, weight in enumerate(instance["weights"][1:], 1):
        objective[f"e_{i}"] = weight * instance["lambda"]
    model = path.read_text(encoding="utf-8").splitlines()
    objective_line, = [line for line in model if line.strip().startswith("obj:")]
    assert terms(objective_line.split(":", 1)[1]) == objective
    bounds, = [line.split() for line in model if " <= G <= " in line]
    assert (float(bounds[0]), float(bounds[4])) == (lo, hi)

    differences = {f"h_{i}_{j}": 1.0 for i in range(1, v + 1) for j in range(i + 1, v + 1)}
    expected_intervals = {}
    for sense, endpoint in ((">=", lo), ("<=", hi)):
        coefficients = differences.copy()
        if endpoint:
            coefficients.update({f"r_{i}": -v * endpoint for i in range(1, v + 1)})
        expected_intervals[sense] = coefficients
    has_cutoff = False
    verified_intervals = set()
    for line in model:
        parts = line.partition(":")[2].strip().rsplit(" ", 2)
        if len(parts) != 3:
            continue
        expression, sense, rhs = parts
        if expression.startswith("G + ") and sense == "<=" and float(rhs) == request["cutoff"]:
            has_cutoff |= terms(expression) == objective
        if sense in expected_intervals and rhs == "0" and expression.startswith("h_") and "h_1_2 " in expression:
            if terms(expression) == expected_intervals[sense]:
                verified_intervals.add(sense)
    assert has_cutoff and verified_intervals == {">=", "<="}


def physical(instance, options, witness):
    assert float(options["--lambda"]) == instance["lambda"]
    assert float(options["--T"]) == instance["T_seconds"]
    assert int(options["--pickup-time"]) == instance["pickup_seconds"]
    assert int(options["--drop-time"]) == instance["drop_seconds"]
    inventory = instance["initial"].copy()
    xy = instance["points"]
    served = set()
    maximum_duration = 0
    assert sorted(route["vehicle"] for route in witness["routes"]) == list(range(instance["M"]))
    for route in witness["routes"]:
        path = route["nodes"]
        moves = {}
        for operation in route["operations"]:
            if isinstance(operation, dict):
                station, take, give = (operation[k] for k in ("station", "pickup", "drop"))
            else:
                station, take, give = operation
            assert station not in moves
            assert type(take) is int and type(give) is int
            assert take >= 0 and give >= 0 and (take == 0) != (give == 0)
            moves[station] = (take, give)
        assert path[0] == path[-1] == 0 and len(path[1:-1]) == len(moves)
        assert set(path[1:-1]) == set(moves)
        duration = sum(math.dist(xy[a], xy[b]) / 1.5 for a, b in zip(path, path[1:]))
        load = 0
        for station in path[1:-1]:
            assert 1 <= station <= instance["V"] and station not in served
            served.add(station)
            take, give = moves[station]
            load += take - give
            inventory[station] += give - take
            assert 0 <= load <= instance["Q_vector"][route["vehicle"]]
            assert 0 <= inventory[station] <= instance["capacities"][station]
            duration += instance["pickup_seconds"] * take + instance["drop_seconds"] * give
        duration += instance["drop_seconds"] * load
        maximum_duration = max(maximum_duration, duration)
    assert maximum_duration <= instance["T_seconds"] + TOL
    ratios = [Fraction(y, target) for y, target in zip(inventory[1:], instance["target"][1:])]
    total = sum(ratios)
    spread = sum(abs(a - b) for a, b in itertools.combinations(ratios, 2))
    gini = spread / (instance["V"] * total) if total else Fraction(0)
    penalty = sum(abs(r - 1) * Fraction(str(w)) for r, w in zip(ratios, instance["weights"][1:]))
    objective = gini + Fraction(options["--lambda"]) * penalty
    assert abs(float(objective) - witness["objective"]) < 1e-12
    return dict(G=float(gini), P=float(penalty), F=float(objective), max_duration_s=maximum_duration)


def check_paid_lp(directory, proof, request, returned, journal_records):
    call = proof["call"]
    batch = [e for e in journal_records if e.get("call") == call]
    scope, = [e for e in batch if e["kind"] == "call"]
    receipt, = [e for e in batch if e["kind"] == "returned"]
    quality, = [e for e in batch if e["kind"] == "native_quality"]
    bound, = [e for e in batch if e["kind"] == "bound" and e["local_available"] and not e["inconsistent"]]
    assert proof["valid"] and request["kind"] == "LP" and returned["call"] == call
    assert returned["status"] == "OPTIMAL" and returned["attempted"] and returned["rc"] == 0
    assert receipt["return_code"] == 0 and quality["native_status"] == 2 and quality["solution_count"] > 0
    assert scope["leaf"] == request["leaf"] == proof["leaf"]
    assert (scope["lower_g"], scope["upper_g"], scope["cutoff"]) == (proof["lo"], proof["hi"], proof["cutoff"])
    assert request["epoch"] == proof["epoch"]
    assert (request["lo"], request["hi"], request["cutoff"]) == (proof["lo"], proof["hi"], proof["cutoff"])
    assert scope["native_preconditions"] and scope["settings"]["read_return_code"] == 0
    assert all(scope["settings"][k] == v for k, v in scope["settings"]["expected"].items())
    path = directory / "external/models" / request["model_file"]
    assert path.name == f"{proof['leaf']}_epoch_{proof['epoch']}_generation_{proof['generation']}.lp"
    assert scope["model_sha256"] == request["model_sha"] == proof["sha"] == digest(path.read_bytes())
    assert returned["ObjBoundC"] == returned["lp_obj"] == bound["native_bound"] == proof["raw"]
    assert min(returned["ObjBoundC"], proof["cutoff"]) == proof["qualified"] == bound["local_bound"]
    assert receipt["t"] <= quality["t"] <= bound["t"] <= returned["process_s"]
    native = (directory / "external/native_logs" / request["log"]).read_text(encoding="utf-8")
    optimum, = re.findall(r"^Optimal objective\s+(\S+)", native, re.M)
    assert abs(float(optimum) - proof["raw"]) <= 1e-8
    return all(quality[name] is None for name in QUALITY_FIELDS)


def credit_cover(directory, registration, events, instance, corrections, published):
    certified = journal(directory, registration["process_s"])
    requests = [e for e in events if e["event"] == "request"]
    returns = [e for e in events if e["event"] == "return"]
    parent, left, right = (registration[k] for k in ("parent", "left", "right"))
    paid = (parent, left, right)
    assert len({s["call"] for s in paid}) == 3
    assert parent["lo"] == left["lo"] < left["hi"] == right["lo"] < right["hi"] == parent["hi"]
    assert parent["epoch"] == left["epoch"] == right["epoch"]
    assert parent["cutoff"] == left["cutoff"] == right["cutoff"] == registration["U"]
    missing_quality = 0
    for source in paid:
        index = source["call"] - 1
        missing_quality += check_paid_lp(directory, source, requests[index], returns[index], certified)
        assert returns[index]["process_s"] <= registration["process_s"]
        if directory.name.startswith("07_"):
            check_saved_model(directory / "external/models" / requests[index]["model_file"], requests[index], instance)
    floor = max(registration["before"], min(registration["U"], left["qualified"], right["qualified"]))
    assert floor == registration["floor"]
    schedulable = [p for p in registration["leaves"] if p["status"] in ("open", "invalid")
                   and p["lo"] < p["c"] - TOL and p["b"] < p["c"] - TOL]
    sole, = schedulable
    assert sole["id"] == registration["leaf"] and sole["b"] == floor
    following = next(e for e in requests if e["process_s"] >= registration["process_s"])
    assert following["leaf"] == sole["id"] and following["kind"] == "terminal" and following["target"] is None

    old, = [r for r in csv_rows(directory / "external/global_bound_trace.csv") if r["event_type"] == "paid_child_cover"]
    corrected = corrections[directory.name]
    assert old["active_leaf"] == corrected["leaf"] == sole["id"]
    assert int(old["open_relevant_leaf_count"]) == 1
    assert float(old["active_leaf_valid_lower_bound"]) == float(old["other_open_leaf_min_valid_lower_bound"]) == floor
    assert float(old["valid_global_lower_bound"]) == registration["scheduler_L"] == floor
    assert float(corrected["raw_legacy_other"]) == float(corrected["active_floor"]) == float(corrected["qualified_global_L"]) == floor
    assert corrected["legacy_other_matches"] == "False"
    for row in (published[directory.name], corrected):
        assert json.loads(row["other_schedulable"]) == [] and row["other_lower_min"] == ""
    return floor, missing_quality


def check_endpoint(directory, events, registration, floor, instance, options):
    result = read(directory / "result.json")
    final_call = events[-1]
    assert final_call["event"] == "return" and final_call["qualified_return"] == final_call["ObjBoundC"]
    fleet = physical(instance, options, result)
    cutoff = registration["U"]
    complete_journal = journal(directory)
    if directory.name.startswith("07_"):
        root_call, = [e for e in complete_journal if e["kind"] == "call" and e["call"] == 1]
        assert len(registration["leaves"]) == 1
        assert registration["left"]["lo"] == 0 and registration["right"]["hi"] == cutoff < root_call["gmax"]
        assert final_call["status"] == "TIME_LIMIT" and not result["strict_certified_original_problem"]
        initial = physical(instance, options, read(directory / "external/initial_witness.json"))
        assert abs(initial["F"] - cutoff) < 1e-12
        final_floor = min(cutoff, max(floor, min(cutoff, final_call["ObjBoundC"])))
        assert final_floor == result["lower_bound"] and fleet["F"] - final_floor > TOL
        return dict(initial=initial, final=fleet, registered_L=floor, final_L=final_floor)
    scopes = {e["call"]: e for e in complete_journal if e["kind"] == "call"}
    empty = {scopes[e["call"]]["leaf"]: scopes[e["call"]] for e in complete_journal
             if e["kind"] == "native_infeasible" and e["qualified"]}
    assert len(empty) == 3
    pieces = sorted(registration["leaves"], key=lambda p: p["lo"])
    assert pieces[0]["lo"] == 0 and pieces[-1]["hi"] == cutoff
    assert all(a["hi"] == b["lo"] for a, b in zip(pieces, pieces[1:]))
    for piece in pieces:
        if piece["id"] in empty:
            scope = empty[piece["id"]]
            assert piece["status"] == "empty" and scope["cutoff"] == piece["b"] == cutoff
            assert (scope["lower_g"], scope["upper_g"]) == (piece["lo"], piece["hi"])
    assert min(p["b"] for p in pieces) == floor
    assert final_call["status"] == "OPTIMAL" and final_call["ObjBoundC"] == result["lower_bound"]
    assert result["strict_certified_original_problem"] and abs(fleet["F"] - result["lower_bound"]) <= TOL
    return dict(final=fleet, registered_L=floor, final_L=result["lower_bound"], empty_siblings=sorted(empty))


def target_evidence(directory):
    filename, = (directory / "external/native_logs").glob("*.round174.jsonl")
    launch, crossing = json_lines(filename)
    assert launch["read_rc"] == 0 and launch["BestBdStop"] >= 1e100
    assert launch["BestObjStop"] <= -1e100 and launch["Cutoff"] >= 1e100
    events = json_lines(directory / "external/round174_events.jsonl")
    call = crossing["call"]
    requests = [e for e in events if e["event"] == "request"][:call]
    returns = [e for e in events if e["event"] == "return"][:call-1]
    assert call == 4 and requests[-1]["kind"] == "target"
    scopes = [(e["kind"], e["lo"], e["hi"], e["cutoff"], e["model_sha"]) for e in requests]
    lps = [(e["lp_obj"], e["ObjBoundC"], e["Work"]) for e in returns]
    start = directory / "external/native_logs" / (requests[-1]["log"] + ".round68.start.values.csv")
    prefix = (scopes, lps, digest(start.read_bytes()), digest((directory / "external/initial_witness.json").read_bytes()))
    return launch, crossing, prefix


def check_pair(baseline, continuous):
    launch_b, mark_b, prefix_b = target_evidence(baseline)
    launch_e, mark_e, prefix_e = target_evidence(continuous)
    assert prefix_b == prefix_e and launch_b["target"] == launch_e["target"]
    assert launch_b["shadow"] == 0 and launch_e["shadow"] == 1
    fields = ("call", "raw_bound", "qualified_bound", "Work", "nodes", "solution_count", "native_U", "physical_U")
    assert all(mark_b[k] == mark_e[k] for k in fields)
    assert mark_b["termination_requested"] == 1 and mark_e["termination_requested"] == 0
    after = [e for e in journal(continuous) if e["kind"] == "witness" and e["call"] == mark_e["call"]
             and e["t"] > mark_e["process_s"] and e["improving"]]
    return dict(bound=mark_e["qualified_bound"], Work=mark_e["Work"], nodes=mark_e["nodes"],
                solutions=mark_e["solution_count"], subsequent_verified_improvements=len(after))


def verify(raw):
    matrix = read(OUT / "matrix_frozen.json")
    instances = {name: input_data(role) for name, role in matrix["inputs"].items()}
    positions = matrix["positions"]
    assert len(positions) == 23 and all((raw / p["run_id"] / "completion.json").is_file() for p in positions)
    corrections = {r["run"]: r for r in csv_rows(OUT / "credit_trace_reconciliation.csv")}
    published = {r["run"]: r for r in csv_rows(OUT / "events.csv") if r["registered"] == "1"}
    floors, endpoints, pairs = {}, {}, {}
    missing_quality = 0
    for position in positions:
        directory = raw / position["run_id"]
        if position["arm"] == "E":
            baseline, = [p for p in positions if p["block"] == position["block"] and p["arm"] == "B"]
            pairs[directory.name] = check_pair(raw / baseline["run_id"], directory)
        if position["arm"] != "S":
            continue
        events = json_lines(directory / "external/round174_events.jsonl")
        invocation = read(directory / "invocation.json")
        instance = instances[position["role"]]
        assert invocation["input_sha256"] == position["input_sha256"] == instance["input_sha256"]
        for event in events:
            if event["event"] == "am_retain" and event["registered"]:
                floor, absent = credit_cover(directory, event, events, instance, corrections, published)
                assert directory.name not in floors
                floors[directory.name] = floor
                missing_quality += absent
                if position["position"] in (4, 7):
                    endpoints[directory.name] = check_endpoint(directory, events, event, floor, instance, invocation["effective_arguments"])
    assert len(floors) == 8 and floors.keys() == corrections.keys() == published.keys()
    assert len(endpoints) == 2 and len(pairs) == 3 and missing_quality == 24
    return dict(registered_floors=floors, paid_LPs=3*len(floors), post_restoration_quality_unavailable=missing_quality,
                endpoints=endpoints, matched_E_callbacks=pairs, solver_starts=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True, help="unpacked Round174 producer directories")
    args = parser.parse_args()
    print(json.dumps(verify(args.raw.resolve()), indent=2, allow_nan=False))
