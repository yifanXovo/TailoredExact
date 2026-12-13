"""Read the Stage II carriers with the standard library only. No Optimize."""
import argparse
from collections import Counter,defaultdict
import csv
import hashlib
import math
from pathlib import Path
import statistics
import time

from round175_plan import OUT,ROOT,read,write,sha
from round175_freeze import RAW
from round174_read import table
from round175_geometry import independent,support,check_tail,excess,eval_row
from round108_reader import lp_model
from round107_reader import instance

F=OUT/'II'


def records(path):
    with path.open(encoding='utf-8-sig',newline='') as file:
        return list(csv.DictReader(file))


def point(d,q):
    if q['status']!='2':
        assert not q['vector_sha'] and not q['objective']
        return {}
    file=d/(q['key']+'.csv')
    assert sha(file)==q['vector_sha']
    x={row['name']:float(row['value']) for row in records(file)}
    assert len(x)==int(q['columns']) and all(map(math.isfinite,x.values()))
    return x


def projection(x,model,role,s):
    n=role['V']
    S=math.fsum(x[f'r_{i}'] for i in range(1,n+1))
    t=n*s['hi']*S/(n-1)
    pairs={(i,j):f'h_{i}_{j}' for i in range(1,n+1) for j in range(i+1,n+1)}
    d={name:abs(x[f'r_{i}']-x[f'r_{j}']) for (i,j),name in pairs.items()}
    a=instance(ROOT,role)
    upper={}
    for (i,j),name in pairs.items():
        l,u=model['bounds'][name]
        assert l==0 and abs(u-a['c'][i]/a['D'][i]-a['c'][j]/a['D'][j])<1e-10
        upper[name]=min(u,t)
    low,high=math.fsum(d.values()),math.fsum(upper.values())
    target=max(low,n*s['lo']*S)
    assert target<=high+2e-6 and all(d[k]<=u+2e-6 for k,u in upper.items())
    frac=min(1,(target-low)/(high-low)) if high>low else 0
    return {**x,**{k:v+frac*(upper[k]-v) for k,v in d.items()}}


def verify_primal(x,model,rows,fixed=None):
    assert x.keys()==model['bounds'].keys()
    worst=max(max(lo-x[k],x[k]-hi,0) for k,(lo,hi) in model['bounds'].items())
    residual=max(eval_row(row,x) for row in model['rows'])
    worst=max(worst,residual)
    if rows:
        worst=max(worst,max(excess(t,c,x)[0] for _,_,t,c,_ in rows))
    if fixed:
        worst=max(worst,max(abs(v-fixed[k]) for k,v in x.items() if not k.startswith('h_')))
    obj=math.fsum(x[k]*v for k,v in model['objective'][0])+model['objective'][1]
    return worst,obj


def rows_for(rows,policy):
    if policy=='Jfull':
        return [r for r in rows if r[0]=='J2' and r[-1] in ('keep','rank')]
    return [r for r in rows if r[0][0] in policy and r[-1]=='keep']


