"""Lossless block-local deduplication, member hashes and empty-root unpacking."""
import argparse
import collections
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
import time

from round174_read import OUT, read, save, sha


ALLOWED={".log",".json",".jsonl",".csv",".lp",".txt",".commit"}
SECRET=re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|github_pat_[A-Za-z0-9_]{20,}|"
                  rb"gh[pousr]_[A-Za-z0-9]{25,}|(?i:WLSACCESSID|WLSSECRET|SERVERPASSWORD|SECRETACCESSKEY)\s*[=:]\s*\S+")
INDEX="raw_members.csv.gz"


def local(root,logical):
    name=PurePosixPath(logical)
    if not logical or "\\" in logical or ":" in logical or name.is_absolute() or ".." in name.parts:
        raise ValueError(f"Invalid member name {logical!r}")
    path=(root/Path(*name.parts)).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"Member escaped raw root {logical!r}")
    return path


def pack(raw,output):
    m=read(OUT/"matrix_frozen.json")
    output.mkdir(parents=True,exist_ok=False)
    tick=time.perf_counter()
    index=[]
    packs=[]
    blocks=collections.defaultdict(list)
    for p in m["positions"]:
        blocks[p["block"]].append(p["run_id"])
    for block,names in blocks.items():
        name=f"block_{block:02d}.tar.xz"
        path=output/name
        known={}
        with tarfile.open(path,"w:xz",preset=2) as tar:
            for run in names:
                directory=raw/run
                assert (directory/"completion.json").is_file()
                for file in sorted(directory.rglob("*")):
                    if not file.is_file():
                        continue
                    if file.is_symlink() or file.suffix.lower() not in ALLOWED:
                        raise ValueError(f"Unexpected raw member {file.name}")
                    data=file.read_bytes()
                    if b"\0" in data or data.startswith(b"MZ") or SECRET.search(data):
                        raise ValueError(f"Inspect unpublishable bytes in {file.name}")
                    logical=file.relative_to(raw).as_posix()
                    digest=hashlib.sha256(data).hexdigest()
                    if digest not in known:
                        known[digest]=logical
                        info=tarfile.TarInfo(logical)
                        info.size=len(data)
                        tar.addfile(info,io.BytesIO(data))
                    index.append((name,logical,len(data),digest,known[digest]))
        assert path.stat().st_size < 95_000_000, "Split this carrier before Git publication"
        packs.append(dict(name=name,bytes=path.stat().st_size,sha256=sha(path),unique_payloads=len(known),runs=names))
    with (output/INDEX).open("wb") as f,gzip.GzipFile(fileobj=f,mode="wb",mtime=0) as gz,io.TextIOWrapper(gz,encoding="utf-8",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(("pack","path","bytes","sha256","payload"))
        writer.writerows(index)
    manifest=dict(format="Round174 block-local tar.xz with exact member reconstruction by payload",
        packs=packs,index=INDEX,index_sha256=sha(output/INDEX),member_count=len(index),member_bytes=sum(x[2] for x in index),
        unique_payloads=sum(p["unique_payloads"] for p in packs),packed_bytes=sum(p["bytes"] for p in packs),
        scope="Only these 23 producer directories. Source, manifests and readers are separate Git files.",
        pack_s=time.perf_counter()-tick)
    save(output.parent/"raw_manifest.json",manifest)
    return manifest


def unpack(artifacts,raw):
    tick=time.perf_counter()
    manifest=read(artifacts.parent/"raw_manifest.json")
    assert sha(artifacts/manifest["index"])==manifest["index_sha256"]
    raw.mkdir(parents=True,exist_ok=True)
    if any(raw.iterdir()):
        raise ValueError("Verification requires an empty raw destination")
    with gzip.open(artifacts/manifest["index"],"rt",encoding="utf-8",newline="") as stream:
        rows=list(csv.DictReader(stream))
    assert len(rows)==manifest["member_count"]==len({r["path"] for r in rows})
    assert {r["pack"] for r in rows}=={p["name"] for p in manifest["packs"]}
    checked=0
    for p in manifest["packs"]:
        path=artifacts/p["name"]
        assert sha(path)==p["sha256"] and path.stat().st_size==p["bytes"]
        group=[r for r in rows if r["pack"]==p["name"]]
        primary={r["path"]:r for r in group if r["path"]==r["payload"]}
        seen=set()
        with tarfile.open(path,"r|xz") as tar:
            for member in tar:
                assert member.isfile() and member.name in primary and member.name not in seen
                r=primary[member.name]
                target=local(raw,member.name)
                assert member.size==int(r["bytes"])
                target.parent.mkdir(parents=True,exist_ok=True)
                with tar.extractfile(member) as source,target.open("xb") as dest:
                    shutil.copyfileobj(source,dest)
                assert sha(target)==r["sha256"]
                seen.add(member.name)
        assert len(seen)==len(primary)==p["unique_payloads"]
        for r in group:
            if r["path"]!=r["payload"]:
                original=primary[r["payload"]]
                assert (original["bytes"],original["sha256"])==(r["bytes"],r["sha256"])
                dest=local(raw,r["path"])
                dest.parent.mkdir(parents=True,exist_ok=True)
                if dest.exists():
                    raise ValueError("Duplicate destination "+r["path"])
                shutil.copyfile(local(raw,r["payload"]),dest)
                assert sha(dest)==r["sha256"]
            checked+=1
    assert checked==len(rows)
    return dict(verified_members=checked,verified_bytes=sum(int(r["bytes"]) for r in rows),
                unpack_and_hash_s=time.perf_counter()-tick)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("action",choices=["pack","unpack"])
    ap.add_argument("--raw",type=Path,required=True)
    ap.add_argument("--artifacts",type=Path,default=OUT/"artifacts")
    opts=ap.parse_args()
    answer=pack(opts.raw.resolve(),opts.artifacts) if opts.action=="pack" else unpack(opts.artifacts,opts.raw.resolve())
    print(json.dumps(answer,ensure_ascii=False))
