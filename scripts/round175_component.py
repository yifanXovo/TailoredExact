"""Read-only marginal comparisons, row audits and work attribution."""
from collections import defaultdict,Counter
from pathlib import Path
import argparse
import csv
import hashlib
import math
import re

from round175_read import OUT,ROOT,read,sha,table,save,compare,EPS
from round175_freeze import RAW
from round175_geometry import independent,serialized,support


def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def prefix(b,a):
    assert b['H']['trace_sha']==a['H']['trace_sha'] and b['H']['fleet']==a['H']['fleet']
    assert b['H']['F']==a['H']['F']
    info=dict(matched_H=True,common_requests=0,common_returns=0)
    left=b['calls']
    right=a['calls']
    for x,y in zip(left,right):
        for k in ['leaf','kind','epoch','lo','hi','cutoff','target','model_sha','settings','start_submitted','start_readback']:
            if x[k]!=y[k]:
                return dict(**info,first_field=k,ref_value=x[k],value=y[k],divergence='request')
        info['common_requests']+=1
        for k in ['status','lp_obj','ObjBoundC','qualified_return','verified_return_U','nodes','Work']:
            if x[k]!=y[k]:
                return dict(**info,first_field=k,ref_value=x[k],value=y[k],divergence='return')
        info['common_returns']+=1
    return dict(**info,divergence='length' if len(left)!=len(right) else 'same observed native trajectory')


def manifest(d,calls):
    by=defaultdict(list)
    for c in calls:by[c['model_file']].append(c)
    result={}
    for key,cs in by.items():
        c=cs[0]
        path=d/'external/models'/key
        assert all(q['model_sha']==sha(path) for q in cs)
        k=c['leaf'],c['lo'],c['hi'],c['cutoff']
        result[k]=(path,c,cs)
    return result


def inspect_model(path,role,arm,control):
    text=path.read_bytes()
    body,bounds=text.split(b'\nBounds')
    n=role['V']
    first,cons=body.split(b'Subject To\r\n')
    lines=cons.splitlines()
    same_base=None
    extra=removed=nnz=0
    times=[]
    if arm!='C':
        trace=read_csv(Path(str(path)+'.r175.csv'))
        signature=arm.replace('+','')
        assert trace and all(r['policy']==signature for r in trace)
        assert (b'\\ R175 '+signature.encode()+b'\r\n') in first
        removed=sum(int(r['removed']) for r in trace)
        extra=sum(int(r['rows']) for r in trace)
        nnz=sum(int(r['nonzeros']) for r in trace)
        assert removed==(5*math.comb(n,2) if 'trim' in arm else 0)
        assert len(lines)-extra==int(trace[0]['first_added_row'])-1
        active=arm.split('+')
        y=support(path,n)
        all_rows,_=independent(role,y)
        expected=[r for r in all_rows if r[0] in active and r[4]=='keep']
        assert extra==len(expected) and nnz==sum(len(t[2]) for t in expected)
        for data,(fam,key,terms,rhs,why) in zip(lines[len(lines)-extra:],expected,strict=True):
            coeff,rel,c=serialized(data.decode())
            assert coeff.keys()==terms.keys() and rel=='<=' and c==rhs,(arm,path,key)
            assert all(0<=v-coeff[k]<=math.ulp(v) for k,v in terms.items())
        if control:
            old=control[0].read_bytes()
            before,domain=old.split(b'\nBounds')
            header,prior=before.split(b'Subject To\r\n')
            assert bounds==domain and header.split(b'Minimize')[1]==first.split(b'Minimize')[1]
            original=[r.split(b':',1)[1] for r in prior.splitlines()]
            actual=[r.split(b':',1)[1] for r in lines[:len(lines)-extra]]
            if removed:
                # Match exact old row text with multiplicity and retained order.
                j=0
                lost=[]
                for r in original:
                    if j<len(actual) and actual[j]==r:j+=1
                    else:lost.append(r)
                assert j==len(actual) and len(lost)==removed
                assert all(set(re.findall(rb'[a-z]+_',r))<={b'r_',b'h_'} and b'<=' in r for r in lost)
            else: assert actual==original
            same_base=True
        times=trace
    else:
        assert b'\\ R175 ' not in first and not Path(str(path)+'.r175.csv').exists()
    return dict(extra=extra,removed=removed,added_nnz=nnz,matched_control_bytes_excluding_changes=same_base,
        build_rows=len(lines),generation_s=sum(float(t['generation_s']) for t in times),
        block_s=max((float(t['block_s']) for t in times),default=0),families=times)


