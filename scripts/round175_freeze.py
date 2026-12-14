"""Round175 preregistration and zero-Optimize reference qualification."""
import argparse
import csv
import gzip
import math
import os
import subprocess
import time
from pathlib import Path

from round175_plan import (ROOT, OUT, WORK, BASE, LIMITS, read, write, git, utc, sha, historical)

BUILD = WORK/'build-cache/round175'
TEMP = WORK/'temp/round175'
RAW = WORK/'raw/round175'
DLL = Path('D:/gurobi1302/win64/bin/gurobi130.dll')


def env():
    e=os.environ.copy()
    e['PATH']='D:/msys64/ucrt64/bin;D:/gurobi1302/win64/bin;'+e['PATH']
    e['TMP']=e['TEMP']=str(TEMP)
    return e


def qualify(stage,version):
    from generate_citibike443_regional_v1 import parse_instance_mirror
    from round107_reader import instance
    from round108_reader import model_contract
    build=BUILD/version
    exporter=build/'Round175Reference.exe'
    pe=build/'ExactEBRP.exe'
    assert sha(DLL)==read(historical(174)/'build_manifest.json')['dll_sha']
    physical=read(OUT/'physical.json')
    start=time.time()
    refs={}
    panel=OUT/version
    blocks=read(panel/'blocks.json') if (panel/'blocks.json').exists() else physical['stages'][stage]
    if (panel/'extra_inputs.json').exists():
        physical['inputs'].update(read(panel/'extra_inputs.json'))
    for name in dict.fromkeys(b['role'] for b in blocks):
        p=physical['inputs'][name]
        path=ROOT/p['input_path']
        assert sha(path)==p['input_sha256']
        data=instance(ROOT,p)
        other=parse_instance_mirror(path)
        assert p['Q_vector']==other['Q'] and (p['V'],p['M'])==(other['V'],other['M'])
        for k,j in (('b','initial'),('D','target'),('c','capacities'),('w','weights')):
            assert list(data[k])==other[j],(name,k)
        assert list(map(list,data['xy']))==list(map(list,other['points']))
        folder=RAW/'reference'/version/name
        cmd=list(map(str,[exporter,path,p['T_seconds'],0,0,0,'p',folder,p['lambda_decimal17'],'off']))
        if not folder.exists():
            folder.mkdir(parents=True,exist_ok=False)
            t=time.perf_counter()
            stamp=utc()
            with (folder/'console.log').open('xb') as stream:
                r=subprocess.run(cmd,env=env(),cwd=folder,stdout=stream,stderr=subprocess.STDOUT,timeout=90)
            write(folder/'receipt.json',dict(utc=stamp,argv=cmd,rc=r.returncode,outer_s=time.perf_counter()-t,
                exporter_sha=sha(exporter),pe_sha=sha(pe),input_sha=sha(path),Optimize=0))
        receipt=read(folder/'receipt.json')
        assert receipt['rc']==0 and receipt['argv']==cmd and receipt['exporter_sha']==sha(exporter)
        assert receipt['pe_sha']==sha(pe) and receipt['input_sha']==sha(path)
        model=read(folder/'build.json')
        assert model['optimizer_calls']==0 and model['canonical_sha256']==sha(folder/'original.lp')
        assert read(folder/'native_version.json')==dict(major=13,minor=0,technical=2)
        facts,lp=model_contract(WORK,dict(p,input_path=str(path)),folder/'original.lp','P-GRB')
        coefficients=dict(lp['objective'][0])
        assert lp['objective'][1]==0 and coefficients=={'G':1,**{f'e_{i}':p['lambda']*w for i,w in enumerate(data['w'][1:],1) if w}}
        assert not any(v.startswith(('state_','rn_','r162_')) for v in lp['order'])
        for i in range(1,p['V']+1):
            assert lp['types'][f'Y_{i}']=='I' and lp['bounds'][f'Y_{i}']==(0,data['c'][i])
        assert read(folder/'native_metadata.json')==dict(Optimize=0,columns=model['columns'],rows=model['rows'],
            objective_sense=1,objective_constant=0)
        for label,items in [('columns',lp['order']),('rows',lp['rows'])]:
            with (folder/f'native_{label}.csv').open(newline='') as stream:
                for i,(r,item) in enumerate(zip(csv.DictReader(stream),items,strict=True)):
                    assert int(r['index'])==i
                    if label=='columns':
                        assert (r['type'],float(r['lower']),float(r['upper']),float(r['objective']))==(
                            lp['types'][item],*lp['bounds'][item],coefficients.get(item,0))
                    else:
                        assert r['sense']==item[1][0] and math.isclose(float(r['RHS']),item[2],rel_tol=1e-14,abs_tol=1e-14)
        refs[name]=dict(model=model,facts=facts,paid_to_science_s=receipt['outer_s'],matched_native_rows_columns=True,
            input_sha=sha(path),dual_parsers=True,members={q.name:sha(q) for q in sorted(folder.iterdir()) if q.is_file()})
        print('Reference',name,model['fingerprint'],flush=True)
    write(OUT/version/'references.json',dict(exporter_sha=sha(exporter),pe_sha=sha(pe),utc=utc(),inputs=refs,
        session_seconds=time.time()-start,Optimize=0))


