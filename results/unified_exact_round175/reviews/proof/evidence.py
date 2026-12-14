"""Small, read-only reader for raw R175 carriers. Python 3.10+, stdlib only."""
from ast import literal_eval
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import csv
import gzip
import hashlib
import io
import itertools
import json
import math
import re
import tarfile

HERE = Path(__file__).resolve().parent
ROUND = HERE.parents[1]
ROOT = ROUND.parents[1]
EPS = 1e-7
if not __debug__:
    raise RuntimeError("Run without -O. Assertions are evidence checks.")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def csv_rows(data):
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig")))


def read_packs(stage, selection, keep):
    """Use only local block aliases. Never extract or execute a member."""
    folder = ROUND / "artifacts" / stage
    meta = json.loads((folder / "manifest.json").read_bytes())
    assert meta["matrix_sha"] == digest((ROUND / stage / "matrix.json").read_bytes())
    index = (folder / "members.csv.gz").read_bytes()
    assert meta["index_sha"] == digest(index)
    lookup = defaultdict(lambda: defaultdict(list))
    prefixes = tuple(f"{stage}_{i:03d}_" for i in selection)
    for row in csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(index)), encoding='utf-8-sig')):
        rid = row["run"]
        if not rid.startswith(prefixes):
            continue
        prefix = stage + "/" + rid + "/"
        assert row["path"].startswith(prefix)
        rel = row["path"][len(prefix):]
        if keep(rel):
            lookup[row["pack"]][row["payload"]].append((rid, rel, row["sha256"], int(row["bytes"])))
    assert lookup
    for name, expected in sorted(lookup.items()):
        pack = next(x for x in meta["packs"] if x["name"] == name)
        file = folder / name
        assert digest(file.read_bytes()) == pack["sha256"]
        found = defaultdict(dict)
        with tarfile.open(file, "r:xz") as archive:
            for member in archive:
                aliases = expected.pop(member.name, None)
                if aliases is None:
                    continue
                assert member.isfile()
                data = archive.extractfile(member).read()
                key = digest(data)
                for rid, rel, key_expected, size in aliases:
                    assert (key, len(data)) == (key_expected, size)
                    assert rel not in found[rid]
                    found[rid][rel] = data
        assert not expected
        for rid, files in sorted(found.items()):
            inv = json.loads(files["invocation.json"])
            end = json.loads(files["completion.json"])
            assert inv["run_id"] == rid and end["rc"] == 0 and not end["wrapper_killed"]
            assert end["mask_readback"] == 4 and end["invocation_sha"] == digest(files["invocation.json"])
            assert end["result_sha"] == digest(files["result.json"])
            build = json.loads((ROUND / stage / "build.json").read_bytes())
            assert build["pe_sha"] == inv["pe_sha"] and build["source"] == inv["source"]
            assert build["dll_sha"] == inv["dll_sha"] == end["loaded_sha"]
            yield rid, files


def instance(inv):
    args = inv["argv"]
    option = lambda k: args[args.index("--" + k) + 1]
    rel = option("input").replace("\\", "/").split("/worktrees/round175/")[-1]
    path = (ROOT / rel).resolve()
    assert ROOT in path.parents and digest(path.read_bytes()) == inv["input_sha256"]
    text = path.read_text(encoding="utf-8-sig").splitlines()
    header = text[0].split(None, 2)
    n, m = map(int, header[:2])
    values = {k.strip(): literal_eval(v.strip()) for k, v in
              (line.split("=", 1) for line in text[1:] if "=" in line and not line.startswith("distances"))}
    values.update(Q=literal_eval(header[-1]), n=n, m=m, T=float(option("T")),
                  lam=float(option("lambda")), rel=rel)
    assert len(values["Q"]) == m and all(len(values[k]) == n+1
        for k in ("initial", "target", "capacities", "points", "weights"))
    assert min(values["target"][1:]) > 0 and min(values["weights"]) >= 0
    assert values["lam"] >= 0 and values["T"] == inv["T"]
    if inv["stage"] != "II":
        assert float(option("pickup-time")) == float(option("drop-time")) == 60
    points = values["points"]
    values["t"] = [[math.dist(a, b)/1.5 for b in points] for a in points]
    return values


