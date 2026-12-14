"""Portable source, matrix and report capsule. Raw packs stay independently downloadable."""
import argparse
import ast
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

from round174_carrier import SECRET,local
from round175_plan import ROOT,OUT,git,read,write,sha

REL=OUT.relative_to(ROOT).as_posix()
MASTER='results/benchmark_tables/GI_TBC_vs_P_GRB_All_Tested_Instances.csv'
CORE=['src','include','tests','CMakeLists.txt','scripts/round175_build.ps1']


def digest(b):
    return hashlib.sha256(b).hexdigest()


def oid(b):
    return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()


def catalogue(ref,*paths):
    result={}
    for entry in git('ls-tree','-rz',ref,'--',*paths).split(b'\0'):
        if not entry:continue
        head,file=entry.split(b'\t',1)
        mode,kind,key=head.decode().split()
        assert mode in ('100644','100755') and kind=='blob',file
        result[file.decode()]=key
    return result


def blobs(keys):
    wanted=sorted(set(keys))
    assert wanted
    raw=subprocess.check_output(
        ['git','cat-file','--batch'],input=''.join(f'{k}\n' for k in wanted).encode(),cwd=ROOT)
    stream=io.BytesIO(raw)
    data={}
    for key in wanted:
        actual,t,n=stream.readline().decode().split()
        assert key==actual and t=='blob'
        b=stream.read(int(n))
        assert oid(b)==key and stream.read(1)==b'\n'
        data[key]=b
    assert not stream.read()
    return data


def imports(paths):
    available={Path(p).stem:p for p in paths if p.startswith('scripts/') and p.endswith('.py') and p.count('/')==1}
    wanted={k for k in available if k.startswith('round175_')}
    seen=set()
    while wanted:
        name=wanted.pop()
        seen.add(name)
        tree=ast.parse((ROOT/available[name]).read_text(encoding='utf-8-sig'))
        for node in ast.walk(tree):
            names=[node.module] if isinstance(node,ast.ImportFrom) else (
                [n.name for n in node.names] if isinstance(node,ast.Import) else [])
            wanted.update((set(names)&available.keys())-seen)
    return [available[n] for n in sorted(seen)]


def seal(ref,dest):
    assert git('rev-parse',ref+'^{commit}').decode().strip()==ref
    dest.mkdir(parents=True,exist_ok=False)
    names=catalogue(ref,REL,'scripts',*CORE,MASTER,'WORKSPACE_POLICY.md','docs/optimization_proofs.md')
    direct={p:k for p,k in names.items() if p.startswith(REL+'/artifacts/')}
    version_names=sorted(p.split('/')[-2] for p in direct if p.endswith('/manifest.json'))
    assert version_names
    current={p:k for p,k in names.items() if p not in direct and not p.startswith(REL+'/public/')
        and (not p.startswith('scripts/') or p.startswith('scripts/round175_'))}
    current.update({p:names[p] for p in imports(names)})
    roles={**read(OUT/'physical.json')['inputs'],**read(OUT/'IVscreen/extra_inputs.json')}
    for v in version_names:
        extra=OUT/v/'extra_inputs.json'
        if extra.exists():roles.update(read(extra))
    deps={item['input_path'] for item in roles.values()}
    deps.update(item['manifest'] for item in roles.values() if 'manifest' in item)
    deps.update(f'results/unified_exact_round{n}/matrix_frozen.json' for n in (137,171,174))
    deps.add('results/unified_exact_round174/build_manifest.json')
    deps.add('reference/hard_stress/V20_M3/manifest.csv')
    selections=read(OUT/'V/source_rows.json')['selections']
    deps.update(selections)
    sources=catalogue(ref,*sorted(deps))
    assert deps==set(sources),deps-set(sources)
    current.update(sources)
    versions={}
    for version in version_names:
        folder=OUT/version
        freeze=git('log','-1','--format=%H','--diff-filter=A',ref,'--',f'{REL}/{version}/matrix.json').decode().strip()
        matrix=read(folder/'matrix.json')
        build=read(folder/'build.json')
        source=build['source']
        assert len(freeze)==len(source)==40
        assert git('show',freeze+f':{REL}/{version}/matrix.json')==(folder/'matrix.json').read_bytes()
        source_files=catalogue(source,*CORE,'scripts/round175_dual.cpp')
        for path,tree in build.get('source_trees',{}).items():
            assert git('rev-parse',source+':'+path).decode().strip()==tree
        runners={p:k for p,k in catalogue(freeze,'scripts').items() if p.startswith('scripts/round175_') and p.endswith('.py')}
        versions[version]=dict(freeze=freeze,source=source,tree=source_files,launchers=runners,
            matrix_sha=sha(folder/'matrix.json'),build_sha=sha(folder/'build.json'),positions=len(matrix['positions']))
    ids=set(current.values())
    for v in versions.values():ids.update([*v['tree'].values(),*v['launchers'].values()])
    data=blobs(ids)
    for path,entry in selections.items():
        assert digest(data[current[path]])==entry['sha256']
    for p,key in current.items():
        if p.startswith(REL+'/') or p==MASTER or p.startswith('scripts/round175_'):
            assert data[key]==(ROOT/p).read_bytes(),p
    inputs={}
    for name,role in roles.items():
        p=role['input_path']
        b=data[current[p]]
        line_endings='git'
        if digest(b)!=role['input_sha256']:
            assert p.startswith('reference/hard_stress/') and b'\r' not in b
            b=b.replace(b'\n',b'\r\n')
            line_endings='CRLF'
        assert digest(b)==role['input_sha256'],p
        inputs[p]=dict(sha=digest(b),experimental_text=line_endings)
    archive=dest/'source_and_results.tar.xz'
    members={}
    with tarfile.open(archive,'x:xz',preset=3,format=tarfile.GNU_FORMAT) as tar:
        for key,body in data.items():
            if SECRET.search(body) or body.startswith(b'MZ'):
                raise ValueError('Review public source payload '+key)
            info=tarfile.TarInfo(key)
            info.size=len(body)
            tar.addfile(info,io.BytesIO(body))
            members[key]=dict(bytes=len(body),sha256=digest(body))
    assert archive.stat().st_size<95_000_000
    index=dict(content_commit=ref,layout='One payload per unique Git blob. The experiment manifests specify checkout line endings.',
               archive=archive.name,bytes=archive.stat().st_size,sha256=sha(archive),files=current,
               inputs=inputs,measured=versions,members=members,raw_files=direct)
    write(dest/'index.json',index)
    print('Source and result files',len(current),'versions',version_names,'archive',archive.stat().st_size,flush=True)


