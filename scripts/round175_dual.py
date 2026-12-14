"""Numerical reserve, run only after the eight II batches. No Python solver."""
import argparse
import csv
from fractions import Fraction
import json
import math
import msvcrt
from pathlib import Path
import subprocess
import time

from round175_plan import OUT,ROOT,WORK,read,write,sha,utc,git
from round175_freeze import BUILD,RAW,TEMP,DLL,env
from round175_run import ledger,require_committed,budget,launch,flags
from round175_lp_read import records,verify_primal,lp_model,table

VERSION='IIdual'
F=OUT/VERSION
FILE=ROOT/'scripts/round175_dual.cpp'
PE=BUILD/VERSION/'Round175Dual.exe'


def build(source):
    assert git('show',source+':scripts/round175_dual.cpp')==FILE.read_bytes()
    PE.parent.mkdir(exist_ok=False,parents=True)
    archive=read(OUT/'II/build.json')
    compiler=Path('D:/msys64/ucrt64/bin/g++.exe')
    native=DLL.parents[1]
    args=list(map(str,[compiler,'-std=c++17','-O3','-DNDEBUG','-I',native/'include',FILE,
                       native/'lib/gurobi130.lib','-o',PE]))
    t=time.perf_counter()
    r=subprocess.run(args,capture_output=True,env=env(),cwd=PE.parent,text=True)
    assert r.returncode==0,r.stderr
    assert sha(DLL)==archive['dll_sha']
    write(F/'build.json',dict(utc=utc(),PE=str(PE),pe_sha=sha(PE),dll=str(DLL),dll_sha=sha(DLL),
        source=source,cpp_sha=sha(FILE),argv=args,compile_s=time.perf_counter()-t,log=r.stdout+r.stderr,
        version=archive['version'],compiler=subprocess.check_output([compiler,'--version'],text=True,env=env()).splitlines()[0],
        host=archive['host'],runner_sha=sha(Path(__file__)),Optimize=0))


def freeze():
    assert not (F/'matrix.json').exists()
    plan=read(OUT/'physical.json')
    prior=read(OUT/'II/matrix.json')['positions']
    entries=records(OUT/'II/tables/diagnostics.csv')
    budget_book=ledger()
    assert all((Path(p['directory'])/'completion.json').exists() for p in prior)
    remaining=budget_book['remaining']['II']
    cuts=[900,900,120,120,600,600,600,1200]
    positions=[]
    for i,(role,cap) in enumerate(zip(plan['conditional_queues']['II'],cuts,strict=True),1):
        if remaining<cap:break
        original,=[p for p in prior if p['role']==role]
        group=[e for e in entries if e['role']==role]
        scope={(e['snapshot'],e['policy']):e for e in group}
        singles=[]
        more=[]
        for s in original['scopes']:
            snap=s['id']
            if scope[snap,'C']['status']!='2':continue
            for pol in s['policies']:
                e=scope[snap,pol]
                if e['status']!='2':continue
                item=dict(key=snap+'_'+pol,model_sha=e['model_sha'],policy=pol,snapshot=snap,
                    source_run=e['run'],source_call=int(e['call']))
                if pol=='C' or (pol in ('G','Q','J') and int(e['added'])>0) or (
                    pol=='Jfull' and int(e['added'])>int(scope[snap,'J']['added'])):
                    singles.append(item)
                if (pol=='trim' and abs(float(e['delta']))>1e-7) or (
                       pol in ('GQ','GJ','QJ','GQJ') and e.get('numerical_conflict')=='True'):
                    more.append(item)
        queries=singles+more
        assert queries
        batch=F/f'{i:02}.txt'
        spec=''
        for q in queries:
            path=RAW/'II'/q['source_run']/(q['key']+'.lp')
            assert q['model_sha']==sha(path)
            spec+=q['key']+' '+json.dumps(path.as_posix())+'\n'
        batch.write_text(spec,encoding='ascii',newline='\n')
        run=f'{VERSION}_{i:03}_{role}_LP'
        d=RAW/VERSION/run
        args=list(map(str,[PE,'--directory',d,'--plan',batch,'--time-limit',cap-6,
            '--process-wall-time-limit',cap,'--process-shutdown-margin',6]))
        positions.append(dict(position=i,block=i,run_id=run,stage='II',version=VERSION,arm='LP',owner='Round175 primary',
            role=role,seed=0,argv=args,cap=cap,plan_sha=sha(batch),directory=str(d),queries=queries,
            input_sha256=original['input_sha256'],T=original['T']))
        remaining-=cap
    total=sum(p['cap'] for p in positions)
    files=[F/'build.json',F/'protocol.md',OUT/'goal.md',OUT/'II/matrix.json',OUT/'II/tables/diagnostics.csv',
           FILE,Path(__file__).resolve(),ROOT/'scripts/round175_run.py',ROOT/'scripts/round175_freeze.py']
    assert total<=5040
    write(F/'matrix.json',dict(stage='II',version=VERSION,utc=utc(),positions=positions,nominal_s=total,
        bindings={f.relative_to(ROOT).as_posix():sha(f) for f in files},affinity=4,
        settings=dict(Threads=1,Presolve=-1,Seed=0,Method=-1,Cuts=-1,MIPFocus=0,DualReductions=1,
            IntFeasTol=1e-5,OptimalityTol=1e-6,FeasibilityTol=1e-6,MIPGap=0,MIPGapAbs=0,NumStart=0,IsMIP=0),
        trigger='protocol.md. Stop at the single deadline, completion, failed binding, native failure or rejection.'))
    write(F/'commitment.json',dict(stage='II',version=VERSION,utc=utc(),matrix_sha=sha(F/'matrix.json'),
        cap_s=total,nominal_before=budget_book['nominal_used'],II_remaining_s=remaining,Optimize_in_version=0))


