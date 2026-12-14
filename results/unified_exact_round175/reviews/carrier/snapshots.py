"""Independent activity readback on the original optimal vectors and printed LP rows."""
import math
import re


def numer(a, b, tol=1e-10):
    assert abs(a - b) < tol, (a, b)


def terms(expr):
    sign = 1.
    words = iter(expr.split())
    for token in words:
        if token in ['+', '-']:
            sign = 1. if token == '+' else -1.
        elif token[0].isalpha():
            yield token, sign
        else:
            yield next(words), sign * float(token)


def activity(line, vec):
    name, expr = line.decode('ascii').split(':')
    lhs, rhs = expr.split('<=')
    cols = list(terms(lhs))
    parts = [mult * vec[var] for var, mult in cols]
    excess = math.fsum(parts) - float(rhs)
    scale = max(1., abs(float(rhs)), math.fsum(map(abs, parts)))
    return excess, max(0., excess) / scale, name.strip(), len(cols)


def vector(r, f, key):
    return {p['name']: float(p['value']) for p in r.rows(f, key + '.csv')}


def lp(r, f, key):
    return r.data(f, key + '.lp').split(b'Minimize', 1)[1].split(b'Bounds', 1)


def query_batch(r, f, x, j, previous):
    rows = r.rows(f, 'queries.csv')
    assert j['gurobi'] == [13, 0, 2] and len(rows) == j['Optimize'] == r.text(f, 'console.log').count('Optimize ')
    assert j['elapsed'] < x['cap'] and not j.get('exhausted')
    dual = x['version'] == 'IIdual'
    params = dict(Threads=1, Seed=0, Presolve=-1, Method=-1, Cuts=-1, MIPFocus=0, MIPGap=0, MIPGapAbs=0,
                  FeasibilityTol=1e-6, OptimalityTol=1e-6, IntFeasTol=1e-5, NumStart=0, IsMIP=0)
    last = 0
    for i, a in enumerate(rows, 1):
        key = a['key']
        assert int(a['call']) == i and a['rc'] == '0' and a['status'] in ['2', '3']
        assert last < float(a['start_s']) < float(a['stop_s']) <= j['elapsed']
        last = float(a['stop_s'])
        numer(float(a['start_s']) + float(a['limit']), x['cap'] - 6, .003)
        if dual:
            plan = x['queries'][i-1]
            base = previous[plan['source_run']][plan['source_call']-1]
            assert key == plan['key'] == base['key'] and plan['model_sha'] == base['model_sha']
            assert a['status'] == base['status'] == '2' and all(a[k] == base[k] for k in ('columns', 'rows', 'nnz', 'fingerprint'))
            numer(float(a['objective']), float(base['objective']), 1e-7)
            assert key + '.pi.csv' in f and key + '.x.csv' in f
        else:
            assert a['model_sha'] == f[key + '.lp']
            assert all(float(a[k]) == z for k, z in params.items())
            if a['status'] == '2':
                assert f[key + '.csv'] == a['vector_sha']
            else:
                assert not a['vector_sha'] and not a['objective']
            if a['recheck'] == '1':
                first = rows[i-2]
                assert key == first['key'] + '_check'
                assert a['status'] == first['status'] and first['model_sha'] == a['model_sha']
                if a['objective']:
                    numer(float(a['objective']), float(first['objective']), 1e-7)
    previous[x['run_id']] = rows
    return rows


