"""Join locked decisions, disclosure clocks and aliases. Read-only with respect to the core."""
import argparse
from collections import defaultdict
from pathlib import Path

from round174_read import table
from round175_index import records
from round175_plan import OUT,read,sha


def gather(v):
    f=OUT/v
    rows=defaultdict(dict)
    for p in read(f/'matrix.json')['positions']:
        rows[p['block']][p['arm']]=read(f/'tables/audits'/(p['run_id']+'.json'))
    return rows


def times(a):
    arm=a['row']['arm']
    e,=a['retains']
    calls=[c for c in a['calls'] if c['process_s']>=e['process_s']]
    m,m2=calls[0],calls[-1]
    assert m['kind'] in ('target','terminal') and m2['kind'] in ('target','terminal')
    p=dict(pair_s=max(a['calls'][e[k]['call']-1]['qualified_return_s'] for k in ('left','right')),
        retain_s=e['process_s'],floor=e['full_cover_L'],registered=e['registered'],leaf=e['leaf'],
        active=e['schedulable'],competitor=e['other_min'],strict=e['strict_higher'],eligible=e['eligible_next'],
        next=m['kind'],request_s=m['process_s'],epoch=m['epoch'],c=m['cutoff'],model=m['model_sha'],
        start=(m['Start'] or {}).get('vector'),nodes=m['nodes'],work=m['Work'],return_s=m['qualified_return_s'],
        supported=m['supported_regional_floor'],verified_U=m['verified_return_U'],
        improving_witness_times=[q['t'] for q in a['witnesses'] if q['improving'] and q['call']==m['call']],
        improving_U=[q['F'] for q in a['witnesses'] if q['improving'] and q['call']==m['call']])
    if arm in ('B','E'):
        s,=a['stop_restart']
        x=s['marker']
        p.update(crossing_s=x['process_s'],marker_bound=x['qualified_bound'],marker_U=x['physical_U'],
             marker_nodes=x['nodes'],marker_Work=x['Work'],termination=x['termination_requested'],
             reentry_s=s['reentry_to_request_s'],reused_model=s['next_reused_native_model'])
        assert p['termination']==int(arm=='B')
    if arm=='B':
        post=calls[1:]
        first=post[0]
        selected=next(q for q in a['decisions'] if q['event']=='select' and q['process_s']>=p['return_s'])
        assert first['epoch']==selected['epoch']==m2['epoch']
        assert first['cutoff']==selected['cutoff']==m2['cutoff']
        p.update(next_selected_s=selected['process_s'],next_c=selected['cutoff'],changed=first['epoch']!=p['epoch'],
            next_epoch=first['epoch'],next_request=first['kind'],next_request_s=first['process_s'],
            next_model=first['model_sha'],next_leaf=first['leaf'],refresh_LP=len(post)-1,
            refresh_LP_work=sum(x['Work'] for x in post[:-1]),refresh_LP_s=sum(x['optimize_s'] for x in post[:-1]),
            final_start=(m2['Start'] or {}).get('vector'),final_model=m2['model_sha'],final_request_s=m2['process_s'],
            final_delay_s=m2['process_s']-p['return_s'],final_Work=m2['Work'],final_nodes=m2['nodes'],
            final_return_s=m2['qualified_return_s'],final_supported=m2['supported_regional_floor'])
    return {arm+'_'+k:v for k,v in p.items()}


def join(out):
    assert all(sha(OUT/k)==v for k,v in read(OUT/'core_lock.json')['sha256'].items())
    timelines=[]
    comparisons=[]
    aliases=[]
    for v in ('I','V'):
        data=gather(v)
        pairs=records(OUT/v/'tables/pairs.csv')
        for i,g in data.items():
            rows={k:t['row'] for k,t in g.items()}
            tests={p['comparison']:p for p in pairs if int(p['block'])==i}
            b,s,p=(rows[k] for k in ('B','S','P'))
            common=dict(stage=v,block=i,role=b['role'],seed=b['seed'],cap=b['cap'],B=b['run'],S=s['run'],
                        P=p['run'],E=rows.get('E',{}).get('run'),exposed=bool(b['child_target_requests']))
            t=dict(common,common_calls=tests['S-B']['common_calls'],action=tests['S-B']['divergence'])
            if common['exposed']:
                for k in ('B','S','E'):
                    if k in g:
                        t.update(times(g[k]))
                assert t['B_model']==t['S_model'] and t['B_start']==t['S_start']
                if 'E' in g:
                    assert t['B_model']==t['E_model'] and t['B_start']==t['E_start']
            timelines.append(t)
            cert=b['state']==s['state']=='CERT'
            observed=cert and s['cert_s']>b['cert_s']
            comp=dict(common,B_cert=b['cert_s'],S_cert=s['cert_s'],P_cert=p['cert_s'],
                S_slower_raw=observed if cert else None,
                slower_and_still_beats_P=observed and tests['S-P']['certificate_direction'] in ['gain','added'],
                P_U_better_B_raw=p['U']<b['U'],P_U_better_S_raw=p['U']<s['U'],
                P_U_better_B_scaled=tests['B-P']['U_direction']=='loss',
                P_U_better_S_scaled=tests['S-P']['U_direction']=='loss')
            for label in ('S-B','S-P','B-P'):
                for k in ['state_pair','d_cert_s','certificate_direction','tradeoff','scaled_tradeoff','d_U','d_L','d_abs_gap']:
                    comp[label+'_'+k]=tests[label][k]
            comparisons.append(comp)
            if v=='V':
                for alias,ref in [('B','B'),('P','P'),('C','S'),('S','S')]:
                    self=(ref=='S')
                    a=dict(block=i,role=b['role'],seed=b['seed'],cap=b['cap'],candidate=s['run'],
                        reference=alias,run=rows[ref]['run'],same_invocation=self,
                        lookup='identity' if self else 'V/tables/pairs.csv S-'+ref,
                        independent_F_star_positions=0)
                    for k in ['U','L','signed_gap','abs_gap','rel_gap','cert_s','Work','nodes']:
                        a['d_'+k]=s[k]-rows[ref][k] if s[k] is not None and rows[ref][k] is not None else None
                    aliases.append(a)
    assert len(timelines)==len(comparisons)==25 and len(aliases)==28
    out.mkdir(exist_ok=True,parents=True)
    table(out/'actions.csv',timelines)
    table(out/'relative_to_P.csv',comparisons)
    table(out/'candidate_references.csv',aliases)
    print('Raw slower, still ahead of P',[(r['stage'],r['role'],r['seed']) for r in comparisons if r['slower_and_still_beats_P']])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=OUT/'crosswalk')
    join(parser.parse_args().out)
