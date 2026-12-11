"""Verify a public fixed science commit in an empty directory, without Optimize."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request

from round174_read import OUT, ROOT, read, sha, save


def git_bytes(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def recovery_paths(commit):
    result_dir=OUT.relative_to(ROOT).as_posix()
    paths=set(git_bytes("ls-tree","-r","--name-only",commit,result_dir).decode().splitlines())
    paths.update(name for name in git_bytes("ls-tree","-r","--name-only",commit,"scripts").decode().splitlines()
                 if name.startswith("scripts/round174_"))
    # The downloaded offline reader must import its dependencies exclusively
    # from the restored checkout or the standard library.
    for module in sys.modules.copy().values():
        file=getattr(module,"__file__",None)
        if file and Path(file).resolve().parent==(ROOT/"scripts").resolve():
            paths.add("scripts/"+Path(file).name)
    for f in ("scripts/round174_carrier.py","scripts/round174_read.py","scripts/round174_recover.py",
              "scripts/round174_run.py","scripts/round174_build.ps1","scripts/round174_delivery.py",
              "CMakeLists.txt","WORKSPACE_POLICY.md","include/ControllingLeafScheduler.hpp",
              "src/ControllingLeafScheduler.cpp","include/NativeEvidenceJournal.hpp","src/NativeEvidenceJournal.cpp",
              "include/PaperExternalGiniTree.hpp","include/GurobiBaseline.hpp","include/IndependentObjectiveProof.hpp","src/ExternalGiniTree.cpp",
              "tests/native_evidence_journal_tests.cpp",
              "include/Round127Research.hpp","tests/round133_terminal_tests.cpp","tests/round134_independent_zero_tests.cpp",
              "results/benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv"):
        paths.add(f)
    paths.update(json.loads(git_bytes("show",commit+":"+result_dir+"/build_manifest.json"))["files"])
    m=json.loads(git_bytes("show",commit+":"+result_dir+"/matrix_frozen.json"))
    paths.update(v["input_path"] for v in m["inputs"].values())
    return sorted(paths)


def get_one(commit,root,name):
    expected=git_bytes("rev-parse",commit+":"+name).decode().strip()
    url=f"https://raw.githubusercontent.com/yifanXovo/TailoredExact/{commit}/{name}"
    elapsed=0.
    errors=[]
    for endpoint in (url,f"https://api.github.com/repos/yifanXovo/TailoredExact/git/blobs/{expected}"):
        for _ in range(2):
            start=time.perf_counter()
            try:
                req=urllib.request.Request(endpoint,headers={"User-Agent":"Round174-public-recovery",
                                           "Accept":"application/vnd.github.raw+json"})
                with urllib.request.urlopen(req,timeout=45) as response:
                    data=response.read()
                if hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()!=expected:
                    raise ValueError("downloaded Git object hash differs")
                path=root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open("xb") as f: f.write(data)
                return dict(path=name,blob=expected,bytes=len(data),sha256=sha(path),url=endpoint,
                            transfer_s=elapsed+time.perf_counter()-start,failed_attempts=errors)
            except (OSError,ValueError) as exc:
                errors.append(type(exc).__name__+": "+str(exc)[:130])
                elapsed+=time.perf_counter()-start
    raise RuntimeError((name,errors))


def public_recover(commit,empty,receipt):
    assert len(commit)==40 and git_bytes("rev-parse",commit+"^{commit}").decode().strip()==commit
    empty.mkdir(parents=True,exist_ok=True)
    if any(empty.iterdir()):
        raise ValueError("Empty-root public recovery requires an unused destination")
    paths=recovery_paths(commit)
    start=time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        files=list(pool.map(lambda p:get_one(commit,empty,p),paths))
    transfer=time.perf_counter()-start
    script_dir=empty/"scripts"
    dest=empty/"results/unified_exact_round174"
    build=read(dest/"build_manifest.json")
    matrix=read(dest/"matrix_frozen.json")
    matrix_sha=sha(dest/"matrix_frozen.json")
    assert all(sha(empty/name)==digest for name,digest in build["files"].items())
    assert all(sha(empty/v["input_path"])==v["input_sha256"] for v in matrix["inputs"].values())
    master=empty/"results/benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv"
    assert sha(master)==read(dest/"CSV_reconciliation.json")["current_sha"]
    env=os.environ.copy()
    env.pop("PYTHONPATH",None)
    env["PYTHONNOUSERSITE"]="1"
    env["PYTHONDONTWRITEBYTECODE"]="1"
    def process(args):
        return subprocess.check_output([sys.executable,"-B",*args],cwd=empty,env=env,text=True)
    unpack=json.loads(process([str(script_dir/"round174_carrier.py"),"unpack","--raw",str(empty/"raw"),
                               "--artifacts",str(dest/"artifacts")]))
    for p in matrix["positions"]:
        inv=read(empty/"raw"/p["run_id"]/"invocation.json")
        assert (inv["matrix_sha"],inv["source"],inv["pe_sha"],inv["dll_sha"],inv["argv"])==(
            matrix_sha,build["source"],build["pe_sha"],build["dll_sha"],p["argv"])
    # Re-evaluate a certified B/E/S triple and an open/difficult B/E/S triple.
    numbers=[1,2,3,6,7,8]
    start=time.perf_counter()
    log=process([str(script_dir/"round174_read.py"),"--raw",str(empty/"raw"),"--out",str(empty/"recomputed"),
                 "--positions",*map(str,numbers)])
    for n in numbers:
        name=f"audits/{n:02d}.json"
        rebuilt=read(empty/"recomputed"/name)
        science=read(dest/name)
        # The duration of running this independent audit is a new measurement.
        for obj in (rebuilt,science): del obj["independent_read_s"]
        if rebuilt!=science:
            raise ValueError(f"Rebuilt audit differs for position {n}")
    import csv
    def pairs(path):
        with path.open(encoding="utf-8",newline="") as f:
            return {(r["block"],r["comparison"]):r for r in csv.DictReader(f)}
    reproduced=pairs(empty/"recomputed/pairs.csv")
    stored=pairs(dest/"pairs.csv")
    assert len(reproduced)==4 and all(stored[k]==v for k,v in reproduced.items())
    correction=empty/"recomputed/credit_trace_reconciliation.csv"
    process([str(script_dir/"round174_delivery.py"),"competition","--raw",str(empty/"raw"),"--competition-out",str(correction)])
    assert correction.read_bytes()==(dest/correction.name).read_bytes()
    independent=process([str(script_dir/"round174_review_pairs.py"),"--raw",str(empty/"raw")])
    proof=json.loads(process([str(script_dir/"round174_review_proof.py"),"--raw",str(empty/"raw")]))
    assert proof["paid_LPs"]==24 and len(proof["registered_floors"])==8 and len(proof["matched_E_callbacks"])==3 and proof["solver_starts"]==0
    save(receipt,dict(commit=commit,empty_root=str(empty),files=files,public_file_count=len(files),
         public_bytes=sum(f["bytes"] for f in files),public_transfer_wall_s=transfer,
         build_source_hashes_checked=len(build["files"]),physical_input_hashes_checked=len(matrix["inputs"]),
         invocation_matrix_bindings_checked=len(matrix["positions"]),matrix_sha=matrix_sha,master_sha=sha(master),
         unpack=unpack,positions=numbers,all_audit_fields_equal_except_new_reader_time=True,
         compared_pairs=[list(k) for k in reproduced],pair_fields_equal=True,recomputed_output=log.splitlines(),
         all_eight_legacy_credit_rows_reconciled=True,independent_all_23_endpoints_and_13_pairs=independent.splitlines()[-1],
         independent_proof_readback=proof,
         recompute_wall_s=time.perf_counter()-start,Optimize=0))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("commit")
    parser.add_argument("--empty",type=Path,required=True)
    parser.add_argument("--receipt",type=Path,required=True)
    opts=parser.parse_args()
    public_recover(opts.commit,opts.empty.resolve(),opts.receipt)
