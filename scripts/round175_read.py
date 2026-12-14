"""Audit completed Round175 GI/native producers without calling a solver.

Reuses the portable R174 journal, physical verifier and model reader.
The call and final-cover checks below are adapted from round174_read.
"""
import argparse
import collections
import csv
import json
import math
from pathlib import Path
import re
import time

from round174_read import (EPS, ROOT, read, lines, csv_rows, sha, signature, save, table,
    journal, schedulable, global_floor, regional_support, replay_H, check_quality, model_and_start,
    inherited, startup, prefix_pair)

OUT=ROOT/"results/unified_exact_round175"


def audit_gi(p,role,directory,build,seen_models):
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
        call["native_start_messages"]=[x.strip() for x in native_log.splitlines() if "MIP start" in x]
        call["start_accepted"]=any("Loaded user MIP start" in x for x in call["native_start_messages"])
        call["quality"]=quality
        call["optimize_s"]=scope["t"]
        call.update(native_shape(native_log))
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
        assert e["registered"]==(p.get("controller",p["arm"])=="S")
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
        assert bool(launch["shadow"])==(single and p["arm"]=="E" and "child_disjunction" in name.name)
        if cross:
            assert cross["event"]=="crossing" and cross["call"]==call["call"]
            assert cross["qualified_bound"]+EPS>=launch["target"] and cross["termination_requested"]==int(not launch["shadow"])
            assert call["termination_requested"]==cross["termination_requested"]
        later=[w for w in witnesses if cross and w["call"]==call["call"] and w["t"]>cross["process_s"]]
        marks.append(dict(launch=launch,cross=cross,return_status=call["status"],return_s=call["qualified_return_s"],
            qualified_return=call["qualified_return"],ObjBoundC=call["ObjBoundC"],final_Work=call["Work"],
            subsequent_verified_improvements=[w for w in later if w["improving"]],
            final_solution_count=call["sol_count"],log=name.name))
    a=finish(p,role,directory,result,h,physical,events,witnesses,calls,claims,credits,marks,completion,tick)
    a["decisions"]=check_decisions(ev,role,directory,calls,claims,p["arm"])
    a["shadow"]=shadow_ledger(a)
    return a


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
    for pct in (25,50,75,100):
        t=p["cap"]*pct/100
        finished=completion["outer_s"]<=t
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
            L_time=completion["outer_s"] if finished else best[0] if best else None,
            U_time=completion["outer_s"] if finished else best_w["t"] if best_w else None,
            provisional_journal_L=online_best["global_bound"] if online_best else None,
            provisional_journal_time=online_best["t"] if online_best else None,
            target_launched_not_yet_crossed=sum(not m["cross"] or m["cross"]["process_s"]>t for m in pending),
            target_termination_waiting_return=sum(m["cross"] is not None and m["cross"]["process_s"]<=t and
                bool(m["cross"]["termination_requested"]) for m in pending)))
    all_marks=marks
    marks=[m for m in all_marks if "child_disjunction" in m["log"]]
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
        abs_gap=gap,rel_gap=gap/U if U>0 else None,cert_s=completion["outer_s"] if cert else None,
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
    row.update(true_G=physical["G"],true_P=physical["P"])
    return dict(row=row,H=h,physical_final=dict(F=U,G=physical["G"],P=physical["P"],max_duration=physical["maximum_duration"]),
        calls=calls,AM_finite=finite_am,accepted_splits=splits,retains=credits,markers=all_marks,stop_restart=changes,
        native_targets=targets,qualified_final_cover=dict(L=checked_floor,pieces=pieces,closed=closed),
        witnesses=witnesses,checkpoints=points,journal_events=len(events),first_actual_native=req_clock(calls),
        independent_read_s=time.perf_counter()-tick)


def req_clock(calls):
    return calls[0]["launch_s"] if calls else None


