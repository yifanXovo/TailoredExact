"""Read-only post-credit analysis for the fixed VI protocol. No optimizer imports."""
import argparse
from pathlib import Path

from round174_read import table
from round175_index import records
from round175_plan import OUT,read,sha


def equal(x,y):
    assert abs(x-y)<1e-10,(x,y)


def staircase(a):
    # The time of disclosure is the qualified return, never the crossing.
    e,=a['retains']
    t=e['process_s']
    tail=[q for q in a['calls'] if q['process_s']>=t]
    assert tail and e['schedulable']==[e['leaf']]
    ready=max(a['calls'][e[s]['call']-1]['qualified_return_s'] for s in ['left','right'])
    assert ready<=t and e['left']['valid'] and e['right']['valid']
    events=[(t,e['full_cover_L'])]
    for i,q in enumerate(tail):
        # The full-floor readback for the next request includes any intervening refresh.
        equal(events[-1][1],q['complete_L'])
        if i+1<len(tail):
            h=tail[i+1]['complete_L']
            if q['kind']=='target':
                equal(h,max(events[-1][1],q['supported_regional_floor']))
            else:
                assert q['kind']=='LP'
                equal(h,events[-1][1])
            events.append((q['qualified_return_s'],h))
    until=tail[-1]['qualified_return_s']
    assert all(x<until for x,y in events)
    for q in a['decisions']:
        if t<=q['process_s']<until:
            x=next(val for s,val in reversed(events) if s<=q['process_s'])
            equal(q['complete_L'],x)
    # Intervening cap snapshots must agree with the parallel disclosure clock.
    for q in a['checkpoints']:
        if t<=q['cap_time']<until:
            x=next(val for s,val in reversed(events) if s<=q['cap_time'])
            equal(q['L'],x)
    return e,ready,[(x-t,y) for x,y in events],until-t,tail


def area(events,h):
    total=0
    for i,(t,x) in enumerate(events):
        stop=min(h,events[i+1][0] if i+1<len(events) else h)
        total+=max(0,stop-t)*x
    return total


def paired(v,p,ref,test,cont):
    result={k:p[k] for k in ('stage','block','role','seed','cap','ref','candidate','divergence',
        'state_pair','d_cert_s','d_U','d_L','d_abs_gap','U_direction','L_direction','abs_gap_direction')}
    result.update(exposed=False)
    if not ref['retains'] or not test['retains']:
        result.update(reason='no matched finite credit')
        return result
    a,ra,X,tx,calls=staircase(ref)
    d,rd,Y,ty,more=staircase(test)
    assert not a['registered'] and d['registered'] and p['prefix_equal']=='True'
    for key in ['before','computed_credit','score','U']:
        equal(a[key],d[key])
    for key in ['parent','left','right']:
        assert a[key]['sha']==d[key]['sha']
    assert a['leaf']==d['leaf'] and len(more)==1 and more[0]['kind']=='terminal'
    assert calls[0]['kind']=='target' and calls[-1]['kind']=='terminal'
    assert len(calls)>=2 and len(Y)==1 and calls[0]['leaf']==more[0]['leaf']==a['leaf']
    b,J,U=a['before'],a['computed_credit'],a['U']
    equal(J,min(U,a['left']['raw'],a['right']['raw']))
    equal(b,X[0][1])
    equal(J,Y[0][1])
    assert U>b and J>b and len(X)>=2
    tau,r=X[1]
    end,=ref['stop_restart']
    assert end['marker']['termination_requested'] and calls[0]['status']=='INTERRUPTED'
    equal(tau,end['return_s']-a['process_s'])
    for _,y in X[1:]:
        equal(y,r)
    h=min(tx,ty)
    plus=(J-b)*min(h,tau)
    over=(r-J)*max(0,h-tau)
    A=plus-over
    direct=area(Y,h)-area(X,h)
    equal(A,direct)
    result.update(exposed=True,reason='single eligible piece and unchanged subsequent floors',
        active_leaf=a['leaf'],score=a['score'],pieces=len(a['leaves']),B_pair_ready_s=ra,S_pair_ready_s=rd,
        B_t0_s=a['process_s'],S_t0_s=d['process_s'],B_duration_s=tx,S_duration_s=ty,
        b=b,J=J,U=U,gain=J-b,fraction=(J-b)/(U-b),B_return_r=r,overshoot=r-J,tau_s=tau,
        B_crossing_s=end['marker']['process_s'],B_return_s=end['return_s'],fresh_epoch=not end['same_model_bytes'],
        B_cutoff_after=end['next_U'],B_refresh_LPs=len(calls)-2,h_s=h,
        lead_area=plus,lag_area=over,net_area=A,integrated_direct=direct,mean_difference=A/h,
        normalized_mean=A/(h*(U-b)),break_even_s=(tau*(r-b)/(r-J) if r>J else None))
    if cont:
        c,_,Z,tz,last=staircase(cont)
        equal(c['before'],b)
        equal(c['computed_credit'],J)
        assert len(Z)==len(last)==1 and len(cont['stop_restart'])==1 and cont['stop_restart'][0]['shadow']
        equal(Z[0][1],b)
        assert not cont['stop_restart'][0]['marker']['termination_requested']
        equal(area(Y,min(ty,tz))-area(Z,min(ty,tz)),(J-b)*min(ty,tz))
        result.update(E=cont['row']['run'],E_return_s=last[0]['qualified_return_s'],
            E_shadow_s=cont['stop_restart'][0]['marker']['process_s'],E_b_before_return=b,
            S_E_mean=J-b)
    return result


def analyze(versions,dest):
    assert all(sha(OUT/k)==v for k,v in read(OUT/'core_lock.json')['sha256'].items())
    rows=[]
    for v in versions:
        folder=OUT/v/'tables'
        ps=[p for p in records(folder/'pairs.csv') if p['comparison']=='S-B']
        rs=records(folder/'arms.csv')
        assert len(ps)==sum(r['arm']=='B' for r in rs)==sum(r['arm']=='S' for r in rs)
        def audit(run):
            return read(folder/'audits'/(run+'.json'))
        E={r['block']:audit(r['run']) for r in rs if r['arm']=='E'}
        for p in ps:
            rows.append(paired(v,p,audit(p['ref']),audit(p['candidate']),E.get(p['block'])))
    dest.mkdir(exist_ok=True,parents=True)
    table(dest/'outer_windows.csv',rows)
    for v in versions:
        sample=[r for r in rows if r['stage']==v]
        exp=[r for r in sample if r['exposed']]
        print(v,len(sample),len(exp),sum(r['net_area']<0 for r in exp),
            'crossovers',[round(r['break_even_s'],3) if r['break_even_s'] else None for r in exp])
    return rows


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--versions',nargs='+',default=['I','V','VI'])
    arg.add_argument('--out',type=Path,default=OUT/'VI')
    opt=arg.parse_args()
    analyze(opt.versions,opt.out)