def cut_stats(ident,rows,base,x):
    info=[]
    events=[]
    examples=[]
    present=[]
    for family in ('G1','Q1','J2'):
        ordered=[r for r in rows if r[0]==family]
        raw=[]
        seen=set()
        for fam,key,t,rhs,why in ordered:
            a,b=excess(t,rhs,x)
            code=(tuple(sorted(t.items())),rhs)
            raw.append((key,a,b,why,t,rhs,code in seen))
            seen.add(code)
        keep=[u for u in raw if u[3]=='keep']
        if any(u[1]>1e-6 for u in keep):
            present.append(family)
        eligible=[u for u in raw if u[3] in ('keep','rank')]
        row=dict(**ident,family=family,base_L=base,dominance=dict(Counter(u[3] for u in raw)),
                 identical_rows=sum(u[-1] for u in raw))
        for name,seq in [('raw',raw),('filtered',eligible),('timed',keep)]:
            row.update({name+'_rows':len(seq),name+'_nnz':sum(len(u[4]) for u in seq),
                        name+'_violated':sum(u[1]>1e-6 for u in seq),
                        name+'_norm_violated':sum(u[2]>1e-8 for u in seq),
                        name+'_max_signed':max((u[1] for u in seq),default=None),
                        name+'_max_norm':max((u[2] for u in seq),default=None)})
        info.append(row)
        for key,a,b,why,t,rhs,dup in raw:
            if a>1e-6 or b>1e-8 or a>5e-7:
                events.append(dict(**ident,family=family,indices=list(key),raw=a,normalized=b,decision=why,
                                   raw_hit=a>1e-6,norm_hit=b>1e-8,near_raw=5e-7<a<=1e-6))
        for desc,sub in [('full',eligible),('sparse',keep)]:
            if not sub: continue
            for label,u in [('strongest',max(sub,key=lambda u:u[1])),('weak',min(sub,key=lambda u:abs(u[1])))]:
                key,a,b,why,t,rhs,dup=u
                active={k:[v,x[k]] for k,v in t.items() if abs(x[k])>1e-9}
                examples.append(dict(**ident,family=family,selection=desc,example=label,indices=list(key),raw=a,
                         normalized=b,rhs=rhs,terms=len(t),nonzero_activity=active))
    for item in info:item['overlap']='+'.join(present)
    return info,events,examples


def nesting(d,s,old,x):
    # Require identical grammar, scopes, objective, columns, all non-row content and no relaxation
    # on the nonnegative r terms. Read every modified row, not just the direct cutoff.
    from round175_geometry import serialized
    left=(d/(old['id']+'_C.lp')).read_text().splitlines()
    right=(d/(s['id']+'_C.lp')).read_text().splitlines()
    changes=[]
    for a,b in zip(left,right,strict=True):
        if a==b:continue
        assert a.split(':')[0]==b.split(':')[0] and a.strip().startswith('c')
        A,rel,c=serialized(a)
        B,rel2,v=serialized(b)
        assert rel==rel2=='<=' and c>=v and A.keys()==B.keys()
        assert all(A[k]==B[k] or (k.startswith('r_') and B[k]>A[k]) for k in A)
        changes.append((a.split(':')[0].strip(),excess(B,v,x)[0]))
    return len(changes),max(changes,key=lambda t:t[1])


