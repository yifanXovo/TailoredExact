"""One serial lane, immutable reservations and atomic receipts. Run from the sparse tree."""
import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime
import json
import msvcrt
import os
import subprocess
import time
from pathlib import Path

from round175_plan import ROOT, OUT, WORK, CLOCK, LIMITS, git, sha, read, write, utc
from round175_freeze import TEMP, RAW, DLL, env

AFFINITY=4
START=datetime.fromisoformat(CLOCK).timestamp()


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


def flags(cmd):
    pairs={}
    i=1
    while i<len(cmd):
        assert cmd[i].startswith('--') and cmd[i] not in pairs
        boolean=i+1==len(cmd) or cmd[i+1].startswith('--')
        pairs[cmd[i]]=True if boolean else cmd[i+1]
        i+=1 if boolean else 2
    return pairs


def require_committed(path):
    assert git('show','HEAD:'+path.relative_to(ROOT).as_posix())==path.read_bytes(),path


def ledger():
    spent={s:0 for s in LIMITS}
    actual={s:0.0 for s in LIMITS}
    rows=[]
    for path in sorted(RAW.glob('*/*/invocation.json')):
        inv=read(path)
        s=inv['stage']
        spent[s]+=inv['cap']
        receipt=path.with_name('completion.json')
        done=read(receipt) if receipt.exists() else {}
        actual[s]+=done.get('outer_s',0)
        rows.append(dict(run=inv['run_id'],owner=inv['owner'],position=inv['position'],stage=s,version=inv['version'],
            cap=inv['cap'],start=inv['utc'],rc=done.get('rc'),elapsed=done.get('outer_s'),result=done.get('result_sha')))
    assert all(spent[s]<=LIMITS[s] for s in LIMITS)
    return dict(utc=utc(),science_elapsed_upper_s=time.time()-START,nominal_used=spent,actual_s=actual,
                remaining={s:LIMITS[s]-spent[s] for s in LIMITS},records=rows)


def budget(p):
    book=ledger()
    assert all(t['rc'] is not None for t in book['records']),"unresolved interrupted launch"
    assert book['remaining'][p['stage']]>=p['cap']
    reserve=dict(I=64320,II=14400,III=34800,IV=36000,V=36000)
    rest=sum(max(0,c-book['nominal_used'][s]) for s,c in reserve.items())
    if p['stage'] in reserve:
        rest-=min(p['cap'],max(0,reserve[p['stage']]-book['nominal_used'][p['stage']]))
    assert book['science_elapsed_upper_s']+rest+21600+p['cap']<345600, "protected closure reserve"


def launch(p,build,matrix_sha):
    directory=Path(p['directory'])
    directory.mkdir(parents=True,exist_ok=False)
    write(directory/'invocation.json',dict(**p,source=build['source'],pe_sha=build['pe_sha'],dll_sha=build['dll_sha'],
         matrix_sha=matrix_sha,independent_H=p['arm'] not in ('P','LP'),utc=utc(),effective_arguments=flags(p['argv'])))
    child_env=env()
    started=time.time()
    clock=time.perf_counter()
    cap=p['cap']
    with (directory/'console.log').open('xb') as log:
        proc=subprocess.Popen(p['argv'],cwd=ROOT,env=child_env,stdout=log,stderr=subprocess.STDOUT)
        loaded=None
        killed=False
        try:
            mask=affinity(int(proc._handle))
            write(TEMP/'active.json',dict(run=p['run_id'],pid=proc.pid,started=started,cap=cap,affinity=mask))
            while loaded is None and proc.poll() is None and time.perf_counter()-clock<cap:
                loaded=loaded_gurobi(int(proc._handle))
                if loaded is None:
                    try:
                        proc.wait(timeout=min(.1,max(0,cap-(time.perf_counter()-clock))))
                    except subprocess.TimeoutExpired:
                        pass
            rc=proc.wait(timeout=max(0,cap-(time.perf_counter()-clock)))
        except subprocess.TimeoutExpired:
            proc.kill()
            killed=True
            rc=proc.wait()
        elapsed=time.perf_counter()-clock
    receipt=dict(started_epoch=started,ended_epoch=time.time(),outer_s=elapsed,rc=rc,wrapper_killed=killed,
        mask_readback=mask,loaded_dll=loaded,loaded_sha=sha(loaded) if loaded else None,
        result_sha=sha(directory/'result.json') if (directory/'result.json').exists() else None,
        invocation_sha=sha(directory/'invocation.json'),console_sha=sha(directory/'console.log'))
    write(directory/'completion.json',receipt)
    write(TEMP/'active.json',dict(run=p['run_id'],returned=utc(),rc=rc))
    return receipt