# Pure matrix and vector checks from the original compact paid-start audit.
core=inherited
def start_audit(root,p,d):
    base=d/'native.log.round112.start'
    a=read(Path(str(base)+'.before.matrix.json'));b=read(Path(str(base)+'.after.matrix.json'))
    assert a==b,'Start changed actual native matrix/domain/objective/name metadata'
    lp=core.lp_model(d/'compact.lp');names=[c[0] for c in a['columns']]
    assert len(names)==len(set(names))==len(lp['order']) and set(names)==set(lp['order'])
    co=dict(lp['objective'][0]);assert a['sense']==1 and a['constant']==lp['objective'][1]
    for name,typ,lo,hi,obj in a['columns']:
        assert lp['types'][name]==typ and lp['bounds'][name]==(lo,hi) and obj==co.get(name,0)
    rows=[]
    for name,sense,rhs,terms in a['rows']:
        merged=collections.defaultdict(float)
        for idx,v in terms:merged[names[idx]]+=v
        rows.append((tuple(sorted((n,v) for n,v in merged.items() if v)),{'<':'<=','>':'>=','=':'='}[sense],rhs))
    assert rows==lp['rows'],'all original row coefficients/order/senses/RHS must match'
    with Path(str(base)+'.values.csv').open(newline='',encoding='utf-8') as f:vectors=list(csv.DictReader(f))
    assert [v['variable'] for v in vectors]==names and len(vectors)==len(a['columns'])
    values={v['variable']:float(v['value']) for v in vectors}
    for v,c in zip(vectors,a['columns']):
        val=values[v['variable']]
        assert math.isfinite(val) and val==float(v['readback']) and v['type']==c[1]
        assert c[2]-1e-7<=val<=c[3]+1e-7
        if c[1] in 'BIN':assert abs(val-round(val))<=1e-7
    maxv=0
    for terms,sense,rhs in rows:
        lhs=sum(v*values[n] for n,v in terms)
        violation=abs(lhs-rhs) if sense=='=' else max(0,lhs-rhs) if sense=='<=' else max(0,rhs-lhs)
        maxv=max(maxv,violation);assert violation<=1e-7
    objective=a['constant']+sum(c[4]*values[c[0]] for c in a['columns'])
    seed=read(d/'result.json.round112.startup.json');physical=core.full_fleet(root,p,seed)
    assert abs(physical['F']-objective)<=1e-7
    receipt=read(Path(str(base)+'.json'))
    assert receipt['submitted'] and receipt['submission_count']==1 and receipt['readback_valid'] and receipt['matrix_unchanged']
    assert receipt['columns']==len(names) and receipt['rows_checked']==len(rows)
    return dict(columns=len(names),rows=len(rows),maximum_row_violation=maxv,objective=objective,
        all_native_columns_checked=True,all_original_numeric_rows_checked=True,names_metadata_also_unchanged=True,
        before_SHA=sha(Path(str(base)+'.before.matrix.json')),after_SHA=sha(Path(str(base)+'.after.matrix.json')),vector_SHA=sha(Path(str(base)+'.values.csv')))



def native_shape(log):
    stats={}
    for key,pattern in (("model",r'Optimize a model with (\d+) rows, (\d+) columns and (\d+) nonzeros'),
                        ("presolved",r'Presolved: (\d+) rows, (\d+) columns, (\d+) nonzeros')):
        m=re.search(pattern,log)
        if m:
            stats[key+"_shape"]=list(map(int,m.groups()))
    for key,pattern in (("root_relaxation_s",r'Root relaxation: [^\n]*?([\d.]+) seconds'),
                        ("presolve_s",r'Presolve time: ([\d.]+)s'),
                        ("reported_peak_GB",r'Maximum memory usage: ([\d.]+) GB')):
        m=re.search(pattern,log)
        stats[key]=float(m[1]) if m else None
    return stats


