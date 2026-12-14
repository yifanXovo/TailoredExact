"""Byte-exact raw payloads grouped by stage and block. Rebuild from a clean root."""
import argparse
import collections
import csv
import gzip
import hashlib
import io
import json
import contextlib
import lzma
from pathlib import Path
import shutil
import tarfile
import time

from round174_carrier import ALLOWED, SECRET, local
from round175_plan import OUT, WORK, read, sha, write, utc


def inventory(raw,version):
    folder=OUT/version
    rows=read(folder/'matrix.json')['positions']
    groups=collections.defaultdict(list)
    for p in rows:
        path=Path(version)/p['run_id']
        if not (raw/path/'completion.json').exists():
            raise ValueError(f'Incomplete process {path}')
        groups[f"block_{p['block']:02d}"].append((p['run_id'],path))
    actual={p.name for p in (raw/version).iterdir() if p.is_dir()}
    assert actual=={p['run_id'] for p in rows}
    if version=='II':
        dry=raw/'qualification'/version
        expected={'two':1,**{p['role']:len(p['scopes']) for p in rows}}
        assert set(expected)=={p.name for p in dry.iterdir()}
        for name,count in expected.items():
            directory=dry/name
            result=read(directory/'result.json')
            receipt=read(directory/'receipt.json')
            assert result['Optimize']==0 and result['complete_scopes']==count
            assert receipt['rc']==0 and receipt['pe_sha']==read(folder/'build.json')['pe_sha']
            groups['exports'].append(('dry_'+name,directory.relative_to(raw)))
    refs=raw/'reference'/version
    if refs.is_dir():
        expected=read(folder/'references.json')['inputs']
        for name,binding in expected.items():
            path=refs/name
            assert {f.name:sha(f) for f in path.iterdir() if f.is_file()}==binding['members']
            groups['reference'].append(('ref_'+name,path.relative_to(raw)))
    return groups


@contextlib.contextmanager
def writer_for(path,version):
    if version=='II':
        # Retain complete model bytes. Nearby clean rewrites differ in a small row block.
        filters=[dict(id=lzma.FILTER_LZMA2,preset=3,dict_size=32*1024*1024)]
        with lzma.open(path,'xb',filters=filters) as stream, tarfile.open(
                fileobj=stream,mode='w|',format=tarfile.GNU_FORMAT) as out:
            yield out
    else:
        with tarfile.open(path,'x:xz',preset=2,format=tarfile.GNU_FORMAT) as out:
            yield out


def package(raw,version,root):
    tick=time.perf_counter()
    artifacts=root/'artifacts'/version
    artifacts.mkdir(parents=True,exist_ok=False)
    packs=[]
    size=count=0
    with (artifacts/'members.csv.gz').open('xb') as index, gzip.GzipFile(fileobj=index,mode='wb',mtime=0) as z, \
            io.TextIOWrapper(z,encoding='utf8',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['run','pack','path','bytes','sha256','payload'])
        for label,items in inventory(raw,version).items():
            cache={}
            path=artifacts/(label+'.tar.xz')
            with writer_for(path,version) as archive:
                for run,rel in items:
                    directory=raw/rel
                    for f in sorted(directory.rglob('*')):
                        if f.is_symlink() or getattr(f,'is_junction',lambda:False)():
                            raise ValueError(f'Nonregular member {f}')
                        if f.is_dir():
                            continue
                        assert f.is_file() and f.suffix.lower() in ALLOWED and f.resolve().is_relative_to(raw),f
                        data=f.read_bytes()
                        if b'\0' in data or data.startswith(b'MZ') or SECRET.search(data):
                            raise ValueError(f'Inspect unpublishable bytes in {f}')
                        logical=f.relative_to(raw).as_posix()
                        key=hashlib.sha256(data).hexdigest()
                        if key not in cache:
                            cache[key]=logical
                            info=tarfile.TarInfo(logical)
                            info.size=len(data)
                            archive.addfile(info,io.BytesIO(data))
                        writer.writerow([run,path.name,logical,len(data),key,cache[key]])
                        size+=len(data)
                        count+=1
            assert path.stat().st_size<95_000_000, 'Require smaller independently indexed chunks'
            packs.append(dict(name=path.name,bytes=path.stat().st_size,sha256=sha(path),
                unique_payloads=len(cache),runs=[n for n,_ in items]))
            print(version,label,count,flush=True)
    manifest=dict(utc=utc(),version=version,matrix_sha=sha(OUT/version/'matrix.json'),
        layout='block-local deterministic tar.xz. Copy a same-sha payload only within this block.',
        index_sha=sha(artifacts/'members.csv.gz'),members=count,bytes=size,packs=packs,
        package_s=time.perf_counter()-tick,packed_bytes=sum(f.stat().st_size for f in artifacts.iterdir()))
    write(artifacts/'manifest.json',manifest)
    return manifest


