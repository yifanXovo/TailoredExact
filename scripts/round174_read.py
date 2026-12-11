"""Rebuild Round174 evidence from portable raw files. No solver or native library."""
import argparse
import collections
import csv
import hashlib
import json
import math
from pathlib import Path
import time

import compare_round112_startup as startup
import round108_reader as inherited
import round99_pure_start_audit as start_reader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/unified_exact_round174"
EPS = 1e-7


def read(path):
    return json.loads(path.read_bytes())


def lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line]


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def signature(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",",":")).encode()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def table(path, rows):
    if not rows:
        path.write_bytes(b"")
        return
    with path.open("w",encoding="utf-8",newline="") as f:
        keys=list(dict.fromkeys(k for row in rows for k in row))
        writer=csv.DictWriter(f,fieldnames=keys)
        writer.writeheader()
        for row in rows:
            writer.writerow({k:json.dumps(v,ensure_ascii=False,separators=(",",":")) if isinstance(v,(dict,list)) else v
                             for k,v in row.items()})


def journal(directory, cap):
    folder=directory/"journal"
    count=sum(1 for _ in folder.glob("event_*.commit"))
    assert count==sum(1 for _ in folder.glob("event_*.json"))
    events=[]
    last=0
    for n in range(1,count+1):
        receipt=(folder/f"event_{n}.commit").read_text("ascii").split()
        schema,seq,clock,size,digest=receipt
        raw=(folder/f"event_{n}.json").read_bytes()
        assert schema=="NEJ1" and int(seq)==n and len(raw)==int(size)
        assert hashlib.sha256(raw).hexdigest()==digest
        now=float(clock)
        assert 0<=last<=now<=cap
        event=json.loads(raw)
        assert event["schema"]==1 and event["sequence"]==n
        event["t"]=now
        events.append(event)
        last=now
    assert events and events[0]["kind"]=="identity"
    return events


def schedulable(p):
    return p["status"] in ("open","invalid") and p["lo"]<p["c"]-EPS and p["b"]<p["c"]-EPS


def global_floor(pieces, cutoff, gmax):
    """Include all objective-cutoff complements and the omitted true-G tail."""
    covered=0.
    floor=cutoff
    for p in sorted(pieces,key=lambda p:(p["lo"],p["hi"])):
        assert 0<=p["lo"]<=p["hi"] and p["lo"]<=covered and p["c"]>=cutoff-EPS
        covered=max(covered,p["hi"])
        floor=min(floor,p["c"],p["b"])
    assert pieces and covered>=min(cutoff,gmax)
    return floor


def regional_support(lo,hi,claims):
    """Independent lower proof on every elementary interval of the true-G cover."""
    knots=sorted({lo,hi}|{x for lower,upper,_ in claims for x in (lower,upper) if lo<x<hi})
    segments=list(zip(knots,knots[1:])) or [(lo,hi)]
    return min(max([a,0.]+[v for l,h,v in claims if l<=a and b<=h]) for a,b in segments)


def replay_H(role,directory):
    meta=read(directory/"primal/base/path.json")
    selection=read(directory/"primal/selection.json")
    trace=startup.reconstruct(ROOT,role,directory)
    fleet=read(directory/"primal/base/fleet.json")
    physical=inherited.full_fleet(ROOT,role,dict(fleet,objective=meta["F"]))
    x=directory/"hga.csv.exchange"
    initial,final=read(x/"initial.json"),read(x/"final.json")
    chosen=final if final["F"]<initial["F"]-1e-10 else initial
    assert startup.fleet_key(role,chosen["routes"])==startup.fleet_key(role,fleet["routes"])
    assert trace["complete"] and meta["complete"] and meta["valid"] and meta["descent_seeds_completed"]==25
    assert selection["mode"]=="off" and selection["calls"]==1 and selection["selected"]=="base"
    assert meta["effective_seed"]==20260626 and meta["search_lambda"]==meta["evaluation_lambda"]==role["lambda"]
    assert meta["input_SHA256"]==role["input_sha256"] and sha(directory/"primal/base/fleet.json")==meta["fleet_SHA256"]
    orders=(directory/"primal/base/initial_random_orders.txt").read_bytes().replace(b"\r\n",b"\n")
    assert len(orders.splitlines())==24 and hashlib.sha256(orders).hexdigest()==meta["initial_random_orders_SHA256"]
    assert abs(meta["G"]-physical["G"])<EPS and abs(meta["P"]-physical["P"])<EPS
    return dict(F=meta["F"],G=meta["G"],P=meta["P"],seed=meta["effective_seed"],
        fleet=meta["fleet_SHA256"],orders=meta["initial_random_orders_SHA256"],seeds=25,
        trace_sha=signature(trace["semantic_traces"]),decoded=meta["decoded_checks"],work=meta["physical_work_counter_sum"],
        H_s=meta["H_seconds"],own_verification_s=meta["original_verification_seconds"],
        initialization_s=selection["total_initialization_seconds"])