def check_decisions(events,role,directory,calls,claims,arm):
    observations=[]
    global_rows=[r for r in csv_rows(directory/'external/global_bound_trace.csv') if r['event_type']=='paid_child_cover']
    registered=0
    for e in events:
        if e['event'] not in ('select','frontier','am_retain','request'):
            continue
        active=next((p for p in e['leaves'] if p['id']==e['leaf']),None)
        b=active['b'] if active else None  # speculative LP is not in the authoritative cover
        rival=[p['b'] for p in e['leaves'] if p['id']!=e['leaf'] and schedulable(p)]
        other=min(rival,default=None)
        higher=min((v for v in rival if b is not None and v>b+EPS),default=None)
        weaker=b is not None and other is not None and other+EPS<b
        target=higher if active and schedulable(active) and not weaker and not e['next_used'] else None
        floor=global_floor(e['leaves'],e['U'],(role['V']-1)/role['V'])
        assert (b,other,higher,target,floor)==tuple(e[k] for k in ('selected_b','other_min','strict_higher','eligible_next','complete_L')),e
        if e['event']=='select':
            assert active and (schedulable(active) or e['U']<=EPS)
            assert not weaker or (arm=='D' and e.get('building'))
        if e['event']=='request' and e['kind']=='target' and '_next_leaf_' in e['log']:
            assert active and schedulable(active) and not weaker and arm not in ('N','root','flat')
            if arm=='R':
                assert e['target']==higher
            else:
                assert e['target']==target and not e['next_used']
        if e['event']=='am_retain':
            denom=max(e['U']-e['before'],EPS,1e-12)
            v=[min(1,max(0,(e[k]['qualified']-e['before'])/denom)) for k in ('left','right')]
            score=min(v)*sum(v)*.5
            assert abs(score-e['score'])<1e-12 and score<.08
            if e['registered']:
                raw=global_rows[registered]
                registered+=1
                assert raw['active_leaf']==e['leaf'] and float(raw['active_leaf_valid_lower_bound'])==b
                assert (float(raw['other_open_leaf_min_valid_lower_bound']) if raw['other_open_leaf_min_valid_lower_bound'] else None)==other
                assert abs(float(raw['valid_global_lower_bound'])-floor)<1e-12
        for p in e['leaves']:
            prior=[(c['lo'],c['hi'],c['supported_regional_floor']) for c in calls
                   if c['qualified_return_s']<=e['process_s'] and c['supported_regional_floor'] is not None]
            assert p['b']<=regional_support(p['lo'],p['hi'],prior)+EPS
        live=[p for p in e['leaves'] if schedulable(p)]
        weak=min((p['b'] for p in live),default=math.inf)
        nxt=next((c for c in calls if c['launch_s']>=e['process_s']),None)
        observations.append(dict(e,eligible_ids=[p['id'] for p in live],requeue=weaker,
            exact_ties=sum(p['b']==weak for p in live),plateau=sum(p['b']<=weak+EPS for p in live),
            near_ties=sum(weak+EPS<p['b']<=weak+1e-4 for p in live),
            next_actual_call=nxt['call'] if nxt else None,next_actual_leaf=nxt['leaf'] if nxt else None))
    assert len(global_rows)==registered
    return observations


def shadow_ledger(a):
    rows=[]
    for e in a['retains']:
        if e['registered']:
            continue
        joint=e['computed_credit']
        other=[x for x in e['leaves'] if x['id']!=e['leaf']]
        old=min([e['before'],e['U']]+[p['b'] for p in other])
        new=min([joint,e['U']]+[p['b'] for p in other])
        ready=max(a['calls'][e[k]['call']-1]['qualified_return_s'] for k in ('left','right'))
        match=next((c for c in a['calls'] if c['leaf']==e['leaf'] and c['launch_s']>=e['process_s']
                    and c['supported_regional_floor'] is not None and c['supported_regional_floor']+EPS>=joint),None)
        rows.append(dict(leaf=e['leaf'],old_b=e['before'],joint=joint,increment=joint-e['before'],old_L=old,
            available_L=new,proof_ready_s=ready,decision_s=e['process_s'],registered=False,
            prunable=joint>=e['U']-EPS,weaker_rival=any(schedulable(p) and p['b']+EPS<joint for p in other),
            caught_at_return_s=match['qualified_return_s'] if match else None,
            caught_by_call=match['call'] if match else None))
    return rows