def inspect(p,build,digest,r):
    d=Path(p['directory'])
    inv=read(d/'invocation.json')
    assert inv['matrix_sha']==digest and inv['argv']==p['argv'] and inv['pe_sha']==build['pe_sha']
    assert r['invocation_sha']==sha(d/'invocation.json')
    assert r['rc']==0 and not r['wrapper_killed'] and r['mask_readback']==AFFINITY and r['outer_s']<=p['cap']
    assert r['result_sha'] and r['result_sha']==sha(d/'result.json') and r['loaded_sha']==build['dll_sha']
    response=read(d/'result.json')
    result=response['results'][0] if 'results' in response else response
    assert result['process_return_code']==0 and result['nominal_process_wall_budget_seconds']==p['cap']
    assert result['process_shutdown_margin_seconds']==6 and result['mip_threads']==1
    if p['compact']:
        assert sha(d/'compact.lp')==p['compact']['canonical_sha256']
    else:
        reason=result['external_gini_tree_failure_reason']
        assert reason in ('none','overall_global_deadline'),reason
    return {k:result.get(k) for k in ('status','upper_bound','lower_bound','gap','strict_certified_original_problem')}


def panel(version,last):
    folder=OUT/version
    for path in [folder/f for f in ('matrix.json','commitment.json','build.json','references.json','fixtures.csv')]+[
        OUT/'research_design.md',OUT/'physical.json',OUT/'budget.json',OUT/'goal.md',Path(__file__).resolve()]:
        require_committed(path)
    m=read(folder/'matrix.json')
    identity=read(folder/'build.json')
    digest=sha(folder/'matrix.json')
    assert digest==read(folder/'commitment.json')['matrix_sha']
    assert sha(folder/'build.json')==m['build_sha'] and sha(OUT/'physical.json')==m['physical_sha']
    assert sha(OUT/'research_design.md')==m['design_sha'] and sha(OUT/'goal.md')==m['protocol_sha']
    assert sha(folder/'references.json')==identity['references_sha']
    assert sha(folder/'fixtures.csv')==identity['fixture_sha']
    assert sha(Path(__file__))==identity['runner_sha']
    assert sum(t['cap'] for t in m['positions'])==m['nominal_s']<=LIMITS[m['stage']]
    with (TEMP/'single_lane.lock').open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        progress=[]
        for p in m['positions'][:last]:
            assert Path(p['directory']).resolve()==RAW/version/p['run_id']
            assert sha(p['argv'][0])==identity['pe_sha'] and sha(DLL)==identity['dll_sha']
            assert sha(flags(p['argv'])['--input'])==p['input_sha256']
            d=Path(p['directory'])
            try:
                if d.exists():
                    assert (d/'completion.json').exists(),f'Preserve and review unfinished {d}'
                    r=read(d/'completion.json')
                else:
                    budget(p)
                    other=subprocess.check_output(['tasklist','/FI','IMAGENAME eq ExactEBRP.exe','/FO','CSV','/NH'])
                    assert b'ExactEBRP.exe' not in other,'Local optimizer occupied'
                    print('START',p['run_id'],utc(),flush=True)
                    r=launch(p,identity,digest)
                observed=inspect(p,identity,digest,r)
                progress.append(dict(run=p['run_id'],block=p['block'],unreviewed=observed,seconds=r['outer_s']))
                print('RETURN',p['run_id'],r['outer_s'],observed,flush=True)
            except Exception as e:
                write(TEMP/f'{version}_issue_{p["position"]}_{time.time_ns()}.json',
                      dict(**ledger(),affected=p['run_id'],problem=repr(e),next_step='diagnose before continuing'))
                raise
            write(TEMP/f'{version}_progress.json',dict(**ledger(),finished=progress,exceptions=[],
                next_step=m['positions'][len(progress)]['run_id'] if len(progress)<len(m['positions']) else 'audit all'))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version')
    parser.add_argument('--last',type=int)
    args=parser.parse_args()
    panel(args.version,args.last)
