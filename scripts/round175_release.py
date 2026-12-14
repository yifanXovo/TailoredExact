"""Deliver all original compact progress side files with the unchanged scientific core."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor,as_completed
import gzip
from itertools import groupby
import io
import os
from pathlib import Path,PureWindowsPath
import re
import subprocess
import sys
import tarfile
import time

from round174_carrier import SECRET,local
from round175_export import catalogue,digest,extract,oid,REL,MASTER,CORE
from round175_plan import ROOT,OUT,WORK,read,sha,utc,write,git
from round175_recover import obtain,PUB,replay

CORE_COMMIT='0354fb59153f7ab860cd2b2d31baf466b6368683'
PROGRESS=OUT/'compact_progress'
NAME='progress.tar.xz'
ADDITIONS=REL+'/compact_progress/'
ENTRY='scripts/round175_release.py'


def compact_runs():
    for v in ['I','V']:
        for p in read(OUT/v/'matrix.json')['positions']:
            if p['arm'] in ['P','PS']:
                yield v,p


def check_csv(v,p,raw,b):
    name=p['run_id']
    f=raw/v/name/'result.json'
    r=read(f)
    if 'results' in r:
        r,=r['results']
    path=PureWindowsPath(r['gurobi_progress_path']).as_posix()
    assert path.startswith('results/gurobi_work/') and path.endswith('/gurobi.progress.csv')
    assert b and not SECRET.search(b) and b'\0' not in b and r['gurobi_progress_read_only_contract']
    events=list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'),newline='')))
    assert len(events)==r['gurobi_progress_record_count']
    assert all(int(e['event_sequence'])==i for i,e in enumerate(events))
    t=[float(e['elapsed_runtime_seconds']) for e in events]
    assert t==sorted(t) and 0<=t[0]<=t[-1]<=p['cap']
    return dict(run=name,version=v,position=p['position'],arm=p['arm'],original=path,bytes=len(b),
        sha256=digest(b),result_sha=sha(f),member=v+'/'+name+'/gurobi.progress.csv',
        events=len(events),first_progress_s=t[0],last_progress_s=t[-1],
        callback_invocations=r['gurobi_progress_callback_invocations'],last_context=events[-1]['context'])


def pack():
    raw=WORK/'raw/round175'
    PROGRESS.mkdir(exist_ok=False)
    rows=[]
    with tarfile.open(PROGRESS/NAME,'x:xz',preset=3,format=tarfile.GNU_FORMAT) as archive:
        for v,p in compact_runs():
            x=read(raw/v/p['run_id']/'result.json')
            if 'results' in x:x,=x['results']
            path=local(ROOT,PureWindowsPath(x['gurobi_progress_path']).as_posix())
            assert path.is_relative_to(ROOT/'results/gurobi_work') and path.is_file()
            b=path.read_bytes()
            rec=check_csv(v,p,raw,b)
            info=tarfile.TarInfo(rec['member'])
            info.size=len(b)
            archive.addfile(info,io.BytesIO(b))
            rows.append(rec)
    observed={f.relative_to(ROOT).as_posix() for f in (ROOT/'results/gurobi_work').rglob('*') if f.is_file()}
    assert len(rows)==len(observed)==28 and {r['original'] for r in rows}==observed
    data=dict(core=CORE_COMMIT,archive=NAME,archive_sha=sha(PROGRESS/NAME),archive_bytes=(PROGRESS/NAME).stat().st_size,
              members=len(rows),bytes=sum(r['bytes'] for r in rows),events=sum(r['events'] for r in rows),
              source='gurobi_progress_path and gurobi_progress_record_count of each original compact result',
              clock='MIP uses local monotonic time since callback state construction. The optional solver_final row uses Native Runtime only when later. These samples do not establish production or proof timing.',files=rows)
    write(PROGRESS/'manifest.json',data)
    print({k:v for k,v in data.items() if k!='files'})


def verify_progress(raw,dest):
    graph=read(PROGRESS/'manifest.json')
    assert graph['core']==CORE_COMMIT and sha(PROGRESS/NAME)==graph['archive_sha']
    records={r['member']:r for r in graph['files']}
    ref={p['run_id']:(v,p) for v,p in compact_runs()}
    assert len(records)==len(ref)==28
    with tarfile.open(PROGRESS/NAME,'r|xz') as t:
        for item in t:
            r=records.pop(item.name)
            assert item.isfile() and item.size==r['bytes']
            v,p=ref.pop(r['run'])
            data=t.extractfile(item).read()
            assert check_csv(v,p,raw,data)==r
            if dest:
                path=local(dest,item.name)
                path.parent.mkdir(parents=True,exist_ok=True)
                if not path.exists():
                    with path.open('xb') as f:f.write(data)
                assert sha(path)==r['sha256']
    assert not records and not ref
    return {k:v for k,v in graph.items() if k!='files'}


def fetch_release(commit,root,resume):
    """Only additive files are allowed beyond the already verified core."""
    if not re.fullmatch(r'[0-9a-f]{40}',commit):
        raise ValueError('Need a full published SHA or the release commit in this Git history.')
    assert git('merge-base','--is-ancestor',CORE_COMMIT,commit)==b''
    changes=git('diff','--no-renames','--name-status',CORE_COMMIT,commit).decode().splitlines()
    extra=[]
    for change in changes:
        action,path=change.split('\t')
        assert action=='A' and (path==ENTRY or path.startswith((ADDITIONS,REL+'/delivery/'))),change
        extra.append(path)
    assert ENTRY in extra and ADDITIONS+'manifest.json' in extra and ADDITIONS+NAME in extra
    stamp=root/'empty_root.json'
    if resume:
        assert read(stamp)['commit']==commit and read(stamp)['root']==str(root)
    else:
        root.mkdir(parents=True,exist_ok=True)
        if any(root.iterdir()):raise ValueError('Expected a new empty root')
        write(stamp,dict(root=str(root),commit=commit,core=CORE_COMMIT,started=utc(),empty=True))
    tick=time.perf_counter()
    pubs=catalogue(commit,REL+'/public')
    index_path=PUB+'index.json'
    first=obtain(root,index_path,pubs.pop(index_path),commit)
    index=read(root/index_path)
    direct=catalogue(commit,REL+'/artifacts')
    assert index['raw_files']==direct
    scope=catalogue(commit,REL,'scripts',*CORE,MASTER,'WORKSPACE_POLICY.md','docs/optimization_proofs.md')
    other=set(index['files'])-scope.keys()
    if other:scope.update(catalogue(commit,*sorted(other)))
    assert index['files'].items()<=scope.items()
    assert {p for p in scope if p.startswith(REL+'/')}==(
        {p for p in index['files'] if p.startswith(REL+'/')}|direct.keys()|pubs.keys()|{index_path}|(set(extra)-{ENTRY}))
    for v in index['measured'].values():
        for ref in (v['source'],v['freeze']):
            assert git('merge-base','--is-ancestor',ref,commit)==b''
        assert catalogue(v['source'],*CORE,'scripts/round175_dual.cpp')==v['tree']
        assert v['launchers'].items()<=catalogue(v['freeze'],'scripts').items()
    requested={**pubs,**direct,**{p:scope[p] for p in extra}}
    groups={}
    for p,k in requested.items():groups.setdefault(k,[]).append(p)
    received=[first]
    with ThreadPoolExecutor(max_workers=4) as pool:
        tickets=[pool.submit(obtain,root,names[0],key,commit) for key,names in groups.items()]
        for ticket in as_completed(tickets):received.append(ticket.result())
    for key,names in groups.items():
        for p in names[1:]:
            dest=local(root,p)
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():
                with dest.open('xb') as f:f.write((root/names[0]).read_bytes())
            assert oid(dest.read_bytes())==key
    record=read(stamp)
    record.update(public_end=utc(),last_transfer_wall_s=time.perf_counter()-tick,
        downloads=sorted(received,key=lambda r:r['path']),bytes=sum(r['bytes'] for r in received),
        additional_paths=sorted(extra))
    write(root/'download.json',record)
    record['unbundled']=extract(root,root/PUB)
    write(root/'download.json',record)
    print('Retrieved',commit,len(received),'objects',record['bytes'],'bytes',flush=True)


def selected(version,p):
    if version=='V':return True
    if version=='I':return p['position']<=4
    if version=='II':return p['position']==4
    if version=='IV':
        return p['role']=='PB-C50-S' and p['cap']==600 and p['seed']==0 and p['arm'] in ('C','N','A')
    return False


def stream(version,raw,full):
    """Check every member. Write the audit inputs or the full expansion, as requested."""
    start=time.perf_counter()
    base=OUT/'artifacts'/version
    manifest=read(base/'manifest.json')
    matrix=OUT/version/'matrix.json'
    assert manifest['version']==version and manifest['matrix_sha']==sha(matrix)
    all_runs=read(matrix)['positions']
    runs={p['run_id'] for p in all_runs if selected(version,p)}
    index=base/'members.csv.gz'
    assert sha(index)==manifest['index_sha']
    seen=set()
    dirs=set()
    nbytes=saved=0
    with gzip.open(index,'rt',encoding='utf8',newline='') as source:
        groups=groupby(csv.DictReader(source),key=lambda r:r['pack'])
        for pack,(name,rows) in zip(manifest['packs'],groups,strict=True):
            assert pack['name']==name
            path=local(base,name)
            assert path.stat().st_size==pack['bytes'] and sha(path)==pack['sha256']
            by_payload={}
            for r in rows:
                logical=r['path']
                assert logical not in seen and r['run'] in pack['runs']
                assert not any(x in logical for x in ('\\',':')) and not {'','.','..'}.intersection(logical.split('/'))
                seen.add(logical)
                nbytes+=int(r['bytes'])
                by_payload.setdefault(r['payload'],[]).append(r)
            assert len(by_payload)==pack['unique_payloads']
            with tarfile.open(path,'r|xz') as archive:
                for entry in archive:
                    assert entry.isfile()
                    aliases=by_payload.pop(entry.name)
                    assert aliases[0]['path']==entry.name
                    data=archive.extractfile(entry).read()
                    key=digest(data)
                    for r in aliases:
                        assert len(data)==entry.size==int(r['bytes']) and key==r['sha256']
                        name=r['path']
                        if not (full or r['run'] in runs or name.endswith(('/invocation.json','/result.json','/completion.json',
                                '/external/round127_root_lp.csv'))):
                            continue
                        parent,leaf=name.rsplit('/',1)
                        if parent not in dirs:
                            local(raw,parent).mkdir(parents=True,exist_ok=True)
                            dirs.add(parent)
                        dest=raw/parent/leaf
                        if dest.is_symlink():raise ValueError(name)
                        if not dest.exists():
                            with dest.open('xb') as out:out.write(data)
                        assert sha(dest)==key
                        saved+=1
            assert not by_payload
            print('Checked',version,pack['name'],len(seen),saved,flush=True)
    assert len(seen)==manifest['members'] and nbytes==manifest['bytes']
    if full:assert saved==len(seen)
    return dict(version=version,verified_members=len(seen),verified_bytes=nbytes,
                packs=len(manifest['packs']),materialized_members=saved,stream_and_hash_s=time.perf_counter()-start)


def verify_release(full):
    tick=time.perf_counter()
    proof=read(ROOT/'download.json')
    assert proof['empty'] and Path(proof['root']).resolve()==ROOT.resolve()
    assert proof['core']==read(OUT/'delivery/receipt.json')['scientific_commit']==CORE_COMMIT
    index=read(ROOT/PUB/'index.json')
    raw=ROOT/'raw'
    check=ROOT/'recomputed'
    check.mkdir(exist_ok=True)
    for v in index['measured']:
        write(check/(v+'_verified.json'),stream(v,raw,full))
    progress=verify_progress(raw,ROOT/'auxiliary')
    replay()
    result=read(ROOT/'public_recovery.json')
    original=read(OUT/'delivery/public_recovery.json')
    for k in ['raw_members','raw_bytes','positions','master_sha','rebuilt','Optimize']:
        assert result[k]==original[k],k
    result.update(compact_progress=progress,total_members=result['raw_members']+progress['members'],
        total_bytes=result['raw_bytes']+progress['bytes'],expanded_all=full,
        materialized_members=progress['members']+sum(x['materialized_members'] for x in result['unpack']),
        packs=1+sum(x['packs'] for x in result['unpack']),all_checks_s=time.perf_counter()-tick,
        scope='All payloads and aliases hash checked. All run bindings, selected audits, all V pairs and all auxiliary samples reconstructed.',
        release_verified=utc())
    write(ROOT/'release_recovery.json',result)
    print('Verified',result['total_members'],result['total_bytes'],'bytes. Optimize',result['Optimize'],flush=True)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Verification requires Python assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['all','fetch','review','replay'])
    parser.add_argument('--commit')
    parser.add_argument('--empty',type=Path)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--full',action='store_true',help='Write every verified raw member to disk')
    args=parser.parse_args()
    if args.mode=='replay':
        verify_release(args.full)
    else:
        if not args.empty:parser.error('Choose a new empty restore directory')
        root=args.empty.resolve()
        if args.mode in ('all','fetch'):
            ref=args.commit or git('log','-1','--diff-filter=A','--format=%H','--',ADDITIONS+'recovery_fix.json').decode().strip()
            fetch_release(ref,root,args.resume)
        if args.mode in ('all','review'):
            env=os.environ.copy()
            env.pop('PYTHONPATH',None)
            env.update(PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
            command=[sys.executable,'-B',str(root/ENTRY),'replay']
            if args.full:command.append('--full')
            subprocess.run(command,cwd=root,env=env,check=True)