def check_quality(event,kind):
    assert event["native_status_read_return_code"]==0 and event["optimize_return_code"]==0
    assert event["native_status"] in (2,3,7,8,9,10,11,15,16,17)
    assert event["solution_count_read_return_code"]==0 and event["solution_count"]>=0
    for col in ("ObjVal","ObjBoundC","ConstrVio","BoundVio","IntVio","DualVio"):
        x=event[col]
        if x is None:
            continue
        assert math.isfinite(x)
        if event["solution_count"] and (col in ("ConstrVio","BoundVio","IntVio") or col=="DualVio" and kind=="LP"):
            assert x <= (1e-5 if col=="IntVio" else 1e-6)


def model_and_start(role,directory,call,seen_models):
    model_path=directory/"external/models"/call["model_file"]
    assert sha(model_path)==call["model_sha"]
    key=(call["model_sha"],role["input_sha256"],role["lambda"],call["lo"],call["hi"],call["cutoff"])
    if key not in seen_models:
        panel=dict(role,input_path=str(ROOT/role["input_path"]))
        fact,model=inherited.model_contract(directory,panel,model_path,"M-B")
        scope=dict(full_original=False,lower_g=call["lo"],upper_g=call["hi"],cutoff=call["cutoff"])
        scope_check=inherited.model_scope_contract(scope,model,panel)
        data=inherited.evidence.instance(ROOT,role)
        assert model["objective"][1]==0
        assert dict(model["objective"][0])=={"G":1,**{f"e_{i}":role["lambda"]*w for i,w in enumerate(data["w"][1:],1)}}
        seen_models[key]=dict(rows=fact["rows"],columns=fact["columns"],AB_rows=fact["frozen_A_B_rows_checked"],
                              scope=scope_check)
    facts=seen_models[key]
    if call["kind"]=="LP":
        return facts,None
    start_file=directory/"external/native_logs"/(call["log"]+".round68.start.json")
    receipt=read(start_file)
    assert receipt["model_sha256"]==call["model_sha"] and receipt["leaf"]==call["leaf"]
    assert bool(receipt["submitted"])==bool(call["start_submitted"])
    checked=dict(source=receipt["source"],submitted=receipt["submitted"],status=receipt["status"],
                 row_count=receipt["checked_rows"],objective=receipt["objective"],retained_model=receipt["retained_model"],
                 readback=receipt["readback_valid"],exact_vector_seen=receipt["exact_vector_observed_in_mipsol"])
    if receipt["submitted"]:
        previous=start_reader.ROOT
        try:
            start_reader.ROOT=directory
            record=start_reader.audit_model(model_path,[(start_file,receipt)],"m-binary")[0]
        finally:
            start_reader.ROOT=previous
        checked.update(vector=record["vector_sha256"],max_residual=record["maximum_absolute_residual"])
    return facts,checked


