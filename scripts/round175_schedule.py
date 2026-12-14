"""Replay interval decisions, binding them to the measured calls and explicit covers."""
import argparse
import csv
from collections import Counter,defaultdict
from functools import cmp_to_key
import math
from pathlib import Path

from round174_read import EPS,read,lines,csv_rows,sha,schedulable,global_floor,regional_support,table,save
from round175_plan import OUT,ROOT
from round175_freeze import RAW
from round175_component import compare_pair,cost,prefix
from round175_lp_read import lp_model,verify_primal


def tie(lhs,rhs):
    for k in ('width','lo','hi'):
        a,b=(q[k] if k!='width' else q['lo']-q['hi'] for q in (lhs,rhs))
        if abs(a-b)>1e-12:
            return -1 if a<b else 1
    return (lhs['id']>rhs['id'])-(lhs['id']<rhs['id'])


def replay(a,events,gmax):
    """Follow the ordinary scheduler separately from D's DFS stack."""
    calls=a['calls']
    arm=a['row']['arm']
    selections=[]
    policy=[]
    partition=[]
    terminals=set()
    frozen=False
    order=[]
    cursor=0
    history=defaultdict(list)
    nxt={c['call']:t for c,t in zip((q for q in calls if q['kind']=='target'),a['native_targets'],strict=True)
         if t['target_kind']=='next_leaf'}
    seen_lp={}
    decisions={t['process_s']:t for t in a['decisions'] if t['event']=='frontier'}
    prev_live=None
    pending=None
    for idx,e in enumerate(events):
        kind=e['event']
        if kind=='return':
            if e['call'] in nxt:
                c=calls[e['call']-1]
                n=nxt[e['call']]
                if n['status']=='target_reached_requeue':
                    assert c['termination_requested'] and c['target_seen']
                    assert c['qualified_return'] is not None and c['qualified_return']+EPS>=c['target']
                    history[e['leaf']].append((c['target'],c['qualified_return']-c['selected_b']))
                continue
            if calls[e['call']-1]['kind']=='LP':
                c=calls[e['call']-1]
                key=(c['leaf'],c['epoch'])
                assert key not in seen_lp,('repeated paid trial',key)
                seen_lp[key]=c
            continue
        if kind.startswith('partition_'):
            assert arm=='D' and not frozen
            active={x['id'] for x in e['leaves'] if schedulable(x)}
            floor=global_floor(e['leaves'],e['U'],gmax)
            for leaf in e['leaves']:
                claims=[(c['lo'],c['hi'],c['supported_regional_floor']) for c in calls
                        if c['qualified_return_s']<=e['process_s'] and c['supported_regional_floor'] is not None]
                assert leaf['b']<=regional_support(leaf['lo'],leaf['hi'],claims)+EPS
            if kind=='partition_frozen':
                assert active<=terminals
                frozen=True
            if kind=='partition_incomplete':
                assert a['row']['state']=='OPEN'
            partition.append(dict(e,qualified_L=floor,active=sorted(active),terminal_ids=sorted(terminals)))
            continue
        if kind in ('primal_check','epoch_check'):
            assert arm=='reuse'
            continue
        k=e['leaf']
        hist=history[k]
        building=arm=='D' and not frozen
        if 'building' in e:
            assert bool(e['building'])==building
            assert e['milestones']==len(hist)
            assert e['previous_target']==(hist[-1][0] if hist else None)
            assert e['last_progress']==(hist[-1][1] if hist else 0)
        if kind=='am_retain' and building:
            assert e['registered']
            terminals.add(k)
        if kind=='terminal_in_partition':
            assert building
            terminals.add(k)
        if kind=='request':
            if building:
                assert e['kind']=='LP'
            if frozen and e['kind']=='LP':
                assert k in terminals and e['epoch']>0
            if e['kind']=='target' and '_next_leaf_' in e['log']:
                assert arm not in ('N','root','flat') and not building
                assert e['target']==e['strict_higher'] and e['other_min']+EPS>=e['selected_b']
                if hist:
                    assert arm=='R' and e['target']>hist[-1][0]+EPS and hist[-1][1]>0
                if arm in ('A','D','R'):
                    assert pending==(k,e['target'])
                    pending=None
            continue
        if kind=='competition':
            assert arm in ('N','A','D','R') and not building and idx>0
            prev=events[idx-1]
            assert prev['event']=='frontier' and prev['leaf']==k
            assert e['target']==prev['strict_higher'] and e['successes']==len(hist)
            assert not hist or arm=='R'
            assert prev['other_min']+EPS>=prev['selected_b']
            assert e['epoch']==prev['epoch']==prev['lp_epoch']
            cell=next(t for t in prev['leaves'] if t['id']==k)
            can_probe=(prev['generation']!=prev['retained_generation'] and not frozen and
                prev['depth']<8 and cell['hi']-cell['lo']>.0001+1e-12)
            defer=arm=='A' and can_probe
            allow=(arm!='N' and not defer and
                   (not hist or (hist[-1][1]>0 and e['target']>hist[-1][0]+EPS)))
            assert (bool(e['can_probe']),bool(e['launch']),bool(e['defer']))==(can_probe,allow,defer)
            if allow:
                pending=(k,e['target'])
            policy.append(dict(e,b=cell['b'],after_lp=prev['process_s'],previous_targets=list(hist),
                               next_call=decisions[prev['process_s']]['next_actual_call']))
            continue
        if kind!='select':
            continue
        live=[t for t in e['leaves'] if schedulable(t)]
        if not live:
            assert arm=='root' or e['U']<=EPS
            continue
        assert bool(e['next_used'])==bool(hist)
        weak=min(t['b'] for t in live)
        ties=sorted([t for t in live if t['b']<=weak+EPS],key=cmp_to_key(tie))
        exact=sum(t['b']==weak for t in live)
        near=[t['id'] for t in live if weak+EPS<t['b']<=weak+1e-4]
        ranking=[t['id'] for t in ties]
        ids=tuple(sorted(t['id'] for t in e['leaves']))
        if building:
            dfs=sorted(t['id'] for t in live if t['id'] not in terminals)
            assert k==dfs[0]
        else:
            if ids!=prev_live or ranking!=order or abs(weak-anchor)>EPS:
                order=ranking
                cursor=0
                anchor=weak
            assert k==order[cursor%len(order)], (a['row']['run'],k,order,cursor)
        paid=[]
        for t in ties:
            children=[seen_lp.get((t['id']+'.'+s,e['epoch'])) for s in ('0','1')]
            if all(c and c['supported_regional_floor'] is not None and c['cutoff']==e['U'] for c in children):
                floors=[c['supported_regional_floor'] for c in children]
                paid.append(dict(leaf=t['id'],calls=[c['call'] for c in children],
                                 credit=max(0,min(floors)-t['b']),prunable=sum(b>=e['U']-EPS for b in floors)))
        selections.append(dict(time=e['process_s'],leaf=k,current=e['selected_b'],epoch=e['epoch'],
           phase='construction' if building else 'scheduler',live=len(live),weakest=weak,order=ranking,
           cursor=None if building else cursor%len(order),exact=exact,plateau=len(ties),near=near,
           paid=paid,distinct_evidence=len({(q['prunable'],q['credit']) for q in paid})>1,
           depth=e['depth'],lp_cached=e['lp_ready'] and e['lp_epoch']==e['epoch'],
           next_used=e['next_used'],strict_higher=e['strict_higher']))
        if not building:
            cursor+=1
        prev_live=ids
    if arm=='D':
        assert len(partition)==1
        if frozen:
            assert all(c['launch_s']>=partition[0]['process_s'] for c in calls if c['kind']!='LP')
    return selections,policy,partition


