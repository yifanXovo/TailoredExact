"""Bind the measured frozen B and reconcile the authoritative 28-column table."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

from round174_read import OUT, ROOT, csv_rows, read, save, sha, table

BASE="2008ac321bf38bb6f221810f498af67648a6ba29"
HIST="781c548b410a2749190e3f0c4b149c2ad885c054"
MASTER=ROOT/"results/benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv"
BASE_MASTER_SHA="0487ebaf90274f85a7cd94358215a701825f328c954a8de235fd5e58633989dc"


def blob(commit,path):
    return subprocess.check_output(["git","show",commit+":"+str(path).replace("\\","/")],cwd=ROOT)


def baseline(raw):
    matrix=read(OUT/"matrix_frozen.json")
    old_dir="results/unified_exact_round171/"
    old_matrix=json.loads(blob(BASE,old_dir+"matrix_frozen.json"))
    archive=json.loads(blob(BASE,old_dir+"evidence_archives.json"))["carrier"]
    old_zip=blob(BASE,archive["path"])
    assert hashlib.sha256(old_zip).hexdigest()==archive["SHA256"]
    pairs=[]
    with zipfile.ZipFile(io.BytesIO(old_zip)) as z:
        for p in matrix["positions"]:
            if not (p["arm"]=="B" and p["seed"]==0 and p["role"].startswith("R171")):
                continue
            old=next(v for v in old_matrix["positions"] if v["role"]==p["role"] and v["arm"]=="B")
            prefix="complete_raw/"+old["run_id"]+"/"
            hist=lambda member:z.read(prefix+member)
            def rows(member):
                return list(csv.DictReader(io.StringIO(hist(member).decode())))
            new=raw/p["run_id"]
            def same(member):
                return hist(member)==(new/member).read_bytes()
            old_H=json.loads(hist("primal/base/path.json"))
            new_H=read(new/"primal/base/path.json")
            shared_H=("input_SHA256","physical_R169_SHA256","fleet_SHA256","initial_random_orders_SHA256",
                      "effective_seed","search_lambda","evaluation_lambda","F","decoded_checks","physical_work_counter_sum")
            header="external/paper_optimize_ledger.csv"
            old_lp=[r for r in rows(header) if r["solve_kind"]=="LP"]
            new_lp=[r for r in csv_rows(new/header) if r["solve_kind"]=="LP"]
            lp_keys=("leaf_id","solve_kind","native_status","work","nodes","model_sha256")
            old_am=rows("external/adaptive_mass_decision_ledger.csv")[0]
            new_am=csv_rows(new/"external/adaptive_mass_decision_ledger.csv")[0]
            old_target=rows("external/native_target_ledger.csv")
            new_target=csv_rows(new/"external/native_target_ledger.csv")
            target_keys=("leaf_id","target_kind","current_bound","target_bound","verified_cutoff","status","native_status",
                         "native_bound","target_reached","requeued","work","nodes")
            def fields(rows,keys):
                return [[r[k] for k in keys] for r in rows]
            pairs.append(dict(run=p["run_id"],historical=old["run_id"],input_sha=old["input_SHA256"],
                same_input=old["input_SHA256"]==p["input_sha256"],H_equal=all(old_H[k]==new_H[k] for k in shared_H),
                initial_solution_equal=same("external/initial_witness.json"),model_and_LP_work_equal=fields(old_lp,lp_keys)==fields(new_lp,lp_keys),
                actual_LP_fields=lp_keys,actual_LPs=fields(new_lp,lp_keys),
                first_AM_equal=old_am==new_am,first_AM=new_am,
                target_equal=fields(old_target,target_keys)==fields(new_target,target_keys),
                target_fields=target_keys,actual_target=fields(new_target,target_keys),
                old_start_vector_equal=[same("external/native_logs/"+Path(r["native_log"]).name+".round68.start.values.csv")
                    for r in rows(header) if r["solve_kind"]=="CHILD_BOUND_TARGET_MIP"]))
    new_build=read(OUT/"build_manifest.json")
    diff=subprocess.check_output(["git","diff","--name-only",HIST,BASE,"--","src","include","CMakeLists.txt"],cwd=ROOT).decode()
    assert not diff
    changed=subprocess.check_output(["git","diff","--name-only",BASE,new_build["source"],"--","src","include","CMakeLists.txt"],cwd=ROOT).decode().splitlines()
    save(OUT/"frozen_B_identity.json",dict(historical_source=HIST,current_source=new_build["source"],
        historical_PE=new_build["historical_PE"],current_PE=new_build["pe_sha"],same_historical_core_through_base=True,
        current_source_changes=changed,archived_source=archive,effective_B_mode="round127=ms2, pair-only, round166=off, round169=off",
        journal_preset="research-round83-vds-equal-net-exchange",inherited_result_summary_label="research-round99-ensc-discrete-structure-m-binary",
        bare_default="ENS-C compatibility",round174_default="off",real_R171_B_prefixes=pairs))


def csv_reconciliation(commit):
    raw_base=blob(BASE,MASTER.relative_to(ROOT).as_posix())
    assert hashlib.sha256(raw_base).hexdigest()==BASE_MASTER_SHA
    old=list(csv.reader(io.StringIO(raw_base.decode("utf-8-sig"))))
    assert len(old)==133 and all(len(r)==28 for r in old)
    matrix=read(OUT/"matrix_frozen.json")
    # The existing records bind named configurations to their original archives.
    old137=json.loads(blob(BASE,"results/unified_exact_round137/input_manifest.json"))
    old171=json.loads(blob(BASE,"results/unified_exact_round171/input_manifest.json"))
    sources={n:{r["id"]:r for r in j["roles"]} for n,j in (("137",old137),("171",old171))}
    result_rows=csv_rows(OUT/"arms.csv")
    assert len(result_rows)==23
    increment=[]
    judgments=[]
    uri=f"https://github.com/yifanXovo/TailoredExact/blob/{commit}/results/unified_exact_round174/"
    for p in matrix["positions"]:
        if p["arm"]!="B":
            continue
        a=next(v for v in result_rows if int(v["position"])==p["position"])
        role=matrix["inputs"][p["role"]]
        numeric=[(i,r) for i,r in enumerate(old[1:],2) if
            (int(r[1]),int(r[2]),int(r[7]),float(r[8]),int(r[10]),int(r[13]))==
            (role["V"],role["M"],role["T_seconds"],role["lambda"],p["seed"],p["cap"])]
        matched=[(i,r) for i,r in numeric if r[0]==p["role"]]
        entry=dict(run=p["run_id"],V=role["V"],M=role["M"],T=role["T_seconds"],seed=p["seed"],cap=p["cap"],
            lambda_hex=role["lambda"].hex(),Q=role["Q_vector"],input_sha=p["input_sha256"],
            matching_budget_numeric_lines=[i for i,r in numeric],matching_original_lines=[i for i,r in matched])
        if matched:
            assert len(matched)==1
            _,r=matched[0]
            original=sources[r[12]][p["role"]]
            assert original["input_sha256"]==p["input_sha256"] and original["Q_vector"]==role["Q_vector"]
            entry["decision"]="historical repeat"
        elif a["source_qualified"]=="True" and a["state"] in ("CERT","OPEN"):
            assert not numeric,"Resolve possible physical aliases first"
            state=["已收敛",a["cert_s"],""] if a["state"]=="CERT" else ["未收敛","",format(float(a["rel_gap"])*100,".17g")]
            note=f"合格B运行；N/A-P；本轮无同条件P；Native Seed{p['seed']}；cap={p['cap']}s；B={p['run_id']}；证时=T_cert_process"
            row=[p["role"],str(role["V"]),str(role["M"]),
                 {"shortage":"库存短缺","balanced":"库存平衡","surplus":"库存过剩"}[role["inventory"]],
                 {"shortage":"S","balanced":"B","surplus":"U"}[role["inventory"]],role["source"],
                 {"compact":"紧凑分布","regional":"区域分布"}[role["geometry"]],str(role["T_seconds"]),
                 format(role["lambda"],".17g"),format(role["lambda"]/.15,".17g"),str(p["seed"]),"1","174",str(p["cap"]),
                 *state,a["L"],a["U"],"无配对结果","","","","","N/A",note,
                 uri+"audits/"+f"{p['position']:02d}.json",uri+"matrix_frozen.json"]
            assert len(row)==28
            increment.append(row)
            entry.update(decision="qualified B, N/A-P",line=len(old)+len(increment))
        else:
            entry["decision"]="no qualified B"
        judgments.append(entry)
    stream=io.StringIO(newline="")
    csv.writer(stream,lineterminator="\r\n").writerows(increment)
    appended=stream.getvalue().encode("utf-8")
    complete=raw_base+appended
    assert MASTER.read_bytes() in (raw_base,complete)
    if appended:
        MASTER.write_bytes(complete)
    now=list(csv.reader(io.StringIO(complete.decode("utf-8-sig"))))
    assert now[:len(old)]==old and len(now)==len(old)+len(increment) and all(len(r)==28 for r in now)
    save(OUT/"CSV_reconciliation.json",dict(base_sha=BASE_MASTER_SHA,base_records=len(old)-1,base_preserved=complete.startswith(raw_base),
        keys="Physical input bytes and operations, T, lambda, native Seed, cap, method and repeat. Numeric collisions checked against source archives.",
        data_commit=commit,current_sha=sha(MASTER),records=len(now)-1,columns=28,new_B=len(increment),new_BP=0,
        new_P=0,new_physical_inputs=0,adjudications=judgments))


def credit_trace_check(raw,output):
    rows=csv_rows(OUT/"events.csv")
    checked=[]
    for p in read(OUT/"matrix_frozen.json")["positions"]:
        credits=[e for e in rows if e["run"]==p["run_id"] and int(e["registered"])]
        legacy=[r for r in csv_rows(raw/p["run_id"]/"external/global_bound_trace.csv") if r["event_type"]=="paid_child_cover"]
        assert len(credits)==len(legacy)
        for e,r in zip(credits,legacy):
            assert r["active_leaf"]==e["leaf"] and float(r["process_elapsed_seconds"])>=float(e["process_s"])
            assert float(r["valid_global_lower_bound"])==float(e["full_cover_L"])
            assert float(r["verified_global_upper_bound"])==float(e["U"])
            raw_other=r["other_open_leaf_min_valid_lower_bound"]
            checked.append(dict(run=p["run_id"],leaf=e["leaf"],registered_s=e["process_s"],legacy_row_s=r["process_elapsed_seconds"],
                active_floor=e["floor"],qualified_global_L=e["full_cover_L"],raw_legacy_other=raw_other,
                other_schedulable=e["other_schedulable"],other_lower_min=e["other_lower_min"],
                legacy_other_matches=(float(raw_other) if raw_other else None)==(float(e["other_lower_min"]) if e["other_lower_min"] else None)))
    table(output,checked)


def cost_ledger(raw):
    matrix=read(OUT/"matrix_frozen.json")
    arms=csv_rows(OUT/"arms.csv")
    assert len(matrix["positions"])==len(arms)==23
    assert {p["run_id"] for p in matrix["positions"]}=={d.name for d in raw.iterdir() if d.is_dir()}
    runs=[]
    previous=None
    for p,a in zip(matrix["positions"],arms):
        assert p["run_id"]==a["run"]
        receipt=read(raw/a["run"]/"completion.json")
        audit=read(OUT/"audits"/f"{p['position']:02d}.json")
        assert receipt["outer_s"]==float(a["process_s"])
        start,end=receipt["started_epoch"],receipt["ended_epoch"]
        assert previous is None or start>=previous
        runs.append(dict(run=a["run"],arm=a["arm"],state=a["state"],seed=p["seed"],cap=p["cap"],
            start_epoch=start,end_epoch=end,outer_s=receipt["outer_s"],cpp_exit_s=float(a["cpp_exit_s"]),
            gap_before_s=start-previous if previous is not None else None,
            LP=int(a["LP"]),MIP=int(a["MIP"]),LP_s=float(a["LP_s"]),MIP_s=float(a["MIP_s"]),
            own_H_initialization_s=float(a["H_total_s"]),start_mapping_s=float(a["start_mapping_s"]),
            model_build_s=float(a["model_build_s"]),model_read_s=float(a["model_read_s"]),
            Work=float(a["Work"]),nodes=int(float(a["nodes"])),review_wall_s=audit["independent_read_s"]))
        previous=end
    aggregate=("cap","outer_s","LP","MIP","LP_s","MIP_s","own_H_initialization_s","start_mapping_s",
               "model_build_s","model_read_s","Work","nodes","review_wall_s")
    def totals(rows):
        return dict(positions=len(rows),CERT=sum(r["state"]=="CERT" for r in rows),
                    OPEN=sum(r["state"]=="OPEN" for r in rows),**{k:sum(r[k] for r in rows) for k in aggregate})
    start=datetime.fromisoformat(read(OUT/"entry_and_protection.json")["science_window_start_utc"]).timestamp()
    end=runs[-1]["end_epoch"]
    save(OUT/"costs.json",dict(formal=totals(runs),by_arm={m:totals([r for r in runs if r["arm"]==m]) for m in "BES"},
        by_native_seed={s:totals([r for r in runs if r["seed"]==s]) for s in (0,1)},
        science_start_utc=datetime.fromtimestamp(start,timezone.utc).isoformat(),
        formal_start_utc=datetime.fromtimestamp(runs[0]["start_epoch"],timezone.utc).isoformat(),
        formal_end_utc=datetime.fromtimestamp(end,timezone.utc).isoformat(),before_first_arm_wall_s=runs[0]["start_epoch"]-start,
        between_serial_processes_wall_s=sum(r["gap_before_s"] or 0 for r in runs),through_last_arm_gross_wall_s=end-start,
        extra_qualifications_or_fault_reruns=[],extra_solver_starts=0,extra_solver_s=0,allowed_extra_starts=2,
        allowed_extra_total_s=2400,science_cap_s=36000,runs=runs,
        interpretation="Process wall seconds pay the complete producer. Internally timed phases can overlap. Work and nodes sum the distinct Optimize calls. Group totals describe cost across the listed positions. Reader seconds are offline and never move a certificate time."))


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("action",choices=["baseline","master","costs","competition"])
    a.add_argument("--raw",type=Path,default=Path("E:/codes/ExactEBRP-work/raw/round174"))
    a.add_argument("--data-commit")
    a.add_argument("--competition-out",type=Path,default=OUT/"credit_trace_reconciliation.csv")
    args=a.parse_args()
    if args.action=="baseline":
        baseline(args.raw)
    elif args.action=="costs":
        cost_ledger(args.raw)
    elif args.action=="competition":
        credit_trace_check(args.raw,args.competition_out)
    else:
        assert args.data_commit and len(args.data_commit)==40
        csv_reconciliation(args.data_commit)