def audit(p,role,directory,build,seen_models):
    tick=time.perf_counter()
    inv,completion=read(directory/"invocation.json"),read(directory/"completion.json")
    result=read(directory/"result.json")
    assert sha(ROOT/role["input_path"])==p["input_sha256"]==role["input_sha256"]
    assert inv["argv"]==p["argv"] and inv["source"]==build["source"] and inv["pe_sha"]==build["pe_sha"]
    assert completion["mask_readback"]==4 and completion["loaded_sha"]==inv["dll_sha"]==build["dll_sha"]
    assert not completion["wrapper_killed"] and completion["rc"]==0 and completion["outer_s"]<=p["cap"]
    assert completion["result_sha"]==sha(directory/"result.json")
    assert result["process_return_code"]==0 and result["nominal_process_wall_budget_seconds"]==p["cap"]
    assert result["overall_deadline_started_at_process_entry"] and result["process_wall_time_comparable"]
    assert result["process_shutdown_margin_seconds"]==6 and result["mip_threads"]==1
    assert result["external_gini_tree_scheduling"]=="round31-nonblocking-native-bound"
    assert result["external_gini_tree_contract_initial_interval_count"]==1
    assert result["external_gini_tree_contract_split_factor"]==2 and result["external_gini_tree_contract_adaptive_max_depth"]==8
    assert result["external_gini_tree_contract_minimum_width"]==.0001
    assert read(directory/"round137_parameters.json")==dict(split_threshold=.08,delete_ab=False,delete_cr=False,delete_cg=False,loaded_after_presets=True)
    h=replay_H(role,directory)
    physical=inherited.full_fleet(ROOT,role,result)
    U=physical["F"]
    assert abs(U-result["upper_bound"])<=EPS and abs(result["initial_heuristic_UB"]-h["F"])<=EPS
    ev=lines(directory/"external/round174_events.jsonl")
    reqs=[x for x in ev if x["event"]=="request"]
    returns=[x for x in ev if x["event"]=="return"]
    assert len(reqs)==len(returns) and all(q["leaf"]==r["leaf"] for q,r in zip(reqs,returns))
    assert len(reqs)==len(csv_rows(directory/"external/paper_optimize_ledger.csv"))
    events=journal(directory,p["cap"])
    identity=events[0]
    assert identity["input_sha256"]==p["input_sha256"] and identity["preset"]=="research-round83-vds-equal-net-exchange"
    assert (identity["T"],identity["lambda"],identity["V"],identity["M"])==tuple(role[k] for k in ("T_seconds","lambda","V","M"))
    assert identity["pickup_seconds"]==identity["drop_seconds"]==60
    assert not any(e["kind"] in ("failure","source_rejected","not_started") for e in events)
    calls_by_id=collections.defaultdict(list)
    witnesses=[]
    for e in events:
        if "call" in e:
            calls_by_id[e["call"]].append(e)
        if e["kind"]=="witness":
            w=inherited.full_fleet(ROOT,role,e)
            assert abs(w["G"]-e["G"])<=EPS and abs(w["P"]-e["P"])<=EPS
            witnesses.append(dict(t=e["t"],call=e["call"],F=e["objective"],G=e["G"],source=e["source"],
                                  improving=e["improving"],fleet=signature(startup.fleet_key(role,e["routes"]))))
    assert witnesses and abs(witnesses[0]["F"]-h["F"])<EPS
    assert min(w["F"] for w in witnesses)>=U-EPS
    gmax=(role["V"]-1)/role["V"]
    calls=[]
    claims=[]
    log_counts=collections.Counter(q["log"] for q in reqs)
    log_cursor=collections.Counter()
    for q,r in zip(reqs,returns):
        cid=r["call"]
        assert cid==len(calls)+1
        batch=calls_by_id[cid]
        scope,=[e for e in batch if e["kind"]=="call"]
        returned,=[e for e in batch if e["kind"]=="returned"]
        quality,=[e for e in batch if e["kind"]=="native_quality"]
        assert returned["return_code"]==r["rc"]==0 and r["attempted"] and r["reason"]=="none"
        assert q["process_s"]<=scope["t"]<=returned["t"]<=quality["t"]<=r["process_s"]
        assert q["lo"]==scope["lower_g"] and q["hi"]==scope["upper_g"] and q["cutoff"]==scope["cutoff"]
        assert q["model_sha"]==scope["model_sha256"] and scope["native_preconditions"] and scope["leaf"]==q["leaf"]
        check_quality(quality,q["kind"])
        settings=scope["settings"]
        assert settings["read_return_code"]==0 and settings["Threads"]==1 and settings["Seed"]==p["seed"]
        assert settings["Presolve"]==-1 and all(settings[k]==v for k,v in settings["expected"].items())
        call=dict(q,**{k:v for k,v in r.items() if k not in ("event","process_s","leaf")})
        call.update(launch_s=q["process_s"],optimize_return_s=returned["t"],native_quality_s=quality["t"],
                    qualified_return_s=r["process_s"],sol_count=quality["solution_count"],settings=settings)
        call["model"],call["Start"]=model_and_start(role,directory,call,seen_models)
        raw=r["lp_obj"] if q["kind"]=="LP" and r["lp_obj"] is not None else r["ObjBoundC"]
        if r["status"]=="INFEASIBLE":
            assert any(e["kind"]=="native_infeasible" and e["qualified"] for e in batch)
            assert not any(q["lo"]<=w["G"]<=q["hi"] and w["F"]<=q["cutoff"] for w in witnesses)
            bound=q["cutoff"]
        elif r["qualified_return"] is None:
            assert r["status"] not in ("OPTIMAL","INFEASIBLE")
            bound=None
        else:
            assert raw is not None
            assert abs(min(q["cutoff"],raw)-r["qualified_return"])<=EPS
            assert all(raw<=w["F"]+EPS for w in witnesses if q["lo"]<=w["G"]<=q["hi"] and w["F"]<=q["cutoff"])
            bound=r["qualified_return"]
        if bound is not None:
            claims.append((q["lo"],q["hi"],bound))
        call["supported_regional_floor"]=bound
        filename=call["log"]
        log_file=(directory/"external/native_logs"/filename).read_text(encoding="utf-8",errors="replace")
        # Gurobi appends later Optimize calls to a leaf's LP log after an epoch change.
        sections=log_file.split("Gurobi Optimizer version ")[1:]
        assert len(sections)==log_counts[filename], (directory,filename,len(sections),log_counts[filename])
        native_log=sections[log_cursor[filename]]
        log_cursor[filename]+=1
        call["native_log_section"]=log_cursor[filename]
        call["native_fingerprints"]=list(dict.fromkeys(line.strip().split()[-1] for line in native_log.splitlines()
                                                       if "Model fingerprint:" in line))
        assert len(call["native_fingerprints"])==1
        if q["kind"]=="LP" and r["status"]=="OPTIMAL":
            paid=next(e for e in batch if e["kind"]=="bound" and e["local_available"] and not e["inconsistent"]
                      and e["native_bound"]==r["lp_obj"] and e["local_bound"]==r["qualified_return"])
            logged,=[float(line.split()[-1]) for line in native_log.splitlines() if line.startswith("Optimal objective")]
            assert abs(logged-r["lp_obj"])<=1e-8 and paid["t"]<=r["process_s"]
            call["optimal_lp_native_log_objective"]=logged
            call["paid_local_journal_sequence"]=paid["sequence"]
        call["native_log_reuse_messages"]=[line.strip() for line in native_log.splitlines()
            if "MIP start from previous solve" in line or "Continuing optimization" in line]
        calls.append(call)
    credits=[]
    for e in ev:
        if e["event"]!="am_retain":
            continue
        parent,l,r=(e[x] for x in ("parent","left","right"))
        assert len({v["call"] for v in (parent,l,r)})==3
        assert l["lo"]==parent["lo"] and l["hi"]==r["lo"] and r["hi"]==parent["hi"]
        for lp in (parent,l,r):
            c=calls[lp["call"]-1]
            assert lp["valid"] and c["kind"]=="LP" and c["status"]=="OPTIMAL" and c["qualified_return_s"]<=e["process_s"]
            assert (c["leaf"],c["model_sha"],c["epoch"],c["lo"],c["hi"],c["cutoff"],c["lp_obj"],c["qualified_return"])==(
                lp["leaf"],lp["sha"],lp["epoch"],lp["lo"],lp["hi"],lp["cutoff"],lp["raw"],lp["qualified"])
            assert c["model_file"]==f"{lp['leaf']}_epoch_{lp['epoch']}_generation_{lp['generation']}.lp"
            assert lp["epoch"]==parent["epoch"] and lp["cutoff"]==parent["cutoff"]==e["U"]
        projected=max(e["before"],min(e["U"],l["qualified"],r["qualified"]))
        assert e["registered"]==(p["arm"]=="S")
        assert e["floor"]==(projected if e["registered"] else e["before"])
        next_call=next((c for c in calls if c["launch_s"]>=e["process_s"]),None)
        credits.append(dict(e,computed_credit=projected,full_cover_L=global_floor(e["leaves"],e["U"],gmax),
            schedulable=[x["id"] for x in e["leaves"] if schedulable(x)],
            next_actual_leaf=next_call["leaf"] if next_call else None,next_kind=next_call["kind"] if next_call else None,
            next_call=next_call["call"] if next_call else None))
    for snapshot in [*reqs,*credits]:
        prior_claims=[(c["lo"],c["hi"],c["supported_regional_floor"]) for c in calls
                      if c["qualified_return_s"]<=snapshot["process_s"] and c["supported_regional_floor"] is not None]
        for piece in snapshot["leaves"]:
            assert piece["b"]<=regional_support(piece["lo"],piece["hi"],prior_claims)+EPS, (directory,piece,snapshot["process_s"])
        global_floor(snapshot["leaves"],snapshot["U"],gmax)
    marks=[]
    for name in sorted((directory/"external/native_logs").glob("*.round174.jsonl")):
        data=lines(name); launch=data[0]; cross=data[1] if len(data)>1 else None
        call=calls[launch["call"]-1]
        assert len(data) in (1,2) and launch["event"]=="target_launch" and launch["target"]==call["target"]
        assert bool(cross)==bool(call["target_seen"])
        assert launch["read_rc"]==0 and launch["BestBdStop"]>=1e100 and launch["BestObjStop"]<=-1e100 and launch["Cutoff"]>=1e100
        single=sum(schedulable(x) for x in call["leaves"])==1
        assert bool(launch["shadow"])==(single and p["arm"]=="E")
        if cross:
            assert cross["event"]=="crossing" and cross["call"]==call["call"]
            assert cross["qualified_bound"]+EPS>=launch["target"] and cross["termination_requested"]==int(not launch["shadow"])
            assert call["termination_requested"]==cross["termination_requested"]
        later=[w for w in witnesses if cross and w["call"]==call["call"] and w["t"]>cross["process_s"]]
        marks.append(dict(launch=launch,cross=cross,return_status=call["status"],return_s=call["qualified_return_s"],
            qualified_return=call["qualified_return"],ObjBoundC=call["ObjBoundC"],final_Work=call["Work"],
            subsequent_verified_improvements=[w for w in later if w["improving"]],
            final_solution_count=call["sol_count"],log=name.name))
    return finish(p,role,directory,result,h,physical,events,witnesses,calls,claims,credits,marks,completion,tick)