def scan(r, f, x, rows, source):
    by_key = {a['key']: a for a in rows}
    for plan in x['scopes']:
        domain = plan['id']
        prefix = domain + '_'
        mother = by_key[prefix + 'C']
        original = source[plan['source_run']]
        call = plan['source_call'] - 1
        req, reply = original['req'][call], original['ret'][call]
        assert req['kind'] == 'LP' and req['model_sha'] == plan['sha'] == mother['model_sha']
        assert req['leaf'] == plan['leaf'] and req['epoch'] == plan['epoch']
        assert (req['lo'], req['hi'], req['cutoff']) == (plan['lo'], plan['hi'], plan['c'])
        if mother['status'] == '3':
            assert reply['status'] == 'INFEASIBLE' and by_key[prefix + 'C_check']['status'] == '3'
            continue
        c = float(mother['objective'])
        numer(c, reply['lp_obj'])
        stock = vector(r, f, prefix + 'C')
        assert len(stock) == int(mother['columns'])
        original_lp, suffix = lp(r, f, prefix + 'C')
        obj = list(terms(original_lp.split(b'obj:', 1)[1].splitlines()[0].decode()))
        numer(math.fsum(coeff * stock[var] for var, coeff in obj), c)
        for family in ['G', 'Q', 'J', 'Jfull']:
            key = prefix + family
            row = by_key[key]
            assert row['status'] == '2' and row['columns'] == mother['columns']
            assert all(row[q] == mother[q] for q in ('lo', 'hi', 'c'))
            header, tail = lp(r, f, key)
            assert header.startswith(original_lp) and suffix == tail
            extra = header[len(original_lp):].splitlines()
            assert len(extra) == int(row['rows']) - int(mother['rows'])
            sides = [activity(line, stock) for line in extra]
            assert sum(s[3] for s in sides) == int(row['nnz']) - int(mother['nnz'])
            updated = vector(r, f, key)
            assert updated.keys() == stock.keys()
            new = float(row['objective'])
            numer(math.fsum(coeff * updated[var] for var, coeff in obj), new)
            assert max((activity(line, updated)[0] for line in extra), default=0) < 1e-6
            raw, _, strongest, _ = max(sides, default=(0, 0, '', 0))
            norm = max((s[1] for s in sides), default=0)
            if raw <= 1e-6:
                assert new <= c + 1e-6
            yield dict(role=x['role'], domain=domain, family=family, rows=len(sides),
                       raw_hits=sum(s[0] > 1e-6 for s in sides), norm_hits=sum(s[1] > 1e-8 for s in sides),
                       max_raw=max(raw, 0), max_norm=norm, row=strongest, base=c, new=new, gain=new-c,
                       repair=by_key[prefix + 'fixG']['status'] if family == 'G' else '')


# Every printed scalar denotes a binary64 value. Use integers at scale D,
# accumulating objective, reduced costs and primal residuals without rounding.
D = 1 << 256


