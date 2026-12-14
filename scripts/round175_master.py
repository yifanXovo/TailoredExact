"""Byte-preserving master extension. Identify historical aliases from primary metadata."""
import argparse
import ast
import csv
from functools import lru_cache
import hashlib
import io
import json
import re

from round175_plan import ROOT, OUT, BASE, git, sha, read, write

MASTER='results/benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv'
DIGEST='84b20fb687e30c4658ac9449ef84feae39990d4e341eb64f85e188e3b35c6b2d'


def digest(b):
    return hashlib.sha256(b).hexdigest()


@lru_cache(None)
def blob(path,ref=BASE):
    return git('show',ref+':'+path)


def grid(raw):
    return list(csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline='')))


def identity(p):
    """Keep the byte identity and independently detect alternate serializations."""
    raw=blob(p['input_path'])
    if digest(raw)!=p['input_sha256']:
        # The two hard_stress sources are LF blobs with CRLF experimental files.
        assert p['input_path'].startswith('reference/hard_stress/') and b'\r' not in raw
        raw=raw.replace(b'\n',b'\r\n')
        assert digest(raw)==p['input_sha256']
    text=raw.decode('utf-8-sig')
    header=text.splitlines()[0].strip().split(maxsplit=2)
    assert [int(header[0]),int(header[1]),ast.literal_eval(header[2])]==[p['V'],p['M'],p['Q_vector']]
    vectors=[ast.literal_eval(re.search(r'^\s*'+k+r'\s*=\s*(\[[^\n]*\])',text,re.M)[1]) for k in
             ('initial','capacities','target','weights','points')]
    if abs(max(vectors[3][1:])-10)<1e-6:vectors[3]=[a/10 for a in vectors[3]]
    def canonical(v):
        if isinstance(v,(list,tuple)):return [canonical(a) for a in v]
        return float(v).hex()
    normalized=digest(json.dumps(canonical([p['Q_vector'],*vectors]),separators=(',',':')).encode())
    return [normalized,p['pickup_seconds'],p['drop_seconds'],float(p.get('speed',1.5)).hex(),
            p['T_seconds'],float(p['lambda']).hex()]


def historical():
    raw=blob(MASTER)
    assert digest(raw)==DIGEST and raw.endswith(b'\r\n')
    old=grid(raw)
    assert len(old)==136 and all(len(r)==28 for r in old)
    records=[]
    for i,r in enumerate(old[1:],2):
        meta='results/'+r[27].split('/results/',1)[1]
        if r[12]=='166':
            assert meta.endswith('/instance.txt')
            meta='results/unified_exact_round163/input_manifest.json'
        src=json.loads(blob(meta))
        if 'roles' in src:
            p=next(p for p in src['roles'] if p['id']==r[0])
        elif 'inputs' in src:
            p=src['inputs'][r[0]]
        else:
            p=next(x['launch']['panel'] for x in src['groups'] if x['launch']['id']==r[0])
        assert [p['V'],p['M'],p['T_seconds']]==[int(r[1]),int(r[2]),int(r[7])]
        multiplier=float(r[8])/p['lambda']
        if multiplier!=1:
            assert r[12] in ('134','137') and multiplier in (.5,2)
            p=dict(p,**{'lambda':float(r[8])})
        key=identity(p)
        records.append(dict(line=i,role=r[0],source_round=r[12],metadata=meta,meta_sha=digest(blob(meta)),lambda_factor=multiplier,
            sha=p['input_sha256'],Q=p['Q_vector'],physical=key,seed=int(r[10]),repeat=int(r[11]),cap=int(r[13]),
            key=[*key,int(r[10]),int(r[13]),int(r[11])],has_P=r[19] not in ('','无配对结果')))
    return raw,records


def lookup(p,seed,cap,history):
    f=identity(p)
    return dict(sha=p['input_sha256'],physical=f,Q=p['Q_vector'],key=[*f,seed,cap,1],
        bytes_seen=[r['line'] for r in history if r['sha']==p['input_sha256']],
        input_seen=[r['line'] for r in history if r['physical'][0]==f[0]],
        configuration_seen=[r['line'] for r in history if r['physical']==f],
        matched=[r['line'] for r in history if r['key']==[*f,seed,cap,1]],
        historical_without_P=[r['line'] for r in history if r['key']==[*f,seed,cap,1] and not r['has_P']])


