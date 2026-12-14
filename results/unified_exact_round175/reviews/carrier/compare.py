"""Compare independently derived records with the publication. Run only after derive.py."""
import csv
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from benchmark_check import blob, verify_master
from derive import LIMITS, ROOT, Reader, load, same, sha, write


def rows(path, folder=ROOT):
    with (folder/path).open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def table(name):
    return rows(name) + rows(('VI/' if name in ['positions.csv', 'paired_checkpoints.csv'] else 'VI/tables/') + name)


def indexed(items, *keys):
    d = {(tuple(q[k] for k in keys) if len(keys)>1 else q[keys[0]]): q for q in items}
    assert len(d) == len(items)
    return d


def match(a, b, names, tol=1e-11):
    for k, l in names.items():
        if a[k] == b[l]:
            continue
        try:
            same(float(a[k]), float(b[l]), tol)
        except Exception as err:
            err.add_note(str((a.get('run', a.get('candidate')), k, l, a[k], b[l])))
            raise


def compare_jobs(derived, reader):
    jobs = indexed(rows('jobs.csv', derived), 'run')
    positions, arms = [indexed(table(t + '.csv'), 'run') for t in ['positions', 'arms']]
    assert positions.keys() == jobs.keys() and set(arms) == {j for j,x in jobs.items() if x['stage'] != 'II'}
    costs = load(ROOT/'all_costs.json')
    stats = load(derived/'derived.json')
    for stage in LIMITS:
        a, b = stats[stage], costs['stages'][stage]
        assert a['jobs'] == b['positions'] and b['limit_s'] == LIMITS[stage]
        match(a, b, dict(cap='nominal_s', outer='actual_s', LP='LP', MIP='MIP'), 1e-7)
    qualifying, neg, max_delta = 0, 0, 0.
    for run, x in jobs.items():
        f, z = reader.files[x['version']][run], positions[run]
        inv = reader.js(f, 'invocation.json')
        complete = reader.js(f, 'completion.json')
        assert all(x[k] == z[k] for k in ('stage','version','role','arm','seed','block','cap','MIP','LP'))
        assert x['outer'] == z['elapsed_s'] and z['affinity'] == '4' and z['rc'] == '0'
        assert all(inv[k] == z[l] for k,l in [('pe_sha','PE'), ('source','source'), ('dll_sha','DLL'), ('matrix_sha','matrix')])
        for k in ('invocation', 'completion', 'result'):
            assert z[k] == f[k+'.json']
        assert sha(blob(z['freeze'], 'results/unified_exact_round175/' + z['version'] + '/matrix.json')) == z['matrix']
        for k,l in [('start','started_epoch'), ('end','ended_epoch')]:
            same(datetime.fromisoformat(z[k]).timestamp(), complete[l], .00001)
        if x['stage'] == 'II':
            assert z['state'] == 'LP diagnostics'
            continue
        a = arms[run]
        assert a['state'] == x['status'] == z['state']
        assert all(a[k] == 'True' for k in ('source_qualified','physical_qualified','performance_eligible'))
        assert a['independent_zero'] == str(float(x['U']) == 0.)
        assert x['outer'] == a['process_s'] and x['exit_phase'] == a['cpp_exit_s']
        assert (a['cert_s'] == x['outer'] if x['status']=='CERT' else not a['cert_s'])
        match(x, a, dict(U='U',L='L',G='true_G',LP='LP',MIP='MIP',nodes='nodes'))
        same(float(x['Work']), float(a['Work']), 1e-7)
        assert int(a['registered'] or '0') == int(x['registrations'])
        assert a['input_sha'] == z['input_sha'] == inv['input_sha256']
        assert float(a['lambda_decimal17']) == float(z['lambda_exact']) == float(inv['effective_arguments']['--lambda'])
        assert a['T'] == z['T'] and a['PE'] == z['PE'] and a['DLL'] == z['DLL']
        assert a['invocation_sha'] == z['invocation'] and a['completion_sha'] == z['completion']
        same(float(a['signed_gap']), float(x['U']) - float(x['L']))
        if float(x['U']) == 0.:
            assert not a['rel_gap']
        else:
            same(float(a['rel_gap']), max(0., float(x['U']) - float(x['L'])) / float(x['U']))
        neg += int(float(a['signed_gap']) < 0.)
        max_delta = max(max_delta, abs(float(a['U'])-float(x['U'])),abs(float(a['L'])-float(x['L'])))
        qualifying += 1
    assert sum(int(a['native_start_acceptances']) for a in arms.values()) == stats['checks']['submitted'] + 3
    return jobs, dict(qualified=qualifying, U_L_maximum_absolute_difference=max_delta,
                      tiny_negative_published_gaps=neg, recorded_readback_seconds=sum(float(a['verify_s']) for a in arms.values()))