def unpack_one(artifacts,raw):
    tick=time.perf_counter()
    m=read(artifacts/'manifest.json')
    assert sha(artifacts/'members.csv.gz')==m['index_sha']
    assert sha(OUT/m['version']/'matrix.json')==m['matrix_sha']
    seen_all=set()
    total=0
    with gzip.open(artifacts/'members.csv.gz','rt',encoding='utf8',newline='') as stream:
        entries=iter(csv.DictReader(stream))
        row=next(entries,None)
        for pack in m['packs']:
            group=[]
            while row and row['pack']==pack['name']:
                assert row['path'] not in seen_all and row['run'] in pack['runs']
                seen_all.add(row['path'])
                group.append(row)
                total+=int(row['bytes'])
                row=next(entries,None)
            origin={r['path']:r for r in group if r['path']==r['payload']}
            assert len(origin)==pack['unique_payloads']
            path=local(artifacts,pack['name'])
            assert pack['bytes']==path.stat().st_size and sha(path)==pack['sha256']
            seen=set()
            with tarfile.open(path,'r|xz') as archive:
                for item in archive:
                    assert item.isfile() and item.name not in seen and item.name in origin
                    entry=origin[item.name]
                    assert item.size==int(entry['bytes'])
                    target=local(raw,item.name)
                    target.parent.mkdir(parents=True,exist_ok=True)
                    with archive.extractfile(item) as payload,target.open('xb') as dest:
                        shutil.copyfileobj(payload,dest)
                    assert sha(target)==entry['sha256']
                    seen.add(item.name)
            assert len(seen)==pack['unique_payloads']
            for entry in group:
                if entry['path']==entry['payload']:
                    continue
                source=origin[entry['payload']]
                assert all(source[key]==entry[key] for key in ('bytes','sha256'))
                dest=local(raw,entry['path'])
                dest.parent.mkdir(parents=True,exist_ok=True)
                with local(raw,entry['payload']).open('rb') as src,dest.open('xb') as out:
                    shutil.copyfileobj(src,out)
                assert sha(dest)==entry['sha256']
            print('Restored',pack['name'],len(group),flush=True)
        assert row is None and len(seen_all)==m['members'] and total==m['bytes']
    return dict(version=m['version'],verified_members=len(seen_all),verified_bytes=total,
                unpack_and_hash_s=time.perf_counter()-tick)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['pack','unpack'])
    parser.add_argument('versions',nargs='+')
    parser.add_argument('--root',type=Path,default=OUT)
    parser.add_argument('--raw',type=Path,required=True)
    args=parser.parse_args()
    raw=args.raw.resolve()
    if args.action=='unpack':
        raw.mkdir(parents=True,exist_ok=False)
        result=[unpack_one(args.root/'artifacts'/v,raw) for v in args.versions]
        write(raw.parent/'hash_verification.json',result)
        print(json.dumps(result))
    else:
        for version in args.versions:
            package(raw,version,args.root)