def cost(a):
    c=a['calls']
    mip=[t for t in c if t['kind']!='LP']
    r=a['row']
    summary={k:r.get(k) for k in ('run','role','arm','seed','cap','state','U','L','H_F','H_total_s',
        'model_build_s','model_read_s','start_mapping_s','LP','LP_s','MIP','MIP_s','Work','nodes','registered',
        'next_requests','accepted_splits','last_verified_improvement_s','tail_s','cert_s','process_s')}
    summary.update(root=c[0]['lp_obj'],root_shape=c[0]['model_shape'],root_presolved=c[0]['presolved_shape'],
        first_MIP=mip[0]['model_shape'] if mip else None,first_MIP_presolved=mip[0]['presolved_shape'] if mip else None,
        mip_root_s=[t['root_relaxation_s'] for t in mip],mip_presolve_s=[t['presolve_s'] for t in mip],
        trial_LP_s=sum(t['sec'] for t in c if t['kind']=='LP' and t['leaf']!='L0'),
        trial_LP=len([t for t in c if t['kind']=='LP' and t['leaf']!='L0']),
        mip_Work=sum(t['Work'] for t in mip),lp_Work=sum(t['Work'] for t in c if t['kind']=='LP'),
        improvements=[(w['t'],w['F']) for w in a['witnesses'] if w['improving']],
        AM=[(t['interval_id'],t['S_AM'],t['selected_action']) for t in a.get('AM_replay',[])])
    return summary


def compare_pair(b,a):
    r=dict(compare(b,a),**prefix(b,a))
    x,y=cost(b),cost(a)
    for key in ('root','model_build_s','LP_s','MIP_s','mip_Work','lp_Work','trial_LP','trial_LP_s','accepted_splits','registered'):
        r['d_'+key]=y[key]-x[key] if x[key] is not None and y[key] is not None else None
    return r


def analyze(version,raw,out,target):
    folder=OUT/version
    m=read(folder/'matrix.json')
    roles=read(OUT/'physical.json')['inputs']
    groups=defaultdict(dict)
    for p in m['positions']:
        path=out/'audits'/(p['run_id']+'.json')
        if not path.is_file():continue
        a=read(path)
        assert a['row']['run']==p['run_id']
        groups[p['block']][p['arm']]=a
    if (folder/'shared.json').is_file():
        share=read(folder/'shared.json')
        assert version=='IIIx' and sha(OUT/'III/matrix.json')==share['matrix_sha']
        assert read(OUT/'III/build.json')['pe_sha']==read(folder/'build.json')['pe_sha']
        for s in share['references']:
            if s['block'] not in groups:continue
            original=OUT/'III/tables/audits'/(s['run']+'.json')
            assert sha(original)==s['sha']
            a=read(original)
            assert all(a['row'][k]==s[k] for k in ('run','arm','block','role','seed','cap','version'))
            assert s['arm'] not in groups[s['block']]
            groups[s['block']][s['arm']]=a
    pairs=[]
    models=[]
    prices=[]
    for group in groups.values():
        if 'C' not in group:continue
        control=group['C']
        bases=manifest(raw/control['row']['version']/control['row']['run'],control['calls'])
        for arm,a in group.items():
            r=a['row']
            if r['version']!=version:continue
            prices.append(cost(a))
            if arm!='C':pairs.append(compare_pair(control,a))
            if r['stage']=='III':
                d=raw/version/r['run']
                ms=manifest(d,a['calls'])
                for k,(path,c,cs) in ms.items():
                    info=inspect_model(path,roles[r['role']],arm,bases.get(k))
                    if k==next(iter(ms)) and arm!='C':assert info['matched_control_bytes_excluding_changes']
                    models.append(dict(run=r['run'],role=r['role'],arm=arm,model=path.name,
                        sha=sha(path),leaf=c['leaf'],epoch=c['epoch'],lo=c['lo'],hi=c['hi'],cutoff=c['cutoff'],
                        calls=[v['call'] for v in cs],start_submissions=sum(v['start_submitted'] for v in cs),
                        start_accepted=sum(v['start_accepted'] for v in cs),**info))
                assert len(ms)==len(list((d/'external/models').glob('*.lp')))
        for arm,a in group.items():
            if '+' in arm:
                for marginal in arm.split('+'):
                    pairs.append(compare_pair(group[marginal],a))
    target.mkdir(exist_ok=True,parents=True)
    table(target/'factors.csv',pairs)
    table(target/'prices.csv',prices)
    if models:
        table(target/'row_audit.csv',models)
        # This panel has factor contrasts only. Populate the generic index too.
        if m['stage']=='III' and (target/'costs.json').is_file():
            table(target/'pairs.csv',pairs)
            totals=read(target/'costs.json')
            totals['pairs']=len(pairs)
            totals['comparison_file']='factors.csv'
            save(target/'costs.json',totals)
    print(version,len(prices),'full solves',len(pairs),'comparisons',len(models),'policies and matrices checked')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version')
    parser.add_argument('--raw',type=Path,default=RAW)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--target',type=Path)
    args=parser.parse_args()
    out=args.out or OUT/args.version/'tables'
    analyze(args.version,args.raw,out,args.target or out)