def scope_replay(d,s,role,ident,queries,prior,domains):
    idx=s['id']
    baseq=queries[0]
    assert baseq['policy']=='C' and baseq['model_sha']==s['sha']
    mother=d/(idx+'_C.lp')
    audit=read(OUT/'I/tables/audits'/(s['source_run']+'.json'))
    old=audit['calls'][s['source_call']-1]
    assert old['model_sha']==s['sha'] and old['kind']=='LP'
    status={'OPTIMAL':'2','INFEASIBLE':'3'}[old['status']]
    assert status==baseq['status'],(ident,status,baseq['status'])
    y=support(mother,role['V'])
    domain=hashlib.sha256(str(y).encode()).hexdigest()
    assert domain==domains[ident['role'],idx]
    x=point(d,baseq)
    b=float(baseq['objective']) if x else None
    if x:assert abs(old['lp_obj']-b)<1e-9,(ident,old['lp_obj'],b)
    ident=dict(**ident,snapshot=idx,source=s['source_run'],I_call=s['source_call'],label=s['label'],
               leaf=s['leaf'],epoch=s['epoch'],lo=s['lo'],hi=s['hi'],c=s['c'],domain=domain)
    root_match=None
    if x and idx=='d01':
        path=d.parents[1]/'I'/s['source_run']/'external/round127_root_lp.csv'
        root_match=sha(path)==baseq['vector_sha']
        assert root_match
    rows,slack=independent(role,y)
    if x:
        stats,hits,detail=cut_stats(ident,rows,b,x)
        model=lp_model(mother)
    else:
        stats,hits,detail=[],[],[]
    reuse=[]
    if s['epoch'] and x:
        first,oldq=prior[s['leaf']]
        primal=point(d,oldq)
        count,(which,worst)=nesting(d,s,first,primal)
        res,obj=verify_primal(primal,model,[])
        assert abs(obj-float(oldq['objective']))<1e-8
        reuse.append(dict(**ident,changed=count,active=which,worst_changed_signed=worst,
            full_new_max_violation=res,old_objective=obj,new_objective=b,difference=b-obj,
            old_survives_at_1e7=res<=1e-7,old_survives_at_1e6=res<=1e-6))
    elif x:prior[s['leaf']]=(s,baseq)
    checked=[]
    results=[]
    available={}
    main={q['policy']:q for q in queries if q['recheck']=='0'}
    assert list(main)==(s['policies'] if x else ['C']),ident
    repeats={q['policy']:q for q in queries if q['recheck']=='1'}
    for q in queries:
        key=q['key']
        pol=q['policy']
        path=d/(key+'.lp')
        assert q['model_sha']==sha(path)
        assert [float(q[k]) for k in ['lo','hi','c']]==[s['lo'],s['hi'],s['c']]
        assert float(q['start_s'])+float(q['limit'])<=1794.01 and float(q['stop_s'])<1800
        assert all(float(q[k])==v for k,v in dict(Threads=1,Seed=0,Presolve=-1,Method=-1,MIPFocus=0,Cuts=-1,
            MIPGap=0,MIPGapAbs=0,FeasibilityTol=1e-6,OptimalityTol=1e-6,IntFeasTol=1e-5,NumStart=0,IsMIP=0,
            nodes=0,rc=0).items())
        assert q['status'] in ('2','3') and q['DualReductions']=='1',q
        checked.append(dict(**{k:ident[k] for k in ('role','run')},**q))
        if q['recheck']=='1':
            assert all(q[k]==main[pol][k] for k in ('model_sha','vector_sha','objective','status','fingerprint','Work')),key
            continue
        extra=rows_for(rows,pol)
        trace=records(Path(str(path)+'.r175.csv')) if pol!='C' else []
        removed=sum(int(t['removed']) for t in trace)
        generation=sum(float(t['generation_s']) for t in trace)
        block=max((float(t['block_s']) for t in trace),default=0)
        if pol!='C' and pol!='trim':
            check_tail(mother,path,extra)
            assert len(extra)==sum(int(t['rows']) for t in trace)
        elif pol=='trim':
            assert removed==5*math.comb(role['V'],2) and int(q['rows'])+removed==int(baseq['rows'])
        z=point(d,q)
        value=delta=fraction=residual=flag=active=None
        if z:
            value=float(q['objective'])
            if pol=='trim':z=projection(z,model,role,s)
            residual,recomputed=verify_primal(z,model,extra,x if pol=='fixG' else None)
            assert abs(value-recomputed)<1e-8 and residual<=2e-6,(ident,key,residual,value,recomputed)
            delta=value-b
            fraction=delta/(s['c']-b) if s['c']>b else None
            flag=abs(delta)>1e-6*max(1,abs(b))
            if residual<=1e-7:
                available[pol]=(z,recomputed,residual)
            active=sum(abs(excess(t,rhs,z)[0])<=1e-6 for fam,k,t,rhs,why in extra)
        critical=not z or any(float(q[k])>=5e-7 for k in ('ConstrVio','BoundVio','DualVio','ComplVio'))
        if critical or abs(delta or 0)>1e-7*max(1,abs(b or 0)):assert pol in repeats,(ident,key)
        vals=[excess(t,rhs,x)[0] for _,_,t,rhs,_ in extra] if x else []
        count=sum(v>1e-6 for v in vals) if x else None
        category=('infeasible mother' if not x else 'mother' if pol=='C' else 'C.3 projection' if pol=='trim'
           else 'fixed columns' if pol=='fixG' else 'empty after cuts' if not z else 'zero rows' if not vals
           else 'material bound change' if flag else 'different same-value optimum' if count else 'no violation above scale')
        results.append(dict(**ident,policy=pol,model_sha=q['model_sha'],status=int(q['status']),category=category,
            original=b,objective=value,delta=delta,closed_fraction=fraction,material=flag,removed=removed,
            added=len(extra),added_nnz=sum(len(r[2]) for r in extra),active_at_new=active,cut_at_C=count,
            max_at_C=max(vals,default=None),repeated=pol in repeats,quality_trigger=critical,
            full_primal_residual=residual,root_vector_matches_I=root_match,call=int(q['call']),
            total_rows=int(q['rows']),columns=int(q['columns']),nnz=int(q['nnz']),generation_s=generation,
            generation_and_emit_s=block,build_s=float(q['build_s']),read_and_relax_s=float(q['read_relax_fix_s']),
            Runtime=float(q['Runtime']),Work=float(q['Work']),DualVio=q['DualVio'],ConstrVio=q['ConstrVio'],
            BoundVio=q['BoundVio'],ComplVio=q['ComplVio']))
    # A lower objective at a competing feasible vector falsifies a claimed increase, even
    # if a second cold read and solve gave exactly the same returned objective.
    for entry in results:
        pol=entry['policy']
        if not x or pol=='fixG':continue
        extra=rows_for(rows,pol)
        alternatives=[]
        for alternative,(primal,objective,err) in available.items():
            gap=max([err]+[excess(t,c,primal)[0] for _,_,t,c,_ in extra])
            if gap<=1e-7:alternatives.append((objective,alternative,gap))
        if alternatives:
            best,via,res=min(alternatives)
            assert entry['objective'] is not None,('infeasible despite witness',ident,pol,via)
            entry.update(feasible_comparison=via,comparison_upper=best,comparison_violation=res,
                         returned_minus_witness=entry['objective']-best)
    if x:
        least=results[0].get('comparison_upper',b)
        for entry in results:
            pol=entry['policy']
            if pol=='fixG':
                if entry['status']==2:
                    assert abs(entry['delta'])<=1e-7
                    repaired=point(d,main[pol])
                    entry['H_changed']=sum(abs(repaired[k]-v)>1e-8 for k,v in x.items() if k.startswith('h_'))
                    entry['non_H_max_change']=max(abs(repaired[k]-v) for k,v in x.items() if not k.startswith('h_'))
                continue
            uncertain=(entry.get('returned_minus_witness',0)>1e-6 or b-least>1e-6 or
                       (entry['delta'] is not None and entry['delta'] < -1e-6))
            entry['numerical_conflict']=uncertain
            if entry['material'] and (uncertain or pol=='trim' or entry.get('comparison_upper',math.inf)<=b+1e-6):
                entry['category']='numerical only'
                entry['material']=False
            if pol=='trim':
                assert not entry['material']
    return dict(diagnostics=results,static_rows=stats,violations=hits,examples=detail,queries=checked,reuse=reuse)