def epoch(a,d,events):
    checks=[]
    models=d/'external/models'
    group=[]
    for e in events:
        if e['event']=='primal_check':
            c=a['calls'][e['old_call']-1]
            assert c['kind']=='LP' and c['status']=='OPTIMAL' and c['qualified_return'] is not None
            assert (e['epoch'],e['leaf'])==(c['epoch']+1,c['leaf']) and e['c']<c['cutoff']
            csv_path=models/(c['model_file']+'.r175x.csv')
            new=models/e['new_file']
            assert sha(csv_path)==e['point_sha'] and sha(new)==e['new_sha']
            x={t['name']:float(t['value']) for t in csv_rows(csv_path)}
            assert all(map(math.isfinite,x.values()))
            old_residual,old_obj=verify_primal(x,lp_model(models/c['model_file']),[])
            m=lp_model(new)
            worst,obj=verify_primal(x,m,[])
            assert abs(old_obj-c['lp_obj'])<EPS
            assert bool(e['ok'])==(worst<=EPS and abs(obj-c['lp_obj'])<=EPS)
            if e['ok']:
                assert len(m['bounds'])==e['columns'] and len(m['rows'])==e['rows']
                assert abs(worst-e['residual'])<=1e-9 and abs(obj-e['objective'])<=1e-9
            checks.append(dict(e,old_lp_residual=old_residual,new_lp_residual=worst,old_objective=old_obj,
                               new_objective=obj,old_model=c['model_sha'],old_cutoff=c['cutoff']))
            group.append(e)
        if e['event']=='epoch_check':
            if e['skip']:
                assert e['trusted'] and len(group)==3 and all(q['ok'] for q in group)
                assert [q['leaf'] for q in group]==[e['leaf']+s for s in ('','.0','.1')]
                assert max(group[0]['objective'],min(group[1]['objective'],group[2]['objective']))+10*EPS<e['b']
                calls=[c for c in a['calls'] if c['launch_s']>e['process_s']]
                assert calls and calls[0]['model_sha']==group[0]['new_sha']
                assert calls[0]['kind']=='terminal' and not calls[0]['reused_model']
                assert calls[0]['selected_b']==e['b']
            checks.append(e)
            group=[]
    return checks