def compare_pairs(derived, jobs, reader):
    raw = indexed(rows('pairs.csv', derived), 'candidate','reference')
    pub = indexed(table('pairs.csv'), 'candidate','ref')
    assert len(raw) == 161 and pub.keys() == raw.keys()
    scale = {'+':'gain', '-':'loss', '=':'close'}
    for key,z in raw.items():
        a = pub[key]
        t,u = (jobs[k] for k in key)
        match(z, a, dict(du='d_U', dl='d_L', dgap='d_abs_gap', douter='d_cert_s'))
        assert a['state'] == t['status'] and a['ref_state'] == u['status']
        assert bool(a['ref_cert_s']) == (u['status'] == 'CERT') and bool(a['cert_s']) == (t['status'] == 'CERT')
        same(float(a['d_Work']), float(t['Work'])-float(u['Work']), 1e-7)
        same(float(a['d_nodes']), float(t['nodes'])-float(u['nodes']))
        direction = z['decision']
        if direction.startswith('time'):
            assert a['certificate_direction'] == scale[direction[-1]]
            same(float(a['ratio_cert_s']), float(t['outer']) / float(u['outer']))
        elif direction.startswith('CERT'):
            assert direction == 'CERT+' and a['certificate_direction'] == 'added'
        else:
            assert [scale[k] for k in direction] == [a[q+'_direction'] for q in ('U','L','abs_gap')]
            assert a['certificate_direction'] == 'both_OPEN'
        if z['stage'] == 'IV':
            assert z['common_calls'] == a['common_requests']
    raw_points = {(q['run'], int(100*float(q['fraction']))):q for q in rows('checkpoints.csv', derived)}
    obs = table('checkpoints.csv')
    assert len(obs) == len(raw_points) == 720
    for q in obs:
        z = raw_points[q['run'], int(q['percent'])]
        match(z, q, dict(U='U', L='L', live='provisional_journal_L'))
        assert all(float(q[k] or 0.) <= float(q['cap_time']) for k in ('U_time','L_time','provisional_journal_time'))
        assert q['completed'] == str(float(jobs[q['run']]['outer']) <= float(q['cap_time']))
    paired = indexed(table('paired_checkpoints.csv'), 'candidate', 'ref', 'percent')
    assert len(paired) == 644
    for (cand, ref, mark), item in paired.items():
        assert (cand, ref) in raw
        for run,prefix in [(cand,''), (ref,'ref_')]:
            match(raw_points[run, int(mark)], item, dict(U=prefix+'U', L=prefix+'L', live=prefix+'provisional_journal_L'))
    for comp in ['S-B','B-P','S-P']:
        expected = {k for k,v in pub.items() if v['comparison'] == comp and v['stage'] in ('I','V')}
        assert indexed(rows(comp+'.csv'), 'candidate','ref').keys() == expected and len(expected) == 25
    migration = rows('migration.csv')
    assert len(migration) == 25
    for m in migration:
        assert all(m[k+'_direction'] == 'preserved' for k in ('certificate','U','L','abs_gap'))
    lock = load(ROOT/'candidate_lock.json')
    assert lock['candidate'] == 'S' and lock['new_F_star_positions'] == lock['V_solver_observations'] == 0
    for item in lock['argv']:
        rec = reader.files['V'][item['run']]
        assert reader.js(rec,'invocation.json')['argv'] == item['argv']
        assert datetime.fromisoformat(lock['utc']).timestamp() < reader.js(rec,'completion.json')['started_epoch']
    aliases = rows('crosswalk/candidate_references.csv')
    assert len(lock['argv']) == 7 and len(aliases) == 28
    for row in aliases:
        identical = row['candidate'] == row['run']
        assert (row['reference'] in ('C','S')) == identical == (row['same_invocation'] == 'True')
        assert row['independent_F_star_positions'] == '0'
        if not identical:
            assert (row['candidate'],row['run']) in raw
    return dict(pairs=len(pub), checkpoints=len(raw_points), paired_checkpoints=len(paired),
                V_comparisons=sum(x['stage']=='V' for x in raw.values()), aliases=len(aliases))