def score(panel,scopes):
    result=[]
    index={(r['epoch'],r['leaf'],r['policy']):r for r in panel}
    eps=1e-7
    for s in scopes:
        e,leaf=s['epoch'],s['leaf']
        if (e,leaf+'.0','C') not in index:continue
        src=read(OUT/'I/tables/audits'/(s['source_run']+'.json'))
        initial=src['calls'][s['source_call']-1]['selected_b'] or 0
        for pol in s['policies']:
            if pol=='fixG':continue
            parent=index.get((e,leaf,pol))
            if not parent:continue
            def lookup(node):
                return index.get((e,node,pol),index[e,node,'C'])['objective']
            left,right=map(lookup,(leaf+'.0',leaf+'.1'))
            U=s['c']
            level=leaf
            b=initial
            while level:
                obj=lookup(level)
                if obj is None:
                    b=None
                    break
                b=max(b,min(obj,U))
                level=level.rpartition('.')[0]
            am=score_tol=order=None
            if b is None or b>=U-eps:
                branch='parent closed'
            elif left is None or right is None:
                branch='logic'
            else:
                den=max(eps,1e-12,U-b)
                vl,vr=[min(1.,max(0.,(v-b)/den)) for v in (left,right)]
                am=min(vl,vr)*(vl+vr)/2
                f=32*2**-52
                score_tol=min(1,max(eps,f*max(1,abs(b),abs(left),abs(right),abs(U)))/den+f)
                branch='no gain' if min(left,right)<=b+eps else 'split' if am+score_tol>=.08 else 'retain credit'
                order='tied' if abs(max(b,left)-max(b,right))<=eps else 'left' if left<right else 'right'
            result.append(dict(role=parent['role'],epoch=e,parent=leaf,snapshot=s['id'],policy=pol,b=b,c=U,
                left=left,right=right,score=am,score_tolerance=score_tol,AM=branch,
                left_closed=left is None or left>=U-eps,right_closed=right is None or right>=U-eps,
                weakest=order,source=s['source_run']))
    return result