def finish(p,role,directory,result,h,physical,events,witnesses,calls,claims,credits,marks,completion,tick):
    U=physical["F"]
    gmax=(role["V"]-1)/role["V"]
    ext=directory/"external"
    leaf_rows=csv_rows(ext/"paper_leaf_ledger.csv")
    global_trace=csv_rows(ext/"global_bound_trace.csv")
    final_cutoff=float(global_trace[-1]["verified_global_upper_bound"])
    pieces=[]
    closed=True
    for row in leaf_rows:
        if row["status"] in ("replaced","coalesced"):
            continue
        lo,hi,b=(float(row[k]) for k in ("gamma_L","gamma_U","lower_bound"))
        supported=regional_support(lo,hi,claims)
        assert b<=supported+EPS,(directory.name,row["leaf_id"],b,supported)
        if row["status"]=="empty":
            assert any(c["status"]=="INFEASIBLE" and c["lo"]<=lo and hi<=c["hi"] and
                       c["cutoff"]>=final_cutoff-EPS for c in calls)
        if row["status"]=="closed":
            assert any(c["status"]=="OPTIMAL" and c["kind"]!="LP" and c["lo"]==lo and c["hi"]==hi and
                       c["qualified_return"] is not None and c["qualified_return"]>=U-EPS for c in calls)
        assert row["status"] in ("open","closed","empty","fathomed")
        x=dict(id=row["leaf_id"],lo=lo,hi=hi,b=b,c=final_cutoff,status=row["status"],support=supported,
               closure=row["closure_source"],sources=row["lower_bound_sources"])
        pieces.append(x)
        closed &= not schedulable(x)
    checked_floor=global_floor(pieces,final_cutoff,gmax)
    reported_L=result["lower_bound"]
    assert abs(final_cutoff-U)<EPS and abs(reported_L-checked_floor)<=EPS and reported_L<=U+EPS
    gates=("root_coverage_valid","parent_child_coverage_valid","all_leaf_bounds_valid","leaf_bounds_monotone",
           "global_bound_monotone","lifecycle_complete","feasibility_consistency_gate")
    assert all(result["external_gini_tree_"+name] for name in gates)
    cert=bool(closed and U-reported_L<=EPS)
    assert closed==result["external_gini_tree_all_relevant_leaves_closed"]
    assert cert==result["strict_certified_original_problem"]
    lp=[c for c in calls if c["kind"]=="LP"]
    mip=[c for c in calls if c["kind"]!="LP"]
    splits=[r for r in csv_rows(ext/"paper_tree_events.csv") if r["event"]=="atomic_split"]
    targets=csv_rows(ext/"native_target_ledger.csv")
    finite_am=csv_rows(ext/"adaptive_mass_decision_ledger.csv")
    for row in finite_am:
        assert float(row["tau"])==.08
    assert len(credits)==sum(r["selected_action"]=="native-target" for r in finite_am)
    assert sum(c["kind"]=="target" for c in calls)==len(targets)
    phases=csv_rows(directory/"phases.csv")
    assert phases[0]["event"]=="process_entry" and phases[-1]["event"]=="process_exit" and phases[-1]["detail"]=="rc=0"
    exit_time=float(phases[-1]["process_seconds"])
    peak=max(sum(schedulable(x) for x in item["leaves"]) for item in [*calls,*credits])
    points=[]
    for pct in (25,50,100):
        t=p["cap"]*pct/100
        finished=exit_time<=t
        proved=[(events[0]["t"],0.,"analytical_nonnegativity")]
        for c in calls:
            qtime=c["launch_s"]
            proved.append((qtime,global_floor(c["leaves"],c["cutoff"],gmax),"outer_at_request"))
            if c["kind"]!="LP" or any(l["id"]==c["leaf"] and l["lo"]==c["lo"] and l["hi"]==c["hi"] for l in c["leaves"]):
                cover=[dict(l) for l in c["leaves"]]
                for l in cover:
                    if l["id"]==c["leaf"]:
                        returned=c["cutoff"] if c["status"]=="INFEASIBLE" else c["qualified_return"]
                        if returned is not None:
                            l["b"]=max(l["b"],returned)
                proved.append((c["qualified_return_s"],global_floor(cover,c["cutoff"],gmax),"qualified_native_return"))
        proved.extend((e["process_s"],e["full_cover_L"],"outer_credit") for e in credits if e["registered"])
        prior=[v for v in proved if v[0]<=t]
        best=max(prior,key=lambda y:y[1]) if prior else None
        seen=[w for w in witnesses if w["t"]<=t]
        best_w=min(seen,key=lambda w:w["F"]) if seen else None
        online=[e for e in events if e["kind"]=="bound" and e["t"]<=t and e["global_available"]]
        online_best=max(online,key=lambda e:e["global_bound"]) if online else None
        pending=[m for m in marks if m["launch"]["process_s"]<=t<m["return_s"]]
        points.append(dict(percent=pct,cap_time=t,U=U if finished else best_w["F"] if best_w else None,
            L=reported_L if finished else best[1] if best else None,completed=finished,
            L_source="completed_producer" if finished else best[2] if best else "unknown",
            L_time=exit_time if finished else best[0] if best else None,
            U_time=exit_time if finished else best_w["t"] if best_w else None,
            provisional_journal_L=online_best["global_bound"] if online_best else None,
            provisional_journal_time=online_best["t"] if online_best else None,
            target_launched_not_yet_crossed=sum(not m["cross"] or m["cross"]["process_s"]>t for m in pending),
            target_termination_waiting_return=sum(m["cross"] is not None and m["cross"]["process_s"]<=t and
                bool(m["cross"]["termination_requested"]) for m in pending)))
    changes=[]
    for m in marks:
        k=m["launch"]["call"]
        current=calls[k-1]
        after=calls[k] if k<len(calls) else None
        changes.append(dict(call=k,shadow=m["launch"]["shadow"],old_target=m["launch"]["target"],start_U=current["U"],
            marker=m["cross"],return_U=current["verified_return_U"],return_bound=current["qualified_return"],
            return_status=current["status"],return_s=current["qualified_return_s"],Work=current["Work"],
            later_verified_improvements=len(m["subsequent_verified_improvements"]),
            next_call=after["call"] if after else None,next_leaf=after["leaf"] if after else None,
            next_U=after["U"] if after else None,next_epoch=after["epoch"] if after else None,
            next_model=after["model_sha"] if after else None,same_model_bytes=after["model_sha"]==current["model_sha"] if after else None,
            next_reused_native_model=after["reused_model"] if after else None,
            reentry_to_request_s=after["launch_s"]-current["qualified_return_s"] if after else None))
    gap=max(0.,U-reported_L)
    pending_durations=[m["return_s"]-m["cross"]["process_s"] for m in marks if m["cross"] and m["cross"]["termination_requested"]]
    row=dict(position=p["position"],block=p["block"],role=p["role"],seed=p["seed"],arm=p["arm"],run=p["run_id"],
        cap=p["cap"],state="CERT" if cert else "OPEN",U=U,L=reported_L,signed_gap=U-reported_L,
        abs_gap=gap,rel_gap=gap/max(abs(U),1e-12),cert_s=completion["outer_s"] if cert else None,
        process_s=completion["outer_s"],cpp_exit_s=exit_time,Work=sum(c["Work"] for c in calls),
        nodes=sum(c["nodes"] for c in calls),LP=len(lp),MIP=len(mip),
        LP_s=sum(c["sec"] for c in lp),MIP_s=sum(c["sec"] for c in mip),root_LP=lp[0]["qualified_return"],
        H_s=h["H_s"],H_verification_s=h["own_verification_s"],H_total_s=h["initialization_s"],
        H_F=h["F"],start_mapping_s=sum(c["start_s"] for c in mip),starts=sum(c["start_submitted"] for c in mip),
        model_build_s=result["external_gini_tree_model_build_seconds"],model_read_s=result["external_gini_tree_model_read_seconds"],
        models=result["external_gini_tree_canonical_artifact_generation_count"],
        invalidations=result["external_gini_tree_canonical_artifact_invalidation_count"],
        accepted_splits=len(splits),retained_with_gain=len(credits),registered=sum(e["registered"] for e in credits),
        credit_switch=sum(e["registered"] and e["next_actual_leaf"] not in (e["leaf"],None) for e in credits),
        credit_same=sum(e["registered"] and e["next_actual_leaf"]==e["leaf"] for e in credits),
        peak_schedulable=peak,final_cover_leaves=len(pieces),child_target_requests=len(marks),
        real_crossings=sum(bool(m["cross"]) and not m["launch"]["shadow"] for m in marks),
        shadow_crossings=sum(bool(m["cross"]) and m["launch"]["shadow"] for m in marks),
        target_unreached=sum(m["cross"] is None for m in marks),target_waiting_at_exit=points[-1]["target_termination_waiting_return"],
        completed_child_termination_requests=len(pending_durations),max_request_to_qualified_return_s=max(pending_durations,default=None),
        child_requeues=sum(r["target_kind"]=="child_disjunction" and r["status"]=="target_reached_requeue" for r in targets),
        next_requests=sum(r["target_kind"]=="next_leaf" for r in targets),
        next_unreached_deadline=sum(r["target_kind"]=="next_leaf" and r["status"]=="deadline_open" and
            r["target_reached"]=="0" for r in targets),source_qualified=True,
        cpp_raw_status=result["status"],cpp_summary_preset=result["algorithm_preset"])
    return dict(row=row,H=h,physical_final=dict(F=U,G=physical["G"],P=physical["P"],max_duration=physical["maximum_duration"]),
        calls=calls,AM_finite=finite_am,accepted_splits=splits,retains=credits,markers=marks,stop_restart=changes,
        native_targets=targets,qualified_final_cover=dict(L=checked_floor,pieces=pieces,closed=closed),
        witnesses=witnesses,checkpoints=points,journal_events=len(events),first_actual_native=req_clock(calls),
        independent_read_s=time.perf_counter()-tick)