def compare_exposures(derived, reader):
    diagnostics = indexed(rows('lp_diagnostics.csv'), 'role', 'snapshot', 'policy')
    rows0 = indexed(rows('II/tables/static_rows.csv'), 'role', 'snapshot', 'family')
    prices = indexed(rows('IIdual/dual_floors.csv'), 'role', 'snapshot', 'policy')
    assert len(diagnostics) == 390 and len(rows0) == 105 and len(prices) == 162
    for v, report in [('II',rows('II/tables/queries.csv')), ('IIdual', list(prices.values()))]:
        calls = indexed(report,'run','key')
        for run,f in reader.files[v].items():
            if not run.startswith(v+'_'):
                continue
            for q in reader.rows(f,'queries.csv'):
                a = calls[run,q['key']]
                assert all(a[k] == q[k] for k in ('status','call','key','fingerprint'))
                match(q,a,dict(objective='objective',Runtime='Runtime',Work='Work'))
        assert len(calls) == (629 if v == 'II' else 162)
    stats = {}
    for z in rows('exposures.csv', derived):
        fam = z['family']
        a = diagnostics[z['role'],z['domain'],fam]
        match(z, a, dict(rows='added', raw_hits='cut_at_C', base='original', new='objective', gain='delta'))
        name = dict(G='G1',Q='Q1',J='J2',Jfull='J2')[fam]
        cohort = 'filtered_' if fam == 'Jfull' else 'timed_'
        census = rows0[z['role'], z['domain'], name]
        match(z, census, dict(rows=cohort+'rows', raw_hits=cohort+'violated', norm_hits=cohort+'norm_violated'))
        if int(z['rows']):
            same(float(z['max_raw']), max(0., float(census[cohort+'max_signed'])), 1e-8)
            same(float(z['max_norm']), max(0., float(census[cohort+'max_norm'])), 1e-8)
        sub = stats.setdefault(fam, Counter())
        sub.update(rows=int(z['rows']), hits=int(z['raw_hits']), points=int(int(z['raw_hits'])>0),
                   empty=int(z['rows']=='0'), gain_nominal=int(float(z['gain'])>1e-6))
    for z in rows('floors.csv', derived):
        k = z['role'],z['domain'],z['family']
        same(float(z['floor']),float(prices[k]['lower']),1e-12)
        if z['family']!='C':
            supported = float(z['over_mother']) > 1e-6
            assert str(supported) == diagnostics[k]['supplement_supports_material_gain']
            stats[z['family']]['supported'] += int(supported)
    return stats


