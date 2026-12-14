"""Round175 second review. Derive endpoints from raw records, without published ledgers."""
import ast
import csv
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime
from itertools import pairwise
from pathlib import Path

from read_carrier import ROOT, Reader, check_file, load, sha

REPO = ROOT.parents[1]
LIMITS = dict(I=64800, II=21600, III=50400, IV=43200, V=36000, VI=28800)
CLOSE = 1e-7


def same(a, b, tol=1e-11):
    assert abs(a - b) <= tol, (a, b)


def write(path, rows):
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def local(path):
    s = path.replace('\\', '/').split('/worktrees/round175/')[1]
    p = (REPO / s).resolve()
    assert p.is_relative_to(REPO)
    return p


def measured(src, digest):
    raw = src.read_bytes()
    if sha(raw) != digest:
        # These two historical text inputs are stored as LF and measured as CRLF.
        assert src.parent.name == 'V20_M3' and b'\r' not in raw
        raw = raw.replace(b'\n', b'\r\n')
        assert sha(raw) == digest
    return raw


class Physical:
    def __init__(self, inv):
        a = inv['effective_arguments']
        src = local(a['--input'])
        lines = measured(src, inv['input_sha256']).decode('utf-8-sig').splitlines()
        n, m, q = lines[0].split(maxsplit=2)
        self.n, self.m, self.q = int(n), int(m), ast.literal_eval(q)
        self.T, self.lam = float(a['--T']), float(a['--lambda'])
        self.d = {k.strip(): ast.literal_eval(v.strip()) for s in lines[1:] if '=' in s and not s.startswith('distances') for k, v in [s.split('=', 1)]}
        assert len(self.q) == self.m and self.T == inv['T'] and self.lam > 0
        assert min(self.d['weights']) >= 0 and min(self.d['target'][1:]) > 0

    def witness(self, w):
        routes = w['routes']
        assert sorted(r['vehicle'] for r in routes) == list(range(self.m))
        y = self.d['initial'].copy()
        seen = set()
        xy = self.d['points']
        for route in routes:
            nodes, operations = route['nodes'], route['operations']
            assert nodes[0] == nodes[-1] == 0 and len(nodes) == len(operations) + 2
            by_station = {op['station']: op for op in operations}
            assert len(by_station) == len(operations)
            t = math.fsum(math.dist(xy[i], xy[j]) for i, j in pairwise(nodes)) / 1.5
            load = 0
            for i in nodes[1:-1]:
                assert 1 <= i <= self.n and i not in seen
                seen.add(i)
                p, d = (by_station[i][k] for k in ('pickup', 'drop'))
                assert all(type(a) is int and a >= 0 for a in (p, d)) and (p > 0) != (d > 0)
                y[i] -= p - d
                load += p - d
                assert 0 <= y[i] <= self.d['capacities'][i] and 0 <= load <= self.q[route['vehicle']]
                t += 60 * (p + d)
            assert t + 60 * load <= self.T + 1e-8
        ratios = [yi / di for yi, di in zip(y[1:], self.d['target'][1:])]
        # Sorted-rank identity, independent of the pair loop in the model.
        g = math.fsum((2*i - self.n + 1) * ri for i, ri in enumerate(sorted(ratios))) / (self.n * math.fsum(ratios))
        penalty = math.fsum(wt * abs(ri - 1) for wt, ri in zip(self.d['weights'][1:], ratios))
        u = g + self.lam * penalty
        for key, value in [('G', g), ('P', penalty), ('objective', u)]:
            if key in w:
                same(w[key], value)
        if u == 0:
            assert all(yi == di for yi, di in zip(y[1:], self.d['target'][1:]))
        return u, g, penalty, y