def audit(entry,raw,target):
    started=time.perf_counter()
    d=raw/'II'/entry['run_id']
    inv=read(d/'invocation.json')
    receipt=read(d/'completion.json')
    build=read(F/'build.json')
    assert inv['argv']==entry['argv'] and inv['pe_sha']==build['pe_sha'] and inv['source']==build['source']
    assert not inv['independent_H'] and inv['matrix_sha']==sha(F/'matrix.json')
    assert receipt['mask_readback']==4 and receipt['loaded_sha']==build['dll_sha'] and not receipt['wrapper_killed']
    assert receipt['rc']==0 and receipt['outer_s']<=entry['cap'] and receipt['invocation_sha']==sha(d/'invocation.json')
    assert receipt['console_sha']==sha(d/'console.log') and receipt['result_sha']==sha(d/'result.json')
    q=records(d/'queries.csv')
    assert len(q)==read(d/'result.json')['Optimize'] and len(q)==len((d/'console.log').read_text().splitlines())
    ss=entry['scopes']
    assert read(d/'result.json')['complete_scopes']==len(ss)
    domains={(v['role'],v['id']):v['domain'] for v in read(F/'qualification.json')['domains']}
    role=read(OUT/'physical.json')['inputs'][entry['role']]
    assert sha(ROOT/role['input_path'])==entry['input_sha256']
    values=defaultdict(list)
    ident=dict(role=entry['role'],run=entry['run_id'])
    prior={}
    for s in ss:
        part=scope_replay(d,s,role,ident,[v for v in q if v['snapshot']==s['id']],prior,domains)
        for k,rows in part.items():values[k].extend(rows)
        print('Checked',entry['role'],s['id'],flush=True)
    values['am']=score(values['diagnostics'],ss)
    for key,data in values.items():table(target/(entry['run_id']+'_'+key+'.csv'),data)
    write(target/(entry['run_id']+'_costs.json'),dict(**ident,Optimize=len(q),
        Runtime=sum(float(r['Runtime']) for r in q),Work=sum(float(r['Work']) for r in q),
        process_s=receipt['outer_s'],verify_s=time.perf_counter()-started,
        original=sum(v['policy']=='C' and v['recheck']=='0' for v in q),
        repeats=sum(r['recheck']=='1' for r in q)))
    return values


def gather(target):
    panels=read(F/'matrix.json')['positions']
    directory=target/'tables'
    directory.mkdir(exist_ok=True)
    for key in ('diagnostics','static_rows','violations','examples','queries','reuse','am'):
        data=[row for p in panels for row in records(target/(p['run_id']+'_'+key+'.csv'))]
        table(directory/(key+'.csv'),data)
    costs=[read(target/(p['run_id']+'_costs.json')) for p in panels]
    table(directory/'costs.csv',costs)
    write(directory/'summary.json',{k:sum(t[k] for t in costs) for k in costs[0] if k not in ('role','run')})


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--raw',type=Path,default=RAW)
    a.add_argument('--target',type=Path,required=True)
    a.add_argument('--blocks',nargs='*',type=int)
    a.add_argument('--gather',action='store_true')
    args=a.parse_args()
    args.target.mkdir(parents=True,exist_ok=True)
    for entry in read(F/'matrix.json')['positions']:
        if args.blocks is None or entry['block'] in args.blocks:
            audit(entry,args.raw,args.target)
    if args.gather:gather(args.target)
