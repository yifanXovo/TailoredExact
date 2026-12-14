"""Rebuild the original-B eligibility set from physical inputs in local Git objects."""
import ast
import csv
import io
import json
import os
import re
import subprocess
from functools import cache

from derive import REPO, ROOT, same, local, measured
from read_carrier import load, sha

BASE = 'c8461e46693335bee0221301b4596cc340bbc932'
DATA = 'a97d4c9621d2eb9e92a32d34ec92aa3c2c8308f1'
META = '26df770dfeaa8f7be191bfb31697fe68f4fbe3d6'
MASTER = 'results/benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv'
PREFIX = 'https://github.com/yifanXovo/TailoredExact/blob/'


@cache
def blob(revision, path):
    assert re.fullmatch('[a-f0-9]{40}', revision)
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0')
    return subprocess.check_output(['git', '-c', 'core.fsmonitor=false', 'cat-file', 'blob', revision + ':' + path],
                                   cwd=REPO, env=env)


def physical(raw):
    lines = raw.decode('utf-8-sig').splitlines()
    n, m, q = lines[0].split(maxsplit=2)
    fields = {k.strip(): ast.literal_eval(v.strip()) for s in lines[1:] if '=' in s and not s.startswith('distances')
              for k, v in [s.split('=', 1)]}
    return (int(n), int(m), tuple(ast.literal_eval(q)),
            *(tuple(fields[k]) for k in ('capacities', 'initial', 'target', 'weights')),
            tuple(map(tuple, fields['points'])))


def link(row):
    role = row[0]
    rev, s = row[-1].split('/blob/')[1].split('/results/')
    if not re.fullmatch('[a-f0-9]{40}', rev):
        # Six historic branch URLs refer to R163 inputs. Anchor them to the
        # inherited base tree rather than resolving a potentially moved branch.
        assert s.endswith('.txt') and s.startswith('unified_exact_round163/')
        rev = BASE
    if s.endswith('.txt'):
        s = s.split('/')[0] + '/input_manifest.json'
    j = json.loads(blob(rev, 'results/' + s))
    hits = [a for a in j.get('roles', []) if a['id'] == role]
    hits += [g['launch']['panel'] for g in j.get('groups', []) if g['launch']['panel']['id'] == role]
    if role in j.get('inputs', {}):
        hits.append(j['inputs'][role])
    assert hits and len({a['input_path'] for a in hits}) == 1
    return hits[0], rev


def key(row, data):
    assert int(row[1]) == data[0] and int(row[2]) == data[1]
    same(float(row[8]) / .15, float(row[9]))
    return data, 60, 60, 1.5, int(row[7]), float(row[8]), int(row[10]), int(row[13]), int(row[11])


def check_input(meta, revision):
    raw = blob(revision, meta['input_path'])
    if sha(raw) != meta['input_sha256']:
        assert meta['input_path'].startswith('reference/hard_stress/')
        assert sha(raw.replace(b'\n', b'\r\n')) == meta['input_sha256']
    data = physical(raw)
    assert tuple(meta['Q_vector']) == data[2] and meta['pickup_seconds'] == meta['drop_seconds'] == 60
    return data


def verify_new(row, jobs, run, paired, inputs, identity):
    b = jobs[run]
    assert row[0] == b['role'] and row[12] == '175' and row[11] == '1'
    assert key(row, check_input(inputs[row[0]], META)) == identity
    assert row[-2] == PREFIX + DATA + '/results/unified_exact_round175/' + b['version'] + '/tables/arms.csv'
    assert row[-1] == PREFIX + META + '/results/unified_exact_round175/benchmark_inputs.json'
    raw = blob(DATA, row[-2].split(DATA+'/')[1])
    linked = {a['run']: a for a in csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))}
    for j, label, name in [(14, 'B', run), (19, 'P', paired)]:
        status, seconds, gap, lower, upper = row[j:j+5]
        if not name:
            assert not any([seconds, gap, lower, upper]) and row[24] == 'N/A'
            continue
        x = jobs[name]
        assert label + '=' + name in row[25] and linked[name]['arm'] == label
        assert linked[name]['state'] == x['status']
        for k, a in [('U', upper), ('L', lower)]:
            same(float(a), float(x[k]))
            assert float(a) == float(linked[name][k])
        if x['status'] == 'CERT':
            assert not gap and float(seconds) == float(x['outer']) == float(linked[name]['cert_s'])
        else:
            assert not seconds
            same(float(gap), 100 * max(0, float(upper)-float(lower))/float(upper))