def validate_job(r, v, run, f, matrix, build):
    x, end = (r.js(f, k + '.json') for k in ('invocation', 'completion'))
    assert x['run_id'] == run and x['version'] == v and x['stage'] == matrix['stage']
    assert all(x[k] == val for k, val in matrix['positions'][x['position'] - 1].items())
    assert x['matrix_sha'] == sha((ROOT / v / 'matrix.json').read_bytes())
    assert all(x[k] == build[k] for k in ('source', 'pe_sha', 'dll_sha'))
    assert end['rc'] == 0 and not end['wrapper_killed'] and end['mask_readback'] == 4
    assert end['loaded_sha'] == x['dll_sha']
    for part in ['invocation.json', 'result.json', 'console.log']:
        assert end[part.split('.')[0] + '_sha'] == f[part]
    assert 0 < end['outer_s'] <= x['cap']
    assert datetime.fromisoformat(matrix['utc']).timestamp() < end['started_epoch'] < end['ended_epoch']
    cap, a = x['cap'], x['effective_arguments']
    assert (int(a['--process-wall-time-limit']), int(a['--time-limit']), int(a['--process-shutdown-margin'])) == (cap, cap - 6, 6)
    if v in ('II', 'IIdual'):
        check_file(local(a['--plan']), x['plan_sha'])
        assert not x['independent_H']
    else:
        assert int(a['--gurobi-seed']) == x['seed'] and a['--gurobi-presolve'] == '-1'
        assert a['--threads'] == a['--mip-threads'] == '1' and a['--pickup-time'] == a['--drop-time'] == '60'
        arm = x['arm']
        assert x['independent_H'] == (arm != 'P') and bool(x['compact']) == (arm in ['P', 'PS'])
        if arm == 'P':
            assert a['--method'] == 'gurobi' and a['--plain-baseline'] and a['--round127-mode'] == 'p'
        elif arm == 'PS':
            assert a['--round112-ens-start-compact'] and '--round127-mode' not in a
        else:
            assert a['--round127-mode'] == ('s2-root' if arm == 'root' else 'ms2')
            assert a['--round166-breakpoint'] == a['--round169-primal-mode'] == 'off'
            assert a['--round174-am-parent'] == {'B': 'b', 'E': 'e', 'reuse': 'b', 'root': 'off'}.get(arm, 's')
            switches = {k[11:]: z for k, z in a.items() if k.startswith('--round175-')}
            expected = {}
            if arm in ['G1', 'Q1', 'G1+Q1', 'J2', 'trim']:
                expected = {k.lower(): 'on' for k in arm.split('+')}
            if arm in ['root', 'flat', 'N', 'A', 'D', 'R']:
                expected = {'schedule': arm.lower()}
            if arm == 'reuse':
                expected = {'epoch-reuse': 'on'}
            assert switches == expected, (switches, expected)
    return x, end, r.js(f, 'result.json')


def journal(r, f, x, phy):
    calls, quality, returned, empty, bounds, incumbents, local = {}, {}, {}, set(), [(0., 0.)], [], defaultdict(list)
    cfg = dict(Threads=1, Seed=x['seed'], Presolve=-1, MIPFocus=0, Cuts=-1, MIPGap=0, MIPGapAbs=0,
               FeasibilityTol=1e-6, IntFeasTol=1e-5, OptimalityTol=1e-6)
    for t, event in r.events(f):
        kind, num = event['kind'], event.get('call')
        assert 0 <= t <= x['cap']
        if kind == 'identity':
            assert event['sequence'] == 1 and event['input_sha256'] == x['input_sha256']
            assert (event['T'], event['lambda'], event['V'], event['M']) == (phy.T, phy.lam, phy.n, phy.m)
        elif kind == 'witness':
            phy.witness(event)
            incumbents.append((t, event['objective'], event['call']))
        elif kind == 'call':
            assert num == len(calls) + 1 == len(returned) + 1 and event['native_preconditions']
            assert bool(event['full_original']) == bool(x['compact'])
            cfg2 = event['settings']
            assert cfg2['read_return_code'] == 0 and all(cfg2[k] == val for k, val in cfg.items())
            name = event['model_path'].replace('\\', '/').split('/' + x['run_id'] + '/')[1]
            assert event['model_sha256'] == f[name]
            assert t < x['cap'] - 6 + 0.01
            calls[num] = event
        elif kind == 'returned':
            assert num == len(returned) + 1 and not event['return_code']
            returned[num] = t
        elif kind == 'native_quality':
            assert num in returned and num not in quality
            assert not event['native_status_read_return_code'] and not event['optimize_return_code']
            assert event['native_status'] in (2, 3, 9, 11)
            quality[num] = event
        elif kind == 'bound':
            assert not event['inconsistent']
            if event['global_available']:
                bounds.append((t, event['global_bound']))
            if event['local_available']:
                local[num].append(event['local_bound'])
        elif kind == 'native_infeasible':
            assert event['qualified']
            empty.add(num)
        else:
            raise ValueError(kind)
    assert calls.keys() == quality.keys() == returned.keys() and incumbents
    assert (incumbents[0][2] == 0) == x['independent_H']
    return calls, quality, returned, empty, bounds, incumbents, local


