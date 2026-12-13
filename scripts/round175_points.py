"""Inspect real LP supports at both sides of each cut, including nonvacuous J2 activity."""
from collections import defaultdict
from pathlib import Path
import argparse
import math
import time

from round107_reader import instance
from round175_geometry import independent,support,excess
from round175_lp_read import records,point
from round175_plan import ROOT,OUT,read,write
from round175_freeze import RAW


def describe(arm,key,t,rhs,x,role,data,y):
    n=role['V']
    b,D,Q,xy=(data[k] for k in ('b','D','Q','xy'))
    def states(i):
        return {v:x[f'state_{i}_{v}'] for v in y[i] if abs(x[f'state_{i}_{v}'])>1e-10}
    def supply(k,j,threshold):
        return {f'p_{k}_{i}' for i in range(1,n+1) if i!=j and Q[k]>=threshold and min(y[i])<b[i]
                and math.fsum((math.dist(xy[0],xy[i]),math.dist(xy[i],xy[j]),math.dist(xy[j],xy[0])))/1.5+
                threshold*(role['pickup_seconds']+role['drop_seconds'])<=role['T_seconds']+1.01e-7}
    def readback(columns):
        positive={k:x[k] for k in sorted(columns) if abs(x[k])>1e-10}
        return dict(count=len(columns),total=math.fsum(x[k] for k in columns),positive=positive)
    if arm=='G1':
        i,=key
        supply0=sum(b[1:])
        expected=math.fsum(float(v)*mass for v,mass in states(i).items())
        ratio=x[f'r_{i}']
        state_hinge=math.fsum(v*x[k] for k,v in t.items() if k.startswith('state_'))
        return dict(B=supply0,D_total=sum(D[1:]),D_i=D[i],states=states(i),expected=expected,r_i=ratio,
            ratio_breakpoint=supply0/sum(D[1:]),expected_hinge=state_hinge,hinge_at_mean=abs(sum(D[1:])*ratio-supply0),
            aggregate_return=supply0-math.fsum(x[f'Y_{j}'] for j in range(1,n+1)),
            incident=math.fsum(-v*x[k] for k,v in t.items() if k.startswith('h_')),
            absolute_lower=math.fsum(D[j]*abs(ratio-x[f'r_{j}']) for j in range(1,n+1) if i!=j))
    if arm=='Q1':
        i,q=key
        base=set().union(*(supply(k,i,1) for k in range(len(Q))))
        kept=set().union(*(supply(k,i,q) for k in range(len(Q))))
        assert kept<base and kept=={k for k in t if k.startswith('p_')}
        return dict(b=b[i],states=states(i),target=D[i],threshold=q,
            delivered_tail=math.fsum((v-b[i])*prob for v,prob in states(i).items() if v>=b[i]+q),
            total_delivery=math.fsum(x[f'd_{k}_{i}'] for k in range(len(Q))),
            q1=readback(base),still_eligible=readback(kept),eliminated=readback(base-kept))
    k,i,j=key
    left,right=supply(k,i,1),supply(k,j,1)
    assert left|right=={s for s in t if s.startswith('p_')}
    return dict(vehicle=k,deliveries=[x[f'd_{k}_{i}'],x[f'd_{k}_{j}']],
        eligible_left=readback(left),eligible_right=readback(right),shared=readback(left&right),
        union=readback(left|right),outside=readback({f'p_{k}_{v}' for v in range(1,n+1) if min(y[v])<b[v]}-(left|right)))


def audit(raw,target):
    start=time.perf_counter()
    roles=read(OUT/'physical.json')['inputs']
    summaries=[]
    for job in read(OUT/'II/matrix.json')['positions']:
        name=job['role']
        role=roles[name]
        data=instance(ROOT,role)
        d=raw/'II'/job['run_id']
        for q in records(d/'queries.csv'):
            if q['policy']!='C' or q['recheck']!='0' or q['status']!='2':continue
            x=point(d,q)
            y=support(d/(q['key']+'.lp'),role['V'])
            rows,_=independent(role,y)
            buckets=defaultdict(list)
            for arm,key,t,c,why in rows:
                if why not in ('keep','rank'):continue
                a,b=excess(t,c,x)
                # Do not let a row of all zeros stand for all unviolated pairs.
                if arm=='J2':
                    k,i,j=key
                    positive=[x[f'd_{k}_{v}']>1e-7 for v in (i,j)]
                    kind='two deliveries' if all(positive) else 'one delivery' if any(positive) else 'zero deliveries'
                elif arm=='Q1':
                    kind='positive tail' if any(k.startswith('state_') and x[k]>1e-7 for k in t) else 'zero tail'
                else:kind='all'
                buckets[arm,kind,'selected' if why=='keep' else 'outside sparse'].append((a,b,key,t,c))
            for (arm,kind,method),items in buckets.items():
                for criterion,op in [('largest raw',lambda r:r[0]),('largest normalized',lambda r:r[1]),
                                     ('closest to equality',lambda r:-abs(r[0]))]:
                    a,b,key,t,c=max(items,key=op)
                    summaries.append(dict(role=name,snapshot=q['snapshot'],model_sha=q['model_sha'],vector_sha=q['vector_sha'],
                        family=arm,kind=kind,selection=method,subset_size=len(items),criterion=criterion,
                        raw=a,normalized=b,indices=key,detail=describe(arm,key,t,c,x,role,data,y)))
        print(name,len(summaries),flush=True)
    write(target,dict(records=summaries,elapsed_s=time.perf_counter()-start))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--raw',type=Path,default=RAW)
    p.add_argument('--target',type=Path,default=OUT/'II/point_details.json')
    args=p.parse_args()
    audit(args.raw,args.target)
