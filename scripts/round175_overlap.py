"""Source-row overlaps only. No solver outcome or vector enters the V identity check."""
from collections import defaultdict
import hashlib
import json
import re
from round175_master import blob
from round175_plan import OUT,ROOT,BASE,read,write,sha
from round174_read import table


def metadata(path,role):
    x=json.loads(blob(path))
    if 'roles' in x:
        return next(p for p in x['roles'] if p['id']==role)
    if 'inputs' in x:
        return x['inputs'][role]
    return next(p['launch']['panel'] for p in x['groups'] if p['launch']['id']==role)


def main():
    panel=read(OUT/'physical.json')
    roles=panel['inputs']
    before=read(OUT/'benchmark_baseline.json')
    old=before['records']
    used=list(dict.fromkeys(q['role'] for stage in ('I','III','IV') for q in panel['stages'][stage]))
    validation=panel['stages']['V']
    entries=[(n,metadata(p['manifest'],n),None) for n,p in roles.items()]
    entries.extend((t['role'],metadata(t['metadata'],t['role']),t['line']) for t in old)
    aliases={p['input_sha256']:p['selection_path'] for _,p,_ in entries if p.get('selection_path')}
    sources={}
    def stations(p):
        if p['input_path'].startswith('reference/hard_stress/'):
            return None
        path=p.get('selection_path') or aliases.get(p['input_sha256'])
        if not path:
            assert p['input_path'].startswith('reference/round122_paper_benchmark/')
            path=p['input_path'][:-4]+'_selection.json'
        b=blob(path)
        x=json.loads(b)
        source=re.search(r'source_sha256=([0-9a-f]{64})',x['dataset_family'])[1]
        if p.get('source_identity_SHA'):
            assert source==p['source_identity_SHA']
        ix=x['selected_source_station_row_indices']
        assert x['V']==len(ix)==len(set(ix))==p['V'] and x['selection_order_is_local_station_order']
        sources[path]=dict(sha256=hashlib.sha256(b).hexdigest(),bytes=len(b),source=source,
                           selection=x['selection_id'],stations=ix)
        return path
    identity=[]
    for name,p,line in entries:
        if line is None:
            assert sha(ROOT/roles[name]['input_path'])==p['input_sha256']==roles[name]['input_sha256']
        identity.append(dict(role=name,line=line,sha=p['input_sha256'],path=stations(p)))
    current={q['role']:q for q in identity if not q['line']}
    pairs=[]
    summary=[]
    for case in validation:
        name=case['role']
        primary=roles[name]
        data=current[name]
        target=sources[data['path']]
        universe=set(target['stations'])
        seen=defaultdict(set)
        for q in identity:
            split='prior master' if q['line'] else 'development' if q['role'] in used else 'other protected'
            if split=='other protected' and q['role']==name:
                continue
            prev=sources[q['path']] if q['path'] else None
            related=bool(prev and target['source']==prev['source'])
            ids=sorted(universe.intersection(prev['stations'])) if related else []
            seen[split].update(ids)
            pairs.append(dict(role=name,seed=case['seed'],station_count=len(universe),compared_with=q['role'],
                set=split,old_line=q['line'],same_input=q['sha']==data['sha'],same_source=related,
                shared_count=len(ids),source_rows=ids,reference=q['path']))
        old_key=next(t for t in before['planned'] if t['role']==name and
                     t['seed']==case['seed'] and t['cap']==case['cap'])
        summary.append(dict(role=name,seed=case['seed'],cap=case['cap'],T=primary['T_seconds'],
            lambda_decimal17=primary['lambda_decimal17'],Q=primary['Q_vector'],input_sha256=data['sha'],
            selection=data['path'],pool=target['source'],V=len(universe),
            exact_bytes_in_development=any(current[n]['sha']==data['sha'] for n in used),
            development_shared=len(seen['development']),older_master_shared=len(seen['prior master']),
            other_protected_shared=len(seen['other protected']),prior_identical_inputs=old_key['bytes_seen'],
            prior_same_key=old_key['matched']))
    assert [t['exact_bytes_in_development'] for t in summary]==[False]*4+[True]*3
    dest=OUT/'V'
    dest.mkdir(exist_ok=True)
    write(dest/'source_rows.json',dict(base=BASE,inputs=identity,selections=sources,
        rule='Equal SHA of original station source and row index, excluding depot. The two synthetic B screens have no such source. No performance fields used.'))
    table(dest/'station_pairs.csv',pairs)
    table(dest/'identity.csv',summary)
    print('selections',len(sources),'bytes',sum(t['bytes'] for t in sources.values()))
    for q in summary:
        print(q['role'],q['development_shared'],q['older_master_shared'],q['other_protected_shared'])


if __name__=='__main__':
    main()