def compact(r, f, x, result, calls, quality, stamps):
    reference = r.files[x['version']]['ref_' + x['role']]
    assert r.js(reference, 'build.json') == x['compact']
    assert len(calls) == 1 and f['compact.lp'] == reference['original.lp'] == x['compact']['canonical_sha256']
    log = r.text(f, 'native.log')
    assert result['gurobi_model_fingerprint'] == x['compact']['fingerprint']
    assert result['gurobi_native_domain_audit_passed'] and result['native_mip_strict_gap_parameters_valid']
    if x['arm'] == 'P':
        assert int(re.search('Model fingerprint: 0x([0-9a-f]+)', log)[1], 16) == (x['compact']['fingerprint'] & 0xffffffff)
        assert not result['hga_wall_time_seconds'] and 'MIP start' not in log and 'native.log.round112.start.json' not in f
    else:
        assert f['native.log.round112.start.before.matrix.json'] == f['native.log.round112.start.after.matrix.json']
        assert r.js(f, 'native.log.round112.native.json')['exact_vector_observed_in_mipsol']
        s = r.js(f, 'native.log.round112.start.json')
        assert s['submitted'] and s['readback_valid'] and s['matrix_unchanged'] and 'Loaded user MIP start' in log
        same(s['objective'], stamps[0][1], CLOSE)
    assert quality[1]['native_status'] in (2, 9)
    assert result['strict_lower_bound_source'] in {'qualified_Gurobi_ObjBoundC', 'independent_full_domain_nonnegative_floor'}
    return quality[1]['ObjBoundC'], quality[1]['native_status'] == 2, result['gurobi_work'], result['gurobi_node_count']