def fixed(z):
    n, d = float(z).as_integer_ratio()
    assert D % d == 0
    return n * (D // d)


def exact_check(free, pi, repair=None):
    prefix, limits = free
    pre, body = prefix.decode('ascii').split('Subject To')
    box = {}
    for line in limits.decode('ascii').splitlines():
        if ' <= ' in line:
            lo, var, hi = line.strip().split(' <= ')
            box[var] = fixed(lo), fixed(hi)
    reduced = {var: fixed(a) * D for var, a in terms(pre.split('obj:')[1])}
    floor = violation = 0
    if repair:
        assert repair.keys() == box.keys()
        violation = max(max(lo-repair[var], repair[var]-hi, 0) * D for var, (lo, hi) in box.items())
    rows = body.strip().splitlines()
    assert len(rows) == len(pi)
    for line in rows:
        name, text = line.split(':')
        weight = pi[name.strip()]
        if not repair and not weight:
            continue
        expr, sign, rhs = text.rsplit(maxsplit=2)
        assert sign in ('=', '>=', '<=')
        if (sign == '<=' and weight > 0) or (sign == '>=' and weight < 0):
            weight = 0
        mul, b = fixed(weight), fixed(rhs)
        floor += b * mul * D
        residual = -b * D
        for var, value in terms(expr):
            coeff = fixed(value)
            reduced[var] = reduced.get(var, 0) - coeff * mul
            if repair:
                residual += repair[var] * coeff
        if repair:
            if sign in ('=', '<='):
                violation = max(violation, residual)
            if sign in ('=', '>='):
                violation = max(violation, -residual)
    for var, coeff in reduced.items():
        floor += coeff * box[var][int(coeff < 0)]
    return floor/(D**3), violation/(D**2) if repair else None


def dual_check(r, single):
    index = {(e['role'], e['domain'], e['family']): e for e in single}
    floors = []
    for run, f in r.files['IIdual'].items():
        x = r.js(f, 'invocation.json')
        for plan in x['queries']:
            key, role = plan['key'], x['role']
            snap, family = key.split('_')
            if family not in ['C', 'G', 'Q', 'J', 'Jfull']:
                continue
            data = r.files['II'][plan['source_run']]
            pi = vector(r, f, key + '.pi')
            repair, gain_floor = None, None
            if family == 'G' and index[role, snap, family]['repair'] == '2':
                base = vector(r, data, snap + '_C')
                trial = vector(r, data, snap + '_fixG')
                assert all(base[var] == trial[var] for var in base if not var.startswith('h_'))
                repair = {k: fixed(z) for k, z in trial.items()}
            lower, vio = exact_check(lp(r, data, key), pi, repair)
            if repair:
                assert vio < 1e-9
            if family != 'C':
                obs = index[role, snap, family]
                gain_floor = lower - obs['base']
                assert lower < obs['new'] + 1e-6
            floors.append(dict(role=role, domain=snap, family=family, floor=lower,
                               over_mother=gain_floor, repair_violation=vio))
    return floors


def independent_census(r, rec, phy, snap):
    """Re-enumerate from stock supports and physical distances, with no row manifest."""
    from collections import defaultdict
    from itertools import combinations
    point = vector(r, rec, snap + '_C')
    stations = range(1, phy.n+1)
    initial, target, xy = (phy.d[k] for k in ('initial','target','points'))
    support, pickup = defaultdict(dict), defaultdict(set)
    for col,value in point.items():
        if re.fullmatch(r'state_\d+_\d+',col):
            _, i, y = col.split('_')
            support[int(i)][int(y)] = value
    limits = r.text(rec, snap+'_C.lp').split('Bounds')[1].split('Generals')[0]
    for line in limits.splitlines():
        if ' <= p_' in line:
            _, name, right = line.split('<=')
            k, i = map(int,name.strip().split('_')[1:])
            if float(right) > 0 and min(support[i]) < initial[i]:
                pickup[k].add(i)
    dist = [[math.dist(x,y)/1.5 for x in xy] for y in xy]

    def donors(k, j, q):
        return {i for i in pickup[k] if i!=j and phy.q[k]>=q
                and dist[0][i]+dist[i][j]+dist[j][0]+120*q <= phy.T+1e-8}

    a = {k:[] for k in ('G','Q','J','Jfull','Gall','Qall','Jall')}
    B, D = sum(initial[1:]),sum(target[1:])
    returned = B - sum(point[f'Y_{j}'] for j in stations)
    for j in stations:
        weighted_h = sum(target[i]*point[f'h_{min(i,j)}_{max(i,j)}'] for i in stations if i!=j)
        excess = sum(abs(D*y/target[j]-B)*val for y,val in support[j].items()) - weighted_h - returned
        a['Gall'].append(excess)
        if min(support[j])*D < target[j]*B < max(support[j])*D:
            a['G'].append(excess)
        previous = None
        for q in range(1,max(support[j])-initial[j]+1):
            names = {f'p_{k}_{i}' for k in range(phy.m) for i in donors(k,j,q)}
            if q > 1:
                excess = sum((y-initial[j])*z for y,z in support[j].items() if y>=initial[j]+q) - sum(point[k] for k in names)
                a['Qall'].append(excess)
                if names != previous:
                    a['Q'].append(excess)
            previous = names
    for k in range(phy.m):
        supply = {j:donors(k,j,1) for j in stations}
        candidates = []
        for i,j in combinations(stations,2):
            union = supply[i] | supply[j]
            deficit = point[f'd_{k}_{i}'] + point[f'd_{k}_{j}'] - sum(point[f'p_{k}_{t}'] for t in union)
            a['Jall'].append(deficit)
            rank = len(supply[i] & supply[j])*len(pickup[k] - union)
            if max(support[i])>initial[i] and max(support[j])>initial[j] and rank:
                a['Jfull'].append(deficit)
                candidates.append((-rank,len(union),i,j,deficit))
        a['J'].extend(row[-1] for row in sorted(candidates)[:2*phy.n])
    return a
