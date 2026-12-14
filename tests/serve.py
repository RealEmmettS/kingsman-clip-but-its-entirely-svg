#!/usr/bin/env python3
"""Local-only QA server. Separate origins mimic GitHub's attachment and byte-range responses."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import argparse, json, mimetypes, re, socketserver, threading
ROOT=Path(__file__).resolve().parents[1]
MOV=ROOT/'media/Movies'
def file(name,fallback):
    path=ROOT/'media/Web'/name if name.startswith('Free Bird - ') else MOV/name
    return path if path.is_file() else fallback

def catalog(port):
    data={
        'landscape':{
            '4K':(file('Free Bird - 4K.mp4',MOV/'Kingsman - Free Bird - Rotoscope 4K.mp4'),3840,2160,'H.264'),
            '8K':(file('Free Bird - 8K.mp4',ROOT/'work/release/8K/00000.mp4'),7680,4320,'HEVC'),
            'HD':(ROOT/'media/Free Bird - SVG/Playback.mp4',1920,804,'H.264')},
        'portrait':{
            q:(file('Kingsman - Free Bird - Rotoscope '+q+' Portrait.mp4',ROOT/f'work/portrait-{q}-test/sample.mp4'),
               2160*scale,3840*scale,'H.264' if scale==1 else 'HEVC') for q,scale in [('4K',1),('8K',2)]}}
    paths={}; listing={}
    for mode,variants in data.items():
        listing[mode]={}
        for key,(p,w,h,codec) in variants.items():
            name=f'/{mode}-{key}.mp4'
            paths[name]=p
            listing[mode][key]={'url':f'http://127.0.0.1:{port}'+name,'bytes':p.stat().st_size if p.is_file() else 0,'width':w,'height':h,'codec':codec}
    return paths,listing

class Loopback(ThreadingHTTPServer):
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name,self.server_port=self.server_address

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def end_headers(self):
        if self.server.server_port != self.server.media_port:
            for header in self.server.site_headers:
                value = header['value']
                if header['key'].lower() == 'content-security-policy':
                    value = value.replace("media-src 'self'", f"media-src 'self' http://127.0.0.1:{self.server.media_port}")
                self.send_header(header['key'], value)
        super().end_headers()
    def do_HEAD(self): self.do_GET(True)
    def do_GET(self,head=False):
        try: self.respond(head)
        except (BrokenPipeError,ConnectionResetError): pass
    def respond(self,head):
        route=urlsplit(self.path).path
        paths,listing=catalog(self.server.media_port)
        movie=self.server.server_port==self.server.media_port
        if movie:
            p=paths.get(route)
            if p is None or not p.is_file(): return self.send_error(404)
        else:
            if route=='/media.js':
                data=('export const media = '+json.dumps(listing)).encode()
                self.send_response(200)
                self.send_header('Content-Type','text/javascript')
                self.send_header('Content-Length',str(len(data)))
                self.end_headers()
                if not head: self.wfile.write(data)
                return
            p=(ROOT/'docs'/(route.lstrip('/') or 'index.html')).resolve()
            if p.is_dir(): p=(p/'index.html').resolve()
            if not p.is_relative_to(ROOT/'docs') or not p.is_file(): return self.send_error(404)
        size=p.stat().st_size
        start=0; end=size-1
        tok=self.headers.get('Range','')
        if tok:
            match=re.fullmatch(r'bytes=(\d*)-(\d*)',tok)
            if not match: return self.send_error(416)
            low,high=match.groups()
            if low:
                start=int(low)
                if high: end=min(end,int(high))
            elif high: start=max(0,size-int(high))
            if start>end: return self.send_error(416)
        self.send_response(206 if tok else 200)
        if movie: self.send_header('Content-Disposition',f'attachment; filename="{route[1:]}"')
        kind=mimetypes.guess_type(p)[0] or 'application/octet-stream'
        self.send_header('Content-Type',self.server.media_type if movie else kind)
        self.send_header('Accept-Ranges','bytes')
        if tok:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        remain=end-start+1
        self.send_header('Content-Length',str(remain))
        self.end_headers()
        if head:return
        with p.open('rb') as f:
            f.seek(start)
            while remain:
                data=f.read(min(remain,256*1024))
                if not data: break
                self.wfile.write(data); remain-=len(data)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--port',type=int,default=8769)
    a.add_argument('--attachment',action='store_true',help='Serve MP4s with a generic download MIME type')
    args=a.parse_args()
    port=args.port
    rules=json.loads((ROOT/'vercel.json').read_text())['headers']
    site_headers=next(rule['headers'] for rule in rules if rule['source']=='/(.*)')
    sites=[]
    for current in [port+1,port]:
        http=Loopback(('127.0.0.1',current),Handler)
        http.media_port=port+1
        http.site_headers=site_headers
        http.media_type='application/octet-stream' if args.attachment else 'video/mp4'
        sites.append(http)
    threading.Thread(target=sites[0].serve_forever,daemon=True).start()
    print('http://127.0.0.1:'+str(port),flush=True)
    sites[1].serve_forever()
