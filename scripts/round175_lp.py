"""Round175 standalone LP orchestration. No solver binding in Python."""
import argparse
import csv
import gzip
import msvcrt
import subprocess
import time
from pathlib import Path

from round175_plan import ROOT, WORK, OUT, LIMITS, read, write, sha, utc, git
from round175_freeze import TEMP, BUILD, DLL, RAW, env
from round175_run import AFFINITY, launch, flags, budget, ledger, require_committed

F=OUT/'II'
PE=BUILD/'II/Round175Diagnostics.exe'


def orders():
    """Read only the original scope metadata, never column values or bounds as answers."""
    plan=read(OUT/'physical.json')
    matrix=read(OUT/'I/matrix.json')['positions']
    for block in plan['stages']['II']:
        role=block['role']
        rr=plan['inputs'][role]
        n=block['block']
        scopes=[]
        for arm,epoch in [('S',0),('B',1)]:
            entry,=[p for p in matrix if p['role']==role and p['seed']==0 and p['arm']==arm]
            path=RAW/'I'/entry['run_id']/'external'
            events=path/'round174_events.jsonl'
            import json
            ev=[json.loads(s) for s in events.read_text().splitlines()]
            installed={x['id'] for e in ev for x in e.get('leaves',[])}
            for call,q in enumerate((e for e in ev if e['event']=='request'),1):
                if q['kind']!='LP' or q['epoch']!=epoch:
                    continue
                assert q['model_sha']==sha(path/'models'/q['model_file'])
                idx=len(scopes)+1
                label='root' if q['leaf']=='L0' else 'installed_child' if q['leaf'] in installed else 'trial_child'
                variants=['G','Q','J']
                shift=(n+idx-2)%3
                variants=variants[shift:]+variants[:shift]
                # All interventions on same clean physical scope. No intervention uses the point to choose rows.
                policies=['C',*variants,'trim','fixG','Jfull','GQ','GJ','QJ','GQJ']
                scopes.append(dict(id=f'd{idx:02}',source_run=entry['run_id'],source_call=call,
                    event_sha=sha(events),epoch=epoch,leaf=q['leaf'],label=label,
                    refreshed_comparison_only=bool(epoch),lo=q['lo'],hi=q['hi'],c=q['cutoff'],
                    sha=q['model_sha'],policies=policies))
        yield n,role,rr,scopes


def arguments(dest,plan,p,dry):
    return list(map(str,[PE,'--input',ROOT/p['input_path'],'--T',p['T_seconds'],'--lambda',p['lambda_decimal17'],
        '--directory',dest,'--plan',plan,'--export-only','yes' if dry else 'no',
        '--time-limit',1794,'--process-wall-time-limit',1800,'--process-shutdown-margin',6]))


def plan_file(path,ss,export=False):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(''.join(' '.join(map(str,[r['id'],r['lo'],r['hi'],r['c'],r['sha'],
      *(['C','GQJ','Jfull','trim'] if export else r['policies'])]))+'\n' for r in ss),encoding='ascii',newline='\n')


def dry_run(folder):
    path=OUT/'II_two_stations.txt'
    toy=dict(input_path=path.relative_to(ROOT).as_posix(),T_seconds=3600,lambda_decimal17='.15')
    jobs=[(0,'two',toy,[dict(id='d00',lo=0,hi=.5,c=.6,sha='-')]),*orders()]
    for n,name,rr,ss in jobs:
        dest=folder/name
        path=dest/'build.txt'
        cmd=arguments(dest,path,rr,True)
        if not (dest/'receipt.json').exists():
            plan_file(path,ss,True)
            tick=time.perf_counter()
            with (dest/'console.log').open('xb') as log:
                r=subprocess.run(cmd,cwd=ROOT,env=env(),stdout=log,stderr=subprocess.STDOUT,timeout=600)
            write(dest/'receipt.json',dict(utc=utc(),argv=cmd,pe_sha=sha(PE),rc=r.returncode,elapsed=time.perf_counter()-tick))
        rc=read(dest/'receipt.json')
        assert rc['rc']==0,(name,(dest/'console.log').read_text()[-500:])
        assert rc['pe_sha']==sha(PE)
        result=read(dest/'result.json')
        assert result['Optimize']==0 and result['complete_scopes']==len(ss),result
        print(name,result,flush=True)


