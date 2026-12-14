#!/usr/bin/env python3
"""Restore exact files from the matching release, with resumable downloads and SHA-256 checks."""
from pathlib import Path
import argparse, csv, hashlib, json, os, re, shutil, sys, tempfile, time
from http.client import IncompleteRead
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT/'work/restore'
REPO = 'RealEmmettS/kingsman-clip-but-its-entirely-svg'
TAG = 'v1.0.0'
BASE = f'https://github.com/{REPO}/releases/download/{TAG}/'
BLOCK = 1024*1024

def filehash(file):
    digest=hashlib.sha256()
    with file.open('rb') as src:
        for data in iter(lambda: src.read(4*BLOCK), b''): digest.update(data)
    return digest.hexdigest()

def valid(file,info):
    return file.is_file() and file.stat().st_size==int(info['bytes']) and filehash(file)==info['sha256']

def intact_or_missing(file,info):
    if file.is_symlink(): raise RuntimeError(f'Unexpected symlink: {file}')
    if file.exists():
        if not valid(file,info):
            raise RuntimeError(f'Stopping to preserve a modified file: {file}. Move it aside before restoring.')
        return True
    return False

def dest(relative):
    file=ROOT/relative
    if Path(relative).is_absolute() or not file.resolve().is_relative_to((ROOT/'media').resolve()):
        raise ValueError('Bad destination')
    return file

def install(file,temp):
    # Link first to avoid overwriting a file created between checking and installing it.
    os.link(temp,file)
    temp.unlink()

def download(info,offline=None):
    name=info['name']
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9.-]*',name): raise ValueError(name)
    if offline:
        file=offline/name
        if not valid(file,info): raise RuntimeError(f'Missing or damaged {file}')
        return file
    CACHE.mkdir(parents=True,exist_ok=True)
    path=CACHE/(name+'.part')
    if path.is_symlink(): raise RuntimeError(f'Unexpected symlink at {path}')
    if valid(path,info): return path
    for i in range(6):
        try:
            size=path.stat().st_size if path.is_file() else 0
            if size>=info['bytes']: path.unlink(); size=0
            print(f'Fetching {name} ({size:,} / {info["bytes"]:,} bytes)',flush=True)
            req=Request(BASE+quote(name),headers={'User-Agent':'Free-Bird-Restore/1','Accept-Encoding':'identity'})
            if size: req.add_header('Range',f'bytes={size}-')
            with urlopen(req,timeout=120) as r:
                if r.status==200: size=0
                elif r.status!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {size}-'):
                    raise OSError('Invalid byte range')
                with path.open('ab' if size else 'wb') as f: shutil.copyfileobj(r,f,BLOCK)
            if valid(path,info): return path
            raise OSError(f'Incomplete or mismatched asset {name}')
        except (OSError,EOFError,IncompleteRead) as e:
            if i==5: raise
            print('Retrying',name,'after',type(e).__name__,file=sys.stderr)
            time.sleep(2**i)
    raise RuntimeError(name)

def restore_file(record,offline,check):
    file=dest(record['file'])
    if intact_or_missing(file,record):
        print('Verified',file.relative_to(ROOT),flush=True)
        return
    if check: raise FileNotFoundError(file)
    if record.get('distribution')=='local':
        raise FileNotFoundError('16K is an offline extra. See agents.md for rendering instructions.')
    file.parent.mkdir(parents=True,exist_ok=True)
    CACHE.mkdir(parents=True,exist_ok=True)
    partial=CACHE/(record['sha256']+'.joining')
    if partial.is_symlink(): raise RuntimeError('Unsafe assembly path')
    with partial.open('wb') as out:
        for part in record['assets']:
            with download(part,offline).open('rb') as f: shutil.copyfileobj(f,out,BLOCK)
    if not valid(partial,record): raise RuntimeError(f'Reconstructed file does not match {file.name}')
    install(file,partial)
    if not offline:
        for part in record['assets']: (CACHE/(part['name']+'.part')).unlink(missing_ok=True)
    print('Restored',file.relative_to(ROOT),flush=True)

def restore_frames(record,offline,check):
    folder=dest(record['directory'])
    if not check: folder.mkdir(parents=True,exist_ok=True)
    with (folder.parent/'Checks/integrity.csv').open(newline='') as f: manifest=list(csv.DictReader(f))
    if len(manifest)!=record['count'] or [int(x['frame']) for x in manifest]!=list(range(11023)):
        raise ValueError('Incomplete integrity table')
    expected=0
    for group in record['assets']:
        if group['first']!=expected or group['last']<expected: raise ValueError('Missing or duplicate sequence')
        expected=group['last']+1
        files=[(folder/f'{i:05d}.svg',manifest[i]) for i in range(group['first'],expected)]
        missing=[(p,d) for p,d in files if not intact_or_missing(p,d)]
        if not missing:
            print('Verified',group['name'],flush=True)
            continue
        if check: raise FileNotFoundError(missing[0][0])
        archive=download(group,offline)
        with ZipFile(archive) as z:
            if z.namelist()!=[f.name for f,_ in files]: raise ValueError('Unexpected ZIP contents')
            for file,info in missing:
                if z.getinfo(file.name).file_size!=int(info['bytes']): raise ValueError(file.name)
                data=z.read(file.name)
                if hashlib.sha256(data).hexdigest()!=info['sha256']: raise ValueError(file.name)
                with tempfile.NamedTemporaryFile(dir=folder,prefix='.'+file.name+'-',suffix='.partial',delete=False) as out:
                    temp=Path(out.name)
                    out.write(data)
                try:
                    install(file,temp)
                finally:
                    temp.unlink(missing_ok=True)
        if not offline: archive.unlink()
        print('Restored',group['name'],flush=True)
    if expected!=len(manifest): raise ValueError('Missing end of sequence')

def main():
    releases={p.stem:p for p in sorted((ROOT/'checks/release').glob('*.json'))}
    bundles={'player':['frames','stereo','surround','preview'],'all':list(releases)}
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('items',nargs='+',choices=sorted([*releases,*bundles]),help='Choose an edition, the SVG player or all assets')
    p.add_argument('--from-directory',type=Path,help='Read previously downloaded release files')
    p.add_argument('--check',action='store_true',help='Check installed files without changing or fetching anything')
    args=p.parse_args()
    if 'all' in args.items and set(releases)!={'4k','8k','16k','frames','stereo','surround','preview',
                                              'web-4k','web-8k','4k-portrait','8k-portrait','doorway','silent','proof'}:
        raise RuntimeError('Incomplete set of release manifests. Restore checks/release from the same tag.')
    for key in dict.fromkeys(x for k in args.items for x in bundles.get(k,[k])):
        data=json.loads(releases[key].read_text())
        if (data['repository'],data['release'])!=(REPO,TAG): raise ValueError('Wrong release')
        if (data.get('distribution')=='local' and key not in args.items
                and not dest(data['file']).exists()):
            continue
        (restore_frames if key=='frames' else restore_file)(data,args.from_directory,args.check)
if __name__=='__main__': main()
