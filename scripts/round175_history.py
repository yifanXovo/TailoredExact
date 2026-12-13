"""Close R47 and R52 physical provenance without running any historical producer."""
import csv
import hashlib
import io
import json
from round175_plan import ROOT,OUT,BASE,read,write,sha,utc,git
from round107_reader import instance

A='results/gf_c6_adaptive_mass_contraction_round47/'
B='results/gf_k1_tailored_cut_final_validation_round52/'


def recover():
    checked={}
    def source(path,commit=BASE):
        raw=git('show',commit+':'+path)
        checked[commit+':'+path]=hashlib.sha256(raw).hexdigest()
        return raw.decode('utf-8-sig')
    def rows(path,commit=BASE):
        return list(csv.DictReader(io.StringIO(source(path,commit))))
    archived=json.loads(source(A+'dataset_freeze.json'))
    producer=json.loads(source(A+'official_executable_freeze.json'))
    results=rows(A+'stage5_1800s_results.csv')
    source47=producer['source_commit']
    medium=rows('results/gf_small_hard_light_round39/frozen_instance_manifest.csv',source47)
    binding=source('scripts/round46_common.py',source47)
    assert 'replace_option(command, "--T", 3600.0)' in binding
    assert 'item["lambda"]' in source('scripts/round39_common.py',source47)
    assert all(float(p['lambda'])==.15 for p in medium)
    selection=json.loads(source(B+'fixed_interval_development_freeze.json'))
    path=selection['source_manifest']
    states=rows(path)
    assert checked[BASE+':'+path]==selection['source_manifest_sha256']
    review=rows(path.replace('manifest','reconstruction_audit'))
    assert 'double lambda = 0.15' in source('src/round50_interval_mip_main.cpp')
    assert '"--T", state["route_time_limit"]' in source('scripts/run_round52_fixed_interval_panel.py')
    panel=read(OUT/'physical.json')['conditional_queues']['IV']
    evidence=[]
    roles={}
    for q in panel:
        name=q['instance']
        assert not any(row['instance_id']==name for row in medium)
        prior,=[row for row in archived['instances'] if row['instance']==name]
        assert prior['path']==q['input_path'] and prior['sha256']==q['input_sha256']==sha(ROOT/q['input_path'])
        assert name in archived['stage5_instances']
        old,=[r for r in results if r['instance']==name and r['arm']=='K1-AM']
        assert old['executable_sha256']==producer['executable_sha256']
        for table in [selection['roles'],states,review]:
            row,=[p for p in table if p['state_id']==q['state_id']]
            assert row['input_sha256']==q['input_sha256'] and row['instance']==name
        assert float(row['route_time_limit'])==3600
        role=dict(id=name,V=20,M=3,Q_vector=[30]*3,T_seconds=3600,pickup_seconds=60,drop_seconds=60,
            input_path=q['input_path'],input_sha256=q['input_sha256'],source='hard_stress',speed=1.5,
            lambda_decimal17=format(.15,'.17g'),lambda_binary64=(.15).hex(),**{'lambda':.15})
        parsed=instance(ROOT,role)
        assert list(parsed['Q'])==role['Q_vector'] and len(parsed['xy'])==21
        roles[name]=role
        evidence.append(dict(name=name,R52=q['state_id'],R47={k:old[k] for k in
            ['run_id','process_cap_seconds','K0','tau','split_count','final_interval_count','lp_jobs','native_target_jobs',
             'lower_bound','verified_upper_bound','certificate']}))
    dest=OUT/'IVscreen'
    write(dest/'extra_inputs.json',roles)
    write(dest/'provenance.json',dict(utc=utc(),source47=source47,old_PE=producer['executable_sha256'],inputs=evidence,
        bindings=checked,old_values_are_inputs=False,Optimize=0))


if __name__=='__main__':recover()
