"""Independent finite lift and archive geometry checks. No optimizer or production input decisions."""
from fractions import Fraction as F
from itertools import combinations, product
import csv
import math
import json
from round175_plan import ROOT, OUT, historical, read, write, sha
from round107_reader import instance


def geometry(name,p,c,alpha=0.):
    assert sha(ROOT/p['input_path'])==p['input_sha256']
    data=instance(ROOT,p)
    n=p['V']
    sites=range(1,n+1)
    b,D,C,w,xy,Q=[data[k] for k in ('b','D','c','w','xy','Q')]
    h=p['pickup_seconds']+p['drop_seconds']
    T=p['T_seconds']
    tau=lambda i,j: math.dist(xy[i],xy[j])/1.5
    lo,hi={},{}
    for i in sites:
        reach=0
        if 2*tau(0,i)<=T+1e-9:
            reach=min(max(Q),math.floor((T-2*tau(0,i))/h+1e-9)) if h else max(Q)
        R=(c-alpha)/p['lambda']/w[i] if w[i]*p['lambda'] else math.inf
        lo[i]=max(0,b[i]-reach,math.ceil(D[i]*(1-R)-1e-9) if w[i] else 0)
        hi[i]=min(C[i],b[i]+reach,math.floor(D[i]*(1+R)+1e-9) if w[i] else C[i])
        assert hi[i]-b[i]<=max(Q)
    sources={i for i in sites if b[i]>lo[i]}
    dest=[i for i in sites if b[i]<hi[i]]
    def eligible(j,q):
        return {i for i in sources if i!=j and tau(0,i)+tau(i,j)+tau(j,0)+h*q<=T+1e-9}
    root={j:eligible(j,1) for j in dest}
    raw=diff=union=shrunk=filtered=actual=0
    for j in dest:
        changed=False
        prev=root[j]
        for q in range(2,hi[j]-b[j]+1):
            raw+=1
            now=eligible(j,q)
            assert now<=prev
            changed|=now!=prev
            diff+=now!=prev
            union+=now!=prev or q-1 in Q
            actual+={(k,i) for k,Qk in enumerate(Q) if Qk>=q-1 for i in prev}!={(k,i) for k,Qk in enumerate(Q) if Qk>=q for i in now}
            prev=now
        shrunk+=changed
    for a,j in combinations(dest,2):
        if root[a]&root[j] and root[a]|root[j]!=sources:
            filtered+=1
    B=sum(b[1:])
    DS=sum(D[1:])
    return dict(role=name,c=c,counts=[len(dest),shrunk,raw,diff,union,filtered],lower=lo,upper=hi,
        G1_straddles=sum(lo[i]*DS<B*D[i]<hi[i]*DS for i in sites),Q1_column_changes=actual,
        UC_path_12_6=sum(tau(i,j) for i,j in ((0,12),(12,6),(6,0))) if name=='UC-B20-B' else None)


def census():
    hist=list(csv.DictReader((historical(174)/'arms.csv').open()))
    inputs=read(OUT/'physical.json')['inputs']
    rows=[geometry(x['role'],inputs[x['role']],float(x['H_F'])) for x in hist if x['arm']=='B' and x['seed']=='0']
    expected=[[15,10,154,53,53,11],[10,9,48,10,10,35],[50,0,728,0,28,0],[50,32,262,134,134,361],
              [50,6,709,22,45,0],[46,21,130,50,50,915],[50,39,414,199,199,448],[50,0,577,0,0,0]]
    for r,e in zip(rows,expected,strict=True):
        r['expected']=e
        print(r['role'],r['counts'],e,r['Q1_column_changes'])
    totals=list(map(sum,zip(*(r['counts'] for r in rows))))
    return dict(origin='R174 archived H_F, Seed 0, alpha=0. Structural census only.',Optimize=0,rows=rows,
                matched=[r['counts'] for r in rows]==expected,totals=totals)


def routes(stock,cap,loc,Q,T,h):
    # Positive entries denote pickups. No compatibility list is used for route generation.
    def extend(i,mask,load,travel,picked,path):
        if travel+abs(loc[i])+picked*h>T:
            return
        yield (mask,load,travel+abs(loc[i])+picked*h,path)
        for j in range(1,len(stock)):
            if mask>>j&1:
                continue
            for amount in range(-min(load,cap[j]-stock[j]),min(stock[j],Q-load)+1):
                if amount:
                    yield from extend(j,mask|1<<j,load+amount,travel+abs(loc[i]-loc[j]),
                                      picked+max(0,amount),path+[(j,amount)])
    yield from extend(0,0,0,0,0,[])


