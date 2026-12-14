"""Build the immutable physical panel from the cited input manifests. No Optimize."""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT.parents[1]
OUT = ROOT / "results/unified_exact_round175"
BASE = 'c8461e46693335bee0221301b4596cc340bbc932'
CLOCK = '2026-12-12T20:18:00+00:00'  # conservative floor of first document read
LIMITS = dict(I=64800, II=21600, III=50400, IV=43200, V=36000, VI=28800, QA=7200)
K, U, X, T, Z, M = 'K-15-S', 'UC-B20-B', 'X-20-S', 'R-X20-S-T1', 'X-15-B', 'K-20-S'
XC, CR, CC, XR, BC, BR = ['R171-'+s for s in ('X50-S-C','C50-S-R','C50-S-C','X50-S-R','B50-S-C','B50-S-R')]
C35, PB = 'R163-C35-U','PB-C50-S'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name+'.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)+'\n', encoding='utf8', newline='\n')
    tmp.replace(path)


def utc():
    return datetime.now(timezone.utc).isoformat()


def git(*args, root=ROOT):
    return subprocess.check_output(['git','--no-optional-locks',*args],cwd=root)


def historical(n):
    return ROOT / f'results/unified_exact_round{n}'


def protected():
    checks=[]
    for path in (WORK.parent/'ExactEBRP', *(ROOT.parent/d for d in ('paper-current','round173','round174'))):
        status=git('status','--porcelain=v1','-z',root=path)
        checks.append(dict(path=str(path),head=git('rev-parse','HEAD',root=path).decode().strip(),
            branch=git('branch','--show-current',root=path).decode().strip(),
            status_sha256=hashlib.sha256(status).hexdigest(),nul_records=status.count(b'\0')))
    return checks


