#!/usr/bin/env python3
"""Compare local manifests with GitHub's SHA-256 receipts, and optionally check public byte ranges."""
from pathlib import Path
from urllib.request import Request, urlopen
from contextlib import nullcontext
import argparse, json, subprocess, time
from restore import ROOT, REPO, TAG, BASE
def gh(*args):
    return json.loads(subprocess.check_output(['gh',*args],cwd=ROOT,text=True))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--public',action='store_true',help='Require a published release, public links and tag matching local HEAD')
    ap.add_argument('--report',type=Path)
    a=ap.parse_args()
    expected={}
    records={}
    for p in sorted((ROOT/'checks/release').glob('*.json')):
        d=json.loads(p.read_text())
        if d['repository']!=REPO or d['release']!=TAG: raise ValueError(p)
        if d.get('distribution')=='local':
            if p.stem!='16k' or d['assets']: raise ValueError('Unexpected local file')
            continue
        if d.get('file') and sum(asset['bytes'] for asset in d['assets'])!=d['bytes']: raise ValueError(p)
        records[p.stem]=d
        for item in d['assets']:
            if item['name'] in expected or item['bytes']>=2*1024**3: raise ValueError(item['name'])
            expected[item['name']]=item
    r=gh('release','view',TAG,'-R',REPO,'--json','tagName,isDraft,isPrerelease,databaseId,url')
    pages=gh('api','--paginate','--slurp',f'repos/{REPO}/releases/{r["databaseId"]}/assets?per_page=100')
    items={d['name']:d for page in pages for d in page}
    if set(items)!=set(expected): raise ValueError(sorted(set(items)^set(expected)))
    for name,e in expected.items():
        entry=items[name]
        if (entry['size'],entry.get('digest'),entry['state'])!=(e['bytes'],'sha256:'+e['sha256'],'uploaded'): raise ValueError(name)
    result={'release':TAG,'draft':r['isDraft'],'asset_count':len(items),'total_bytes':sum(e['bytes'] for e in expected.values()),'all_sha256_match':True}
    if a.public:
        commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        main=gh('api',f'repos/{REPO}/commits/main')['sha']
        tag=gh('api',f'repos/{REPO}/commits/{TAG}')['sha']
        if r['isDraft'] or r['isPrerelease'] or not main==tag==commit: raise ValueError('Check release and branches')
        result.update({'commit':commit,'public_url':r['url']})
        ranges={}
        types={}
        for key,d in records.items():
            offset=0
            with ((ROOT/d['file']).open('rb') if 'file' in d else nullcontext()) as f:
                for part in d['assets']:
                    name=part['name']
                    if items[name]['browser_download_url']!=BASE+name: raise ValueError(name)
                    local_archive=ROOT/'work/upload'/name
                    for pos in [0,part['bytes']-256]:
                        header={'Range':f'bytes={pos}-{pos+255}','Accept-Encoding':'identity','User-Agent':'Free-Bird-Verification/1'}
                        for attempt in range(4):
                            try:
                                with urlopen(Request(BASE+name,headers=header),timeout=50) as response:
                                    if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {pos}-{pos+255}/{part["bytes"]}':
                                        raise ValueError('Unexpected HTTP range for '+name)
                                    data=response.read(257)
                                    if len(data)!=256: raise ValueError('Short read '+name)
                                    if f is not None:
                                        f.seek(offset+pos)
                                        if f.read(256)!=data: raise ValueError('Byte mismatch '+name)
                                    elif key=='frames':
                                        if local_archive.is_file():
                                            with local_archive.open('rb') as z:
                                                z.seek(pos)
                                                if z.read(256)!=data: raise ValueError('ZIP mismatch '+name)
                                        # The published frame ZIPs have no comment or ZIP64 trailer.
                                        elif (data[:4] if not pos else data[-22:-18])!=(b'PK\x03\x04' if not pos else b'PK\x05\x06'):
                                            raise ValueError('Invalid archive boundary '+name)
                                    else:
                                        raise ValueError('Unknown asset '+name)
                                    if name.endswith('.mp4'):
                                        mime=response.headers.get_content_type()
                                        if mime not in ('video/mp4','application/octet-stream'):
                                            raise ValueError('Wrong media type '+name)
                                        if response.headers.get_content_disposition()!='attachment':
                                            raise ValueError('Expected a download attachment for '+name)
                                        types[name]=mime
                                break
                            except OSError:
                                if attempt==3: raise
                                time.sleep(2**attempt)
                    print('Verified ranges',name,flush=True)
                    ranges[name]=[0,part['bytes']-256]
                    offset+=part['bytes']
        result['public_range_checks']=len(ranges)*2
        result['mp4_mime_types']=types
    print(json.dumps(result,indent=2))
    if a.report:
        a.report.write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__': main()
