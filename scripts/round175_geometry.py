"""Second construction of rows by printed VD-P supports and physical matching."""
from collections import defaultdict,Counter
from itertools import combinations
from fractions import Fraction
from pathlib import Path
import csv
import hashlib
import math
import re
import time

from round175_lp import F, TEMP, PE, OUT, ROOT, RAW, orders, read, write, sha, utc
from round107_reader import instance
from round108_reader import lp_model,full_fleet
from round99_pure_start_audit import expression,REL
from round175_oracle import finite


def excess(terms,rhs,x):
    parts=[v*x.get(k,0) for k,v in terms.items()]
    raw=math.fsum(parts)-rhs
    return raw,raw/max(1,abs(rhs),math.fsum(map(abs,parts)))


def eval_row(row,x):
    terms,rel,rhs=row
    val=math.fsum(v*x[k] for k,v in terms)-rhs
    return max(0,val) if rel=='<=' else max(0,-val) if rel=='>=' else abs(val)


def two(folder):
    a=lp_model(folder/'d00_C.lp')
    extended=lp_model(folder/'d00_GQJ.lp')
    x=dict.fromkeys(a['bounds'],0.)
    x['W_SP']=2
    for i in [1,2]:
        j=3-i
        for key in [f'x_0_0_{i}',f'x_0_{i}_0',f'x_0_{i}_{j}',f'conn_0_{i}_{j}',f'mode_0_{i}',
                    f'state_{i}_5',f'state_{i}_15',f'e_{i}']:
            x[key]=.5
        for key in ['p','d','load']:
            x[f'{key}_0_{i}']=2.5
        x[f'Y_{i}']=10
        x[f'ord_0_{i}']=1.5
        x[f'conn_0_0_{i}']=x[f'r_{i}']=x[f'z_0_{i}']=1
    assert set(x)==set(a['bounds'])==set(extended['bounds'])
    assert all(lo<=x[k]<=hi for k,(lo,hi) in a['bounds'].items())
    worst=max(eval_row(row,x) for row in a['rows'])
    violations=[eval_row(row,x) for row in extended['rows'][len(a['rows']):]]
    assert worst<1e-12 and violations==[10,10],(worst,violations)
    assert ((('h_1_2',-1.),('zprod_1',.2),('zprod_2',.2)),'>=',0.) in a['rows']
    return dict(rows=len(a['rows']),columns=len(x),worst=worst,x=x,G1=violations,
        objective=math.fsum(x[k]*v for k,v in a['objective'][0]),H_upper_by_epigraph=0,H_lower_by_G1=1)


def support(path,n):
    data=path.read_bytes().split(b'Bounds',1)[1].split(b'Generals')[0]
    pairs=re.findall(rb'0 <= state_(\d+)_(\d+) <= 1',data)
    y=defaultdict(list)
    for i,v in pairs:y[int(i)].append(int(v))
    assert len(y)==n
    for i in y:y[i].sort()
    return dict(sorted(y.items()))


def independent(role,y):
    data=instance(ROOT,role)
    b,d,xy,Q=[data[k] for k in ('b','D','xy','Q')]
    n=len(y)
    V=range(1,n+1)
    m=range(len(Q))
    B=sum(b[1:])
    D=sum(d[1:])
    path={(i,j):math.fsum([math.dist(xy[0],xy[i]),math.dist(xy[i],xy[j]),math.dist(xy[j],xy[0])])/1.5
        for i in V for j in V if i!=j}
    T=role['T_seconds']
    h=role['pickup_seconds']+role['drop_seconds']
    touch=0
    def compatible(i,j,q):
        nonlocal touch
        if i==j:return False
        mark=path[i,j]+q*h-T
        touch+=1e-9<mark<=1.01e-7
        return mark<=1.01e-7
    sources={(k,i) for k in m for i in V if any(v<b[i] for v in y[i]) and min(b[i],Q[k])>0}
    eligible={j:{(k,i) for k,i in sources if compatible(i,j,1)} for j in V}
    result=[]
    for i in V:
        coeff={f'Y_{j}':1 for j in V}
        coeff.update({f'h_{min(i,j)}_{max(i,j)}':-d[j] for j in V if j!=i})
        diffs={v:Fraction(D*v,d[i])-B for v in y[i]}
        coeff.update({f'state_{i}_{v}':float(abs(z)) for v,z in diffs.items() if z})
        test=min(diffs.values())<0<max(diffs.values())
        result.append(('G1',(i,),coeff,B,'keep' if test else 'affine'))
    for j in V:
        assert max(y[j])-b[j]<=max(Q)
        seen={frozenset(eligible[j])}
        for q in range(2,max(y[j])-b[j]+1):
            sub=frozenset((k,i) for i in V if compatible(i,j,q) for k in m if (k,i) in sources and Q[k]>=q)
            coeff={f'state_{j}_{v}':v-b[j] for v in y[j] if v>=b[j]+q}
            coeff.update({f'p_{k}_{i}':-1 for k,i in sub})
            result.append(('Q1',(j,q),coeff,0,'identical_RHS' if sub in seen else 'keep'))
            seen.add(sub)
    for k in m:
        available={i for l,i in sources if l==k}
        lists={i:{t for l,t in eligible[i] if l==k} for i in V}
        rank=[]
        for i,j in combinations(V,2):
            shared=lists[i]&lists[j]
            either=lists[i]|lists[j]
            outside=available-either
            coeff={f'd_{k}_{i}':1,f'd_{k}_{j}':1}
            coeff.update({f'p_{k}_{t}':-1 for t in either})
            row=('J2',(k,i,j),coeff,0)
            reason='zero_receiver' if min(max(y[i])-b[i],max(y[j])-b[j],Q[k])<=0 else (
                'disjoint' if not shared else 'balance' if not outside else '')
            if reason:
                result.append((*row,reason))
            else:
                rank.append((len(shared)*len(outside),-len(either),-i,-j,row))
        for no,(*_,row) in enumerate(sorted(rank,reverse=True)):
            result.append((*row,'keep' if no<2*n else 'rank'))
    return result,touch


