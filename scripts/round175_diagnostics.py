"""Report same-scope diagnostics. This never optimizes or sets controller evidence."""
import argparse
from collections import Counter,defaultdict
import json
import math
from pathlib import Path

from round175_plan import OUT,read,write
from round175_lp_read import records,table

SINGLE={'G':'G1','Q':'Q1','J':'J2','Jfull':'J2 full'}


def typ(r):
    return ('refresh ' if r['epoch']!='0' else 'initial ')+r['label']


def adjudicate(r,pi,mother):
    """Keep solver values intact and decorate with independent numerical support."""
    out=dict(r,scope=typ(r),primary_category=r['category'])
    if pi:
        for field in ['run','key','status','lower','dual_excess','nominal_duality_gap','supports_material_gain']:
            out['supplement_'+field]=pi.get(field)
    pol=r['policy']
    if r['status']=='3':
        out['category']='infeasible mother' if pol=='C' else 'no H-only repair' if pol=='fixG' else 'empty after cuts'
        return out
    assert r['status']=='2'
    if pol=='fixG' or pol=='C':return out
    b=float(mother['objective'])
    eps=1e-6*max(1,abs(b))
    z=float(r['objective'])
    best=float(r['comparison_upper'] or z)
    out['difference_to_mother_at_best_witness']=best-b
    if pol=='trim':
        out['category']='C.3 same projection'
    elif int(r['added'])==0:
        assert abs(z-b)<1e-9
        out['category']='zero rows'
    elif best<=b+eps:
        out['category']=('cuts point only at scale' if int(r['cut_at_C']) else 'no violation above scale')
    elif z<=b+eps:
        out['category']='no resolved increase'
    elif pi and pi.get('supports_material_gain')=='True':
        out['category']='dual-supported increase'
    elif pol in SINGLE or r['numerical_conflict']=='True':
        out['category']='nominal increase only'
    else:
        out['category']='reproduced increase without supplemental dual'
    return out


def marginal(group):
    for small,big in [('G','GQ'),('G','GJ'),('Q','GQ'),('Q','QJ'),('J','GJ'),('J','QJ'),
                      ('GQ','GQJ'),('GJ','GQJ'),('QJ','GQJ'),('J','Jfull')]:
        x,y=group[small],group[big]
        row={k:x[k] for k in ['role','run','snapshot','scope','epoch','leaf']}
        row.update(ref=small,plus=big,ref_status=x['status'],status=y['status'],added=int(y['added'])-int(x['added']),
            marginal_nnz=int(y['added_nnz'])-int(x['added_nnz']),d_Work=float(y['Work'])-float(x['Work']),
            d_build_s=float(y['build_s'])-float(x['build_s']),d_Runtime=float(y['Runtime'])-float(x['Runtime']))
        if x['status']==y['status']=='2':
            a,b=(float(q['objective']) for q in (x,y))
            ax,bx=(float(q['comparison_upper'] or q['objective']) for q in (x,y))
            noise=(x['numerical_conflict']=='True' or y['numerical_conflict']=='True')
            threshold=1e-6*max(1,abs(a))
            row.update(d_objective=b-a,d_point_upper=bx-ax,conflict=noise,consistent_nominal_increase=(
                not noise and min(b-a,bx-ax)>threshold),dual_supported_marginal=(
                float(y.get('supplement_lower') or '-inf')-ax>threshold and bx-ax>threshold))
        yield row