def req_clock(calls):
    return calls[0]["launch_s"] if calls else None


def prefix_pair(b,x):
    """Match the shared decision prefix, including the launch at the first affected parent."""
    br,xr=b["row"],x["row"]
    assert br["block"]==xr["block"] and br["arm"]=="B"
    h_keys=("F","G","P","seed","fleet","orders","seeds","decoded","work","trace_sha")
    h_differences=[k for k in h_keys if b["H"][k]!=x["H"][k]]
    differences=[]
    first_x=next((e for e in x["retains"] if e["registered"]),None)
    # For E with a shadow, compare through its actual crossing. Otherwise
    # compare all common request identities and all completed pre-limit work.
    shadow=next((m for m in x["markers"] if m["launch"]["shadow"]),None)
    limit=first_x["next_call"]-1 if first_x and first_x["next_call"] else shadow["launch"]["call"] if shadow else len(x["calls"])
    if first_x and first_x["next_call"] is None:
        limit=len(x["calls"])
    for bc,xc in zip(b["calls"][:limit],x["calls"][:limit]):
        for k in ("leaf","kind","epoch","model_sha","native_fingerprints","lo","hi","cutoff","target","settings","U","next_used","leaves"):
            if bc[k]!=xc[k]: differences.append(f"call {xc['call']} {k}")
        for k in ("submitted","source","vector","objective","readback"):
            if (bc["Start"] or {}).get(k)!=(xc["Start"] or {}).get(k): differences.append(f"call {xc['call']} Start {k}")
        is_cross=shadow and xc["call"]==shadow["launch"]["call"]
        at_limit=bc["status"] in ("TIME_LIMIT","TIMELIMIT") or xc["status"] in ("TIME_LIMIT","TIMELIMIT")
        if not is_cross and not at_limit:
            for k in ("status","qualified_return","lp_obj","Work","nodes","verified_return_U"):
                if bc[k]!=xc[k]: differences.append(f"call {xc['call']} {k}")
    if len(b["calls"])<limit or not (first_x or shadow) and len(b["calls"])!=len(x["calls"]):
        differences.append("number of common requests")
    if first_x:
        y=next((e for e in b["retains"] if e["leaf"]==first_x["leaf"] and e["parent"]["call"]==first_x["parent"]["call"]),None)
        if not y: differences.append("missing corresponding frozen AM decision")
        else:
            for k in ("parent","left","right","before","U","old_target","score","next_used"):
                if y[k]!=first_x[k]:differences.append("AM "+k)
    if shadow:
        bm=next((m for m in b["markers"] if m["launch"]["call"]==shadow["launch"]["call"]),None)
        if not bm: differences.append("missing frozen child target")
        elif bool(bm["cross"])!=bool(shadow["cross"]):differences.append("only one first crossing")
        elif shadow["cross"]:
            for k in ("qualified_bound","raw_bound","Work","nodes","solution_count","native_U","physical_U"):
                if bm["cross"][k]!=shadow["cross"][k]:differences.append("crossing "+k)
        if bm and any(bm["launch"][k]!=shadow["launch"][k] for k in ("target","read_rc","BestBdStop","BestObjStop","Cutoff")):
            differences.append("target parameter readback")
    return dict(H_differences=h_differences,prefix_differences=differences,common_calls=limit,
                divergence="paid_credit" if first_x else "shadow_callback" if shadow else "untriggered",
                prefix_equal=not (h_differences or differences))