def baseline():
    _,records=historical()
    panel=read(OUT/'physical.json')
    extras=read(OUT/'IVscreen/extra_inputs.json')
    roles={**panel['inputs'],**extras}
    checks=[]
    for x in panel['stages']['I']+[dict(role=n,seed=0,cap=600) for n in extras]+panel['stages']['V']:
        role=x['role']
        a=dict(role=role,seed=x['seed'],cap=x['cap'],**lookup(roles[role],x['seed'],x['cap'],records))
        checks.append(a)
        print(role,x['seed'],x['cap'],a['matched'],a['historical_without_P'])
    write(OUT/'benchmark_baseline.json',dict(base=BASE,csv_sha=DIGEST,records=records,planned=checks,
        method='Original S2/B only. Input bytes, serialized Q and physical vectors, handling, speed, T, lambda, Native Seed, cap, repeat. Also compare binary64 physical contents across filenames and serialization. Audit all archived records without collapsing previous repeats.'))


def fields(a):
    if not a:return ['无配对结果','','','','']
    if a['state']=='CERT':
        head=['已收敛',a['cert_s'],'']
    else:
        assert a['state']=='OPEN'
        head=['未收敛','',format(float(a['rel_gap'])*100,'.17g') if a['rel_gap'] else '']
    return [*head,a['L'],a['U']]


def qualified(a):
    return bool(a and a['state'] in ('CERT','OPEN') and
        all(a[k]=='True' for k in ['source_qualified','physical_qualified','performance_eligible']))


def description(role,p):
    if role=='moderate_seed3301':
        assert p['input_sha256'].encode() in blob('reference/hard_stress/V20_M3/manifest.csv')
        return ['中等不平衡（三簇，总量短缺）','MODERATE','synthetic hard_v20_m3_v1','三簇分布']
    return [{'shortage':'库存短缺','balanced':'库存平衡','surplus':'库存盈余'}[p['inventory']],
            {'shortage':'S','balanced':'B','surplus':'U'}[p['inventory']],p['source'],
            {'compact':'紧凑分布','regional':'区域分布'}[p['geometry']]]