def finite():
    stocks=([0,2,1,0,1],[0,0,1,0,1])
    target=[0,1,2,2,1]
    cap=[0,3,3,3,3]
    sites=range(1,len(target))
    loc=[0,-1,2,1,-2]
    Q=[1,2]
    vehicles=range(2)
    DS=sum(target)
    stats=dict(fleets=0,nonzero_return=0,alternating=0,multiple_sources=0,unvisited=0,at_T=0,at_Q=0,
               positive_G=0,zero_stock=0,pickups_above_Q=0,empty_supply=0,h_zero=0,hole=0)
    rows=dict(G1=0,Q1=0,J2=0)
    scenarios=[(stocks[0],T,h) for T,h in [(4,0),(6,2),(8,2),(12,2),(14,2),(20,2)]]+[(stocks[1],14,2)]
    for stock,T,h in scenarios:
        B=sum(stock)
        fleets=[list(routes(stock,cap,loc,q,T,h)) for q in Q]
        def compatible(i,j,q):
            return i!=j and abs(loc[i])+abs(loc[i]-loc[j])+abs(loc[j])+h*q<=T
        for f in product(*fleets):
            if f[0][0]&f[1][0]:
                continue
            stats['fleets']+=1
            stats['h_zero']+=not h
            p,d={},{}
            y=stock.copy()
            for k,(mask,load,t,path) in enumerate(f):
                for j in sites:
                    p[k,j]=d[k,j]=0
                before=[]
                current=0
                for j,v in path:
                    current+=v
                    assert 0<=current<=Q[k]
                    stats['at_Q']+=current==Q[k]
                    p[k,j]=max(0,v); d[k,j]=max(0,-v)
                    if v<0 and len(before)>1 and max(before)<-v:
                        stats['multiple_sources']+=1
                    if v>0:
                        before.append(v)
                    y[j]-=v
                stats['alternating']+=any(x[1]>0>z[1] and w[1]>0 for x,z,w in zip(path,path[1:],path[2:]))
                stats['pickups_above_Q']+=sum(before)>Q[k]
                stats['at_T']+=t==T
            R=sum(t[1] for t in f)
            assert R==B-sum(y)==sum(p.values())-sum(d.values())
            stats['nonzero_return']+=R>0
            stats['unvisited']+=(f[0][0]|f[1][0]).bit_count()<len(stock)-1
            stats['zero_stock']+=sum(y)==0
            r={i:F(y[i],target[i]) for i in sites}
            H={(i,j):abs(r[i]-r[j]) for i,j in combinations(sites,2)}
            S=sum(r.values())
            G=sum(H.values())/(len(sites)*S) if S else F(0)
            stats['positive_G']+=G>0
            # Closed positive-lower cells, shared divider and a tighter inclusive cutoff.
            objective=G+F(3,20)*sum(abs(x-1) for x in r.values())
            for alpha,beta,c in [(F(0),G,objective+1),(G,F(3,4),objective)]:
                assert alpha<=G<=beta and G<=objective<=c
                assert len(sites)*alpha*S<=sum(H.values())<=len(sites)*beta*S
                assert all((len(sites)-1)*v<=len(sites)*beta*S for v in H.values())
            domains={i:sorted({0,y[i],cap[i]}) for i in sites}
            stats['hole']+=any(len(D)<cap[i]+1 for i,D in domains.items())
            for j in sites:
                lhs=R+sum(target[i]*H[min(i,j),max(i,j)] for i in sites if i!=j)
                assert lhs*target[j]>=abs(DS*y[j]-B*target[j])
                rows['G1']+=1
                for q in range(1,max(Q)+1):
                    lhs=sum(z-stock[j] for z in domains[j] if z==y[j] and z>=stock[j]+q)
                    rhs=sum(p[k,i] for (k,i) in p if Q[k]>=q and compatible(i,j,q))
                    assert lhs<=rhs
                    rows['Q1']+=1
                    stats['empty_supply']+=not any(compatible(i,j,q) and stock[i] for i in sites)
            for k in vehicles:
                for a,b in combinations(sites,2):
                    assert d[k,a]+d[k,b]<=sum(p[k,i] for i in sites if compatible(i,a,1) or compatible(i,b,1))
                    rows['J2']+=1
    assert all(v>0 for v in stats.values())
    # Identical marginals can have zero distance. Demand overlap double-counts one source.
    masses={5:F(1,2),15:F(1,2)}
    assert sum(y*w for y,w in masses.items())==10
    required=sum(w*abs(2*y-20) for y,w in masses.items())/10
    assert required==1
    elig=[{0},{0}]
    available=[1,1]
    demand=[1,1]
    assert all(t<=sum(available[i] for i in l) for t,l in zip(demand,elig))
    assert sum(demand)<=sum(available)
    shortfall=sum(demand)-sum(available[i] for i in set.union(*elig))
    assert shortfall==1
    return dict(Optimize=0,statistics=stats,checked=rows,scenarios=scenarios,capacity=cap,target=target,Q=Q,loc=loc,
                cases='Integer line metric. Every distinct feasible vehicle order and operation per scenario, including idle.',
                hand_checks=dict(identical_distributions_G1_H_min=float(required),J2_joint_shortfall=shortfall))


if __name__=='__main__':
    geometry_check=census()
    assert geometry_check['matched']
    write(OUT/'historical_census.json',geometry_check)
    tests=finite()
    print(geometry_check['totals'],tests['statistics'])
    write(OUT/'finite_lifts.json',tests)