def tree(r, f, x, result, calls, quality, empty, local, bounds, stamps):
    events = [json.loads(s) for s in r.text(f, 'external/round174_events.jsonl').splitlines() if s]
    reqs = [e for e in events if e['event'] == 'request']
    replies = [e for e in events if e['event'] == 'return']
    opt = r.rows(f, 'external/paper_optimize_ledger.csv')
    assert len(calls) == len(reqs) == len(replies) == len(opt)
    evidence, holes, optimal = defaultdict(list), {}, set()
    for n, (a, b, c) in enumerate(zip(reqs, replies, opt), 1):
        native = quality[n]
        assert a['model_sha'] == calls[n]['model_sha256'] == c['model_sha256']
        assert a['process_s'] < b['process_s'] and b['attempted'] and not b['rc'] and b['call'] == n
        assert b['status'] == c['native_status'] == {2: 'OPTIMAL', 3: 'INFEASIBLE', 9: 'TIME_LIMIT', 11: 'INTERRUPTED'}[native['native_status']]
        assert a['leaf'] == b['leaf'] == c['leaf_id'] == calls[n]['leaf']
        assert a['lo'] == calls[n]['lower_g'] and a['hi'] == calls[n]['upper_g'] and a['cutoff'] == calls[n]['cutoff']
        assert float(c['work']) == b['Work'] and float(c['nodes']) == b['nodes'] and not int(c['optimize_return_code'])
        assert bool(a['kind'] == 'LP') == (c['solve_kind'] == 'LP')
        if n in empty:
            assert b['status'] == 'INFEASIBLE' and b['qualified_return'] is None
            holes[a['leaf']] = a['cutoff']
        elif a['kind'] == 'LP':
            if b['status'] == 'OPTIMAL':
                assert b['lp_obj'] == b['ObjBoundC'] == b['qualified_return']
                same(local[n][-1], b['lp_obj'])
                evidence[a['leaf']].append(min(b['lp_obj'], a['cutoff']))
            else:
                assert b['status'] == 'TIME_LIMIT' and b['lp_obj'] is None
        else:
            assert native['ObjBoundC'] == b['ObjBoundC']
            bound = min(a['cutoff'], b['ObjBoundC'])
            same(bound, b['qualified_return'])
            evidence[a['leaf']].append(bound)
            if b['status'] == 'OPTIMAL':
                optimal.add(a['leaf'])
            if b['start_submitted']:
                assert b['start_readback'] and b['objective_valid'] and b['rows_valid'] and b['start'] == 'accepted_by_native_log'
                assert any(t <= a['process_s'] and abs(u - b['start_obj']) <= CLOSE for t, u, _ in stamps)
            else:
                assert 'outside_static_gini_interval' in b['start'], b
    for e in events:
        if e['event'] != 'am_retain':
            continue
        p, l, h = e['parent'], e['left'], e['right']
        for cell in [p, l, h]:
            n = cell['call']
            assert cell['valid'] and cell['cutoff'] == p['cutoff']
            assert cell['sha'] == reqs[n-1]['model_sha'] and replies[n-1]['status'] == 'OPTIMAL'
            assert cell['raw'] == replies[n-1]['lp_obj']
        assert p['lo'] == l['lo'] and l['hi'] == h['lo'] and h['hi'] == p['hi'] and l['call'] != h['call']
        u, b = e['U'], e['before']
        v, w = [min(1, max(0, (s['raw'] - b) / max(u - b, 1e-7))) for s in [l, h]]
        same(e['score'], min(v, w) * (v + w) / 2)
        floor = max(b, min(l['raw'], h['raw'], p['cutoff']))
        if e['registered']:
            same(floor, e['floor'])
            evidence[p['leaf']].append(floor)
    # Reconstruct each installed leaf from paid requests, their qualified returns
    # and predecessor bounds. A speculative timed-out child never replaces a parent.
    leaves = sorted(r.rows(f, 'external/paper_leaf_ledger.csv'), key=lambda z: int(z['depth']))
    floors, final = {}, []
    for row in leaves:
        leaf, status = row['leaf_id'], row['status']
        inherited = floors.get(row['parent_id'], 0.)
        floor = max([inherited] + evidence[leaf])
        if status == 'empty':
            floor = holes[leaf]
        if status == 'closed':
            assert leaf in optimal
        same(floor, float(row['lower_bound']))
        floors[leaf] = floor
        if status != 'replaced':
            final.append((float(row['gamma_L']), float(row['gamma_U']), floor, status))
    final.sort()
    assert final[0][0] == 0 and final[-1][1] >= min(stamps[0][1], calls[1]['gmax'])
    assert all(a[1] == b[0] for a, b in pairwise(final))
    lower = min([stamps[0][1]] + [z[2] for z in final])
    return lower, all(z[3] in ('closed', 'empty') for z in final), reqs, replies, events