def compare(b,x):
    a,z=b["row"],x["row"]
    threshold=max(1e-6,.001*max(abs(a["U"]),1e-12))
    row=dict(block=a["block"],role=a["role"],seed=a["seed"],comparison=z["arm"]+"-B",cap=a["cap"],
             B=a["run"],candidate=z["run"],state_B=a["state"],state_X=z["state"],delta=threshold)
    for k,direction in (("U",-1),("L",1),("abs_gap",-1)):
        change=z[k]-a[k]
        score=direction*change
        row.update({k+"_B":a[k],k+"_X":z[k],"d_"+k:change,k+"_class":
                    "improved" if score>threshold else "regressed" if score< -threshold else "within_scale"})
    for k in ("rel_gap","Work","nodes","LP","MIP","start_mapping_s","model_build_s","model_read_s"):
        row["d_"+k]=z[k]-a[k]
    row.update(Work_B=a["Work"],Work_X=z["Work"],Work_ratio=z["Work"]/a["Work"] if a["Work"] else None,
               T_B=a["cert_s"],T_X=z["cert_s"],d_T=None,T_ratio=None,time_scale=None,time_class=None)
    if a["cert_s"] is not None and z["cert_s"] is not None:
        dt=z["cert_s"]-a["cert_s"]
        scale=max(2.,.1*a["cert_s"])
        row.update(d_T=dt,T_ratio=z["cert_s"]/a["cert_s"],time_scale=scale,
                   time_class="faster" if dt< -scale else "slower" if dt>scale else "within_scale")
    row.update(prefix_pair(b,x))
    return row