def register():
    assert git('rev-parse','HEAD').decode().strip()==BASE
    assert not (OUT/'physical.json').exists()
    panel={}
    source={K:137,U:137,X:132,T:137,Z:132,M:137,**{n:171 for n in (XC,CR,CC,XR,BC,BR)},
            C35:163,PB:123,'R163-X20-S':163,'R163-B20-B':163,'N-B35-S':137}
    previous=read(historical(174)/'matrix_frozen.json')['inputs']
    for role,n in source.items():
        manifest=historical(n)/'input_manifest.json'
        p=next(p for p in read(manifest)['roles'] if p['id']==role)
        assert sha(ROOT/p['input_path'])==p['input_sha256']
        assert p['pickup_seconds']==p['drop_seconds']==60
        fields=('id','source','inventory','geometry','V','M','Q_vector','input_path','input_sha256',
                'pickup_seconds','drop_seconds','T_seconds','lambda','source_identity_SHA','source_mapping_path')
        rec={k:p[k] for k in fields if k in p}
        if role in previous:
            assert all(v==rec[k] for k,v in previous[role].items() if k in rec)
        rec.update(manifest=manifest.relative_to(ROOT).as_posix(),manifest_sha256=sha(manifest),
                   lambda_decimal17=p.get('lambda_decimal17',format(p['lambda'],'.17g')),
                   lambda_binary64=p['lambda'].hex(),speed=1.5)
        assert float(rec['lambda_decimal17'])==rec['lambda']
        panel[role]=rec
    assert panel[X]['input_sha256']=='ed520ce851838681ff94ab1a4b982d67f49a16cc9e063435984c3f8c2d43d77f'
    assert panel[BR]['T_seconds']==18600
    common=['B','S','P']
    stages={key:[] for key in LIMITS}
    def block(stage,name,seed,cap,arms,expected):
        rows=stages[stage]
        i=len(rows)
        k=i%len(arms)
        rows.append(dict(block=i+1,role=name,seed=seed,cap=cap,order=arms[k:]+arms[:k],expected=expected))
    for name,seeds,cap,anticipate in (
        (K,1,600,'sole target, positive proof'),(U,1,600,'logical splits, positive proof'),
        (X,2,1200,'hundreds of seconds, target, capped P'),(T,1,600,'short positive proof with target'),
        (Z,2,120,'independent zero'),(XC,2,1200,'epoch, late U reversal risk'),
        (CR,2,1200,'epoch, U/L conflict'),(CC,1,1200,'P incumbent advantage and GI target'),
        (XR,1,1200,'possible target, capped'),(BC,1,1200,'no target expected'),
        (C35,1,2400,'P incumbent stress without child target'),(PB,2,600,'multiple pieces, NEXT before AM'),
        (M,1,1200,'medium capped target')):
        for seed in range(seeds):
            arms=common+(['E'] if name in (K,X,XC,CR) else [])+(['PS'] if not seed and name in (X,XC,CC) else [])
            block('I',name,seed,cap,arms,anticipate)
    for name in (K,U,CC,XC,CR,XR,BC,PB):
        block('II',name,0,1800,['batch'],'own root, two closed halves, fixed non-H, same-domain resolves')
    for name in (K,U,X,BC,XC,XR,CC,PB,CR):
        cap=600 if name in (K,U,PB) else 1200
        if name!=CR:
            block('III',name,0,cap,['C','G1','Q1','J2']+(['trim'] if name in (K,X,XC,PB) else []),
                  'single factors including zero emissions')
        block('IV',name,0,cap,['C','root']+(['N','A','D','R'] if name==PB else ['D'] if name in (U,K,XC) else []),
              'root equality before first differing request')
    for seed,cap in ((1,600),(0,1800)):
        block('IV',PB,seed,cap,['C','N','A','D','R'],'competition, early MIP, recursive delay')
    for name,seed,cap in (('R163-X20-S',0,1200),('R163-B20-B',0,600),('N-B35-S',0,2400),(BR,1,1200),
                           (X,2,1200),(XC,2,1200),(CR,2,1200)):
        block('V',name,seed,cap,common+['F*'],'protected configuration' if seed!=2 else 'fresh Native seed')
    totals={k:[len(b),sum(len(t['order']) for t in b),sum(t['cap']*len(t['order']) for t in b)] for k,b in stages.items()}
    assert totals['I']==[18,64,64320] and totals['II']==[8,8,14400] and totals['III']==[8,36,34800]
    assert totals['IV']==[11,35,34800] and totals['V']==[7,28,36000] and sum(LIMITS.values())==252000
    screens=[]
    for name in ('moderate_seed3301','high_imbalance_seed3201'):
        path=ROOT/f'reference/hard_stress/V20_M3/{name}.txt'
        old=json.loads(git('show',BASE+':results/gf_k1_tailored_cut_final_validation_round52/fixed_interval_development_freeze.json'))
        row=next(x for x in old['roles'] if x['instance']==name)
        assert sha(path)==row['input_sha256']
        screens.append(dict(row,seed=0,cap=600,first='B',condition='current multileaf competition or actionable decision'))
    queues=dict(II=[XC,CR,U,K,CC,XR,BC,PB],III=[X,XC,BC,XR,CC,K,U,PB],IV=screens,
                V='drop F* only for identical B or S',VI='after core lock only')
    table=ROOT/'results/benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv'
    rows=list(csv.reader(table.open(encoding='utf-8-sig')))
    assert len(rows)==136 and {len(r) for r in rows}=={28}
    assert sha(table)=='84b20fb687e30c4658ac9449ef84feae39990d4e341eb64f85e188e3b35c6b2d'
    write(OUT/'physical.json',dict(inputs=panel,stages=stages,conditional_queues=queues,totals_blocks_positions_seconds=totals))
    write(OUT/'budget.json',dict(start= CLOCK,science_limit_s=345600,serial_limits=LIMITS,owner='Round175 primary',
        serial_limit_s=sum(LIMITS.values()),initial_spent_s=0,initial_starts=0,physical_sha256=sha(OUT/'physical.json'),
        instruction_sha256=sha(OUT/'goal.md'),written=utc()))
    write(OUT/'entry.json',dict(base=BASE,main=git('rev-parse','origin/main').decode().strip(),
        PR236=dict(base='codex/round173-review-entry',head='codex/round174-am-parent-credit',draft=True,open=True),
        fetch='First two HTTPS fetch attempts returned empty reply. GitHub PR metadata and REST main verified local tracking tips.',
        prior_round175_refs_or_PRs=0,master_sha=sha(table),master_records=len(rows)-1,master_columns=28,
        free_bytes=shutil.disk_usage(WORK).free,protected=protected(),root=str(ROOT),
        common_dir=git('rev-parse','--git-common-dir').decode().strip(),work=str(WORK),
        cpu=subprocess.check_output(['powershell','-NoProfile','-Command',
        'Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json']).decode().strip(),
        recorded=utc()))
    print(totals)


if __name__=='__main__':
    register()
