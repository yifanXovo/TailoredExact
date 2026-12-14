"""Build the cross-stage evidence index without changing a measured table."""
from collections import Counter,defaultdict
from datetime import datetime,timezone
import argparse
import csv
import json
from pathlib import Path

from round175_plan import OUT,ROOT,LIMITS,git,read,sha,write
from round175_freeze import RAW
from round174_read import table

ORDER=['I','II','IIdual','III','IIIx','IV','IVscreen','IVguard','IVfollow','V']


def iso(epoch):
    return datetime.fromtimestamp(epoch,timezone.utc).isoformat()


def records(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def frozen(path):
    h=git('log','-1','--diff-filter=A','--format=%H','--',path.relative_to(ROOT).as_posix()).decode().strip()
    assert len(h)==40 and git('show',h+':'+path.relative_to(ROOT).as_posix())==path.read_bytes()
    return h


def index(versions,dest,raw,with_carriers=True):
    roles=read(OUT/'physical.json')['inputs']
    costs=defaultdict(Counter)
    prev=0
    positions=[]
    arms={}
    pairs=[]
    migration=[]
    points={}
    files=[]
    latest_iv=next((v for v in versions[::-1] if v.startswith('IV')),None)
    for v in versions:
        folder=OUT/v
        book=read(folder/'commitment.json')
        matrix=read(folder/'matrix.json')
        h=frozen(folder/'matrix.json')
        b=read(folder/'build.json')
        assert book['matrix_sha']==sha(folder/'matrix.json')
        phase=book['stage']
        assert matrix['nominal_s']==book['cap_s']==sum(p['cap'] for p in matrix['positions'])
        if 'nominal_before' in book:
            assert book['nominal_before'][phase]==costs[phase]['nominal_s']
        if 'build_sha' in matrix:
            assert matrix['build_sha']==sha(folder/'build.json')
        if (folder/'extra_inputs.json').is_file():roles.update(read(folder/'extra_inputs.json'))
        carrier=OUT/'artifacts'/v
        packs={}
        if with_carriers:
            info=read(carrier/'manifest.json')
            assert info['matrix_sha']==book['matrix_sha'] and info['index_sha']==sha(carrier/'members.csv.gz')
            for l in info['packs']:
                lp=carrier/l['name']
                assert lp.stat().st_size==l['bytes'] and sha(lp)==l['sha256']
                for n in l['runs']:
                    assert n not in packs
                    packs[n]=l['name']
        src=folder/'tables'
        paths=[folder/'matrix.json',OUT/'research_design.md' if v=='I' else folder/'protocol.md',folder/'build.json']
        if with_carriers:
            paths.extend([carrier/'manifest.json',carrier/'members.csv.gz'])
        if phase!='II':
            for r in records(src/'arms.csv'):
                assert r['run'] not in arms and r['version']==v
                arms[r['run']]=r
            for q in records(src/'checkpoints.csv'):
                key=(q['run'],int(q['percent']))
                assert key not in points and key[1] in [25,50,75,100]
                points[key]=dict(stage=phase,version=v,**q)
            paths.extend([src/'arms.csv',src/'checkpoints.csv',src/'native_calls.csv'])
            if phase in ('I','V','VI'):
                pairs.extend(records(src/'pairs.csv'))
                migration.extend(dict(stage=phase,**r) for r in records(src/'migration.csv'))
                paths.extend([src/'pairs.csv',src/'migration.csv'])
            elif phase=='III':
                pairs.extend(records(src/'factors.csv'))
                paths.append(src/'factors.csv')
            elif v==latest_iv:
                pairs.extend(records(src/'cumulative/factors.csv'))
                paths.extend(sorted((src/'cumulative').glob('*.csv')))
            else:
                assert phase=='IV'
        else:
            paths.append(folder/'dual_floors.csv' if v=='IIdual' else src/'queries.csv')
        for f in paths:
            files.append(dict(version=v,freeze=h,path=f.relative_to(OUT).as_posix(),sha256=sha(f),bytes=f.stat().st_size))
        for i,p in enumerate(matrix['positions'],1):
            run=p['run_id']
            assert p['stage']==phase and p['version']==v and p['position']==i
            d=raw/v/run
            inv=read(d/'invocation.json')
            rc=read(d/'completion.json')
            assert rc['invocation_sha']==sha(d/'invocation.json') and rc['result_sha']==sha(d/'result.json')
            assert not rc['wrapper_killed'] and rc['rc']==0 and rc['mask_readback']==4 and rc['outer_s']<=p['cap']
            assert inv['argv']==p['argv'] and inv['matrix_sha']==book['matrix_sha']
            assert inv['pe_sha']==b['pe_sha'] and inv['source']==b['source'] and inv['dll_sha']==b['dll_sha']==rc['loaded_sha']
            assert prev<=rc['started_epoch'] and rc['ended_epoch']>=rc['started_epoch']
            assert datetime.fromisoformat(book['utc']).timestamp()<=rc['started_epoch']
            prev=rc['ended_epoch']
            role=roles[p['role']]
            assert role['input_sha256']==p['input_sha256']==sha(ROOT/role['input_path'])
            if phase=='II':
                result=read(d/'result.json')
                assert result['gurobi']==[13,0,2] and not result.get('exhausted')
                lp,mip,state=result['Optimize'],0,'LP diagnostics'
                audit=None
            else:
                a=arms[run]
                assert a['physical_qualified']==a['performance_eligible']=='True'
                assert a['source_qualified']=='True' or a['independent_zero']=='True'
                assert a['input_sha']==p['input_sha256'] and a['PE']==b['pe_sha'] and a['DLL']==b['dll_sha']
                assert a['result_sha']==rc['result_sha'] and float(a['process_s'])==rc['outer_s']
                lp,mip,state=int(a['LP']),int(a['MIP']),a['state']
                audit=v+'/tables/audits/'+run+'.json'
                assert read(OUT/audit)['row']['run']==run
                assert all((run,q) in points for q in (25,50,75,100))
                assert all(abs(float(points[run,100][k])-float(a[k]))<1e-12 for k in ('U','L'))
            rel=f'artifacts/{v}/'
            positions.append(dict(sequence=len(positions)+1,stage=phase,version=v,position=i,owner=p['owner'],run=run,
                block=p['block'],arm=p['arm'],role=p['role'],seed=p['seed'],cap=p['cap'],T=p['T'],Q=role['Q_vector'],
                lambda_exact=role['lambda_decimal17'],input_sha=p['input_sha256'],freeze=h,matrix=book['matrix_sha'],
                source=inv['source'],PE=inv['pe_sha'],DLL=inv['dll_sha'],start=iso(rc['started_epoch']),
                end=iso(rc['ended_epoch']),elapsed_s=rc['outer_s'],rc=rc['rc'],affinity=rc['mask_readback'],
                state=state,LP=lp,MIP=mip,invocation=rc['invocation_sha'],completion=sha(d/'completion.json'),
                result=rc['result_sha'],audit=audit,pack=rel+packs[run] if with_carriers else None,
                raw_index=rel+'members.csv.gz',prefix=v+'/'+run+'/'))
            z=costs[phase]
            z.update(dict(positions=1,nominal_s=p['cap'],actual_s=rc['outer_s'],LP=lp,MIP=mip))
            z[state]+=1
    assert len(arms)*4==len(points)
    assert len(set(r['run'] for r in positions))==len(positions)
    seen=set()
    differences=[]
    for r in pairs:
        x,y=r['ref'],r['candidate']
        assert (x,y) not in seen
        seen.add((x,y))
        assert all(arms[x][k]==arms[y][k] for k in ('PE','DLL','stage','cap','seed','input_sha','T','Q','lambda_decimal17'))
        for q in (25,50,75,100):
            p=dict(stage=r['stage'],version=r['version'],block=r['block'],role=r['role'],seed=r['seed'],
                cap=r['cap'],comparison=r['comparison'],ref=x,candidate=y,percent=q)
            left,right=points[x,q],points[y,q]
            for k in ['U','L','U_time','L_time','L_source','provisional_journal_L','abs_gap','rel_gap','signed_gap','completed']:
                a,b=left[k],right[k]
                p['ref_'+k]=a
                p[k]=b
                if k in ('U','L','abs_gap','signed_gap','rel_gap','provisional_journal_L'):
                    p['d_'+k]=float(b)-float(a) if a and b else None
            differences.append(p)
    for phase,limit in LIMITS.items():
        d=costs[phase]
        assert d['actual_s']<=d['nominal_s']<=limit
        d.update(dict(limit_s=limit,uncommitted_s=limit-d['nominal_s']))
    total={k:sum(d[k] for d in costs.values()) for k in ('positions','nominal_s','actual_s','LP','MIP','uncommitted_s')}
    total.update(full_runs=len(arms),pairs=len(pairs),checkpoints=len(points),paired_snapshots=len(differences),
        status=dict(Counter(a['state'] for a in arms.values())),stages=costs,versions=versions)
    dest.mkdir(exist_ok=True,parents=True)
    for label,rows in [('arms',list(arms.values())),('positions',positions),('pairs',pairs),('migration',migration),
                       ('checkpoints',list(points.values())),('paired_checkpoints',differences),('evidence_files',files)]:
        table(dest/(label+'.csv'),rows)
    for label in ['B-P','S-P','S-B']:
        table(dest/(label+'.csv'),[r for r in pairs if r['comparison']==label and r['stage'] in ('I','V')])
    write(dest/'costs.json',total)
    print(json.dumps(total,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--versions',nargs='+',default=ORDER)
    parser.add_argument('--raw',type=Path,default=RAW)
    parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--finalize',action='store_true',help='verify sealed core and publish VI addendum only')
    args=parser.parse_args()
    assert not args.preview or args.out!=OUT
    if args.finalize:
        assert args.out!=OUT and not args.preview and args.versions==ORDER
        lock=read(OUT/'core_lock.json')
        assert all(sha(OUT/k)==v for k,v in lock['sha256'].items())
        index(ORDER+['VI'],args.out,args.raw)
        for name in ['positions','pairs','checkpoints','paired_checkpoints','arms','evidence_files']:
            core=records(OUT/(name+'.csv'))
            full=records(args.out/(name+'.csv'))
            assert core==full[:len(core)]
            if name in ['positions','paired_checkpoints','evidence_files']:
                table(OUT/'VI'/(name+'.csv'),full[len(core):])
        for name in ['B-P','S-P','S-B','migration']:
            assert sha(OUT/(name+'.csv'))==sha(args.out/(name+'.csv'))
        write(OUT/'all_costs.json',read(args.out/'costs.json'))
    else:
        assert args.out!=OUT or (args.versions==ORDER and not (OUT/'core_lock.json').exists())
        index(args.versions,args.out,args.raw,not args.preview)
