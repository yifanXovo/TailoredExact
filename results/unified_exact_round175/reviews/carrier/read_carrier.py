"""Create a temporary, compressed *subset* from verified R175 tar members.

Python >=3.11, standard library. No extraction to paths named by a tar member.
Nothing in this module reads the authors' derived tables or runs solver code.
"""
import csv
import gzip
import hashlib
import io
import itertools
import json
import lzma
import re
import tarfile
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'artifacts'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def check_file(path, checksum):
    with path.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == checksum, path


def keep(path):
    if path.endswith('.lp'):
        return bool(re.search(r'^II/II_.*/d\d+_(C|G|Q|J|Jfull)\.lp$', path))
    if '/journal/' in path:
        return True
    if '/external/' in path and path.endswith(('global_bound_trace.csv', 'paper_tree_events.csv')):
        return False
    if path.endswith(('.start.values.csv', 'progress.csv', 'descent.csv', 'joint.csv')):
        return False
    return True


def get_block(folder, pack, entries, z):
    name = pack['name']
    file = folder / name
    check_file(file, pack['sha256'])
    assert file.stat().st_size == pack['bytes']
    sizes, expected, by_run, retain = {}, {}, defaultdict(dict), set()
    for run, _, path, size, digest, target in entries:
        assert path not in sizes and '..' not in path and not path.startswith('/')
        assert run in pack['runs'] and ('/' + run + '/' in path or not name.startswith('block'))
        sizes[path] = int(size)
        want = (int(size), digest)
        assert expected.setdefault(target, want) == want
        short = path.split('/', 2)[2]
        if not name.startswith('block'):
            short = short.split('/', 1)[-1]
        assert short not in by_run[run]
        by_run[run][short] = digest
        if keep(path):
            retain.add(target)
    assert set(by_run) == set(pack['runs'])
    assert len(expected) == pack['unique_payloads']
    data = {}
    with lzma.open(file, 'rb') as stream, tarfile.open(fileobj=io.BufferedReader(stream, 2**20), mode='r:') as tf:
        for obj in tf:
            assert obj.isfile() and obj.name in sizes
            raw = tf.extractfile(obj).read()
            digest = sha(raw)
            assert expected.pop(obj.name) == (len(raw), digest), obj.name
            if obj.name not in retain:
                continue
            if '/journal/' in obj.name:
                data[digest] = raw
            elif digest not in z.NameToInfo:
                z.writestr(digest, raw)
    assert not expected
    counts = {'members': len(sizes), 'bytes': sum(sizes.values()), 'archives': 1,
              'compressed_bytes': pack['bytes'], 'payloads': pack['unique_payloads'], 'journal_events': 0}
    for run, records in by_run.items():
        def event(n, ext):
            return data[records.pop(f'journal/event_{n}.{ext}')]
        parts = sum(key.startswith('journal/') for key in records)
        if parts:
            rows, last = [], -1
            assert parts % 2 == 0
            for n in range(1, parts // 2 + 1):
                raw, mark = event(n, 'json'), event(n, 'commit')
                tag, seq, timestamp, size, h = mark.split()
                assert tag == b'NEJ1' and int(seq) == n and int(size) == len(raw)
                assert sha(raw) == h.decode() and float(timestamp) >= last
                last = float(timestamp)
                rows.append(timestamp + b'\t' + raw.rstrip() + b'\n')
            counts['journal_events'] += len(rows)
            journal = b''.join(rows)
            records['journal'] = sha(journal)
            z.writestr(sha(journal), journal)
    return dict(by_run), counts


def prepare(path):
    assert __debug__, 'Do not use Python -O'
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=2) as z:
        for folder in sorted(ART.iterdir()):
            if not folder.is_dir():
                continue
            version = folder.name
            manifest = load(folder / 'manifest.json')
            assert version == manifest['version']
            check_file(ROOT / version / 'matrix.json', manifest['matrix_sha'])
            check_file(folder / 'members.csv.gz', manifest['index_sha'])
            packs = {p['name']: p for p in manifest['packs']}
            assert set(packs) == {p.name for p in folder.glob('*.tar.xz')}
            total, index = defaultdict(int), {}
            with gzip.open(folder / 'members.csv.gz', 'rt', encoding='utf-8-sig', newline='') as f:
                it = csv.reader(f)
                assert next(it) == ['run', 'pack', 'path', 'bytes', 'sha256', 'payload']
                for key, group in itertools.groupby(it, lambda row: row[1]):
                    block, counts = get_block(folder, packs.pop(key), group, z)
                    assert not set(index).intersection(block)
                    index.update(block)
                    for k, v in counts.items():
                        total[k] += v
            assert not packs and all(total[k] == manifest[k] for k in ('members', 'bytes'))
            z.writestr('index/' + version, json.dumps([index, total]))
            print(version, dict(total), flush=True)


class Reader:
    def __init__(self, path):
        self.z = zipfile.ZipFile(path)
        self.stats, self.files = {}, {}
        for name in self.z.namelist():
            if name.startswith('index/'):
                v = name[6:]
                self.files[v], self.stats[v] = json.loads(self.z.read(name))

    def data(self, rec, key):
        raw = self.z.read(rec[key])
        assert sha(raw) == rec[key]
        return raw

    def js(self, rec, key):
        return json.loads(self.data(rec, key))

    def text(self, rec, key):
        return self.data(rec, key).decode('utf-8-sig').replace('\r', '')

    def rows(self, rec, key):
        return list(csv.DictReader(io.StringIO(self.text(rec, key))))

    def events(self, rec):
        for seq, row in enumerate(self.data(rec, 'journal').splitlines(), 1):
            t, raw = row.split(b'\t', 1)
            body = json.loads(raw)
            assert seq == body['sequence']
            yield float(t), body


if __name__ == '__main__':
    import sys
    prepare(sys.argv[1])
