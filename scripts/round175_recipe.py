"""Print or launch a fresh Windows reproduction of one locked S vector."""
import argparse
from pathlib import Path
import subprocess

from round175_candidate import stable
from round175_plan import ROOT,OUT,read,write,sha,utc
import round175_freeze as freeze
import round175_run as supervisor


def recipe(block,pe,directory):
    lock=read(OUT/'candidate_lock.json')
    matrix=read(OUT/'V/matrix.json')
    assert lock['policy_sha256']==stable(lock['policy'])
    item,=[x for x in lock['argv'] if x['block']==block]
    p=dict(matrix['positions'][item['position']-1])
    cmd=list(item['argv'])
    assert p['arm']=='S' and p['argv']==cmd and item['argv_sha256']==stable(cmd)
    assert sha(OUT/'V/matrix.json')==read(OUT/'V/commitment.json')['matrix_sha']
    role=read(OUT/'physical.json')['inputs'][p['role']]
    input_file=ROOT/role['input_path']
    assert sha(input_file)==item['input']==p['input_sha256']
    old=Path(p['directory'])
    cmd[0]=str(pe)
    cmd[cmd.index('--input')+1]=str(input_file)
    for flag in ['--out','--log','--process-phase-ledger','--external-gini-artifact-dir',
                 '--primal-heuristic-generation-log','--progress-log','--native-evidence-dir',
                 '--export-incumbent','--round169-trace']:
        j=cmd.index(flag)+1
        cmd[j]=str(directory/Path(cmd[j]).relative_to(old))
    flags=supervisor.flags(cmd)
    assert all(flags[k]==v for k,v in lock['policy']['explicit'].items())
    assert not set(flags).intersection(lock['policy']['defaults'])
    assert int(flags['--time-limit'])+6==int(flags['--process-wall-time-limit'])==item['cap']
    p.update(argv=cmd,directory=str(directory),owner='Separate reproduction',stage='reproduction',
        version='reproduction',run_id='reproduce_'+item['run'],original=item['run'])
    return p,role


def run(p,role):
    import round175_read
    build=read(OUT/'V/build.json')
    pe=p['argv'][0]
    assert sha(freeze.DLL)==build['dll_sha']
    assert sha(Path(supervisor.__file__))==build['runner_sha']
    if b'ExactEBRP.exe' in subprocess.check_output(['tasklist','/FI','IMAGENAME eq ExactEBRP.exe','/FO','CSV','/NH']):
        raise RuntimeError('Another solver is active')
    build.update(PE=pe,pe_sha=sha(pe))
    if build['pe_sha']!=read(OUT/'candidate_lock.json')['PE']:
        build['source']='rebuild, unverified provenance'
    dest=Path(p['directory'])
    work=dest.parent
    work.mkdir(exist_ok=False,parents=True)
    freeze.TEMP=supervisor.TEMP=work
    plan=work/'reproduction.json'
    write(plan,dict(utc=utc(),position=p,executable=pe,pe_sha=build['pe_sha'],source=build['source'],
                    lock=sha(OUT/'candidate_lock.json'),original_matrix=sha(OUT/'V/matrix.json')))
    receipt=supervisor.launch(p,build,sha(plan))
    supervisor.inspect(p,build,sha(plan),receipt)
    check=round175_read.qualify(p,role,dest,build,{})
    round175_read.save(work/'readback.json',check)
    print(check['row'])


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--block',type=int,choices=range(1,8),default=1)
    a.add_argument('--pe',type=Path,default=Path(read(OUT/'V/build.json')['PE']))
    a.add_argument('--new',type=Path,required=True,help='fresh output folder outside the historical lane')
    a.add_argument('--execute',action='store_true',help='pay for a separate C++ solve')
    args=a.parse_args()
    dest=args.new.resolve()
    if dest.is_relative_to(freeze.RAW) or dest.is_relative_to(OUT) or dest.exists():
        a.error('Choose an unused path outside the archive and serial lane')
    p,role=recipe(args.block,args.pe.resolve(),dest/'run')
    print(subprocess.list2cmdline(p['argv']),flush=True)
    if args.execute:
        run(p,role)