def arguments(arm,role,seed,cap,folder,pe,ref=None):
    if arm=='PS':
        launch=next(t['launch'] for t in read(historical(137)/'matrix_frozen.json')['groups'] if t['launch']['method']=='PS')
        template=launch['command']
        prefix=launch['destination']
    else:
        source=174 if arm!='P' else 171
        old=next(t for t in read(historical(source)/'matrix_frozen.json')['positions'] if t['arm']==('P' if arm=='P' else 'B'))
        template=old['argv']
        prefix=old['directory']
    cmd=[str(pe)]+[v.replace(prefix,str(folder)) for v in template[1:]]
    changes={'--input':str(ROOT/role['input_path']),'--T':str(role['T_seconds']),'--lambda':role['lambda_decimal17'],
        '--gurobi-seed':str(seed),'--time-limit':str(cap-6),'--process-wall-time-limit':str(cap),'--process-shutdown-margin':'6'}
    if arm in ('P','PS'):
        changes.update({'--round24-expected-gurobi-model-fingerprint':str(ref['model']['fingerprint']),
                        '--round24-executable-sha256':sha(pe),'--round24-manifest-executable-sha256':sha(pe)})
        assert '--plain-baseline' in cmd and ('--round112-ens-start-compact' in cmd)==(arm=='PS')
    else:
        assert arm in ('B','S','E')
        changes['--round174-am-parent']=arm.lower()
    for flag,value in changes.items():
        assert cmd.count(flag)==1
        cmd[cmd.index(flag)+1]=value
    for flag,value in [('--threads','1'),('--mip-threads','1'),('--gurobi-presolve','-1'),('--pickup-time','60'),('--drop-time','60')]:
        assert cmd[cmd.index(flag)+1]==value
    assert all(str(folder) in cmd[cmd.index(flag)+1] for flag in ('--log','--out','--native-evidence-dir','--progress-log'))
    assert all('paper-current' not in a and 'worktrees\\round174' not in a for a in cmd)
    return cmd


def freeze(stage,version,source):
    folder=OUT/version
    assert not (folder/'matrix.json').exists()
    build=BUILD/version
    pe=build/'ExactEBRP.exe'
    ref=read(folder/'references.json')
    assert sha(pe)==ref['pe_sha']
    assert not git('diff',source,'--','src','include','CMakeLists.txt','tests','scripts/round175_build.ps1')
    log=TEMP/f'build-{version}.log'
    (folder/'build.log.gz').write_bytes(gzip.compress(log.read_bytes(),mtime=0))
    old=read(historical(174)/'build_manifest.json')
    metadata=dict(source=source,base=BASE,PE=str(pe),pe_sha=sha(pe),dll=str(DLL),dll_sha=sha(DLL),
        build_argv=['pwsh','-NoProfile','-File','scripts/round175_build.ps1','-Build',str(build)],
        cmake_cache_sha=sha(build/'CMakeCache.txt'),build_log_sha=sha(log),version='Gurobi 13.0.2',
        compiler=subprocess.check_output(['g++.exe','--version'],text=True,env=env()).splitlines()[0],
        source_trees={d:git('rev-parse',source+':'+d).decode().strip() for d in ('src','include','tests','CMakeLists.txt')},
        previous_PE=old['pe_sha'],host=read(OUT/'entry.json')['cpu'],references_sha=sha(folder/'references.json'),
        fixture_sha=sha(folder/'fixtures.csv'),runner_sha=sha(ROOT/'scripts/round175_run.py'),utc=utc())
    assert metadata['dll_sha']==old['dll_sha'] and metadata['compiler']==old['compiler']
    write(folder/'build.json',metadata)
    plan=read(OUT/'physical.json')
    positions=[]
    for block in plan['stages'][stage]:
        role=block['role']
        seed,cap=block['seed'],block['cap']
        physical=plan['inputs'][role]
        for arm in block['order']:
            n=len(positions)+1
            run_id=f'{version}_{n:03}_{role}_S{seed}_{arm}'
            directory=RAW/version/run_id
            cmd=arguments(arm,physical,seed,cap,directory,pe,ref['inputs'][role])
            positions.append(dict(position=n,stage=stage,version=version,owner='Round175 primary',block=block['block'],
                role=role,seed=seed,arm=arm,cap=cap,run_id=run_id,directory=str(directory),argv=cmd,
                input_sha256=physical['input_sha256'],expected=block['expected'],T=physical['T_seconds'],
                compact=ref['inputs'][role]['model'] if arm in ('P','PS') else None))
    total=sum(x['cap'] for x in positions)
    assert total<=LIMITS[stage] and [len(positions),total]==plan['totals_blocks_positions_seconds'][stage][1:]
    matrix=dict(stage=stage,version=version,source=source,utc=utc(),physical_sha=sha(OUT/'physical.json'),
        build_sha=sha(folder/'build.json'),design_sha=sha(OUT/'research_design.md'),protocol_sha=sha(OUT/'goal.md'),
        qualification='goal B2, C1 and H. Stop on identity, budget, controller or witness failure. Preserve and isolate.',
        thresholds='goal C3, H2 and H3. No results-based early exit, additions or substitutions.',
        definitions='research_design.md and actual argument vectors',nominal_s=total,affinity=4,
        Threads=1,MIPThreads=1,H_seed=20260626,margin=6,positions=positions)
    write(folder/'matrix.json',matrix)
    write(folder/'commitment.json',dict(matrix_sha=sha(folder/'matrix.json'),stage=stage,cap_s=total,
        stage_remaining_s=LIMITS[stage]-total,positions=len(positions),solver_starts_before_freeze=0,utc=utc()))


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('action',choices=['qualify','freeze'])
    a.add_argument('--stage',default='I')
    a.add_argument('--version',default='I')
    a.add_argument('--source')
    args=a.parse_args()
    if args.action=='qualify':
        qualify(args.stage,args.version)
    else:
        freeze(args.stage,args.version,args.source)