def run():
    b=read(F/'build.json')
    m=read(F/'matrix.json')
    digest=sha(F/'matrix.json')
    for p in [F/'matrix.json',F/'commitment.json']:require_committed(p)
    assert digest==read(F/'commitment.json')['matrix_sha']
    for key,h in m['bindings'].items():
        require_committed(ROOT/key)
        assert sha(ROOT/key)==h
    with (TEMP/'single_lane.lock').open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        done=[]
        for p in m['positions']:
            d=Path(p['directory'])
            assert d.resolve()==RAW/VERSION/p['run_id']
            batch=Path(flags(p['argv'])['--plan'])
            require_committed(batch)
            assert sha(batch)==p['plan_sha'] and sha(PE)==b['pe_sha'] and sha(DLL)==b['dll_sha']
            for q in p['queries']:
                assert sha(RAW/'II'/q['source_run']/(q['key']+'.lp'))==q['model_sha']
            try:
                if d.exists():r=read(d/'completion.json')
                else:
                    budget(p)
                    assert b'ExactEBRP.exe' not in subprocess.check_output(['tasklist','/FI','IMAGENAME eq ExactEBRP.exe'])
                    print('START',p['run_id'],utc(),flush=True)
                    r=launch(p,b,digest)
                assert not r['wrapper_killed'] and r['rc']==0 and r['outer_s']<=p['cap'],r
                assert r['mask_readback']==4 and r['loaded_sha']==b['dll_sha']
                assert r['invocation_sha']==sha(d/'invocation.json') and r['result_sha']==sha(d/'result.json')
                report=read(d/'result.json')
                calls=records(d/'queries.csv')
                assert report['gurobi']==[13,0,2] and report['Optimize']==len(calls)
                assert all(x['status'] in ('2','9') and x['rc']=='0' for x in calls)
                done.append(dict(run=p['run_id'],seconds=r['outer_s'],planned=len(p['queries']),**report))
                print('RETURN',done[-1],flush=True)
            except Exception as e:
                write(TEMP/f'IIdual_issue_{p["position"]}_{time.time_ns()}.json',
                      dict(**ledger(),affected=p['run_id'],problem=repr(e),next_step='isolate failure'))
                raise
            write(TEMP/'IIdual_progress.json',dict(**ledger(),finished=done,exceptions=[
                t['run'] for t in done if t['Optimize']!=t['planned']],next_step='next reserved batch or audit'))