def stock_zero(role,physical):
    data=inherited.evidence.instance(ROOT,role)
    y=physical['Y']
    return all(y[i]*data['D'][1]==y[1]*data['D'][i] and
        (not role['lambda'] or not data['w'][i] or y[i]==data['D'][i]) for i in range(1,role['V']+1))


def audit_compact(p,role,d,build,seen_models):
    start=time.perf_counter()
    inv,receipt=read(d/'invocation.json'),read(d/'completion.json')
    r=read(d/'result.json')
    assert inv['argv']==p['argv'] and inv['pe_sha']==build['pe_sha'] and inv['source']==build['source']
    assert sha(ROOT/role['input_path'])==p['input_sha256']==role['input_sha256']
    assert receipt['rc']==0 and not receipt['wrapper_killed'] and receipt['mask_readback']==4
    assert receipt['loaded_sha']==build['dll_sha'] and receipt['outer_s']<=p['cap']
    assert receipt['result_sha']==sha(d/'result.json') and r['process_return_code']==0
    assert r['overall_deadline_started_at_process_entry'] and r['process_wall_time_comparable']
    assert r['process_shutdown_margin_seconds']==6 and r['mip_threads']==1
    assert r['gurobi_native_domain_audit_passed'] and r['gurobi_lifecycle_valid']
    assert r['gurobi_mip_gap_effective']==r['gurobi_mip_gap_abs_effective']==0
    compact=p['compact']
    assert sha(d/'compact.lp')==compact['canonical_sha256'] and r['gurobi_model_fingerprint']==compact['fingerprint']
    assert (r['gurobi_num_constrs'],r['gurobi_num_vars'])==(compact['rows'],compact['columns'])
    events=journal(d,p['cap'])
    ident=events[0]
    assert ident['input_sha256']==p['input_sha256']
    assert (ident['T'],ident['lambda'],ident['V'],ident['M'])==tuple(role[k] for k in ('T_seconds','lambda','V','M'))
    assert ident['pickup_seconds']==ident['drop_seconds']==60
    scope,=[e for e in events if e['kind']=='call']
    done,=[e for e in events if e['kind']=='returned']
    quality,=[e for e in events if e['kind']=='native_quality']
    assert scope['full_original'] and scope['native_preconditions'] and scope['model_sha256']==compact['canonical_sha256']
    assert scope['call']==done['call']==quality['call']==1 and done['return_code']==0
    assert scope['t']<=done['t']<=quality['t']
    settings=scope['settings']
    assert settings['read_return_code']==0 and settings['Threads']==1 and settings['Seed']==p['seed']
    assert settings['Presolve']==-1 and all(settings[k]==v for k,v in settings['expected'].items())
    check_quality(quality,'MIP')
    physical=inherited.full_fleet(ROOT,role,r)
    U=physical['F']
    assert abs(U-r['upper_bound'])<=EPS
    zero=stock_zero(role,physical)
    rejected=any(e['kind'] in ('failure','source_rejected','not_started') for e in events)
    assert not rejected or zero
    witnesses=[]
    for e in events:
        if e['kind']=='witness':
            w=inherited.full_fleet(ROOT,role,e)
            assert abs(w['G']-e['G'])<=EPS and abs(w['P']-e['P'])<=EPS
            witnesses.append(dict(t=e['t'],call=e['call'],F=e['objective'],G=e['G'],source=e['source'],
                improving=e['improving'],fleet=signature(startup.fleet_key(role,e['routes']))))
    assert witnesses and min(w['F'] for w in witnesses)>=U-EPS
    phases=csv_rows(d/'phases.csv')
    assert phases[0]['event']=='process_entry' and phases[-1]['event']=='process_exit' and phases[-1]['detail']=='rc=0'
    text=(d/'native.log').read_text(errors='replace')
    info=native_shape(text)
    msg=[s.strip() for s in text.splitlines() if 'MIP start' in s]
    paid=p['arm']=='PS'
    h=None
    submitted=None
    init=0
    mapping=0
    if paid:
        seed=read(d/'result.json.round112.startup.json')
        own=inherited.full_fleet(ROOT,role,seed)
        trace=startup.reconstruct(ROOT,role,d)
        assert trace['complete'] and abs(witnesses[0]['F']-own['F'])<=EPS
        submitted=start_audit(ROOT,role,d)
        mapping=read(d/'native.log.round112.start.json')['mapping_validation_submission_seconds']
        h_times=[float(r['process_seconds']) for r in phases if r['event']=='round112_ENS_H']
        assert len(h_times)==2
        init=h_times[1]-h_times[0]
        h=dict(F=own['F'],G=own['G'],P=own['P'],trace_sha=signature(trace['semantic_traces']),
            seeds=len(trace['seed_ids']),fleet=signature(trace['fleet']),initialization_s=init)
    else:
        assert not msg and not (d/'hga.csv.exchange').exists() and not list(d.glob('*.round112.start*'))
        assert not any(e['event'] in ('round112_ENS_H','hga_start') for e in phases)
    L=r['lower_bound']
    assert L<=U+EPS
    if not rejected:
        if r['native_mip_best_bound_available']:
            assert abs(r['native_mip_best_bound']-L)<=EPS and abs(quality['ObjBoundC']-L)<=EPS
            printed=re.findall(r'Best objective [^,]+, best bound ([^,]+), gap',text)
            assert printed and abs(float(printed[-1])-L)<=EPS
        else:
            assert L==0 and not r['strict_certified_original_problem']
    else:
        assert L==0
    cert=bool(zero or (r['gurobi_status']==2 and abs(U-L)<=EPS and not rejected))
    assert bool(r['strict_certified_original_problem'])==cert
    points=[]
    for percent in (25,50,75,100):
        t=p['cap']*percent/100
        finished=receipt['outer_s']<=t
        witness=min((w for w in witnesses if w['t']<=t),key=lambda w:w['F'],default=None)
        live=max((e for e in events if e['kind']=='bound' and e['t']<=t and e['global_available']),
                 key=lambda e:e['global_bound'],default=None)
        points.append(dict(percent=percent,cap_time=t,completed=finished,
            U=U if finished else witness['F'] if witness else None,L=L if finished else 0,
            L_source='completed_producer' if finished else 'analytical_nonnegativity',
            U_time=receipt['outer_s'] if finished else witness['t'] if witness else None,
            L_time=receipt['outer_s'] if finished else 0,provisional_journal_L=live['global_bound'] if live else None,
            provisional_journal_time=live['t'] if live else None))
    gap=max(0.,U-L)
    call=dict(kind='compact',leaf='full',call=1,quality=quality,settings=settings,Start=submitted,
        model_sha=compact['canonical_sha256'],launch_s=scope['t'],optimize_s=scope['t'],optimize_return_s=done['t'],
        qualified_return_s=quality['t'],status=r['gurobi_status_text'],ObjBoundC=quality['ObjBoundC'],
        nodes=r['gurobi_node_count'],Work=r['gurobi_work'],sec=r['gurobi_runtime'],native_start_messages=msg,
        start_accepted=any('Loaded user MIP start' in x for x in msg),**info)
    row=dict(position=p['position'],block=p['block'],role=p['role'],seed=p['seed'],arm=p['arm'],run=p['run_id'],
        cap=p['cap'],state='CERT' if cert else 'OPEN',U=U,L=L,signed_gap=U-L,abs_gap=gap,rel_gap=gap/U if U>0 else None,
        true_G=physical['G'],true_P=physical['P'],cert_s=receipt['outer_s'] if cert else None,
        process_s=receipt['outer_s'],cpp_exit_s=float(phases[-1]['process_seconds']),
        Work=call['Work'],nodes=call['nodes'],LP=0,MIP=1,LP_s=0,MIP_s=call['sec'],H_total_s=init,
        H_F=h['F'] if paid else None,start_mapping_s=mapping,starts=int(paid),models=1,source_qualified=not rejected,
        cpp_raw_status=r['status'],cpp_summary_preset=r['algorithm_preset'])
    return dict(row=row,H=h,physical_final=physical,calls=[call],witnesses=witnesses,checkpoints=points,
        journal_events=len(events),independent_read_s=time.perf_counter()-start)