def verify_master(r, jobs):
    old = blob(BASE, MASTER)
    assert sha(old) == '84b20fb687e30c4658ac9449ef84feae39990d4e341eb64f85e188e3b35c6b2d'
    raw = (REPO / MASTER).read_bytes()
    assert raw.startswith(old)
    records = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
    assert len(records) == 149 and all(len(z) == 28 for z in records)
    identities, old_na = {}, set()
    for n, row in enumerate(records[1:136], 2):
        meta, rev = link(row)
        data = check_input(meta, rev)
        assert meta['T_seconds'] == int(row[7])
        # Prior sensitivity rows use their measured lambda, including half and twice base.
        assert float(row[8]) in {meta['lambda'] * k for k in (0.5, 1, 2)}
        identities[n] = key(row, data)
        if not row[23]:
            old_na.add(n)
    meta_path = 'results/unified_exact_round175/benchmark_inputs.json'
    mapped = blob(META, meta_path)
    assert mapped == (REPO / meta_path).read_bytes()
    inputs = json.loads(mapped)['inputs']
    raw_inputs = {name: check_input(z, META) for name, z in inputs.items()}
    selection = []
    for role, n in [('UC-B20-B',129),('R163-B20-B',163),('R171-B50-S-R',171)]:
        src = json.loads(blob(BASE, f'results/unified_exact_round{n}/input_manifest.json'))
        item = next(z for z in src['roles'] if z['id']==role)
        assert item['input_sha256'] == inputs[role]['input_sha256']
        selected = json.loads(blob(BASE, item['selection_path']))
        selection.append(set(selected['selected_source_station_row_indices']))
    c, d, e = selection
    assert (len(c&d), len(c&e), len(d&e)) == (17,15,16)
    for run, job in jobs.items():
        if job['stage'] == 'II':
            continue
        x = r.js(r.files[job['version']][run], 'invocation.json')
        q = inputs[x['role']]
        assert q['input_sha256'] == x['input_sha256'] and q['T_seconds'] == x['T']
        assert float.fromhex(q['lambda_binary64']) == float(x['effective_arguments']['--lambda'])
        assert q['speed'] == 1.5 and q['input_path'] == local(x['effective_arguments']['--input']).relative_to(REPO).as_posix()
    def start(job):
        return r.js(r.files[job['version']][job['run']], 'completion.json')['started_epoch']
    eligible = sorted([z for z in jobs.values() if z['arm'] == 'B'], key=start)
    admitted, decisions = {}, {}
    for b in eligible:
        role, run = b['role'], b['run']
        x = r.js(r.files[b['version']][run], 'invocation.json')
        args = x['effective_arguments']
        data = physical(measured(local(args['--input']), x['input_sha256']))
        assert data == raw_inputs[role]
        identity = data, 60, 60, 1.5, x['T'], float(args['--lambda']), x['seed'], x['cap'], 1
        exact = [i for i, k in identities.items() if k == identity]
        possible = [z['run'] for z in jobs.values() if z['version'] == b['version'] and z['block'] == b['block'] and z['arm'] == 'P']
        assert len(possible) <= 1
        paired = possible[0] if possible else None
        line = None
        if not exact and identity not in admitted:
            line = 137 + len(admitted)
            admitted[identity] = line
            verify_new(records[line-1], jobs, run, paired, inputs, identity)
        decisions[run] = dict(line=line, matched=exact, P=paired,
                              historical_without_P=[i for i in exact if i in old_na],
                              input_seen=[i for i, k in identities.items() if k[0] == data],
                              configuration_seen=[i for i, k in identities.items() if k[:6] == identity[:6]])
    assert len(admitted) == 13 and len(decisions) == 31
    audit = load(ROOT/'benchmark_reconciliation.json')
    assert audit['data_commit'] == DATA and audit['metadata_commit'] == META
    assert audit['metadata_sha'] == sha(mapped) and audit['current_sha'] == sha(raw)
    assert {z['run'] for z in audit['adjudications']} == set(decisions)
    for z in audit['adjudications']:
        assert all(z.get(k) == value for k, value in decisions[z['run']].items()), (z['run'], decisions[z['run']])
    n_input, n_cfg = [len({k[:n] for k in admitted} - {k[:n] for k in identities.values()}) for n in (1, 6)]
    paired = sum(bool(a['line'] and a['P']) for a in decisions.values())
    assert audit['new_physical_inputs'] == n_input == audit['new_configurations'] == n_cfg == 1
    assert audit['new_BP'] == paired == 12
    return dict(historical=len(identities), original_B=len(eligible), added=len(admitted),
                added_with_P=paired, new_inputs=n_input, new_configs=n_cfg, roles=len(inputs), sha256=sha(raw))