def census(d,rows):
    summary=[]
    for p,fam in SINGLE.items():
        selection='filtered' if p=='Jfull' else 'timed'
        for label in ['all']+sorted({r['scope'] for r in d}):
            chosen=[r for r in d if r['policy']==p and (label=='all' or r['scope']==label)]
            if not chosen:continue
            stats=[rows[r['role'],r['snapshot'],fam.split()[0]] for r in chosen]
            hits=[r for r in chosen if r['category']=='dual-supported increase']
            cat=Counter(r['category'] for r in chosen)
            metrics=['rows','nnz','violated','norm_violated']
            sums={k:sum(int(r[selection+'_'+k]) for r in stats) for k in metrics}
            assert sums['rows']==sum(int(r['added']) for r in chosen)
            assert sums['violated']==sum(int(r['cut_at_C']) for r in chosen)
            summary.append(dict(policy=p,family=fam,scope=label,solves=len(chosen),**sums,
                nonempty=sum(int(r['added'])>0 for r in chosen),
                raw_hits=sum(int(r['cut_at_C'])>0 for r in chosen),
                normalized_hits=sum(int(r[selection+'_norm_violated'])>0 for r in stats),
                supported_increases=len(hits),distinct_roles=len({r['role'] for r in hits}),
                categories=dict(cat),peak_signed=max((float(r[selection+'_max_signed']) for r in stats
                    if r[selection+'_max_signed']),default=None),
                peak_normalized=max((float(r[selection+'_max_norm']) for r in stats
                    if r[selection+'_max_norm']),default=None),
                sum_Work=sum(float(r['Work']) for r in chosen),sum_Runtime=sum(float(r['Runtime']) for r in chosen),
                sum_generation_s=sum(float(r['generation_s']) for r in chosen),
                sum_build_s=sum(float(r['build_s']) for r in chosen)))
    return summary


def examples(detail,groups):
    selection=[]
    for family in ['G1','Q1','J2']:
        for kind in (['full','sparse'] if family=='J2' else ['full']):
            eligible=[t for t in detail if t['family']==family and t['selection']==kind]
            strong=max(eligible,key=lambda t:float(t['raw']))
            weak=min((r for r in eligible if r['role']!=strong['role']),key=lambda t:abs(float(t['raw'])))
            for tag,point in [('largest raw',strong),('near equality on another configuration',weak)]:
                values=json.loads(point['nonzero_activity'])
                active=defaultdict(list)
                for k,(v,x) in values.items():active[k.split('_')[0]].append(v*x)
                parts={k:math.fsum(terms) for k,terms in active.items()}
                assert abs(math.fsum(parts.values())-float(point['rhs'])-float(point['raw']))<1e-5
                group=groups[point['role'],point['snapshot']]
                answer=group['Jfull' if family=='J2' and kind=='full' else family[0]]
                entry=dict(point,case=tag,parts=parts,category=answer['category'],delta=answer['delta'],
                    repair_status=group['fixG']['status'] if family=='G1' else None)
                selection.append(entry)
    return selection


def derive(folder,extra,target):
    data=records(folder/'diagnostics.csv')
    prices={(t['role'],t['snapshot'],t['policy']):t for t in records(extra/'dual_floors.csv')}
    lookup={(t['role'],t['snapshot']):t for t in data if t['policy']=='C'}
    assert len(lookup)==40
    answer=[]
    groups=defaultdict(dict)
    for r in data:
        k=r['role'],r['snapshot']
        item=adjudicate(r,prices.get((*k,r['policy'])),lookup[k])
        answer.append(item)
        groups[k][r['policy']]=item
    rows=records(folder/'static_rows.csv')
    summary=census(answer,{(r['role'],r['snapshot'],r['family']):r for r in rows})
    pairs=[entry for d in groups.values() if len(d)>1 for entry in marginal(d)]
    target.mkdir(exist_ok=True,parents=True)
    table(target/'lp_diagnostics.csv',answer)
    table(target/'lp_census.csv',summary)
    table(target/'lp_margins.csv',pairs)
    table(target/'lp_examples.csv',examples(records(folder/'examples.csv'),groups))
    for r in summary:
        if r['scope']=='all':print(r)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--folder',type=Path,default=OUT/'II/tables')
    parser.add_argument('--extra',type=Path,default=OUT/'IIdual')
    parser.add_argument('--target',type=Path,default=OUT)
    a=parser.parse_args()
    derive(a.folder,a.extra,a.target)
