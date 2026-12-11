"""Freeze the R174 panel and supervise its independent native producers."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
WORK = Path("E:/codes/ExactEBRP-work")
OUT = ROOT / "results/unified_exact_round174"
RAW = WORK / "raw/round174"
BUILD = WORK / "build-cache/round174"
TEMP = WORK / "temp/round174"
PE = BUILD / "ExactEBRP.exe"
DLL = Path("D:/gurobi1302/win64/bin/gurobi130.dll")
BASE = "2008ac321bf38bb6f221810f498af67648a6ba29"
SOURCE = "edd0163e24013eb173bd7a227741b3fe4d192541"
SCIENCE_START = 1797011140
AFFINITY = 4
BLOCKS = [
    ("K-15-S", 0, 600, "BES"), ("UC-B20-B", 0, 120, "SB"),
    ("R171-C50-S-C", 0, 1200, "ESB"), ("R171-X50-S-C", 0, 1200, "SBE"),
    ("R171-C50-S-R", 0, 1200, "BS"), ("R171-X50-S-R", 0, 1200, "SB"),
    ("R171-B50-S-C", 0, 1200, "BS"), ("PB-C50-S", 0, 600, "SB"),
    ("K-15-S", 1, 600, "BS"), ("R171-C50-S-C", 1, 1200, "SB"),
]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def sha(path):
    with Path(path).open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8").strip()


def utc():
    return datetime.now(timezone.utc).isoformat()


def env(scratch=None):
    result = os.environ.copy()
    result["PATH"] = "D:/msys64/ucrt64/bin;D:/gurobi1302/win64/bin;" + result["PATH"]
    scratch = scratch or TEMP / "native_tmp"
    scratch.mkdir(parents=True, exist_ok=True)
    result["TMP"] = result["TEMP"] = str(scratch)
    return result


def freeze():
    assert not (OUT / "matrix_frozen.json").exists()
    assert git("rev-parse", "HEAD") == SOURCE
    r171 = ROOT / "results/unified_exact_round171"
    manifests = {}
    for n in (123, 137, 171):
        for role in read(ROOT / f"results/unified_exact_round{n}/input_manifest.json")["roles"]:
            manifests[role["id"]] = role
    actual = next(p for p in read(r171 / "matrix_frozen.json")["positions"] if p["arm"] == "B")
    archived = read(r171 / "argv_templates.json")["arms"]["B"]
    for flag in ("--threads", "--mip-threads", "--algorithm-preset", "--round127-mode",
                 "--process-shutdown-margin", "--gurobi-presolve", "--round98-state-service"):
        assert actual["argv"][actual["argv"].index(flag)+1] == archived["argv"][archived["argv"].index(flag)+1]
    small = read(ROOT / "results/unified_exact_round137/reports/arms.json")
    inputs, positions = {}, []
    for block, (name, seed, cap, arms) in enumerate(BLOCKS, 1):
        role = manifests[name]
        path = ROOT / role["input_path"]
        assert sha(path) == role["input_sha256"]
        if name in ("K-15-S", "UC-B20-B"):
            b = next(r for r in small if r["role"] == name and r["method"] == "S2")
            assert (b["T"], b["input_SHA"]) == (role["T_seconds"], sha(path))
        inputs[name] = {k: role[k] for k in ("V", "M", "Q_vector", "source", "geometry", "inventory",
            "T_seconds", "lambda", "input_path", "input_sha256", "pickup_seconds", "drop_seconds")}
        inputs[name]["weights_and_coordinates"] = "original bytes in input_path"
        for arm in arms:
            n = len(positions) + 1
            run = f"{n:02d}_{name}_S{seed}_{arm}"
            directory = RAW / run
            argv = [arg.replace(actual["directory"], str(directory)) for arg in actual["argv"]]
            argv[0] = str(PE)
            changes = {"--input": str(path), "--lambda": role.get("lambda_decimal17", format(role["lambda"], ".17g")),
                       "--T": str(role["T_seconds"]), "--gurobi-seed": str(seed), "--time-limit": str(cap-6),
                       "--process-wall-time-limit": str(cap)}
            for flag, value in changes.items():
                argv[argv.index(flag)+1] = value
            argv += ["--round174-am-parent", arm.lower()]
            positions.append(dict(position=n, block=block, role=name, seed=seed, arm=arm, cap=cap,
                                  run_id=run, directory=str(directory), argv=argv, input_sha256=sha(path)))
    assert [sum(p["cap"] for p in positions if p["seed"]==s) for s in (0,1)] == [17640,3600]
    assert len(positions) == 23
    dll_sha = sha(DLL)
    assert dll_sha == read(r171 / "environment_manifest.json")["DLL"]["SHA256"]
    files = ("scripts/round174_build.ps1", "tests/round174_controller_tests.cpp", "CMakeLists.txt",
             "src/PaperExternalGiniTree.cpp", "src/GurobiBaseline.cpp", "src/main.cpp", "src/Round174Trace.hpp",
             "include/Round174ParentCredit.hpp", "include/Instance.hpp", "include/FixedIntervalMipBackend.hpp")
    build = dict(source=SOURCE, base=BASE, historical_source="781c548b410a2749190e3f0c4b149c2ad885c054",
        historical_PE=read(r171/"environment_manifest.json")["PE"]["SHA256"], PE=str(PE), pe_sha=sha(PE),
        dll=str(DLL), dll_sha=dll_sha, version="Gurobi 13.0.2", command="scripts/round174_build.ps1",
        cmake_cache_sha=sha(BUILD/"CMakeCache.txt"), build_log_sha=sha(TEMP/"build.log"),
        compiler=subprocess.check_output(["D:/msys64/ucrt64/bin/g++.exe","--version"],text=True).splitlines()[0],
        source_trees={d:git("rev-parse",SOURCE+":"+d) for d in ("src","include","tests")},
        files={f:sha(ROOT/f) for f in files}, controller_checks_sha=sha(OUT/"controller_checks.csv"),
        solver_starts_before_freeze=0)
    write(OUT/"build_manifest.json", build)
    write(OUT/"matrix_frozen.json", dict(frozen_utc=utc(), source=SOURCE, build_manifest_sha=sha(OUT/"build_manifest.json"),
        inputs=inputs, nominal_s=21240, formal=23, cap_by_seed={"0":17640,"1":3600}, affinity_mask=4,
        threads=1, mip_threads=1, H_seed=20260626, shutdown_margin=6, wrapper="R171 serial full-process watchdog",
        old_B_argv_sha=sha(r171/"matrix_frozen.json"), positions=positions))


def affinity(handle):
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    set_mask = api.SetProcessAffinityMask
    set_mask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    get_mask = api.GetProcessAffinityMask
    get_mask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
    actual, system = ctypes.c_size_t(), ctypes.c_size_t()
    if not set_mask(handle, AFFINITY) or not get_mask(handle, ctypes.byref(actual), ctypes.byref(system)):
        return None
    return actual.value


def loaded_gurobi(handle):
    api = ctypes.WinDLL("psapi", use_last_error=True)
    enum_modules = api.EnumProcessModulesEx
    enum_modules.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE), wintypes.DWORD,
                             ctypes.POINTER(wintypes.DWORD), wintypes.DWORD]
    get_name = api.GetModuleFileNameExW
    get_name.argtypes = [wintypes.HANDLE, wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD]
    modules, needed = (wintypes.HMODULE * 512)(), wintypes.DWORD()
    if not enum_modules(handle, modules, ctypes.sizeof(modules), ctypes.byref(needed), 3):
        return None
    name = ctypes.create_unicode_buffer(2048)
    for h in modules[:min(len(modules),needed.value//ctypes.sizeof(wintypes.HMODULE))]:
        if get_name(handle,h,name,len(name)) and Path(name.value).name.lower()=="gurobi130.dll":
            return name.value
    return None


def launch(p, build, matrix_hash, *, replay=False):
    directory = Path(p["directory"])
    directory.mkdir(parents=True, exist_ok=False)
    write(directory/"invocation.json", dict(**p, source=git("rev-parse","HEAD") if replay else SOURCE, pe_sha=build["pe_sha"], dll_sha=build["dll_sha"],
        matrix_sha=matrix_hash, independent_H=True, utc=utc(), effective_arguments=dict(zip(p["argv"][1::2],p["argv"][2::2]))))
    started = time.time()
    clock = time.perf_counter()
    cap = p["cap"]
    with (directory/"console.log").open("xb") as console:
        proc = subprocess.Popen(p["argv"], cwd=ROOT, env=env(directory/"scratch" if replay else None),
                                stdout=console, stderr=subprocess.STDOUT)
        mask = affinity(int(proc._handle))
        write((directory if replay else TEMP)/"active.json",dict(run=p["run_id"],pid=proc.pid,started=started,cap=cap,affinity=mask))
        loaded = None
        killed = False
        try:
            while loaded is None and proc.poll() is None and time.perf_counter()-clock<cap:
                loaded = loaded_gurobi(int(proc._handle))
                if loaded is None:
                    try:
                        proc.wait(timeout=min(.25,max(0,cap-(time.perf_counter()-clock))))
                    except subprocess.TimeoutExpired:
                        pass
            rc = proc.wait(timeout=max(0,cap-(time.perf_counter()-clock)))
        except subprocess.TimeoutExpired:
            proc.kill()
            killed = True
            rc = proc.wait()
        elapsed = time.perf_counter()-clock
    receipt = dict(started_epoch=started, ended_epoch=time.time(), outer_s=elapsed, rc=rc, wrapper_killed=killed,
                   mask_readback=mask, loaded_dll=loaded, loaded_sha=sha(loaded) if loaded else None,
                   result_sha=sha(directory/"result.json") if (directory/"result.json").exists() else None)
    write(directory/"completion.json", receipt)
    return receipt


def panel(first, last):
    for f in ("matrix_frozen.json","research_design.md","build_manifest.json"):
        path = OUT/f
        assert subprocess.check_output(["git","show",f"HEAD:{path.relative_to(ROOT).as_posix()}"],cwd=ROOT)==path.read_bytes()
    m, build = read(OUT/"matrix_frozen.json"), read(OUT/"build_manifest.json")
    assert sha(PE)==build["pe_sha"] and sha(DLL)==build["dll_sha"]
    for path, digest in build["files"].items():
        assert sha(ROOT/path)==digest
    for p in m["positions"][first-1:last]:
        assert sha(ROOT/m["inputs"][p["role"]]["input_path"])==p["input_sha256"]
        receipt = Path(p["directory"])/"completion.json"
        if receipt.exists():
            r=read(receipt)
        else:
            assert time.time()-SCIENCE_START+p["cap"]<36000, "Science budget exhausted"
            other = subprocess.check_output(["tasklist","/FI","IMAGENAME eq ExactEBRP.exe","/FO","CSV","/NH"])
            assert b"ExactEBRP.exe" not in other, "Another producer is running"
            print("START",p["run_id"],utc(),flush=True)
            r=launch(p,build,sha(OUT/"matrix_frozen.json"))
        print("END",p["run_id"],r["outer_s"],r["rc"],flush=True)
        if (r["rc"] or r["wrapper_killed"] or r["mask_readback"]!=4 or not r["result_sha"] or
            r["loaded_sha"]!=build["dll_sha"] or r["outer_s"]>p["cap"]):
            raise RuntimeError("Inspect the paid position: "+p["run_id"])
        result=read(Path(p["directory"])/"result.json")
        core=result["results"][0] if "results" in result else result
        if core["external_gini_tree_failure_reason"] not in ("none","overall_global_deadline"):
            raise RuntimeError("Inspect reported controller status: "+str(core["external_gini_tree_failure_reason"]))


def replay_one(position, directory, exe):
    """Repeat one published command in a new directory, independently of the measured campaign."""
    m=read(OUT/"matrix_frozen.json")
    p=dict(m["positions"][position-1])
    assert p["position"]==position
    if directory.exists():
        raise ValueError("The reproduction directory must be new")
    if not exe.is_file() or not DLL.is_file():
        raise FileNotFoundError("Supply the rebuilt executable and the declared installed runtime")
    src_delta=git("diff",SOURCE,"--","src","include","CMakeLists.txt")
    if src_delta:
        raise ValueError("The checked-out production sources differ from the measured source")
    busy=subprocess.check_output(["tasklist","/FI","IMAGENAME eq ExactEBRP.exe","/FO","CSV","/NH"])
    if b"ExactEBRP.exe" in busy:
        raise RuntimeError("The local optimizer is occupied")
    input_path=ROOT/m["inputs"][p["role"]]["input_path"]
    assert sha(input_path)==p["input_sha256"]
    old_dir=p["directory"]
    p["directory"]=str(directory)
    argv=[a.replace(old_dir,str(directory)) for a in p["argv"]]
    argv[0]=str(exe)
    argv[argv.index("--input")+1]=str(input_path)
    p.update(argv=argv,run_type="independent_reproduction",measured_source=SOURCE)
    build=read(OUT/"build_manifest.json")
    assert sha(DLL)==build["dll_sha"]
    receipt=launch(p,dict(build,pe_sha=sha(exe)),sha(OUT/"matrix_frozen.json"),replay=True)
    if receipt["rc"] or receipt["wrapper_killed"] or receipt["mask_readback"]!=4 or receipt["loaded_sha"]!=build["dll_sha"]:
        raise RuntimeError("Inspect the reproduction receipt")
    print(json.dumps(receipt,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["freeze","run","replay"])
    parser.add_argument("--position",type=int,choices=range(1,24))
    parser.add_argument("--directory",type=Path)
    parser.add_argument("--exe",type=Path,default=PE)
    parser.add_argument("--first",type=int,default=1)
    parser.add_argument("--last",type=int,default=23)
    args=parser.parse_args()
    if args.action=="freeze":
        freeze()
    elif args.action=="replay":
        if args.position is None or args.directory is None:
            parser.error("replay requires --position and a new --directory")
        replay_one(args.position,args.directory.resolve(),args.exe.resolve())
    else:
        assert 1<=args.first<=args.last<=23
        panel(args.first,args.last)
