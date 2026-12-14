#!/usr/bin/env python3
"""Package the checked artwork and movies as independently verifiable GitHub assets."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import argparse, csv, hashlib, json, subprocess, time
ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT/'media'
PLAYER = MEDIA/'Free Bird - SVG'
DEST = ROOT/'work/upload'
REPORT = ROOT/'checks/release'
REPO = 'RealEmmettS/kingsman-clip-but-its-entirely-svg'
TAG = 'v1.0.0'
GROUPS = {
    'proof': (MEDIA/'Proof/Free Bird - SVG Proof.zip','Free-Bird-SVG-Proof.zip'),
    'silent': (MEDIA/'Proof/4K - Rebuilt from SVG without audio.mp4','Free-Bird-Silent-4K.mp4'),
    'doorway': (MEDIA/'Comparisons/Free Bird - Doorway Comparison.mp4','Doorway.mp4'),
    'stereo': (PLAYER/'Stereo.m4a','Stereo.m4a'),
    'surround': (PLAYER/'Surround.m4a','Surround.m4a'),
    'preview': (PLAYER/'Playback.mp4','Playback.mp4'),
}
for size in ('4K','8K','16K'):
    GROUPS[size.lower()] = (MEDIA/f'Movies/Kingsman - Free Bird - Rotoscope {size}.mp4',f'Free-Bird-{size}.mp4')
    if size != '16K':
        GROUPS[size.lower()+'-portrait'] = (MEDIA/f'Movies/Kingsman - Free Bird - Rotoscope {size} Portrait.mp4',f'Free-Bird-{size}-Portrait.mp4')
        GROUPS['web-'+size.lower()] = (MEDIA/f'Web/Free Bird - {size}.mp4',f'Free-Bird-Web-{size}.mp4')
LIMIT = 2 * 1024**3
PART_SIZE = 768 * 1024**2
N = 11023

def checksum(file):
    with file.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def log(*t):
    print(time.strftime('%H:%M:%S'),*t,flush=True)

def gh(*args):
    return subprocess.check_output(['gh',*args],cwd=ROOT, text=True)

def release():
    d=json.loads(gh('release','view',TAG,'-R',REPO,'--json','databaseId,isDraft,tagName'))
    pages=json.loads(gh('api','--paginate','--slurp',f'repos/{REPO}/releases/{d["databaseId"]}/assets?per_page=100'))
    d['assets']=[asset for page in pages for asset in page]
    if d['tagName']!=TAG: raise RuntimeError('Check the release tag')
    return d

def match(entry,info):
    return entry['size']==info['bytes'] and entry.get('digest')=='sha256:'+info['sha256'] and entry['state']=='uploaded'

def ensure(info,send,prepare):
    item=DEST/info['name']
    if info['bytes']>=LIMIT: raise ValueError('File exceeds the GitHub asset limit')
    if not send: return
    for attempt in range(6):
        try:
            d=release()
            existing=next((a for a in d['assets'] if a['name']==item.name),None)
            if existing:
                if match(existing,info):
                    log('verified',item.name,info['bytes'])
                    return
                raise RuntimeError(f'Unexpected remote bytes or incomplete asset for {item.name}')
            if not d['isDraft']: raise RuntimeError('Uploads require a draft release')
            if not item.exists() or checksum(item)!=info['sha256']:
                prepare(item)
            if not item.is_file() or item.stat().st_size!=info['bytes'] or checksum(item)!=info['sha256']:
                raise ValueError(f'Checksum failure: {item.name}')
            log('uploading',item.name,info['bytes'])
            gh('release','upload',TAG,str(item),'-R',REPO)
        except subprocess.CalledProcessError as e:
            if attempt >= 5: raise
            log('retry',item.name,e.returncode)
            time.sleep(3*(attempt+1))
    d=release()
    if not any(x['name']==item.name and match(x,info) for x in d['assets']): raise RuntimeError('Upload verification failed')

def package_file(name,source,target,send):
    size=source.stat().st_size
    parts=[]
    total=hashlib.sha256()
    offset=0
    with source.open('rb') as f:
        while offset<size:
            length=min((PART_SIZE if size>=LIMIT else size),size-offset)
            part=target+(f'.part{len(parts)+1:03d}' if size>=LIMIT else '')
            h=hashlib.sha256()
            for n in range(0,length,2**22):
                block=f.read(min(2**22,length-n))
                total.update(block)
                h.update(block)
            if f.tell()!=offset+length: raise EOFError(source)
            info={'name':part,'bytes':length,'sha256':h.hexdigest()}
            def prepare(p):
                with source.open('rb') as full,p.open('wb') as dest:
                    full.seek(offset)
                    for n in range(0,length,2**22):
                        dest.write(full.read(min(2**22,length-n)))
            ensure(info,send,prepare)
            parts.append(info)
            if send and len(parts) and size>=LIMIT: (DEST/part).unlink(missing_ok=True)
            offset+=length
    return {'file':str(source.relative_to(ROOT)),'bytes':size,'sha256':total.hexdigest(),'assets':parts}

def package_frames(send):
    with (PLAYER/'Checks/integrity.csv').open() as f: manifest=list(csv.DictReader(f))
    if len(manifest)!=N: raise RuntimeError('Invalid frame inventory')
    parts=[]
    for start in range(0,N,1000):
        stop=min(N,start+1000)
        target=DEST/f'Frames-{start:05d}-{stop-1:05d}.zip'
        def prepare(p):
            temp=p.with_suffix('.part')
            with ZipFile(temp,'w',ZIP_DEFLATED,compresslevel=2,allowZip64=False) as z:
                for i in range(start,stop):
                    name=f'{i:05d}.svg'
                    data=(PLAYER/'Frames'/name).read_bytes()
                    if hashlib.sha256(data).hexdigest()!=manifest[i]['sha256']: raise RuntimeError(name)
                    entry=ZipInfo(name,date_time=(2026,12,14,0,0,0))
                    entry.external_attr=0o100644<<16
                    z.writestr(entry,data,compress_type=ZIP_DEFLATED,compresslevel=2)
            temp.replace(p)
        if not target.exists(): prepare(target)
        with ZipFile(target) as z:
            if z.namelist()!=[f'{i:05d}.svg' for i in range(start,stop)]: raise ValueError(target)
            for i,entry in enumerate(z.infolist(),start):
                if hashlib.sha256(z.read(entry)).hexdigest()!=manifest[i]['sha256']: raise ValueError(entry.filename)
        info={'name':target.name,'bytes':target.stat().st_size,'sha256':checksum(target),'first':start,'last':stop-1}
        ensure(info,send,prepare)
        parts.append(info)
    return {'directory':str((PLAYER/'Frames').relative_to(ROOT)),'count':N,'assets':parts}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--upload',action='store_true',help='Send missing objects to the draft and check GitHub SHA-256 values')
    p.add_argument('groups',nargs='+',choices=[*GROUPS,'frames'])
    args=p.parse_args()
    REPORT.mkdir(parents=True,exist_ok=True)
    DEST.mkdir(parents=True,exist_ok=True)
    for key in args.groups:
        if key=='16k':
            movie=GROUPS[key][0]
            data=dict(file=str(movie.relative_to(ROOT)), bytes=movie.stat().st_size,
                      sha256=checksum(movie), assets=[], distribution='local')
        else:
            data=package_frames(args.upload) if key=='frames' else package_file(key,*GROUPS[key],args.upload)
        path=REPORT/(key+'.json')
        report=json.dumps({'repository':REPO,'release':TAG,**data},indent=2)+'\n'
        if path.exists() and path.read_text()!=report: raise ValueError(f'Existing manifest differs for {key}')
        path.write_text(report)
        log('finished',key)
if __name__=='__main__': main()