def serialized(line):
    body=line.split(':',1)[1]
    match=REL.search(body)
    assert match
    terms,c=expression(body[:match.start()],lambda name:None)
    assert not c and len(terms)==len(dict(terms))
    return dict(terms),match[1],float(match[2])


def check_tail(base,other,rows):
    def split(path):
        data=path.read_bytes().replace(b'\r',b'')
        main,bounds=data.split(b'\nBounds\n')
        head,cons=main.split(b'Subject To\n')
        return head.split(b'Minimize')[1],cons.splitlines(),bounds
    h,old,b=split(base)
    head,new,bounds=split(other)
    assert h==head and b==bounds and old==new[:len(old)] and len(new)-len(old)==len(rows)
    largest=0.
    for data,(family,idx,terms,rhs,why) in zip(new[len(old):],rows,strict=True):
        observed,rel,c=serialized(data.decode())
        assert rel=='<=' and c==rhs and observed.keys()==terms.keys(),(family,idx,other)
        for k,v in terms.items():
            assert (v==observed[k] or (family=='G1' and k.startswith('state_') and
                    0<=v-observed[k]<=math.ulp(v))),(idx,k,v,observed[k])
            largest=max(largest,abs(v-observed[k]))
    return largest


def physical_point(role,w):
    a=instance(ROOT,role)
    point=defaultdict(int)
    y=a['b'].copy()
    for car in w['routes']:
        k=car['vehicle']
        for op in car['operations']:
            i=op['station']
            point[f'p_{k}_{i}']=op['pickup']
            point[f'd_{k}_{i}']=op['drop']
            y[i]+=op['drop']-op['pickup']
    for i in range(1,len(y)):
        point[f'Y_{i}']=y[i]
        point[f'state_{i}_{y[i]}']=1
        for j in range(1,i):
            point[f'h_{j}_{i}']=abs(y[i]/a['D'][i]-y[j]/a['D'][j])
    return point


def qualify(folder):
    start=time.perf_counter()
    result=two(folder/'two')
    data=[]
    for n,role,rr,ss in orders():
        root=folder/role
        fit=[]
        for p in read(OUT/'I/matrix.json')['positions']:
            if p['role']!=role:continue
            outcome=read(RAW/'I'/p['run_id']/'result.json')
            if 'results' in outcome:outcome=outcome['results'][0]
            w=full_fleet(ROOT,rr,outcome)
            fit.append((w['G'],w['F'],physical_point(rr,w),p['run_id'],sum(w['return_loads'])))
        for s in ss:
            part=root/s['id']
            base=part.with_name(part.name+'_C.lp')
            assert sha(base)==s['sha']
            y=support(base,rr['V'])
            domain=hashlib.sha256(str(y).encode()).hexdigest()
            rows,touched=independent(rr,y)
            selection=[r for r in rows if r[4]=='keep']
            extended=[r for r in rows if r[0]=='J2' and r[4] in ('keep','rank')]
            error=check_tail(base,root/(s['id']+'_GQJ.lp'),selection)
            assert check_tail(base,root/(s['id']+'_Jfull.lp'),extended)==0
            trim=list(csv.DictReader((root/(s['id']+'_trim.lp.r175.csv')).open()))
            assert {r['family'] for r in trim}=={'gini_pairwise_spread','low_gini_centering_band','variable_s_low_gini_centering'}
            assert sum(int(r['removed']) for r in trim)==5*math.comb(rr['V'],2)
            checked=[]
            for G,obj,x,rid,ret in fit:
                if s['lo']-1e-10<=G<=s['hi']+1e-10 and obj<=s['c']+1e-10:
                    assert all(x[f'Y_{i}'] in z for i,z in y.items())
                    maximum=max(excess(terms,rhs,x)[0] for fam,idx,terms,rhs,why in rows)
                    assert maximum<1e-9,(rid,s['id'],maximum)
                    checked.append(dict(run=rid,G=G,F=obj,leftover=ret,worst_signed=maximum))
            data.append(dict(role=role,id=s['id'],source=s['source_run'],epoch=s['epoch'],
               model_sha=sha(base),domain=domain,label=s['label'],rows=dict(Counter(r[0] for r in selection)),
               full_J=len(extended),max_rounding=error,tolerance_band_hits=touched,verified_fleets=checked))
        print(role,flush=True)
    assert len(data)==40
    receipts={p.parent.name:read(p) for p in folder.glob('*/receipt.json')}
    assert all(p['pe_sha']==sha(PE) and p['rc']==0 for p in receipts.values())
    write(F/'qualification.json',dict(utc=utc(),Optimize=0,pe_sha=sha(PE),export=receipts,
          toy=result,domains=data,check_s=time.perf_counter()-start))


if __name__=='__main__':
    qualify(TEMP/'geometry')