def am_replay(a):
    result=[]
    for entry in a.get('AM_finite',[]):
        if not all(entry[k] for k in ('B_p','B_L','B_R','U','S_AM')):
            continue
        b,l,r,u=map(float,[entry[k] for k in ('B_p','B_L','B_R','U')])
        if not all(math.isfinite(v) for v in [b,l,r,u]):
            continue
        gap=max(u-b,EPS,1e-12)
        v=[max(0.,min(1.,(x-b)/gap)) for x in (l,r)]
        score=min(v)*sum(v)/2
        tol=min(1,max(EPS,32*math.ulp(1.)*max(1,abs(b),abs(l),abs(r),abs(u)))/gap+32*math.ulp(1.))
        assert abs(score-float(entry['S_AM']))<1e-12 and abs(tol-float(entry['score_tolerance']))<1e-12
        decisions=['terminal' if min(l,r)<=b+EPS else 'split' if score+tol>=tau else 'retain' for tau in (.04,.08,.16)]
        result.append(dict(entry,margin=score-.08,decisions=decisions,can_change=len(set(decisions))>1))
    return result


def qualify(p,role,d,build,seen):
    tick=time.perf_counter()
    audit=audit_compact if p['compact'] else audit_gi
    a=audit(p,role,d,build,seen)
    r=read(d/'result.json')
    row=a['row']
    physical=inherited.full_fleet(ROOT,role,r)
    zero=stock_zero(role,physical)
    assert not zero or (row['state']=='CERT' and abs(row['U'])<EPS)
    if row['state']=='CERT':
        assert abs(row['signed_gap'])<=EPS
    if not p['compact']:
        opts=csv_rows(d/'external/paper_optimize_ledger.csv')
        for c,t in zip(a['calls'],opts,strict=True):
            assert c['model_sha']==t['model_sha256'] and c['Work']==float(t['work'])
            c['memory_gb']=float(t['memory_gb'])
            c['integer_domain_restored']=t['integer_domain_restored']
            c['basis_reuse_status']=t['basis_reuse_status']
            if c['kind']=='LP':
                assert t['integer_domain_restored']=='1'  # flag written on the LP-to-integer transition
            else:
                if not c['start_submitted']:
                    assert not c['start_accepted']
        a['AM_replay']=am_replay(a)
        if p['stage']=='IV':
            import round175_schedule
            a['schedule']=round175_schedule.inspect(a,d,role)
    row.update(stage=p['stage'],version=p['version'],input_sha=p['input_sha256'],T=p['T'],Q=role['Q_vector'],
               lambda_decimal17=role['lambda_decimal17'],source=build['source'],PE=build['pe_sha'],DLL=build['dll_sha'],
               physical_qualified=True,independent_zero=zero,performance_eligible=True,
               basis='independent_exact_stock_zero' if zero else 'native_full_original' if p['compact'] else 'qualified_complete_cover',
               return_loads=physical['return_loads'],max_duration=physical['maximum_duration'],
               native_start_acceptances=sum(c['start_accepted'] for c in a['calls']),
               last_verified_improvement_s=max((w['t'] for w in a['witnesses'] if w['improving']),default=None),
               invocation_sha=sha(d/'invocation.json'),completion_sha=sha(d/'completion.json'),result_sha=sha(d/'result.json'),
               fleet_sha=sha(d/'fleet.json') if (d/'fleet.json').exists() else signature(physical['routes']),
               peak_gb=r.get('external_gini_tree_peak_memory_gb') if not p['compact'] else r.get('gurobi_max_mem_used'),
               verify_s=time.perf_counter()-tick)
    if row['last_verified_improvement_s'] is not None:
        row['tail_s']=row['process_s']-row['last_verified_improvement_s']
    a['physical_final']=physical
    for point in a['checkpoints']:
        point['signed_gap']=point['U']-point['L'] if point['U'] is not None and point['L'] is not None else None
        point['abs_gap']=max(0.,point['signed_gap']) if point['signed_gap'] is not None else None
        point['rel_gap']=point['abs_gap']/point['U'] if point['abs_gap'] is not None and point['U']>0 else None
    return a


