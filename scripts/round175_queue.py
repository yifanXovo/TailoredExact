"""Freeze the evidence-gated balance of IV using only the two original B screens."""
from round175_plan import OUT,read,write,sha,utc


def expose(a):
    decisions=a['decisions']
    active=[d for d in decisions if d['event'] in ('select','frontier','am_retain')]
    multiple=any(len(d['eligible_ids'])>1 for d in active)
    opportunity=any(d['eligible_next'] is not None for d in active if d['event']=='frontier')
    requeue=any(d['requeue'] for d in active if d['event']=='frontier')
    repeat=any(d['event']=='frontier' and d['next_used'] and not d['requeue'] and
               d['strict_higher'] is not None for d in active)
    return dict(multiple=multiple,strict=opportunity,requeue=requeue,repeat=repeat,
                actionable=multiple or opportunity or requeue)


def allocate(cases):
    blocks=[]
    offers=[]
    for arm,key in [('C','actionable'),('A','strict'),('N','strict'),('D','multiple'),('R','repeat')]:
        for i in sorted(cases):
            ev=cases[i]
            if not ev[key]:
                continue
            taken=sum(t['accepted'] for t in offers)<7
            offers.append(dict(arm=arm,block=i,rule=key,accepted=taken))
    for i in sorted(cases):
        subset={t['arm'] for t in offers if t['accepted'] and t['block']==i}
        if not subset:
            continue
        rotation=['C','A','N','D','R'] if i==12 else ['N','D','R','C','A']
        assert 'C' in subset
        blocks.append(dict(block=i,role=cases[i]['role'],seed=0,cap=600,
            order=[arm for arm in rotation if arm in subset],expected='exposed live competition or requeue on current B'))
    if sum(t['accepted'] for t in offers)<=3:
        blocks.append(dict(block=15,role='R171-C50-S-R',seed=0,cap=1200,order=['reuse','B'],
            expected='second independently identified change of cutoff, predeclared reverse order of XC'))
    seconds=sum(q['cap']*len(q['order']) for q in blocks)
    assert 0<seconds<=4200
    return dict(offers=offers,blocks=blocks,nominal=seconds,expires=4200-seconds)


def freeze():
    folder=OUT/'IVscreen'
    before=read(folder/'matrix.json')
    cases={}
    assert len(before['positions'])==2
    for p in before['positions']:
        path=folder/'tables/audits'/(p['run_id']+'.json')
        a=read(path)
        assert p['arm']=='B' and a['row']['performance_eligible'] and p['block'] in (12,13)
        cases[p['block']]=dict(run=p['run_id'],role=p['role'],sha=sha(path),**expose(a))
    plan=allocate(cases)
    assert not (folder/'queue.json').exists()
    out=OUT/'IVfollow'
    out.mkdir(parents=True,exist_ok=False)
    write(folder/'queue.json',dict(utc=utc(),cases=cases,**plan))
    write(out/'blocks.json',plan['blocks'])
    historical=read(folder/'extra_inputs.json')
    roles={q['role']:historical[q['role']] for q in plan['blocks'] if q['role'] in historical}
    if roles:
        write(out/'extra_inputs.json',roles)
    (out/'protocol.md').write_text("""# Predeclared IV balance

Use the exact [queue result](../IVscreen/queue.json), [interval protocol](../IV/protocol.md) and [epoch treatment](../IVguard/protocol.md). No screen outside the two archived cases. All arms have the common release IV, isolated starts, original static rows and qualification gates. For a historical block use its prior B as reference for C, then C for each changed schedule. For a second epoch block compare the guard only with its matched fresh B. Keep the remaining budget unused.
""",encoding='utf8',newline='\n')
    print(plan)


if __name__=='__main__':
    freeze()