# All LP coefficients and finite bounds in this series are exactly on this grid.
# Multipliers do not have to be exact optimizer prices. Truncate them toward zero.
UNIT=1<<192
def grid(v,price=False):
    a,d=float(v).as_integer_ratio()
    if not price:assert not UNIT%d
    return (-1 if a<0 else 1)*(abs(a)*UNIT//d)


def dual(model,multipliers):
    assert len(model['rows'])==len(multipliers) and model['objective'][1]==0
    rc={key:grid(coef)*UNIT for key,coef in model['objective'][0]}
    rhs=projection=nonzero=0
    for j,(terms,op,c) in enumerate(model['rows'],1):
        v=multipliers[f'c{j}']
        p=grid(v,True)
        if op=='<=' and p>0 or op=='>=' and p<0:
            projection+=1
            p=0
        if not p:continue
        nonzero+=1
        rhs+=p*grid(c)
        for name,z in terms:
            rc[name]=rc.get(name,0)-p*grid(z)
    correction=0
    for key,value in rc.items():
        lo,hi=model['bounds'][key]
        correction+=value*grid(lo if value>=0 else hi)
    num=rhs*UNIT+correction
    exact=Fraction(num,UNIT**3)
    rounded=float(exact)
    lower=rounded if Fraction.from_float(rounded)<=exact else math.nextafter(rounded,-math.inf)
    assert Fraction.from_float(lower)<=exact
    return dict(nonzero_pi=nonzero,sign_projections=projection,rhs_term=rhs/UNIT**2,
        box_term=correction/UNIT**3,lower=lower,exact_numerator=str(num),denominator_exponent=576)


def audit(raw,target):
    start=time.perf_counter()
    model_rows=records(OUT/'II/tables/diagnostics.csv')
    earlier={(r['run'],r['snapshot']+'_'+r['policy']):r for r in model_rows}
    m=read(F/'matrix.json')
    b=read(F/'build.json')
    report=[]
    for p in m['positions']:
        d=raw/VERSION/p['run_id']
        receipt=read(d/'completion.json')
        inv=read(d/'invocation.json')
        assert inv['matrix_sha']==sha(F/'matrix.json') and inv['argv']==p['argv'] and inv['pe_sha']==b['pe_sha']
        assert receipt['rc']==0 and receipt['mask_readback']==4 and receipt['loaded_sha']==b['dll_sha']
        assert not receipt['wrapper_killed'] and receipt['outer_s']<=p['cap']
        assert receipt['console_sha']==sha(d/'console.log') and receipt['result_sha']==sha(d/'result.json')
        assert receipt['invocation_sha']==sha(d/'invocation.json')
        calls=records(d/'queries.csv')
        assert len(calls)==read(d/'result.json')['Optimize']<=len(p['queries'])
        base={}
        for j,q in enumerate(p['queries']):
            f=raw/'II'/q['source_run']/(q['key']+'.lp')
            assert sha(f)==q['model_sha']
            row=dict(**q,role=p['role'],run=p['run_id'])
            report.append(row)
            if j>=len(calls):
                row['status']='not reached'
                continue
            call=calls[j]
            assert q['key']==call['key'] and call['rc']=='0' and int(call['call'])==j+1
            assert float(call['start_s'])+float(call['limit'])<p['cap']-5.9
            row.update(call)
            if call['status']!='2':continue
            original=earlier[q['source_run'],q['key']]
            model=lp_model(f)
            path=d/(q['key']+'.pi.csv')
            pi={r['name']:float(r['value']) for r in records(path)}
            xfile=d/(q['key']+'.x.csv')
            x={r['name']:float(r['value']) for r in records(xfile)}
            assert len(x)==int(call['columns']) and len(pi)==int(call['rows'])
            residual,cost=verify_primal(x,model,[])
            assert abs(cost-float(call['objective']))<=1e-8 and residual<=2e-6
            row.update(dual(model,pi))
            assert row['lower']<=cost+1e-6
            row.update(pi_sha=sha(path),x_sha=sha(xfile),primal_residual=residual,primal_objective=cost,
                earlier_objective=float(original['objective']),earlier_difference=cost-float(original['objective']),
                nominal_duality_gap=cost-row['lower'])
            if q['policy']=='C':
                base[q['snapshot']]=min(cost,float(original.get('comparison_upper') or original['objective']))
            anchor=base[q['snapshot']]
            row.update(mother_reference=anchor,dual_excess=row['lower']-anchor,
                supports_material_gain=(row['lower']-anchor>max(1,abs(anchor))*1e-6 and
                    float(original.get('comparison_upper') or cost)-anchor>max(1,abs(anchor))*1e-6))
        print(p['role'],len(calls),flush=True)
    target.mkdir(parents=True,exist_ok=True)
    table(target/'dual_floors.csv',report)
    write(target/'dual_summary.json',dict(seconds=time.perf_counter()-start,planned=len(report),
        calls=sum('call' in r for r in report),optimal=sum(r['status']=='2' for r in report),
        Work=sum(float(r['Work']) for r in report if 'Work' in r),Runtime=sum(float(r['Runtime']) for r in report if 'Runtime' in r)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['build','freeze','run','audit'])
    parser.add_argument('--source')
    parser.add_argument('--raw',type=Path,default=RAW)
    parser.add_argument('--target',type=Path,default=F)
    a=parser.parse_args()
    if a.action=='build':build(a.source)
    elif a.action=='freeze':freeze()
    elif a.action=='run':run()
    elif a.action=='audit':audit(a.raw,a.target)