def compare(b,x):
    r,y=b['row'],x['row']
    assert all(r[k]==y[k] for k in ('stage','block','source','input_sha','T','Q','lambda_decimal17','seed','cap','PE','DLL'))
    if r['version']!=y['version']:
        assert r['role']==y['role']
        if r['stage']=='IV':
            if y['version']=='IVguard':
                assert r['version']=='IV' and r['block']==1 and r['arm'] in ('C','root')
                assert y['arm']=='flat' and r['seed']==0 and r['role']=='K-15-S'
            else:
                assert (r['version'],y['version'])==('IVscreen','IVfollow')
                assert r['block'] in (12,13) and r['arm']=='B' and y['arm']=='C'
        else:
            assert r['version']=='III' and y['version']=='IIIx' and r['block']==5 and r['seed']==0
            assert r['arm'] in ('C','G1','Q1') and y['arm']=='G1+Q1' and r['role']=='R171-X50-S-C'
    assert r['performance_eligible'] and y['performance_eligible']
    delta=max(1e-6,.001*max(abs(r['U']),1e-12))
    p=dict(stage=r['stage'],version=r['version'],block=r['block'],role=r['role'],seed=r['seed'],cap=r['cap'],
           comparison=y['arm']+'-'+r['arm'],ref=r['run'],candidate=y['run'],ref_state=r['state'],state=y['state'],
           state_pair=y['state']+'/'+r['state'],scale=delta,ref_targets=r.get('child_target_requests'),
           ref_next=r.get('next_requests'),ref_splits=r.get('accepted_splits'),candidate_registrations=y.get('registered'))
    if r['version']!=y['version']:
        p.update(ref_version=r['version'],version=y['version'],shared_reference=True)
    for k in ('U','L','abs_gap','signed_gap','rel_gap','Work','nodes','cert_s'):
        p['ref_'+k]=r[k]
        p[k]=y[k]
        change=y[k]-r[k] if y[k] is not None and r[k] is not None else None
        p['d_'+k]=change
        p['ratio_'+k]=y[k]/r[k] if change is not None and r[k]>0 else None
        if k in ('U','L','abs_gap'):
            value=change if k=='L' else -change
            p[k+'_direction']='gain' if value>delta else 'loss' if value<-delta else 'close'
            p[k+'_raw_direction']='gain' if value>0 else 'loss' if value<0 else 'equal'
    p['tradeoff']=p['d_U']*p['d_L']>0
    p['scaled_tradeoff']={p['U_direction'],p['L_direction']}=={'gain','loss'}
    if r['state']==y['state']=='CERT':
        assert abs(p['d_U'])<=EPS
        p['cert_scale_s']=max(2,.10*r['cert_s'])
        p['certificate_direction']='gain' if p['d_cert_s']<-p['cert_scale_s'] else 'loss' if p['d_cert_s']>p['cert_scale_s'] else 'close'
    elif r['state']==y['state']=='OPEN':
        p['certificate_direction']='both_OPEN'
    else:
        p['certificate_direction']='added' if y['state']=='CERT' else 'lost'
    if r['arm']=='B' and y['arm'] in ('S','E'):
        p.update(prefix_pair(b,x))
    elif r['arm']=='P':
        p.update(common_calls=0,divergence='own_paid_start' if y['arm']=='PS' else 'own_H_and_GI_model')
    return p