def trials(a,d):
    rows=csv_rows(d/'external/c6_split_decision_ledger.csv')
    finite={int(e['decision_sequence']):e for e in a['AM_replay']}
    outputs=[]
    paid=set()
    for row in rows:
        k=row['interval_id']
        index=int(row['decision_sequence'])
        cutoff=float(row['verified_incumbent'])
        sides={c['leaf']:c for c in a['calls'] if c['kind']=='LP' and c['cutoff']==cutoff and
               c['selected_b'] is None and c['leaf'] in (k+'.0',k+'.1')}
        left,right=sides[k+'.0'],sides[k+'.1']
        pair=left['call'],right['call']
        assert left['epoch']==right['epoch'] and left['hi']==right['lo']
        assert left['lo']==float(row['gamma_L']) and right['hi']==float(row['gamma_U'])
        assert left['hi']==(left['lo']+right['hi'])*.5
        infeasible=0
        for which,c in zip(('left','right'),(left,right)):
            empty=c['status']=='INFEASIBLE'
            assert c['status']=='OPTIMAL' or empty
            assert int(row[which+'_child_infeasible'])==int(empty)
            if not empty:
                assert float(row[which+'_child_bound'])==c['qualified_return']
            infeasible+=empty
        f=finite.get(index)
        if infeasible:
            assert not f and row['selected_action']=='split'
            decision='logical_split'
        else:
            assert f and f['interval_id']==k
            decision=f['decisions'][1]
            assert row['selected_action']==dict(split='split',retain='native-target',terminal='exact-close')[decision]
        outputs.append(dict(sequence=index,leaf=k,depth=int(row['depth']),epoch=left['epoch'],lo=left['lo'],
            mid=left['hi'],hi=right['hi'],b=float(row['parent_bound']),c=cutoff,left=left['qualified_return'],
            right=right['qualified_return'],empty=infeasible,left_call=pair[0],right_call=pair[1],
            cached=pair in paid,left_s=left['sec'],right_s=right['sec'],left_Work=left['Work'],right_Work=right['Work'],
            extra_LP_s=0 if pair in paid else left['sec']+right['sec'],first_available_s=max(
            left['qualified_return_s'],right['qualified_return_s']),decision=decision,
            registered=decision=='retain' and any(q['registered'] and q['left']['call']==pair[0] for q in a['retains']),
            score=float(f['S_AM']) if f else None,tolerance=float(f['score_tolerance']) if f else None,
            margin=f['margin'] if f else None,actions=f['decisions'] if f else None,changes=f['can_change'] if f else None))
        paid.add(pair)
    return outputs