def freeze(source):
    assert not (F/'matrix.json').exists()
    assert not git('diff',source,'--','src','include','CMakeLists.txt','tests','scripts/round175_build.ps1')
    old=read(OUT/'I/build.json')
    log=TEMP/'build-II.log'
    (F/'build.log.gz').write_bytes(gzip.compress(log.read_bytes(),mtime=0))
    tool=PE.parent/'ExactEBRP.exe'
    b=dict(source=source,base=old['base'],PE=str(PE),pe_sha=sha(PE),dll=str(DLL),dll_sha=sha(DLL),
        build_argv=[*old['build_argv'][:-1],str(PE.parent)],cmake_cache_sha=sha(PE.parent/'CMakeCache.txt'),
        build_log_sha=sha(log),version='Gurobi 13.0.2',compiler=subprocess.check_output(
            ['g++.exe','--version'],text=True,env=env()).splitlines()[0],host=old['host'],
        source_trees={d:git('rev-parse',source+':'+d).decode().strip() for d in old['source_trees']},
        production_PE_same_core=sha(tool),utc=utc())
    assert b['dll_sha']==old['dll_sha'] and b['compiler']==old['compiler']
    write(F/'build.json',b)
    rows=[]
    for n,name,p,ss in orders():
        run=f'II_{n:03}_{name}_LP'
        dest=RAW/'II'/run
        path=F/f'{n:02}.txt'
        plan_file(path,ss)
        cmd=arguments(dest,path,p,False)
        rows.append(dict(position=n,stage='II',version='II',block=n,owner='Round175 primary',
          role=name,seed=0,arm='LP',cap=1800,directory=str(dest),run_id=run,argv=cmd,
          plan_sha=sha(path),input_sha256=sha(ROOT/p['input_path']),T=p['T_seconds'],scopes=ss))
    assert len(rows)==8 and sum(len(p['scopes']) for p in rows)==40
    files=[OUT/f for f in ['physical.json','goal.md','control_lock.json','research_design.md','proofs.md',
            'II/build.json','II/protocol.md','II/qualification.json','I/matrix.json']]+[
            ROOT/'scripts'/f for f in ['round175_lp.py','round175_run.py','round175_freeze.py','round175_plan.py']]
    write(F/'matrix.json',dict(utc=utc(),stage='II',version='II',source=source,positions=rows,
        bindings={f.relative_to(ROOT).as_posix():sha(f) for f in files},nominal_s=14400,
        thresholds_and_exit='protocol.md, goal D4 and research_design.md',preliminary_Optimize=0))
    write(F/'commitment.json',dict(utc=utc(),stage='II',cap_s=14400,positions=8,
        matrix_sha=sha(F/'matrix.json'),stage_remaining_s=7200))


def run(last):
    for path in ('matrix.json','commitment.json'):
        require_committed(F/path)
    m=read(F/'matrix.json')
    b=read(F/'build.json')
    digest=sha(F/'matrix.json')
    assert digest==read(F/'commitment.json')['matrix_sha']
    for f,h in m['bindings'].items():
        require_committed(ROOT/f)
        assert sha(ROOT/f)==h
    with (TEMP/'single_lane.lock').open('a+b') as guard:
        guard.seek(0)
        msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
        done=[]
        for p in m['positions'][:last]:
            d=Path(p['directory'])
            args=flags(p['argv'])
            assert d.resolve()==RAW/'II'/p['run_id']
            assert sha(args['--input'])==p['input_sha256'] and sha(PE)==b['pe_sha'] and sha(DLL)==b['dll_sha']
            require_committed(Path(args['--plan']))
            assert sha(args['--plan'])==p['plan_sha']
            try:
                if d.exists():
                    r=read(d/'completion.json')
                else:
                    budget(p)
                    assert b'ExactEBRP.exe' not in subprocess.check_output(['tasklist','/FI','IMAGENAME eq ExactEBRP.exe'])
                    print('START',p['run_id'],utc(),flush=True)
                    r=launch(p,b,digest)
                inv=read(d/'invocation.json')
                assert inv['argv']==p['argv'] and inv['matrix_sha']==digest
                assert r['rc']==0 and not r['wrapper_killed'] and r['outer_s']<=p['cap'],r
                assert r['loaded_sha']==b['dll_sha'] and r['mask_readback']==AFFINITY
                assert r['invocation_sha']==sha(d/'invocation.json') and r['result_sha']==sha(d/'result.json')
                report=read(d/'result.json')
                queries=list(csv.DictReader((d/'queries.csv').open()))
                assert report['Optimize']==len(queries) and report['gurobi']==[13,0,2]
                assert all(int(q['call'])==i and q['rc']=='0' and q['status'] in ('2','3','4','9')
                           for i,q in enumerate(queries,1))
                done.append(dict(run=p['run_id'],report=report,seconds=r['outer_s'],queries_sha=sha(d/'queries.csv')))
                print('RETURN',done[-1],flush=True)
            except Exception as e:
                write(TEMP/f'II_issue_{p["position"]}_{time.time_ns()}.json',
                    dict(**ledger(),affected=p['run_id'],problem=repr(e),next_step='isolate failure'))
                raise
            write(TEMP/'II_progress.json',dict(**ledger(),finished=done,
                exceptions=[q['run'] for q in done if q['report']['exhausted']],
                next_step=m['positions'][len(done)]['run_id'] if len(done)<8 else 'replay or refill'))


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('mode',choices=['dry','freeze','run'])
    a.add_argument('--source')
    a.add_argument('--last',type=int)
    a.add_argument('--folder',default=str(TEMP/'geometry'))
    args=a.parse_args()
    if args.mode=='dry':dry_run(Path(args.folder))
    elif args.mode=='freeze':freeze(args.source)
    else:run(args.last)