def tables(audits,out):
    groups=collections.defaultdict(dict)
    for a in audits:
        groups[a['row']['block']][a['row']['arm']]=a
    pairs=[]
    migrations=[]
    for block,group in groups.items():
        for ref,candidate in [('B','S'),('P','B'),('P','S'),('B','E'),('P','PS')]:
            if ref in group and candidate in group:
                pairs.append(compare(group[ref],group[candidate]))
        if all(arm in group for arm in ('B','S','P')):
            rel={p['comparison']:p for p in pairs if p['block']==block}
            b,s,change=[rel[k] for k in ('B-P','S-P','S-B')]
            m=dict(block=block,role=b['role'],seed=b['seed'],cap=b['cap'],exposure=change['divergence'],
                   B_to_S=change['certificate_direction'],P_U_better_than_B=b['U_direction']=='loss',
                   slower_still_ahead=change['certificate_direction']=='loss' and s['certificate_direction'] in ('gain','added'))
            for k in ['certificate_direction','U_direction','L_direction','abs_gap_direction']:
                u,v=b[k],s[k]
                m['B_'+k],m['S_'+k]=u,v
                m[k]=('preserved' if u==v else 'reversal' if {u,v} in ({'gain','loss'},{'added','lost'}) else
                      'added' if v in ('gain','added') else 'lost' if u in ('gain','added') else 'changed')
            migrations.append(m)
    table(out/'arms.csv',[a['row'] for a in audits])
    table(out/'pairs.csv',pairs)
    table(out/'migration.csv',migrations)
    for label,key in [('checkpoints','checkpoints'),('native_calls','calls'),('decisions','decisions'),
                      ('retains','retains'),('shadow','shadow'),('stops','stop_restart'),('AM','AM_replay'),
                      ('witnesses','witnesses'),('target_markers','markers')]:
        table(out/(label+'.csv'),[dict(t,run=a['row']['run']) for a in audits for t in a.get(key,[])])
    for label in ('B-P','S-P'):
        table(out/(label+'.csv'),[p for p in pairs if p['comparison']==label])
    save(out/'costs.json',dict(n=len(audits),pairs=len(pairs),
        **{k:sum(a['row'][k] for a in audits) for k in ('cap','process_s','verify_s','LP','MIP','LP_s','MIP_s','nodes','Work')},
        status=dict(collections.Counter(a['row']['state'] for a in audits))))