def targets(r, f, x, req, ret, events, stamps):
    logs = r.rows(f, 'external/native_target_ledger.csv')
    assert len(logs) == sum(a['kind'] == 'target' for a in req)
    for log, i in zip(logs, [i for i, a in enumerate(req) if a['kind'] == 'target']):
        a, b = req[i], ret[i]
        launch, *cross = [json.loads(s) for s in r.text(f, 'external/native_logs/' + a['log'] + '.round174.jsonl').splitlines() if s]
        assert launch['call'] == i+1 and launch['read_rc'] == 0 and launch['target'] == a['target'] == float(log['target_bound'])
        assert launch['BestBdStop'] == launch['Cutoff'] == 1e100 and launch['BestObjStop'] == -1e100
        assert len(cross) == b['target_seen'] and bool(launch['shadow']) == (x['arm'] == 'E')
        child = log['target_kind'] == 'child_disjunction'
        if child:
            assert any(e['event'] == 'am_retain' and e['old_target'] == a['target'] and not e['registered'] for e in events)
        else:
            assert a['target'] == a['eligible_next'] == a['strict_higher'] and not cross
        obs = cross[0] if cross else {}
        if cross:
            assert launch['process_s'] <= obs['process_s'] <= b['process_s']
            assert obs['qualified_bound'] >= a['target'] - CLOSE
            assert obs['termination_requested'] == b['termination_requested'] == 1 - launch['shadow']
            assert any(t <= obs['process_s'] and abs(w - obs['physical_U']) < CLOSE for t, w, _ in stamps)
        more = req[i+1:]
        if b['termination_requested']:
            assert b['status'] == 'INTERRUPTED' and more and more[-1]['kind'] == 'terminal'
        if launch['shadow']:
            assert not more and not b['termination_requested']
        if not cross:
            assert b['status'] == 'TIME_LIMIT' and log['target_reached'] == '0'
        changed = bool(more and more[-1]['model_sha'] != a['model_sha'])
        if more:
            assert changed == (more[-1]['epoch'] != a['epoch'])
            assert changed == (more[-1]['cutoff'] < a['cutoff'])
        yield dict(run=x['run_id'], leaf=a['leaf'], call=i+1, kind=log['target_kind'], target=a['target'],
                   launch=launch['process_s'], crossing=obs.get('process_s'), at_nodes=obs.get('nodes'),
                   at_work=obs.get('Work'), U=obs.get('physical_U'), pre_cutoff=a['cutoff'],
                   requested_stop=b['termination_requested'], returned=b['process_s'], status=b['status'],
                   return_L=b['qualified_return'], return_nodes=b['nodes'], return_work=b['Work'],
                   extra_LPs=sum(a['kind'] == 'LP' for a in more), changed_model=int(changed),
                   next_cutoff=more[-1]['cutoff'] if more else None,
                   to_request=more[0]['process_s']-b['process_s'] if more else None,
                   to_MIP=more[-1]['process_s']-b['process_s'] if more else None)


