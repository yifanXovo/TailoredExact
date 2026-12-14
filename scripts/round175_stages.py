"""Freeze expanded, matched full solves on a single release build."""
import argparse
import csv
import gzip
import shutil
import subprocess
import time

from round175_plan import ROOT,WORK,OUT,BASE,LIMITS,read,write,sha,utc,git
from round175_freeze import BUILD,RAW,TEMP,DLL,arguments,env,qualify
from round175_run import flags,ledger


def prepare(stage,version,release):
    folder=OUT/version
    folder.mkdir(parents=True,exist_ok=True)
    assert not (folder/'matrix.json').exists()
    build=BUILD/release
    assert build.is_dir()
    # A reference belongs to a distinct PE, version and physical configuration.
    if version!=release:
        alias=BUILD/version
        alias.mkdir(parents=True,exist_ok=True)
        for name in ['ExactEBRP.exe','Round175Reference.exe']:
            if not (alias/name).exists():shutil.copyfile(build/name,alias/name)
            assert sha(build/name)==sha(alias/name)
    qualify(stage,version)
    tick=time.perf_counter()
    tests=['Round174ControllerTests','Round175ControllerTests','NativeEvidenceJournalTests']
    if (build/'Round175ScheduleTests.exe').exists():tests.append('Round175ScheduleTests')
    cases=[]
    for test in tests:
        path=build/(test+'.exe')
        output=subprocess.check_output([str(path)],env=env(),cwd=TEMP,text=True)
        for line in output.splitlines():
            if not line.strip():continue
            if test=='NativeEvidenceJournalTests':
                assert 'zero Optimize calls' in line
                line+=',PASS'
            case,status=line.rsplit(',',1)
            assert status=='PASS'
            cases.append([test,sha(path),case,status])
    with (folder/'fixtures.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['suite','exe_sha','case','status'])
        w.writerows(cases)
    write(folder/'test_clock.json',dict(utc=utc(),seconds=time.perf_counter()-tick,Optimize=0,cases=len(cases)))


def build_identity(source,release,version):
    assert not git('diff',source,'--','src','include','CMakeLists.txt','tests','scripts/round175_build.ps1')
    build=BUILD/release
    folder=OUT/version
    pe=build/'ExactEBRP.exe'
    refs=read(folder/'references.json')
    assert refs['pe_sha']==sha(pe) and refs['exporter_sha']==sha(build/'Round175Reference.exe')
    old=read(OUT/'I/build.json')
    log=TEMP/f'build-{release}.log'
    (folder/'build.log.gz').write_bytes(gzip.compress(log.read_bytes(),mtime=0))
    b=dict(source=source,base=BASE,PE=str(pe),pe_sha=sha(pe),dll=str(DLL),dll_sha=sha(DLL),
        build_argv=[*old['build_argv'][:-1],str(build)],build_log_sha=sha(log),release=release,
        cmake_cache_sha=sha(build/'CMakeCache.txt'),version='Gurobi 13.0.2',compiler=subprocess.check_output(
            ['g++.exe','--version'],env=env(),text=True).splitlines()[0],
        host=old['host'],source_trees={d:git('rev-parse',source+':'+d).decode().strip() for d in old['source_trees']},
        references_sha=sha(folder/'references.json'),fixture_sha=sha(folder/'fixtures.csv'),utc=utc(),
        runner_sha=sha(ROOT/'scripts/round175_run.py'),launcher_source=sha(ROOT/'scripts/round175_stages.py'))
    assert b['dll_sha']==old['dll_sha'] and b['compiler']==old['compiler']
    if release=='II':
        assert read(OUT/'II/build.json')['production_PE_same_core']==b['pe_sha']
    write(folder/'build.json',b)
    return b


def settings(arm):
    if arm in ('B','S','P','PS','E','C'):
        return ('S' if arm=='C' else arm),[]
    if arm in ('root','flat','N','A','D','R'):
        return 'S',['--round175-schedule',arm.lower()]
    if arm=='reuse':
        return 'B',['--round175-epoch-reuse','on']
    factors=arm.split('+')
    assert len(set(factors))==len(factors)<=2
    assert set(factors)<={'G1','Q1','J2','trim'} and set(factors)!={'G1','trim'}
    return 'S',[t for f in factors for t in ['--round175-'+f.lower(),'on']]


def freeze(stage,version,release,source):
    folder=OUT/version
    assert not (folder/'matrix.json').exists()
    build=build_identity(source,release,version)
    refs=read(folder/'references.json')['inputs']
    plan=read(OUT/'physical.json')
    override=folder/'blocks.json'
    blocks=read(override) if override.exists() else plan['stages'][stage]
    roles={**plan['inputs'],**(read(folder/'extra_inputs.json') if (folder/'extra_inputs.json').exists() else {})}
    assert read(OUT/'control_lock.json')
    positions=[]
    for block in blocks:
        role,seed,cap=block['role'],block['seed'],block['cap']
        x=roles[role]
        assert sha(ROOT/x['input_path'])==x['input_sha256']
        for arm in block['order']:
            controller,additional=settings(arm)
            n=len(positions)+1
            run=f'{version}_{n:03}_{role}_S{seed}_{arm}'
            dest=RAW/version/run
            cmd=arguments(controller,x,seed,cap,dest,build['PE'],refs.get(role))
            if arm=='root':
                assert stage=='IV' and controller=='S'
                for flag,before,new in [('--round127-mode','ms2','s2-root'),('--round174-am-parent','s','off')]:
                    j=cmd.index(flag)+1
                    assert cmd[j]==before
                    cmd[j]=new
                controller='s2-root'
            cmd.extend(additional)
            parameters=flags(cmd)
            assert parameters['--gurobi-seed']==str(seed) and parameters['--threads']=='1'
            positions.append(dict(stage=stage,version=version,position=n,block=block['block'],
               owner='Round175 primary',role=role,seed=seed,arm=arm,cap=cap,controller=controller,
               run_id=run,directory=str(dest),argv=cmd,input_sha256=x['input_sha256'],expected=block['expected'],
               T=x['T_seconds'],compact=refs[role]['model'] if arm in ('P','PS') else None))
    total=sum(p['cap'] for p in positions)
    book=ledger()
    assert total<=book['remaining'][stage]
    if stage==version and stage in ('III','IV'):
        assert [len(blocks),len(positions),total]==plan['totals_blocks_positions_seconds'][stage]
    required=[folder/'protocol.md',OUT/'goal.md',OUT/'control_lock.json',OUT/'research_design.md',OUT/'proofs.md']
    if override.exists():required.append(override)
    if version=='IIIx':
        required.extend([OUT/'cut_decision.md',folder/'shared.json',OUT/'III/matrix.json',OUT/'III/build.json'])
        required.extend(OUT/'III/tables/audits'/(s['run']+'.json') for s in read(folder/'shared.json')['references'])
    if stage=='IV':
        required.extend([OUT/'IV/protocol.md',OUT/'IVscreen/protocol.md',OUT/'IVguard/protocol.md',
            OUT/'IVscreen/blocks.json',OUT/'IVscreen/extra_inputs.json',OUT/'IVguard/blocks.json',
            OUT/'historical_review.md',OUT/'II/tables/reuse.csv',ROOT/'scripts/round175_schedule.py',
            ROOT/'scripts/round175_read.py',ROOT/'scripts/round175_steps.py',ROOT/'scripts/round175_queue.py'])
        if version!='IV':
            required.extend([OUT/'IV/matrix.json',OUT/'IV/build.json'])
            assert build['pe_sha']==read(OUT/'IV/build.json')['pe_sha']
        if version=='IVguard':
            required.extend(OUT/'IV/tables/audits'/(p['run_id']+'.json')
                for p in read(OUT/'IV/matrix.json')['positions'] if p['block']==1 and p['arm'] in ('root','C'))
        if version=='IVfollow':
            required.extend([OUT/'IVscreen/queue.json',OUT/'IVscreen/matrix.json',OUT/'IVscreen/build.json'])
            required.extend(sorted((OUT/'IVscreen/tables/audits').glob('*.json')))
    if stage=='V':required.append(OUT/'candidate_lock.json')
    if stage=='VI':
        assert version==stage and release=='IV' and total==2400 and len(positions)==4
        assert build['pe_sha']==read(OUT/'V/build.json')['pe_sha']==read(OUT/'IVscreen/build.json')['pe_sha']
        core=read(OUT/'core_lock.json')
        assert core['positions']==192 and all(sha(OUT/path)==val for path,val in core['sha256'].items())
        assert sha(folder/'extra_inputs.json')==sha(OUT/'IVscreen/extra_inputs.json')
        required.extend([OUT/'extension_protocol.md',OUT/'core_lock.json',OUT/'IVscreen/matrix.json',
            OUT/'candidate_lock.json',ROOT/'scripts/round175_read.py',ROOT/'scripts/round175_steps.py',
            ROOT/'scripts/round175_stages.py'])
    if (folder/'extra_inputs.json').exists():required.append(folder/'extra_inputs.json')
    m=dict(stage=stage,version=version,utc=utc(),source=source,positions=positions,nominal_s=total,
        design_sha=sha(OUT/'research_design.md'),protocol_sha=sha(OUT/'goal.md'),physical_sha=sha(OUT/'physical.json'),
        build_sha=sha(folder/'build.json'),bindings={f.relative_to(ROOT).as_posix():sha(f) for f in required},
        affinity=4,Threads=1,MIPThreads=1,margin=6,H_seed=20260626,
        definitions='protocol.md, frozen complete argv. C is S. All other switches default off.',
        qualification='B2, H1. Stop affected panel on failed source, identity or supervision. Preserve incomplete attempts.',
        thresholds='H2 and H3, protocol.md. No response-based changes inside a panel.')
    write(folder/'matrix.json',m)
    write(folder/'commitment.json',dict(utc=utc(),stage=stage,version=version,positions=len(positions),
        matrix_sha=sha(folder/'matrix.json'),cap_s=total,stage_remaining_s=book['remaining'][stage]-total,
        nominal_before=book['nominal_used'],prior_Optimize_in_this_panel=0))


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('action',choices=['prepare','freeze'])
    a.add_argument('stage')
    a.add_argument('version')
    a.add_argument('release')
    a.add_argument('--source')
    args=a.parse_args()
    if args.action=='prepare':prepare(args.stage,args.version,args.release)
    else:freeze(args.stage,args.version,args.release,args.source)