def root_check(a,d,gmax):
    arm=a['row']['arm']
    root=a['calls'][0]
    assert root['kind']=='LP' and root['lo']==0 and root['leaf']=='L0'
    assert root['hi']==min(gmax,root['cutoff']) and abs(root['cutoff']-a['H']['F'])<=EPS
    assert not root['start_submitted']
    path=d/'external/native_logs'/(root['log']+'.round128.pre_lp.values.csv')
    assert path.exists()==(arm=='root')
    q=dict(H_trace=a['H']['trace_sha'],H_fleet=a['H']['fleet'],H_G=a['H']['G'],H_F=a['H']['F'],
           lo=root['lo'],hi=root['hi'],cutoff=root['cutoff'],root_sha=root['model_sha'],shape=root['model_shape'],
           lp_fp=root['native_fingerprints'],root_LP=root['qualified_return'],root_sec=root['sec'],
           root_LP_Work=root['Work'],precheck_s=root['start_s'],LP_validation_only=path.exists())
    if arm in ('flat','root'):
        lp,mip=a['calls']
        assert mip['kind']=='terminal' and mip['model_sha']==lp['model_sha'] and mip['leaf']=='L0'
        assert mip['settings']==lp['settings'] and mip['start_submitted'] and mip['start_readback']
        assert mip['Start']['submitted'] and mip['Start']['max_residual']<=EPS
        assert not (a['native_targets'] or a['accepted_splits'] or a['retains'])
        q.update(MIP_fp=mip['native_fingerprints'],MIP_start=mip['Start']['vector'],
                 MIP_start_objective=mip['start_obj'],accepted=mip['start_accepted'])
        if path.exists():
            vals=csv_rows(path)
            sub=csv_rows(path.parent/(mip['log']+'.round68.start.values.csv'))
            assert len(vals)==len(sub)==lp['model']['columns']
            assert all((x['variable'],x['type'],float(x['mapped_value']))==
                       (y['variable'],y['type'],float(y['value'])) for x,y in zip(vals,sub))
            q.update(precheck_sha=sha(path),same_checked_start=True)
    return q


def timeline(a):
    calls=a['calls']
    mips=[c for c in calls if c['kind']!='LP']
    phases=[]
    marks={t['launch']['call']:t for t in a['markers']}
    sources={q['call']:t for q,t in zip((c for c in calls if c['kind']=='target'),a['native_targets'],strict=True)}
    last_leaf=None
    visits=Counter()
    for q in mips:
        k=q['leaf']
        active=q['call']
        earlier=visits[k]
        visits[k]+=1
        after=next((c for c in calls if c['call']>active),None)
        nxt=next((c for c in mips if c['call']>active),None)
        wt=[w for w in a['witnesses'] if w['call']==active and w['improving']]
        cross=marks[active]['cross'] if active in marks else None
        native=sources.get(active,{})
        phases.append(dict(leaf=k,epoch=q['epoch'],call=active,kind=native.get('target_kind','terminal'),
            dispatch=q['launch_s'],optimize=q['optimize_s'],qualified=q['qualified_return_s'],status=q['status'],
            switch=last_leaf is not None and last_leaf!=k,returning=bool(earlier and last_leaf!=k),
            previous_visits=earlier,work=q['Work'],nodes=q['nodes'],sec=q['sec'],b=q['selected_b'],
            competing=q['other_min'],strict_higher=q['strict_higher'],global_before=q['complete_L'],target=q['target'],
            target_status=native.get('status'),success=native.get('status')=='target_reached_requeue',
            callback=cross,termination_requested=q['termination_requested'],return_L=q['supported_regional_floor'],
            return_U=q['verified_return_U'],c=q['cutoff'],U_steps=[(w['t'],w['F']) for w in wt],
            new_U=bool(wt),post_cutoff=after['cutoff'] if after else None,
            next_actual=after['call'] if after else None,next_mip=nxt['call'] if nxt else None,
            next_mip_leaf=nxt['leaf'] if nxt else None,
            later_probes=sum(t['kind']=='LP' and t['selected_b'] is None and
                (not nxt or t['call']<nxt['call']) and t['call']>active for t in calls)))
        last_leaf=k
    work=sum(c['Work'] for c in mips)
    allocation=[]
    for k in sorted({c['leaf'] for c in calls}):
        local=[c for c in calls if c['leaf']==k]
        mip=[c for c in local if c['kind']!='LP']
        paid=sum(c['Work'] for c in mip)
        allocation.append(dict(leaf=k,calls=[c['call'] for c in local],mip_calls=[c['call'] for c in mip],
           mips=len(mip),mip_s=sum(c['sec'] for c in mip),mip_Work=paid,mip_share=paid/work if work else None,
           total_Work=sum(c['Work'] for c in local),total_share=sum(c['Work'] for c in local)/a['row']['Work']
                if a['row']['Work'] else None))
    return phases,allocation


