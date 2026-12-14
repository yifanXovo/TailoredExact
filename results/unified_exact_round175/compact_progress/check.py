"""Check the compact progress supplement against original I/V records. Python 3.11+."""
import csv
import gzip
import hashlib
import io
import json
import lzma
import tarfile
from collections import Counter, defaultdict
from pathlib import Path, PureWindowsPath

HERE = Path(__file__).resolve().parent
CORE = '0354fb59153f7ab860cd2b2d31baf466b6368683'
ORIGINALS = {
    'I': '4f8b26493cd457974dbfffdcc98f9393437557b6c7d6605781d5d1642fc1abe7',
    'V': '5687cd36339ba01496e3ac740334f566ecf28bd5c4fab62eb2cadabe0d003ad9',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def scan(path, checksum, selected=None):
    assert sha(path.read_bytes()) == checksum
    with lzma.open(path, 'rb') as stream, tarfile.open(fileobj=io.BufferedReader(stream, 2**20), mode='r:') as tf:
        for item in tf:
            assert item.isfile()
            if selected is None or item.name in selected:
                yield item.name, tf.extractfile(item).read()


def originals(version):
    root = HERE.parent
    folder = root/'artifacts'/version
    original = (folder/'manifest.json').read_bytes()
    assert sha(original) == ORIGINALS[version]
    manifest = json.loads(original)
    matrix = (root/version/'matrix.json').read_bytes()
    index = (folder/'members.csv.gz').read_bytes()
    assert sha(matrix) == manifest['matrix_sha'] and sha(index) == manifest['index_sha']
    jobs = {x['run_id']: x for x in json.loads(matrix)['positions'] if x['arm'] in ('P','PS')}
    needs = defaultdict(dict)
    for row in csv.DictReader(io.StringIO(gzip.decompress(index).decode('utf-8-sig'))):
        run = row['run']
        if run in jobs:
            path = row['path'].removeprefix(f'{version}/{run}/')
            if path.startswith('journal/') or path in ('result.json','completion.json','invocation.json'):
                needs[row['pack']][run, path] = row
    for pack in manifest['packs']:
        rows = needs.pop(pack['name'], {})
        if not rows:
            continue
        files = dict(scan(folder/pack['name'], pack['sha256'], {q['payload'] for q in rows.values()}))
        grouped = defaultdict(dict)
        for (run, path), q in rows.items():
            raw = files[q['payload']]
            assert len(raw) == int(q['bytes']) and sha(raw) == q['sha256']
            grouped[run][path] = raw
        for run, data in grouped.items():
            yield jobs.pop(run), data
    assert not jobs and not needs


def journal(data):
    t = 0.
    for n in range(1, 1 + len(data)//2):
        raw = data.pop(f'journal/event_{n}.json')
        label, seq, stamp, size, digest = data.pop(f'journal/event_{n}.commit').split()
        assert label == b'NEJ1' and int(seq) == n and int(size) == len(raw) and digest.decode() == sha(raw)
        assert t <= float(stamp)
        t = float(stamp)
        event = json.loads(raw)
        assert event['sequence'] == n
        yield t, event
    assert not data


def increases(samples):
    prev = None
    for t, v in samples:
        if prev is None or v > prev + 1e-12 * max(1, abs(prev)):
            yield t, v
            prev = v


def check(job, data, meta, raw):
    inv, done, result = (data.pop(k + '.json') for k in ('invocation','completion','result'))
    assert all(json.loads(inv)[k] == job[k] for k in ('version','run_id','arm','position','argv'))
    assert all(meta[k] == job[k] for k in ('version','arm','position'))
    done, z = json.loads(done), json.loads(result)
    assert done['rc'] == 0 and sha(result) == meta['result_sha'] == done['result_sha']
    assert done['invocation_sha'] == sha(inv) and z['gurobi_optimize_count'] == 1
    assert z['gurobi_progress_read_only_contract']
    assert PureWindowsPath(z['gurobi_progress_path']).as_posix() == meta['original']
    assert sha(raw) == meta['sha256'] and len(raw) == meta['bytes']
    events = list(journal(data))
    end, = [t for t, e in events if e['kind'] == 'returned']
    quality, = [e for _,e in events if e['kind'] == 'native_quality']
    assert quality['ObjBoundC'] == z['gurobi_obj_bound_c'] and quality['ObjVal'] == z['gurobi_obj_val']
    assert abs(min(e['objective'] for _,e in events if e['kind']=='witness') - z['upper_bound']) < 1e-12

    rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    assert len(rows) == meta['events'] == z['gurobi_progress_record_count']
    assert meta['callback_invocations'] == z['gurobi_progress_callback_invocations']
    assert rows[-1]['context'] == meta['last_context']
    time = lambda x: float(x['elapsed_runtime_seconds'])
    assert time(rows[0]) == meta['first_progress_s'] and time(rows[-1]) == meta['last_progress_s']
    prev_t = prev_w = 0.
    for n, row in enumerate(rows):
        assert int(row['event_sequence']) == n and prev_t <= time(row) <= done['outer_s']
        assert prev_w <= float(row['work']) <= z['gurobi_work']
        prev_t, prev_w = time(row), float(row['work'])
    final = rows.pop() if rows[-1]['context'] == 'solver_final' else None
    assert all(q['context']=='MIP' and q['callback_where']=='3' for q in rows)
    assert len(rows) <= meta['callback_invocations'] and time(rows[-1]) <= end
    assert bool(final) == (time(rows[-1]) + 1e-12 < z['gurobi_runtime'])
    if final:
        assert final['callback_where']=='-1' and time(final)==z['gurobi_runtime']
        for k, s in [('work','work'),('incumbent','obj_val'),('best_bound','obj_bound_c'),
                     ('processed_nodes','node_count'),('solution_count','solution_count')]:
            assert float(final[k]) == z['gurobi_'+s]
    assert next(time(q) for q in rows if q['incumbent_available']=='true') == z['gurobi_first_incumbent_time']
    assert abs(float(rows[-1]['incumbent']) - z['gurobi_obj_val']) < 1e-12
    sampled = list(increases((time(q), float(q['best_bound'])) for q in rows if q['best_bound_available']=='true'))
    changed = {t for t,v in sampled}
    best, last = None, -1.
    for q in rows:
        t = time(q)
        if q['incumbent_available'] == 'true':
            u = float(q['incumbent'])
            if best is None or u < best - 1e-12*max(1,abs(best)):
                changed.add(t)
            best = u if best is None else min(best,u)
        assert t in changed or t >= last + .1
        last = t
    bounds = [(t, e['native_bound']) for t,e in events if e['kind']=='bound' and t < end]
    assert sampled[-1][0] == z['gurobi_last_lower_bound_improvement_time']
    for (ts, x), (tj, y) in zip(sampled, increases(bounds), strict=True):
        assert x == y and ts <= tj
    if abs(z['upper_bound'] - z['gurobi_obj_val']) > 1e-8:
        print(job['run_id'], 'physical U minus Native ObjVal', z['upper_bound'] - z['gurobi_obj_val'])
    if not final:
        print(job['run_id'], 'ends at MIP, last seconds minus Runtime', time(rows[-1])-z['gurobi_runtime'],
              'returned bound minus sampled', z['gurobi_obj_bound_c']-float(rows[-1]['best_bound']))
    return Counter(files=1, MIP=len(rows), solver_final=int(bool(final)), callbacks=meta['callback_invocations'],
                   bytes=len(raw), sampled_increases=len(sampled), journal_bounds=len(bounds))


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    m = json.loads((HERE/'manifest.json').read_bytes())
    assert m['core'] == CORE
    files = {q['run']:q for q in m['files']}
    archive = HERE/m['archive']
    assert archive.stat().st_size == m['archive_bytes']
    samples = list(scan(archive,m['archive_sha']))
    contents = dict(samples)
    assert len(files) == len(contents) == len(samples) == len(m['files']) == m['members'] == 28
    assert len({q['original'] for q in files.values()}) == 28
    total = Counter()
    for v in ('I','V'):
        for job,data in originals(v):
            run = job['run_id']
            info = files.pop(run)
            assert info['member'] == f'{v}/{run}/gurobi.progress.csv'
            counts = check(job,data,info,contents.pop(info['member']))
            total.update(counts)
            total[v+'_'+job['arm']] += counts['MIP'] + counts['solver_final']
    assert not files and not contents and total['bytes'] == m['bytes']
    assert total['MIP'] + total['solver_final'] == m['events']
    print(json.dumps(total, indent=2))


if __name__ == '__main__':
    main()