def run(version,raw,out,positions=None):
    folder=OUT/version
    assert sha(folder/'matrix.json')==read(folder/'commitment.json')['matrix_sha']
    matrix=read(folder/'matrix.json')
    assert matrix['build_sha']==sha(folder/'build.json') and matrix['physical_sha']==sha(OUT/'physical.json')
    build=read(folder/'build.json')
    inputs=read(OUT/'physical.json')['inputs']
    if (folder/'extra_inputs.json').exists():
        inputs.update(read(folder/'extra_inputs.json'))
    out.mkdir(parents=True,exist_ok=True)
    audits=[]
    models={}
    for p in matrix['positions']:
        if positions and p['position'] not in positions:
            continue
        d=raw/version/p['run_id']
        assert read(d/'invocation.json')['matrix_sha']==sha(folder/'matrix.json')
        a=qualify(p,inputs[p['role']],d,build,models)
        save(out/'audits'/(p['run_id']+'.json'),a)
        audits.append(a)
        print('Verified',p['run_id'],a['row']['state'],flush=True)
    tables(audits,out)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version')
    parser.add_argument('--raw',type=Path,default=ROOT.parents[1]/'raw/round175')
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--positions',type=int,nargs='+')
    args=parser.parse_args()
    run(args.version,args.raw,args.out,args.positions)