def extract(root,public):
    index=read(public/'index.json')
    archive=public/index['archive']
    assert archive.stat().st_size==index['bytes'] and sha(archive)==index['sha256']
    paths=defaultdict(list)
    for p,k in index['files'].items():paths[k].append(p)
    overlays={}
    for v in index['measured'].values():
        for label,ref in [('tree',v['source']),('launchers',v['freeze'])]:
            for p,k in v[label].items():
                if index['files'].get(p)!=k:overlays['_versions/'+ref+'/'+p]=k
    for p,k in overlays.items():paths[k].append(p)
    assert set(paths)==set(index['members'])
    seen=set()
    with tarfile.open(archive,'r|xz') as tar:
        for item in tar:
            assert item.isfile() and item.name in paths and item.name not in seen
            info=index['members'][item.name]
            assert item.size==info['bytes']
            data=tar.extractfile(item).read()
            assert digest(data)==info['sha256'] and oid(data)==item.name
            seen.add(item.name)
            for p in paths[item.name]:
                out=local(root,p)
                out.parent.mkdir(parents=True,exist_ok=True)
                b=data
                if index['inputs'].get(p,{}).get('experimental_text')=='CRLF':b=b.replace(b'\n',b'\r\n')
                if p in index['inputs']:assert digest(b)==index['inputs'][p]['sha']
                if out.exists():
                    assert out.is_file() and out.read_bytes()==b,p
                else:
                    with out.open('xb') as f:f.write(b)
    assert seen==set(index['members'])
    for version,definition in index['measured'].items():
        f=root/REL/version
        assert sha(f/'build.json')==definition['build_sha']
        assert sha(f/'matrix.json')==definition['matrix_sha']
        b=read(f/'build.json')
        assert b['source']==definition['source']
        if b.get('runner_sha'):
            script='round175_dual.py' if version=='IIdual' else 'round175_run.py'
            k=definition['launchers']['scripts/'+script]
            assert index['members'][k]['sha256']==b['runner_sha'],version
    return dict(files=len(index['files']),unique_blobs=len(seen),version_files=len(overlays),inputs=len(index['inputs']))


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('action',choices=['seal','extract'])
    a.add_argument('--ref')
    a.add_argument('--dest',type=Path,default=OUT/'public')
    a.add_argument('--root',type=Path)
    args=a.parse_args()
    if args.action=='seal':seal(args.ref,args.dest)
    else:print(extract(args.root,args.dest))