def inspect(a,d,role):
    gmax=(role['V']-1)/role['V']
    events=lines(d/'external/round174_events.jsonl')
    sel,policy,part=replay(a,events,gmax)
    checks=epoch(a,d,events)
    pairs=trials(a,d)
    root=root_check(a,d,gmax)
    phases,allocation=timeline(a)
    row=a['row']
    dispatch=[q for q in sel if q['phase']=='scheduler']
    last=max((w for w in a['witnesses'] if w['improving']),key=lambda w:w['t'])
    known=max([0.]+[c['complete_L'] for c in a['calls'] if c['launch_s']<=last['t']]+[
        q['complete_L'] for q in a['decisions'] if q['process_s']<=last['t']])
    improvements=[w for w in a['witnesses'] if w['call'] and w['improving']]
    switch=next((q for q in phases if q['switch']),None)
    pre=part[0] if part else None
    paid=cost(a)
    trials_paid=[c for c in a['calls'] if c['kind']=='LP' and c['selected_b'] is None]
    paid.update(phase_end=pre['event'] if pre else None,partition_s=pre['process_s'] if pre else None,
        dispatches=len(dispatch),exact_ties=sum(q['exact']>1 for q in dispatch),
        plateau_ties=sum(q['plateau']>1 for q in dispatch),near_ties=sum(bool(q['near']) for q in dispatch),
        distinct_paid=sum(q['distinct_evidence'] for q in dispatch),depth_stop=sum(q['depth']>=8 for q in sel),
        width_stop=sum(1 for q in a['decisions'] if q['event']=='select'
            and any(t['id']==q['leaf'] and t['hi']-t['lo']<=.0001+1e-12 for t in q['leaves'])),
        trial_LP_s=sum(c['sec'] for c in trials_paid),trial_LP=len(trials_paid),
        logical=sum(q['decision']=='logical_split' for q in pairs),finite_split=sum(q['decision']=='split' for q in pairs),
        no_gain=sum(q['decision']=='terminal' for q in pairs),AM_flips=sum(bool(q['changes']) for q in pairs),
        next_success=sum(q['kind']=='next_leaf' and q['success'] for q in phases),
        repeated_next=sum(q['kind']=='next_leaf' and q['previous_visits']>0 for q in phases),
        deferred=sum(q['defer'] for q in policy),multi_credit=sum(q['registered'] and len(q['schedulable'])>1 for q in a['retains']),
        first_MIP_s=phases[0]['dispatch'] if phases else None,
        switches=sum(q['switch'] for q in phases),first_switch_s=switch['dispatch'] if switch else None,
        revisits=sum(q['returning'] for q in phases),mip_leaves=sum(t['mips']>0 for t in allocation),
        max_mip_fraction=max((t['mip_share'] for t in allocation if t['mip_share'] is not None),default=None),
        post_start_improvements=len(improvements),first_new_U_s=improvements[0]['t'] if improvements else None,
        final_U_s=last['t'],final_U_call=last['call'],last_outer_L_snapshot_before_final_U=known,
        remaining_L_difference=row['L']-known,
        tail_wall_s=row['process_s']-last['t'],tail_fraction=(row['process_s']-last['t'])/row['process_s'],
        old_epoch_checks=sum(t['event']=='epoch_check' for t in checks),
        skipped_trios=sum(t.get('skip',0) for t in checks))
    return dict(prices=paid,roots=root,dispatch=sel,competition=policy,partitions=part,epoch_checks=checks,
                trial_pairs=pairs,phases=phases,allocation=allocation)



