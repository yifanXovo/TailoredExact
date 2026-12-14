"""I2.1 offline proof audit. Reads the tracked packs. No solver, network or build."""
import argparse
from collections import Counter, defaultdict
import json
import math

from evidence import HERE, ROUND, EPS, instance
import fixtures
import matrix
import readback


def margins(controllers):
    """Nearest duration boundary for every ordered pair and q in the observed inputs."""
    archive = {}
    for area in readback.SAMPLES:
        rows = json.loads((ROUND / area / "matrix.json").read_bytes())["positions"]
        for row in rows:
            name = row["run_id"]
            if name not in controllers:
                continue
            data = instance(row)
            assert controllers[name]["input_sha"] == row["input_sha256"]
            key = data["rel"]+" @ "+str(data["T"])
            if key in archive:
                continue
            t = data["t"]
            def offsets():
                for i in range(1,len(t)):
                    for j in range(1,len(t)):
                        if i != j:
                            for q in range(1,max(data["Q"])+1):
                                extra = math.fsum([t[0][i],t[i][j],t[j][0],120*q,-data["T"]])
                                yield abs(extra), i, j, q, extra
            distance, i, j, q, extra = min(offsets())
            assert distance > 1.01e-7
            archive[key] = dict(station_i=i, station_j=j, q=q, seconds_above_limit=extra)
    return archive


def summarize(controllers):
    stages = defaultdict(Counter)
    statuses, optional, actions, targets = Counter(), Counter(), Counter(), Counter()
    endpoints, samples = {}, {}
    examples = {"I_005", "III_006", "IV_033", "IV_034", "IV_021", "IV_030",
                "IVguard_002", "IVguard_003"}
    for rid, record in sorted(controllers.items()):
        area, no, _ = rid.split("_", 2)
        if area+"_"+no in examples:
            samples[rid] = record
        st = stages[area]
        st["arms"] += 1
        st[record["endpoint"]] += 1
        st["exact_zero"] += int(record["independent_zero"])
        st["journal_entries"] += record["journal_entries"]
        st["witnesses"] += record["witnesses"]
        st["requests"] += len(record["requests"])
        st["first_epoch_vectors"] += len(record["epoch_guard"])
        for r in record["requests"]:
            statuses[r["kind"]+" "+r["status"]] += 1
            if r["kind"] == "target":
                marker = "no crossing" if "crossing_nodes" not in r else (
                    "at node zero" if r["crossing_nodes"] == 0 else "after node zero")
                targets[" ".join([r["target_role"], record["arm"], marker])] += 1
            kind = "LP" if r["kind"] == "LP" else "MIP"
            group = "positive_count" if r["sol_count"] else "zero_count"
            optional[" ".join([kind,group,*r["reported"]])] += 1
        for a in record["actions"]:
            key = a["decision"]
            if key == "retain":
                key += " registered" if a["registered"] else " unregistered"
            actions[key] += 1
        endpoints[rid] = {k:record[k] for k in ("endpoint","U","L","signed","independent_zero")}
        endpoints[rid].update(requests=len(record["requests"]), cells=len(record["cells"]),
                              witnesses=record["witnesses"])
    assert len(samples) == len(examples)
    total = Counter()
    for stage in stages.values():
        total.update(stage)
    total["positive_CERT"] = total["CERT"]-total["exact_zero"]
    assert all(0 <= v["signed"] <= EPS for v in endpoints.values() if v["endpoint"] == "CERT")
    return dict(totals=total, stages=dict(stages), statuses=statuses, quality_fields=optional,
                targets=targets, decisions=actions, endpoints=endpoints, samples=samples)


def compare(ref, actual, path=""):
    """Allow only minor platform variation in the human-readable float summaries."""
    if isinstance(ref, dict):
        assert ref.keys() == actual.keys(), path
        for k in ref:
            compare(ref[k], actual[k], path+"/"+str(k))
    elif isinstance(ref, list):
        assert len(ref) == len(actual), path
        for i, value in enumerate(ref):
            compare(value, actual[i], path+"/"+str(i))
    elif isinstance(ref, float):
        assert math.isclose(ref, actual, rel_tol=1e-12, abs_tol=1e-11), (path,ref,actual)
    else:
        assert ref == actual, (path,ref,actual)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate review_checks.json in this directory")
    args = parser.parse_args()
    controllers = readback.run()
    counts = summarize(controllers)
    print("Replayed", counts["totals"]["arms"], "GI runs", flush=True)
    static = matrix.run(controllers)
    print("Inspected", len(static["models"]), "LP scopes", flush=True)
    checks = dict(replay=counts, matrices=static, travel=margins(controllers), fixtures=fixtures.run())
    path = HERE / "review_checks.json"
    if args.write:
        path.write_bytes((json.dumps(checks, indent=2, sort_keys=True, allow_nan=False)+"\n").encode("utf8"))
        print("Recorded", path.name)
    else:
        compare(json.loads(path.read_bytes()), checks)
        print("Verified", path.name, "with no solver calls")


if __name__ == "__main__":
    main()
