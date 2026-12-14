"""Public, resumable empty-root test, all downloads verified against the fixed Git tree."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

from round175_export import CORE,REL,MASTER,catalogue,extract,oid
from round174_carrier import local
from round175_plan import ROOT,WORK,OUT,read,write,git,sha,utc

REPOSITORY='yifanXovo/TailoredExact'
PUB=REL+'/public/'


def obtain(root,name,key,commit):
    target=local(root,name)
    proof=local(root/'_transfer',key+'.json')
    if target.exists():
        assert oid(target.read_bytes())==key and read(proof)['blob']==key
        return read(proof)
    errors=[]
    transfer=0.
    url=f'https://raw.githubusercontent.com/{REPOSITORY}/{commit}/'+urllib.parse.quote(name)
    raw=f'https://api.github.com/repos/{REPOSITORY}/git/blobs/{key}'
    for attempt in range(12):
        if attempt:time.sleep(min(30,2**(attempt-1)))
        endpoint=raw if attempt in (3,7,11) else url
        start=time.perf_counter()
        try:
            request=urllib.request.Request(endpoint,headers={
               'User-Agent':'TailoredExact-Round175-public-recovery','Accept':'application/vnd.github.raw+json'})
            with urllib.request.urlopen(request,timeout=150) as stream:
                data=stream.read()
            if oid(data)!=key:raise ValueError('Public Git blob mismatch')
        except (OSError,ValueError) as e:
            transfer+=time.perf_counter()-start
            errors.append(dict(kind=type(e).__name__,endpoint=endpoint,detail=str(e)[:120]))
            continue
        transfer+=time.perf_counter()-start
        target.parent.mkdir(parents=True,exist_ok=True)
        record=dict(utc=utc(),path=name,bytes=len(data),blob=key,sha256=hashlib.sha256(data).hexdigest(),
                    url=endpoint,transfer_s=transfer,failures=errors)
        write(proof,record)
        with target.open('xb') as f:f.write(data)
        print('Fetched',name,transfer,flush=True)
        return record
    raise RuntimeError((name,errors))


def fetch(commit,root,resume):
    assert re.fullmatch(r'[0-9a-f]{40}',commit)
    assert git('rev-parse',commit+'^{commit}').decode().strip()==commit
    stamp=root/'empty_root.json'
    if resume:
        assert read(stamp)['commit']==commit
    else:
        root.mkdir(parents=True,exist_ok=True)
        if any(root.iterdir()):raise ValueError('Expected a new empty root')
        write(stamp,dict(root=str(root),commit=commit,started=utc(),empty=True))
    tick=time.perf_counter()
    pubs=catalogue(commit,REL+'/public')
    index_file=PUB+'index.json'
    first=obtain(root,index_file,pubs[index_file],commit)
    index=read(root/index_file)
    assert index['raw_files']==catalogue(commit,REL+'/artifacts')
    assert {k:v for k,v in catalogue(commit,REL,'src','include','tests',MASTER).items()
          if not k.startswith((PUB,REL+'/artifacts/'))}.items()<=index['files'].items()
    all_paths=catalogue(commit,'scripts','docs/optimization_proofs.md','CMakeLists.txt','WORKSPACE_POLICY.md')
    for p,k in all_paths.items():
        if p.startswith('scripts/round175_') or not p.startswith('scripts/'):
            assert index['files'].get(p)==k,p
    for p in index['inputs']:
        assert git('rev-parse',commit+':'+p).decode().strip()==index['files'][p]
    for v in index['measured'].values():
        assert git('merge-base','--is-ancestor',v['source'],commit)==b''
        assert git('merge-base','--is-ancestor',v['freeze'],commit)==b''
        assert catalogue(v['source'],*CORE,'scripts/round175_dual.cpp')==v['tree']
        frozen=catalogue(v['freeze'],'scripts')
        assert all(frozen[p]==k for p,k in v['launchers'].items())
    requested={**pubs,**index['raw_files']}
    del requested[index_file]
    received=[first]
    # A member stored once in the public tree may map to multiple carrier names.
    groups={}
    for p,k in requested.items():groups.setdefault(k,[]).append(p)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(obtain,root,names[0],key,commit) for key,names in groups.items()]
        for item in as_completed(futures):received.append(item.result())
    for key,names in groups.items():
        for p in names[1:]:
            dst=local(root,p)
            dst.parent.mkdir(parents=True,exist_ok=True)
            if not dst.exists():
                with dst.open('xb') as f:f.write((root/names[0]).read_bytes())
            assert oid(dst.read_bytes())==key
    record=read(stamp)
    record.update(public_end=utc(),last_transfer_wall_s=time.perf_counter()-tick,
        downloads=sorted(received,key=lambda r:r['path']),bytes=sum(r['bytes'] for r in received))
    write(root/'download.json',record)
    record['unbundled']=extract(root,root/PUB)
    write(root/'download.json',record)
    print('Public export complete',commit,record['bytes'],flush=True)


def launch(root):
    # Execute the retrieved readers with a clean module search path. No solver invoked.
    env=os.environ.copy()
    env.pop('PYTHONPATH',None)
    env['PYTHONNOUSERSITE']='1'
    env['PYTHONDONTWRITEBYTECODE']='1'
    script=root/'scripts/round175_recover.py'
    subprocess.run([sys.executable,'-B',str(script),'replay'],cwd=root,env=env,check=True)


def same_audit(x,y):
    for obj in (x,y):
        obj.pop('independent_read_s',None)
        del obj['row']['verify_s']
    return x==y


def replay():
    import round175_carrier as carrier
    import round175_read as full
    import round175_lp_read as lp
    receipt=read(ROOT/'download.json')
    assert receipt['empty'] and ROOT.resolve()==Path(receipt['root']).resolve()
    index=read(OUT/'public/index.json')
    assert sha(ROOT/MASTER)==read(OUT/'benchmark_reconciliation.json')['current_sha']
    raw=ROOT/'raw'
    evidence=ROOT/'recomputed'
    evidence.mkdir(exist_ok=True)
    start=time.perf_counter()
    recovery=[]
    arms=0
    for version,v in index['measured'].items():
        marker=evidence/(version+'_verified.json')
        if not marker.exists():write(marker,carrier.unpack_one(OUT/'artifacts'/version,raw))
        recovery.append(read(marker))
        build=read(OUT/version/'build.json')
        m=read(OUT/version/'matrix.json')
        for item in m['positions']:
            d=raw/version/item['run_id']
            inv=read(d/'invocation.json')
            complete=read(d/'completion.json')
            assert inv['matrix_sha']==v['matrix_sha'] and inv['argv']==item['argv']
            assert inv['source']==build['source'] and inv['pe_sha']==build['pe_sha']
            assert inv['dll_sha']==build['dll_sha'] and complete['loaded_sha']==build['dll_sha']
            assert complete['invocation_sha']==sha(d/'invocation.json') and complete['result_sha']==sha(d/'result.json')
            arms+=1
    receipt.update(unpack=recovery,positions=arms,raw_members=sum(v['verified_members'] for v in recovery),
        raw_bytes=sum(v['verified_bytes'] for v in recovery),master_sha=sha(ROOT/MASTER),Optimize=0)
    write(ROOT/'raw_bindings.json',receipt)
    replay_start=time.perf_counter()
    panels={'I':[1,2,3,4],'V':None}
    pb=[p for p in read(OUT/'IV/matrix.json')['positions'] if p['role']=='PB-C50-S' and p['cap']==600 and p['seed']==0]
    panels['IV']=[p['position'] for p in pb if p['arm'] in ('C','A','N')]
    assert len(panels['IV'])==3
    checks={}
    for version,numbers in panels.items():
        out=evidence/version
        full.run(version,raw,out,numbers)
        truth=OUT/version/'tables'
        jobs=read(OUT/version/'matrix.json')['positions']
        checked=[]
        for p in jobs:
            if numbers and p['position'] not in numbers:continue
            name='audits/'+p['run_id']+'.json'
            assert same_audit(read(out/name),read(truth/name)),name
            checked.append(p['run_id'])
        rows=lp.records(out/'pairs.csv')
        original=lp.records(truth/'pairs.csv')
        key=lambda r:(r['block'],r['comparison'])
        old={key(r):r for r in original}
        for r in rows:
            assert {k:v for k,v in old[key(r)].items() if v}=={k:v for k,v in r.items() if v}
        if version=='V':assert len(rows)==len(original)
        checks[version]=dict(positions=checked,pairs=len(rows),audit_equality_excluding_verification_clock=True)
    c,=[p for p in pb if p['arm']=='C']
    decision=read(evidence/'IV/audits'/(c['run_id']+'.json'))
    assert decision['row']['next_requests']>=1
    checks['PB']=dict(run=c['run_id'],next_requests=decision['row']['next_requests'],
        accepted_splits=decision['row']['accepted_splits'],snapshots=len(decision['decisions']))
    lpd=evidence/'II'
    lpd.mkdir(exist_ok=True)
    source=read(OUT/'II/matrix.json')['positions'][3]
    lp.audit(source,raw,lpd)
    count={}
    for k in ['diagnostics','static_rows','am','violations','queries','reuse','examples']:
        actual=lp.records(lpd/(source['run_id']+'_'+k+'.csv'))
        expected=[t for t in lp.records(OUT/'II/tables'/(k+'.csv')) if t['role']==source['role']]
        nonempty=lambda t:{col:v for col,v in t.items() if v}
        assert list(map(nonempty,actual))==list(map(nonempty,expected)),k
        count[k]=len(expected)
    checks['II']=dict(run=source['run_id'],equal_rows=count)
    receipt.update(rebuilt=checks,offline_wall_s=time.perf_counter()-replay_start,
                   recovery_and_review_s=time.perf_counter()-start,done=utc())
    write(ROOT/'public_recovery.json',receipt)
    print('Replayed all selected evidence with zero Optimize',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['all','fetch','review','replay'])
    parser.add_argument('--commit')
    parser.add_argument('--empty',type=Path)
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    if args.mode=='replay':replay()
    else:
        if args.empty is None:parser.error('Choose a dedicated --empty restore directory')
        dest=args.empty.resolve()
        if args.mode in ('all','fetch'):
            commit=args.commit or git('log','-1','--diff-filter=A','--format=%H','--',PUB+'index.json').decode().strip()
            if len(commit)!=40:parser.error('Supply --commit with the published scientific SHA')
            fetch(commit,dest,args.resume)
        if args.mode in ('all','review'):launch(dest)
