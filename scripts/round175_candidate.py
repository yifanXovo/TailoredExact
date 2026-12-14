"""Bind the one trial candidate, with no input from V producers."""
import argparse
import hashlib
import json
from pathlib import Path

from round175_plan import OUT,ROOT,git,read,write,utc,sha
from round175_run import flags,require_committed
from round175_freeze import RAW,arguments,DLL
from round175_index import ORDER


def stable(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def proposed():
    plan=read(OUT/'physical.json')
    release=read(OUT/'IV/build.json')
    blocks=[]
    copies=[]
    n=0
    for q in plan['stages']['V']:
        order=[t for t in q['order'] if t!='F*']
        assert len(order)==3 and set(order)=={'B','S','P'}
        blocks.append(dict(q,order=order))
        p=plan['inputs'][q['role']]
        for t in order:
            n+=1
            if t!='S':
                continue
            run=f"V_{n:03}_{p['id']}_S{q['seed']}_S"
            out=RAW/'V'/run
            cmd=arguments('S',p,q['seed'],q['cap'],out,release['PE'],None)
            f=flags(cmd)
            assert f['--round174-am-parent']=='s' and f['--round127-mode']=='ms2'
            assert not any(k.startswith('--round175-') for k in f)
            copies.append(dict(run=run,role=q['role'],seed=q['seed'],block=q['block'],cap=q['cap'],T=p['T_seconds'],
                 input=p['input_sha256'],position=n,argv=cmd,argv_sha256=stable(cmd)))
    assert n==21 and len(copies)==7 and sum(o['cap'] for o in copies)==9000
    return blocks,copies


def lock():
    path=OUT/'candidate_lock.json'
    assert not path.exists() and not (OUT/'V/matrix.json').exists() and not (RAW/'V').exists()
    assert read(OUT/'control_lock.json')['C']=='S'
    files=['goal.md','physical.json','research_design.md','controller_decision.md','control_lock.json',
           'cut_decision.md','lp_report.md','IIIx/post.md','interval_decision.md','V/identity.csv',
           'V/station_pairs.csv','V/source_rows.json','V/protocol.md','IV/build.json']
    verified={}
    for v in ORDER[:-1]:
        fold=OUT/v
        matrix=read(fold/'matrix.json')
        assert read(fold/'commitment.json')['matrix_sha']==sha(fold/'matrix.json')
        for p in matrix['positions']:
            assert read(Path(p['directory'])/'completion.json')['rc']==0
        verified[v]=len(matrix['positions'])
        files.extend([v+'/production.json',v+'/matrix.json','artifacts/'+v+'/manifest.json'])
    for entry in files:
        require_committed(OUT/entry)
    release=read(OUT/'IV/build.json')
    assert sha(release['PE'])==release['pe_sha'] and sha(DLL)==release['dll_sha']
    assert not git('diff',release['source'],'--','src','include','CMakeLists.txt','tests','scripts/round175_build.ps1')
    blocks,copies=proposed()
    write(OUT/'V/blocks.json',blocks)
    files.append('V/blocks.json')
    policy=dict(identity='S',explicit={'--round127-mode':'ms2','--round98-state-service':'m-binary',
        '--round166-breakpoint':'off','--round169-primal-mode':'off','--round174-am-parent':'s'},
        defaults={'--round175-'+q:'off' for q in ['g1','q1','j2','trim','schedule','epoch-reuse']},
        coverage='paid qualified closed child LP cover and cutoff complement, prune and reselect',
        geometry='one root, midpoint, depth 8, minimum width .0001, AM .08, one successful NEXT per leaf',
        controller_source_sha=sha(ROOT/'src/PaperExternalGiniTree.cpp'),
        credit_source_sha=sha(ROOT/'include/Round174ParentCredit.hpp'),
        scheduler_source_sha=sha(ROOT/'src/ControllingLeafScheduler.cpp'))
    manifest=dict(utc=utc(),basis=git('rev-parse','HEAD').decode().strip(),complete=verified,
         C='S',candidate='S',F_star='S',identical_to=['C','S'],distinct_methods=3,new_positions=21,
         total_cap=27000,new_F_star_positions=0,V_solver_observations=0,source=release['source'],
         PE=release['pe_sha'],DLL=release['dll_sha'],release='IV',policy=policy,policy_sha256=stable(policy),
         decision={'B':'historical reference and fallback','S':'only controlled change from B',
           'P':'cold contemporary reference','PS':'paid-start attribution only',
           'E':'shadow continuation is not a credit and shows no additional advantage',
           'G1':'genuine tightening with exposed primal losses, timing unstable',
           'Q1':'genuine tightening in fewer scopes, adverse X20 and reversal in XC',
           'G1+Q1':'observed as one strategy, does not rescue both adverse XR and X20',
           'J2':'no resolved marginal LP contribution','trim':'limited gains without replication',
           'root':'no robust interval endpoint advantage, one material root gain on PB',
           'flat':'single matched control only','N':'extra probes without endpoint gains',
           'A':'earlier credit without improved endpoint','D':'construction exhausts two PB blocks',
           'R':'no repeated NEXT exposure','reuse':'two real B hits with no endpoint gain'},
         expected='Retain certificates, much of the paired advantage over P and shorter control logic. No uniform runtime gain expected.',
         risk='An interrupted B solve can get a productive new cutoff or a different incumbent. Uniform continuation may miss it. The 50-station reversals and an unobserved depth remain material.',
         veto=['Disqualify an unresolved physical, coverage, provenance, source or proof failure.',
               'A B certificate lost by qualified S blocks replacement. Do not tune on V.',
               'For losses over H2 scales on two Seeds of a configuration or two configurations, inspect exposed decisions and P migration. Replicated uncompensated deterioration or loss of key advantages favors B.',
               'An isolated major loss, tradeoff or missing exposure limits conclusions. No extrapolation beyond I and V.'],
         fallback='B, no alternate candidate from V',argv=copies,bindings={p:sha(OUT/p) for p in files})
    write(path,manifest)
    print(manifest['utc'],manifest['policy_sha256'],manifest['complete'])


def check():
    lock=read(OUT/'candidate_lock.json')
    assert all(sha(OUT/p)==v for p,v in lock['bindings'].items())
    assert stable(lock['policy'])==lock['policy_sha256']
    panel=read(OUT/'V/matrix.json')
    build=read(OUT/'V/build.json')
    assert lock['PE']==build['pe_sha'] and lock['DLL']==build['dll_sha'] and lock['source']==build['source']
    assert lock['utc']<panel['utc'] and len(panel['positions'])==21 and panel['nominal_s']==27000
    for item in lock['argv']:
        p=panel['positions'][item['position']-1]
        assert item['run']==p['run_id'] and item['argv']==p['argv'] and p['arm']=='S'
        assert item['argv_sha256']==stable(p['argv'])
    print('Verified seven exact F* = S references with no duplicate charge')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['lock','check'])
    args=parser.parse_args()
    (lock if args.action=='lock' else check)()