def integrate(versions,target):
    groups=defaultdict(dict)
    audits=[]
    for version in versions:
        for p in read(OUT/version/'matrix.json')['positions']:
            path=OUT/version/'tables/audits'/(p['run_id']+'.json')
            if not path.exists():
                continue
            a=read(path)
            assert a['row']['run']==p['run_id']
            assert p['arm'] not in groups[p['block']]
            groups[p['block']][p['arm']]=a
            audits.append(a)
    factors=[]
    off=[]
    previous=defaultdict(list)
    for version in ['I','III']:
        for p in read(OUT/version/'matrix.json')['positions']:
            if p['arm'] in ('C','S','B'):
                key=(p['role'],p['seed'],p['cap'],'C' if p['arm']=='S' else p['arm'])
                previous[key].append(OUT/version/'tables/audits'/(p['run_id']+'.json'))
    keys=('H_trace','H_fleet','H_G','H_F','lo','hi','cutoff','root_sha','shape','lp_fp','root_LP')
    for index,group in groups.items():
        for arm,a in group.items():
            z=a['row']
            if arm in ('C','B'):
                for prev in previous[(z['role'],z['seed'],z['cap'],arm)]:
                    b=read(prev)
                    common=prefix(b,a)
                    count=common['common_requests']
                    assert count>=1
                    off.append(dict(ref=b['row']['run'],run=z['run'],**common,
                        same_root=a['calls'][0]['model_sha']==b['calls'][0]['model_sha'],
                        native_prefix_fp_equal=all(c['native_fingerprints']==t['native_fingerprints']
                        for c,t in zip(a['calls'][:count],b['calls'][:count]))))
            if arm=='B':
                continue
            refs=['B'] if arm in ('C','reuse') else ['C','root'] if arm=='flat' else ['C']
            for ref in refs:
                if ref not in group:
                    assert arm=='C' and index<=11
                    continue
                b=group[ref]
                assert all(a['schedule']['roots'][k]==b['schedule']['roots'][k] for k in keys)
                assert b['calls'][0]['settings']==a['calls'][0]['settings']
                if ref=='root':
                    assert all(a['schedule']['roots'][k]==b['schedule']['roots'][k]
                        for k in ('MIP_start','MIP_start_objective','MIP_fp'))
                k=compare_pair(b,a)
                k.update(same_root=True,common_root_keys=keys)
                for tag,t in (('ref',b),('candidate',a)):
                    q=t['schedule']['prices']
                    for field in ('logical','finite_split','registered','next_requests','next_success','no_gain',
                         'repeated_next','deferred','first_MIP_s','partition_s','switches','trial_LP','trial_LP_s',
                         'multi_credit','post_start_improvements','first_new_U_s','max_mip_fraction','skipped_trios'):
                        k[tag+'_'+field]=q[field]
                factors.append(k)
    target.mkdir(parents=True,exist_ok=True)
    table(target/'factors.csv',factors)
    table(target/'off_prefix.csv',off)
    for name in ('prices','roots','dispatch','competition','partitions','epoch_checks','trial_pairs','phases','allocation'):
        items=[]
        for a in audits:
            entry=a['schedule'][name]
            for t in entry if isinstance(entry,list) else [entry]:
                items.append(dict({k:a['row'][k] for k in ('run','role','block','arm','seed','cap')},**t))
        table(target/(name+'.csv'),items)
    save(target/'totals.json',dict(versions=versions,runs=len(audits),factors=len(factors),off_prefixes=len(off),
        **{key:sum(a['schedule']['prices'][key] for a in audits) for key in
        ('cap','process_s','LP','MIP','trial_LP','trial_LP_s','logical','finite_split','registered','multi_credit',
         'deferred','next_requests','next_success','repeated_next','switches','revisits','exact_ties','plateau_ties',
         'near_ties','AM_flips','depth_stop','width_stop','skipped_trios')}))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('versions',nargs='+')
    parser.add_argument('--out',type=Path,default=OUT/'IV/combined')
    args=parser.parse_args()
    integrate(args.versions,args.out)