def endpoints(r, f, x, j, end, stops, points, stats):
    phy = Physical(x)
    calls, qual, returned, holes, bounds, stamps, loc = journal(r, f, x, phy)
    u, g, p, y = phy.witness(j)
    if 'fleet.json' in f:
        same(u, phy.witness(r.js(f, 'fleet.json'))[0])
    assert j['verification']['final_inventories'] == y
    same(u, min(s[1] for s in stamps))
    same(u, j['upper_bound'])
    assert j['verifier_passed'] and j['option_audit_consistent'] and j['process_wall_time_comparable']
    stats['witnesses'] += len(stamps)
    stats['independent_H'] += int(x['independent_H'])
    if x['compact']:
        lower, cert, work, nodes = compact(r, f, x, j, calls, qual, stamps)
        req, ret, ev = [], [], []
        lp = 0
    else:
        lower, cert, req, ret, ev = tree(r, f, x, j, calls, qual, holes, loc, bounds, stamps)
        work, nodes = sum(a['Work'] for a in ret), sum(a['nodes'] for a in ret)
        same(work, j['external_gini_tree_work'], 1e-7)
        lp = sum(a['kind'] == 'LP' for a in req)
        stops.extend(targets(r, f, x, req, ret, ev, stamps))
        stats['submitted'] += sum(a['start_submitted'] for a in ret)
        stats['ineligible'] += sum(a['kind'] != 'LP' and not b['start_submitted'] for a, b in zip(req, ret))
    for n, q in qual.items():
        is_lp = bool(req and req[n-1]['kind'] == 'LP')
        if is_lp:
            stats['LP_' + ret[n-1]['status']] += 1
            assert q['ConstrVio'] is None and q['BoundVio'] is None and q['DualVio'] is None
            if q['native_status'] == 2:
                assert q['solution_count'] > 0 and q['solution_count_read_return_code'] == 0
                log = r.text(f, 'external/native_logs/' + req[n-1]['log'])
                samples = [float(z) for z in re.findall(r'Optimal objective\s+([-+.0-9eE]+)', log)]
                assert any(abs(z - ret[n-1]['lp_obj']) < 1e-8 for z in samples), (n, samples)
        elif q['solution_count']:
            stats['MIP_with_solution'] += 1
            assert all(q[k] is not None for k in ('ConstrVio', 'BoundVio', 'IntVio'))
        else:
            assert q['native_status'] == 9
            stats['MIP_without_solution'] += 1
    same(lower, j['lower_bound'])
    assert lower <= u + CLOSE and cert == j['strict_certified_original_problem']
    if cert:
        same(u, lower, CLOSE)
        assert j['status'] == ('independent_zero_optimal' if u == 0 else 'optimal')
    else:
        assert j['status'].endswith('time_limit') and u - lower > CLOSE
    exit_event = r.rows(f, 'phases.csv')[-1]
    prod, exit_s = j['final_process_wall_time_seconds'], float(exit_event['process_seconds'])
    assert exit_event['event'] == 'process_exit' and max(returned.values()) <= prod <= exit_s <= end['outer_s']
    for fraction in (.25, .5, .75, 1.):
        t = fraction * x['cap']
        # Official process time includes shutdown. The journal may report a
        # stronger provisional callback bound than the available outer proof.
        pending = max(a for t0, a in bounds if t0 <= t)
        if t >= end['outer_s']:
            U, L = j['upper_bound'], lower
        else:
            U = min((a for t0, a, _ in stamps if t0 <= t), default=None)
            L = max([0.] + [a['complete_L'] for a in req if a['process_s'] <= t])
        points.append(dict(run=x['run_id'], fraction=fraction, U=U, L=L, live=pending))
    out = dict(production=prod, exit_phase=exit_s, status='CERT' if cert else 'OPEN',
               U=j['upper_bound'], L=lower, G=j['verification']['G'], LP=lp, MIP=len(calls)-lp,
               Work=work, nodes=nodes, registrations=sum(e.get('registered', 0) for e in ev),
               last_U=min(t for t, v, _ in stamps if v <= j['upper_bound'] + 1e-11))
    same(out['G'], g)
    return out, dict(req=req, ret=ret, ev=ev, x=x, stamps=stamps, phy=phy)