def build(ref,versions,apply=False):
    base,records=historical()
    assert read(OUT/'benchmark_baseline.json')['records']==records
    assert re.fullmatch('[0-9a-f]{40}',ref)
    url='https://github.com/yifanXovo/TailoredExact/blob/'+ref+'/'
    def bind(path):
        rel=path.relative_to(ROOT).as_posix()
        assert blob(rel,ref)==path.read_bytes(),rel
        return url+rel
    bind(OUT/'physical.json')
    meta=OUT/'benchmark_inputs.json'
    key_path=meta.relative_to(ROOT).as_posix()
    metadata_ref=git('log','-1','--format=%H','--diff-filter=A','--',key_path).decode().strip()
    assert len(metadata_ref)==40 and blob(key_path,metadata_ref)==meta.read_bytes()
    contents=read(meta)
    assert all(sha(OUT/n)==s for n,s in contents['source_digests'].items())
    metadata_url='https://github.com/yifanXovo/TailoredExact/blob/'+metadata_ref+'/'+key_path
    roles=read(OUT/'physical.json')['inputs']
    added=[]
    memo=[]
    prior={}
    for v in versions:
        folder=OUT/v
        src=bind(folder/'tables/arms.csv')
        matrix=bind(folder/'matrix.json')
        if (folder/'extra_inputs.json').is_file():
            bind(folder/'extra_inputs.json')
            roles.update(read(folder/'extra_inputs.json'))
        panel=read(folder/'matrix.json')
        with (folder/'tables/arms.csv').open(encoding='utf-8-sig',newline='') as file:
            observed={r['run']:r for r in csv.DictReader(file)}
        for item in panel['positions']:
            if item['arm']!='B':continue
            role,seed,cap=item['role'],item['seed'],item['cap']
            p=roles[role]
            assert contents['inputs'][role]==p
            assert item.get('controller',item['arm'])=='B' and item['input_sha256']==p['input_sha256']
            cmd=item['argv']
            assert not any(x.startswith('--round175-') for x in cmd)
            for key,value in {'--round127-mode':'ms2','--round98-state-service':'m-binary',
                              '--round166-breakpoint':'off','--round169-primal-mode':'off','--round174-am-parent':'b'}.items():
                assert cmd[cmd.index(key)+1]==value
            b=observed.get(item['run_id'])
            other=[q for q in panel['positions'] if q['arm']=='P' and q['block']==item['block']]
            assert len(other)<=1
            plain=observed.get(other[0]['run_id']) if other else None
            if not qualified(plain):plain=None
            if plain:
                assert all(b[key]==plain[key] for key in
                    ['role','seed','cap','T','Q','lambda_decimal17','input_sha','PE','DLL','version','source'])
            j=dict(run=item['run_id'],version=v,role=role,seed=seed,cap=cap,
                   matrix=matrix,P=plain['run'] if plain else None,**lookup(p,seed,cap,records))
            memo.append(j)
            k=tuple(j['key'])
            if not qualified(b):j['decision']='ineligible B'
            elif j['matched']:j['decision']='historical repeat'
            elif k in prior:
                j.update(decision='repeat within round',first=prior[k])
            else:
                prior[k]=j['run']
                note='合格B运行，N/A-P，本轮无同条件P'
                if plain:
                    note=f"同条件B/P，B {b['state']}，P {plain['state']}"
                    for label,key in [('ΔU','U'),('ΔL','L'),('Δ绝对gap','abs_gap')]:
                        note+=f"，{label}={float(b[key])-float(plain[key]):.17g}"
                    note+=f"，P={plain['run']}"
                note+=f"，Native Seed{seed}，cap={cap}s，B={b['run']}，CPP={b['source']}，PE={b['PE']}，证时=T_cert_process"
                row=[role,p['V'],p['M'],*description(role,p),p['T_seconds'],format(p['lambda'],'.17g'),
                     format(p['lambda']/.15,'.17g'),seed,1,175,cap,*fields(b),*fields(plain),
                     '分指标比较' if plain else 'N/A',note,src,metadata_url]
                assert len(row)==28
                added.append(row)
                j.update(decision='new eligible B/P' if plain else 'new eligible B, N/A-P',line=136+len(added))
    stream=io.StringIO(newline='')
    csv.writer(stream,lineterminator='\r\n').writerows(added)
    complete=base+stream.getvalue().encode()
    now=grid(complete)
    assert now[:136]==grid(base) and len(now)==136+len(added) and all(len(r)==28 for r in now)
    new=[j for j in memo if 'line' in j]
    stats=dict(data_commit=ref,metadata_commit=metadata_ref,metadata_sha=sha(meta),base=BASE,base_sha=DIGEST,base_records=135,old_bytes=len(base),
        prefix_preserved=complete.startswith(base),current_sha=digest(complete),records=len(now)-1,columns=28,
        baseline='benchmark_baseline.json',versions=versions,B_positions=len(memo),new_B=len(new),
        new_BP=sum(bool(j['P']) for j in new),new_P=sum(bool(j['P']) for j in new),
        new_physical_inputs=len({j['physical'][0] for j in new if not j['input_seen']}),
        new_configurations=len({tuple(j['physical']) for j in new if not j['configuration_seen']}),
        repeats=sum('repeat' in j['decision'] for j in memo),
        repeats_with_P_for_prior_NA=[j['P'] for j in memo if j['historical_without_P'] and j['P']],
        keys='Physical vectors including Q, operations, T, lambda, Native Seed, cap, repeat. Archived duplicates all count as matches. First eligible original B in execution order for each new key. Same-version, same-block P only.',
        adjudications=memo)
    print({k:v for k,v in stats.items() if k!='adjudications'})
    if apply:
        assert 'I' in versions and 'V' in versions
        assert (ROOT/MASTER).read_bytes() in (base,complete)
        if added:(ROOT/MASTER).write_bytes(complete)
        write(OUT/'benchmark_reconciliation.json',stats)
    return stats


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('commit',nargs='?')
    parser.add_argument('versions',nargs='*')
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    if args.commit:build(args.commit,args.versions,args.apply)
    else:baseline()