def physical(ins, routes):
    """Reconstruct a solution from the sequence of nodes. Operation lists can be unordered."""
    n = ins["n"]
    inventory = ins["initial"][:]
    seen, trucks = set(), set()
    duration, returning, peaks = [], [], []
    for route in sorted(routes, key=lambda r: r["vehicle"]):
        k, stops = route["vehicle"], route["nodes"]
        assert 0 <= k < ins["m"] and k not in trucks
        trucks.add(k)
        assert stops[0] == stops[-1] == 0
        ops = {o["station"]: o for o in route["operations"]}
        assert len(ops) == len(route["operations"]) and set(ops) == set(stops[1:-1])
        a = b = peak = 0
        for i in stops[1:-1]:
            assert 0 < i <= n and i not in seen
            seen.add(i)
            p, d = ops[i]["pickup"], ops[i]["drop"]
            assert type(p) is type(d) is int and min(p, d) == 0 and max(p, d) > 0
            a += p
            b += d
            assert 0 <= a-b <= ins["Q"][k]
            peak = max(peak, a-b)
            inventory[i] += d-p
            assert 0 <= inventory[i] <= ins["capacities"][i]
        t = math.fsum(ins["t"][i][j] for i, j in zip(stops, stops[1:])) + 60*(a+b) + 60*(a-b)
        assert t <= ins["T"] + 1e-7
        duration.append(t)
        returning.append(a-b)
        peaks.append(peak)
    assert sum(returning) == sum(ins["initial"]) - sum(inventory)
    ratio = [F(y, d) for y, d in zip(inventory[1:], ins["target"][1:])]
    den = n*sum(ratio)
    g = sum(abs(u-v) for u, v in itertools.combinations(ratio, 2))/den if den else F(0)
    p = sum(F(w)*abs(r-1) for w, r in zip(ins["weights"][1:], ratio))
    f = g + F(ins["lam"])*p
    return dict(G=float(g), P=float(p), U=float(f), Y=inventory[1:], duration=duration,
                return_load=returning, peak_load=peaks)


def terms(tokens, number=float):
    """LP writer grammar, including unary minus and implicit unit coefficients."""
    out, coeff = {}, 1
    for token in tokens:
        if token == "+":
            coeff = 1
        elif token == "-":
            coeff = -1
        elif token[0].isalpha():
            assert token not in out
            out[token] = coeff
            coeff = 1
        else:
            coeff *= number(token)
    return out


def equation(line, number=float):
    name, *tokens, op, rhs = line.split()
    assert name.endswith(":") and op in ("<=", ">=", "=")
    return name[:-1], terms(tokens, number), op, number(rhs)


def sections(data):
    lines = data.decode("ascii").splitlines()
    obj, start, stop = lines.index("Minimize")+1, lines.index("Subject To")+1, lines.index("Bounds")
    assert lines[obj].strip().startswith("obj:") and lines[-1] == "End" and start == obj+2
    return lines[obj].split()[1:], lines[start:stop], lines[stop+1:]


def bounds(tail, number=float):
    out = {}
    for s in tail:
        if s in ("Binaries", "Generals"):
            return out
        lo, le, var, le2, hi = s.split()
        assert le == le2 == "<=" and var not in out
        out[var] = number(lo), number(hi)
    raise ValueError("Missing integer domains")


def point(data, number=float):
    out = {}
    for v in csv_rows(data):
        key = v["name"]
        assert key not in out and math.isfinite(float(v["value"]))
        out[key] = number(v["value"])
    return out


def residual(expr, op, rhs, vector, summation=math.fsum):
    e = summation(a*vector[k] for k, a in expr.items()) - rhs
    return max(0, e if op == "<=" else -e if op == ">=" else abs(e))


def validate_primal(data, values):
    objective, lines, tail = sections(data)
    box = bounds(tail)
    assert box.keys() == values.keys()
    worst = max(max(0, a-values[k], values[k]-b) for k, (a, b) in box.items())
    for line in lines:
        _, expr, op, rhs = equation(line)
        worst = max(worst, residual(expr, op, rhs, values))
    return dict(rows=len(lines), columns=len(values), residual=worst,
                objective=math.fsum(values[k]*a for k, a in terms(objective).items()))
