"""Guard full-solve blocks with between-block physical, source and model reviews."""
import argparse
from itertools import groupby
import time
import traceback

import round175_read as audit
import round175_run as lane
from round175_component import analyze
from round175_plan import ROOT,OUT,read,write,sha,utc
from round175_freeze import TEMP,RAW


def check(version):
    f=OUT/version
    m=read(f/'matrix.json')
    assert sha(f/'matrix.json')==read(f/'commitment.json')['matrix_sha']
    for name,digest in m['bindings'].items():
        lane.require_committed(ROOT/name)
        assert sha(ROOT/name)==digest
    b=read(f/'build.json')
    assert b['launcher_source']==sha(ROOT/'scripts/round175_stages.py')
    assert b['runner_sha']==sha(ROOT/'scripts/round175_run.py')
    assert b['pe_sha']==sha(b['PE'])
    assert [p['position'] for p in m['positions']]==list(range(1,len(m['positions'])+1))
    return m,b


def blocks(version):
    folder=OUT/version
    m,build=check(version)
    physical=read(OUT/'physical.json')['inputs']
    if (folder/'extra_inputs.json').is_file():physical.update(read(folder/'extra_inputs.json'))
    out=folder/'tables'
    cache=TEMP/f'{version}_block_reviews'
    out.mkdir(parents=True,exist_ok=True)
    groups={n:list(items) for n,items in groupby(m['positions'],key=lambda p:p['block'])}
    assert sum(len(block) for block in groups.values())==len(m['positions'])
    all_audits=[]
    seen={}
    reviewed=[]
    for n,items in groups.items():
        through=items[-1]['position']
        stamp=cache/f'block_{n:02}.json'
        print('BLOCK',n,version,'through',through,utc(),flush=True)
        try:
            # The inner panel validates the archived receipts before every resume.
            lane.panel(version,through)
            start=time.perf_counter()
            if stamp.is_file():
                rec=read(stamp)
                assert rec['matrix']==sha(folder/'matrix.json')
                for p in items:
                    path=out/'audits'/(p['run_id']+'.json')
                    assert rec['verified'][p['run_id']]==sha(path)
                    all_audits.append(read(path))
            else:
                rec=dict(utc=utc(),block=n,version=version,matrix=sha(folder/'matrix.json'),
                    auditor=sha(ROOT/'scripts/round175_read.py'),wrapper=sha(ROOT/'scripts/round175_steps.py'),
                    verified={},Optimize=0)
                for p in items:
                    d=RAW/version/p['run_id']
                    assert read(d/'invocation.json')['matrix_sha']==rec['matrix']
                    a=audit.qualify(p,physical[p['role']],d,build,seen)
                    path=out/'audits'/(p['run_id']+'.json')
                    audit.save(path,a)
                    all_audits.append(a)
                    rec['verified'][p['run_id']]=sha(path)
                    print('REVIEWED',p['run_id'],a['row']['state'],flush=True)
                rec.update(elapsed_s=time.perf_counter()-start,done=utc())
                write(stamp,rec)
            reviewed.append(rec)
            audit.tables(all_audits,out)
            if m['stage']=='III':
                analyze(version,RAW,out,out)
            if m['stage']=='IV':
                from round175_schedule import integrate
                used=['IV','IVscreen','IVguard','IVfollow']
                integrate(used[:used.index(version)+1],out/'cumulative')
            write(TEMP/f'{version}_review.json',dict(blocks=reviewed,positions=len(all_audits),utc=utc(),
                next_step=m['positions'][through]['run_id'] if through<len(m['positions']) else 'aggregate'))
            print('CHECKED',version,n,len(all_audits),utc(),flush=True)
        except Exception:
            write(TEMP/f'{version}_block_issue_{n}_{time.time_ns()}.json',dict(utc=utc(),version=version,
                 block=n,error=traceback.format_exc(),next_step='pause, preserve, inspect'))
            raise
    assert len(all_audits)==len(m['positions'])
    write(folder/'block_reviews.json',dict(utc=utc(),records=reviewed))
    write(folder/'production.json',read(TEMP/f'{version}_progress.json'))
    print('DONE',version,utc(),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version')
    args=parser.parse_args()
    blocks(args.version)