def collect(r):
    from snapshots import query_batch, scan, independent_census
    positions, details, stops, points, exposures, stack = [], {}, [], [], [], []
    stats, lp_history = Counter(), {}
    for ver, files in r.files.items():
        m, build = load(ROOT / ver / 'matrix.json'), load(ROOT / ver / 'build.json')
        jobs = {}
        for run, f in files.items():
            if run.startswith('ref_'):
                receipt = r.js(f, 'receipt.json')
                assert receipt['rc'] == receipt['Optimize'] == 0 and receipt['pe_sha'] == build['pe_sha']
                assert r.js(f, 'native_metadata.json')['Optimize'] == 0
                assert r.js(f, 'build.json')['canonical_sha256'] == f['original.lp']
                measured(local(receipt['argv'][1]), receipt['input_sha'])
                stats['reference'] += 1
                continue
            if run.startswith('dry_'):
                assert r.js(f, 'receipt.json')['rc'] == r.js(f, 'result.json')['Optimize'] == 0
                stats['exports'] += 1
                continue
            try:
                x, end, j = validate_job(r, ver, run, f, m, build)
                stack.append((end['started_epoch'], end['ended_epoch'], ver, x['position']))
                jobs[x['position']] = run
                item = dict(run=run, stage=x['stage'], version=ver, block=x['block'], role=x['role'],
                            seed=x['seed'], arm=x['arm'], cap=x['cap'], outer=end['outer_s'])
                if x['stage'] == 'II':
                    queries = query_batch(r, f, x, j, lp_history)
                    if ver == 'II':
                        instance = Physical(x)
                        work = list(scan(r, f, x, queries, details))
                        for scope in sorted({z['domain'] for z in work}):
                            census = independent_census(r, f, instance, scope)
                            for family, vals in census.items():
                                if family.endswith('all'):
                                    stats[family + '_rows'] += len(vals)
                                    stats[family + '_hits'] += sum(w > 1e-6 for w in vals)
                                else:
                                    exposure = next(z for z in work if z['domain']==scope and z['family']==family)
                                    assert exposure['rows'] == len(vals) and exposure['raw_hits'] == sum(w > 1e-6 for w in vals)
                                    same(max([0.]+vals), exposure['max_raw'], 1e-8)
                        exposures.extend(work)
                        stats['scopes'] += len(x['scopes'])
                        stats['repeat'] += sum(int(a['recheck']) for a in queries)
                        stats['infeasible_calls'] += sum(a['status'] == '3' for a in queries)
                    item.update(status='DIAGNOSTIC', LP=len(queries), MIP=0,
                                Work=sum(float(a['Work']) for a in queries), nodes=0, production=j['elapsed'])
                else:
                    outcome, details[run] = endpoints(r, f, x, j, end, stops, points, stats)
                    item.update(outcome)
                positions.append(item)
            except Exception as exc:
                exc.add_note(run)
                raise
        assert jobs == {a['position']: a['run_id'] for a in m['positions']}
    stack.sort()
    assert all(a[1] <= b[0] for a, b in pairwise(stack))
    for v in r.files:
        assert [p for _, _, ver, p in stack if v == ver] == list(range(1, 1+sum(z['version'] == v for z in positions)))
    assert all(sum(z['cap'] for z in positions if z['stage'] == k) <= val for k, val in LIMITS.items())
    return positions, details, stops, points, exposures, stats


def direction(value, threshold):
    return '+' if value > threshold else '-' if value < -threshold else '='