def summarize(audits,dest):
    positions=sorted(audits,key=lambda a:a["row"]["position"])
    table(dest/"arms.csv",[a["row"] for a in positions])
    pairs=[]
    for b in positions:
        if b["row"]["arm"]=="B":
            pairs.extend(compare(b,x) for x in positions if x["row"]["block"]==b["row"]["block"] and x is not b)
    table(dest/"pairs.csv",pairs)
    table(dest/"checkpoints.csv",[dict(run=a["row"]["run"],**pt) for a in positions for pt in a["checkpoints"]])
    event_rows=[]
    for a in positions:
        for e in a["retains"]:
            others=[dict(leaf=x["id"],lower=x["b"]) for x in e["leaves"] if x["id"]!=e["leaf"] and schedulable(x)]
            event_rows.append(dict(run=a["row"]["run"],**{k:v for k,v in e.items() if k!="event"},
                other_schedulable=others,other_lower_min=min((x["lower"] for x in others),default=None)))
    table(dest/"events.csv",event_rows)
    table(dest/"native_calls.csv",[dict(run=a["row"]["run"],**{k:v for k,v in c.items() if k not in ("event","leaves","settings","model")})
                                  for a in positions for c in a["calls"]])
    save(dest/"stops.json",[{ "run":a["row"]["run"],"events":a["stop_restart"]} for a in positions])
    return pairs


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--raw",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--positions",type=int,nargs="*")
    parser.add_argument("--summarize-only",action="store_true")
    args=parser.parse_args()
    dest=args.out.resolve()
    dest.mkdir(parents=True,exist_ok=True)
    matrix=read(OUT/"matrix_frozen.json")
    build=read(OUT/"build_manifest.json")
    seen={}
    audits=[]
    for p in matrix["positions"]:
        if args.positions and p["position"] not in args.positions:
            continue
        name=dest/"audits"/f"{p['position']:02d}.json"
        if args.summarize_only:
            a=read(name)
        else:
            a=audit(p,matrix["inputs"][p["role"]],args.raw.resolve()/p["run_id"],build,seen)
            save(name,a)
            print(p["run_id"],a["row"]["state"],a["row"]["U"],a["row"]["L"],round(a["independent_read_s"],3),flush=True)
        audits.append(a)
    summarize(audits,dest)


if __name__=="__main__":
    main()