def compare_events(derived, r, jobs):
    targeted = indexed(rows('targets.csv',derived), 'run')
    marker_rows = [q for v in r.files if v not in ('II','IIdual') for q in rows(v+'/tables/target_markers.csv')]
    markers = indexed(marker_rows,'run')
    assert len(targeted) == 51 and targeted.keys() == markers.keys()
    for run,s in targeted.items():
        m = markers[run]
        match(s,m,dict(returned='return_s',return_L='qualified_return',return_work='final_Work'))
        launch = json.loads(m['launch'])
        same(float(s['launch']), launch['process_s'])
        if s['crossing']:
            assert s['at_nodes'] == '0' and json.loads(m['cross'])['process_s'] == float(s['crossing'])
        else:
            assert s['kind'] == 'next_leaf' and s['status'] == 'TIME_LIMIT'
    controls = {}
    stats = Counter()
    prechecks = []
    for run,x in jobs.items():
        v = x['version']
        if x['stage'] == 'II' or x['arm'] in ('P','PS'):
            continue
        f = r.files[v][run]
        events = [json.loads(line) for line in r.text(f,'external/round174_events.jsonl').splitlines() if line]
        req = [e for e in events if e['event'] == 'request']
        ret = [e for e in events if e['event'] == 'return']
        controls[run] = (events, req, ret)
        for z in events:
            if z.get('registered'):
                others = [leaf['b'] for leaf in z['leaves'] if leaf['status']=='open' and leaf['id'] != z['leaf']]
                assert z['other_min'] == min(others, default=None)
                if others:
                    assert v == 'IV'
                    stats['competing_registrations'] += 1
                    stats['multi_'+x['arm']] += 1
        if x['arm'] == 'trim':
            for k in f:
                if k.endswith('.lp.r175.csv'):
                    stats['trimmed_rows'] += sum(int(q['removed']) for q in r.rows(f,k))
        if v != 'IV':
            continue
        if x['arm'] == 'root':
            check = r.js(f,'external/native_logs/L0_lp.gurobi.log.round68.start.json')
            assert check['rows_valid'] and check['objective_valid'] and not check['submitted']
            prechecks.append(check['mapping_validation_submission_seconds'])
            ref = next(k for k,y in jobs.items() if y['version']==v and y['arm']=='C' and y['block']==x['block'])
            other = r.files[v][ref]
            assert f['external/initial_witness.json'] == other['external/initial_witness.json']
            def fp(data):
                log = r.text(data, 'external/native_logs/L0_lp.gurobi.log')
                return re.findall(r'Model fingerprint: (0x\w+)', log)
            assert fp(f) == fp(other) and fp(f)
        am = r.rows(f,'external/adaptive_mass_decision_ledger.csv')
        trial = r.rows(f,'external/c6_split_decision_ledger.csv')
        finite = {z['interval_id']:z for z in am}
        for a in trial:
            left, right = [a[k+'_child_id'] for k in ('left','right')]
            sources = {q['leaf']:s for q,s in zip(req,ret) if q['kind']=='LP'}
            if any(sources[k]['status']=='INFEASIBLE' for k in (left,right)):
                assert a['child_infeasibility_trigger'] == '1'
                stats['IV_logical'] += 1
                continue
            z = finite[a['interval_id']]
            b, u = float(z['B_p']), float(z['U'])
            values = [sources[k]['lp_obj'] for k in (left,right)]
            assert None not in values
            g = [max(0.,min(1., (raw-b)/max(u-b, 1e-7))) for raw in values]
            score = min(g)*sum(g)/2
            same(score,float(z['S_AM']))
            stats['IV_finite'] += 1
            stats['changes_at_04'] += int(.04 <= score < .08)
            stats['changes_at_16'] += int(.08 <= score < .16)
    assert len(prechecks) == 9 and stats['competing_registrations'] == 15
    assert stats['trimmed_rows'] == 65675 and stats['IV_logical'] == 42 and stats['IV_finite'] == 50
    assert stats['changes_at_04'] == 12 and stats['changes_at_16'] == 24
    stats['child_stops'] = sum(int(z['requested_stop']) for z in targeted.values())
    stats['child_shadows'] = sum(jobs[run]['arm']=='E' for run in targeted)
    stats['next'] = sum(z['kind']=='next_leaf' for z in targeted.values())
    # Reconstruct the constant and two-step outer bounds on the common window.
    windows = rows('VI/outer_windows.csv')
    assert len(windows) == 27
    for z in windows:
        B, S = z['ref'], z['candidate']
        stop = targeted.get(B,{})
        if stop.get('kind') != 'child_disjunction':
            assert z['exposed']=='False'
            continue
        eb, qb, rb = controls[B]
        es, qs, rs = controls[S]
        b = next(e for e in eb if e['event']=='am_retain')
        s = next(e for e in es if e['event']=='am_retain')
        assert not b['registered'] and s['registered'] and s['leaf'] == qs[-1]['leaf']
        assert b['other_min'] is None and s['other_min'] is None
        assert b['before'] == s['before'] and b['old_target'] == s['floor'] > b['before']
        assert stop['at_nodes']=='0'
        tau = float(stop['returned']) - b['process_s']
        h = min(rb[-1]['process_s'] - b['process_s'], rs[-1]['process_s'] - s['process_s'])
        lag = float(stop['return_L']) - s['floor']
        gain = s['floor'] - b['before']
        assert lag > 0 and h > tau
        area = gain*tau - lag*(h-tau)
        assert area < 0
        same(h, float(z['h_s']))
        same(tau * (1. + gain/lag), float(z['break_even_s']), 1e-8)
        same(area, float(z['net_area']), 1e-8)
        stats['B_S_windows'] += 1
    return dict(stats, root_precheck_range_s=[min(prechecks), max(prechecks)])


def reconcile(cache, folder):
    r = Reader(cache)
    jobs, status = compare_jobs(folder,r)
    summary = load(folder/'derived.json')
    summary.update(endpoints=status, comparison=compare_pairs(folder,jobs,r),
                   static=compare_exposures(folder,r), mechanisms=compare_events(folder,r,jobs),
                   benchmark=verify_master(r,jobs))
    (folder/'verified.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf8')
    write(folder/'confirmation.csv', [q for q in rows('pairs.csv',folder) if q['stage']=='V'])
    print('All comparisons passed. See verified.json and confirmation.csv.')


if __name__ == '__main__':
    assert __debug__
    reconcile(Path(sys.argv[1]), Path(sys.argv[2]))