def pair_rows(r, positions, details, stops):
    groups = defaultdict(dict)
    targets_by_run = {s['run']: s for s in stops}
    for z in positions:
        if z['stage'] != 'II':
            group = groups[z['stage'], z['block']]
            assert z['arm'] not in group
            group[z['arm']] = z
    for (stage, block), group in groups.items():
        if 'P' in group:
            comparisons = [('S', 'B'), ('B', 'P'), ('S', 'P')]
            comparisons.extend((a, b) for a, b in [('E', 'B'), ('PS', 'P')] if a in group)
        elif 'C' in group:
            comparisons = [(a, 'C') for a in group if a != 'C']
            if 'flat' in group:
                comparisons.append(('flat', 'root'))
            if 'G1+Q1' in group:
                comparisons.extend([('G1+Q1', 'G1'), ('G1+Q1', 'Q1')])
        else:
            comparisons = [(a, 'B') for a in group if a != 'B']
        for a, b in comparisons:
            t, u = group[a], group[b]
            left, right = details[t['run']], details[u['run']]
            assert all(left['x'][k] == right['x'][k] for k in ('role', 'seed', 'input_sha256', 'T', 'pe_sha', 'dll_sha', 'cap'))
            assert left['phy'].lam == right['phy'].lam
            delta = max(1e-6, .001 * abs(u['U']))
            du, dl = t['U'] - u['U'], t['L'] - u['L']
            gap = max(0., t['U'] - t['L']) - max(0., u['U'] - u['L'])
            tp, to = None, None
            if t['status'] == u['status'] == 'CERT':
                same(t['U'], u['U'], CLOSE)
                tp, to = t['production'] - u['production'], t['outer'] - u['outer']
                verdict = 'time' + direction(-to, max(2., .1 * u['outer']))
                assert verdict == 'time' + direction(-tp, max(2., .1 * u['production']))
            elif t['status'] == u['status'] == 'OPEN':
                verdict = ''.join(direction(z, delta) for z in (-du, dl, -gap))
            else:
                verdict = 'CERT+' if t['status'] == 'CERT' else 'CERT-'
            # Prefix of paid request identities. A shadow crossing itself is a separate event.
            prefix, A, B = 0, left['req'], right['req']
            for e, h in zip(A, B):
                if any(e[k] != h[k] for k in ('leaf', 'kind', 'target', 'model_sha', 'epoch')):
                    break
                prefix += 1
            if A and B:
                assert left['stamps'][0][1] == right['stamps'][0][1]
            if a == 'E':
                e, h = targets_by_run[t['run']], targets_by_run[u['run']]
                assert all(e[k] == h[k] for k in ('target', 'U', 'at_nodes', 'at_work', 'pre_cutoff'))
                assert e['at_nodes'] == 0 and prefix == len(A)
            if a == 'root':
                assert prefix == 1 and len(A) == 2 and A[1]['kind'] == 'terminal' and B[1]['kind'] == 'LP'
                assert left['ret'][0]['lp_obj'] == right['ret'][0]['lp_obj']
                if B[-1]['leaf'] == 'L0':
                    def start_sha(z):
                        f = r.files[z['version']][z['run']]
                        return f['external/native_logs/L0_terminal_mip.gurobi.log.round68.start.values.csv']
                    assert start_sha(t) == start_sha(u)
            if a in ('A', 'D', 'N', 'R') and t['role'] == 'PB-C50-S':
                assert (prefix == 8 == len(A) if a == 'R' else prefix == 7 and A[7]['kind'] == 'LP')
                assert B[7]['kind'] == 'target' and B[7]['target'] == B[7]['strict_higher']
            yield dict(stage=stage, block=block, candidate=t['run'], reference=u['run'],
                       du=du, dl=dl, dgap=gap, dprod=tp, douter=to, decision=verdict,
                       common_calls=prefix if A and B else None)


def run(cache, out):
    from snapshots import dual_check
    out.mkdir(parents=True, exist_ok=True)
    reader = Reader(cache)
    jobs, details, stops, checkpoints, exposures, stats = collect(reader)
    pairs = list(pair_rows(reader, jobs, details, stops))
    floors = dual_check(reader, exposures)
    for name, data in [('jobs', jobs), ('targets', stops), ('checkpoints', checkpoints),
                       ('pairs', pairs), ('exposures', exposures), ('floors', floors)]:
        write(out / (name + '.csv'), data)
    counts = dict(archives=dict(sum(map(Counter, reader.stats.values()), Counter())), checks=stats)
    for stage in LIMITS:
        group = [j for j in jobs if j['stage'] == stage]
        counts[stage] = dict(jobs=len(group), status=Counter(j['status'] for j in group),
                             **{k: sum(z[k] for z in group) for k in ('cap', 'outer', 'LP', 'MIP')})
    counts['pairs'] = len(pairs)
    counts['checkpoints'] = len(checkpoints)
    counts['support'] = Counter(z['family'] for z in floors if z['over_mother'] is not None and z['over_mother'] > 1e-6)
    (out / 'derived.json').write_text(json.dumps(counts, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(counts, indent=2))


if __name__ == '__main__':
    import sys
    assert __debug__, 'Do not use Python -O'
    run(Path(sys.argv[1]), Path(sys.argv[2]))
