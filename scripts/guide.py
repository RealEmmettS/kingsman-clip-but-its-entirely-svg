"""Create a two-page index of the project and its reproducible proof for the delivery folder."""
from pathlib import Path
import hashlib, html, json, re
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'work/production'
SITE='https://kingsman-clip-but-its-entirely-svg.vercel.app/'
REPO='https://github.com/RealEmmettS/kingsman-clip-but-its-entirely-svg'
DEST.mkdir(parents=True,exist_ok=True)
target=DEST/'Start Here.pdf'
report=json.loads((ROOT/'checks/rebuild/result.json').read_text())
if (report['byte_identical_pictures']!=11023 or report['same_timing_and_flags']!=11023 or
        not report['same_configuration'] or report['release_video_sha256']!=report['rebuilt_video_sha256']):
    raise ValueError('The guide requires a complete verified rebuild.')
count='11,023 / 11,023'
digest=report['release_video_sha256']
cover=(ROOT/'docs/assets/02780.svg').read_text()
door=(ROOT/'media/Comparisons/09100.svg').read_text()
def image(svg,uid):
    return svg.replace(' id="',' id="'+uid+'-')
def link(url,text):
    return f'<a href="{html.escape(url)}">{html.escape(text)} <span>↗</span></a>'
def header(n):
    return f'<header><span>Kingsman in SVG</span><span>Free Bird&nbsp; &nbsp; / &nbsp; &nbsp;0{n}</span></header>'
def footer(n):
    return f'<footer><span>Free Bird &nbsp;·&nbsp; Kingsman: The Secret Service</span><span>{n} &nbsp; / &nbsp; 2</span></footer>'
def group(n,head,info):
    return f'<section><div class="num">{n:02}</div><div><h3>{html.escape(head)}</h3><p>{info}</p></div></section>'
css="""
@page { size: letter; margin:0 }
* { box-sizing:border-box }
body { margin:0; font:16px/1.42 "Helvetica Neue", Arial, sans-serif; color:#211b18; background:#f8f4e9; -webkit-print-color-adjust:exact }
.page { width:816px; height:1056px; padding:36px 52px 40px; position:relative; overflow:hidden }
.page+.page { break-before:page }
header,footer,.links,.artNote,.values { display:flex; justify-content:space-between; align-items:center }
header { padding-bottom:12px; border-bottom:1px solid #9d8d7b; text-transform:uppercase; font-weight:500; letter-spacing:.14em; font-size:12px }
footer { position:absolute; bottom:30px; left:52px; right:52px; padding-top:13px; font-size:12px; color:#655951; border-top:1px solid #9d8d7b }
h1,h2,h3,p { margin:0 }
h1,h2,h3,.value { font-family:Georgia,"Times New Roman",serif; font-weight:400 }
h1 { font-style:italic; line-height:1.04; font-size:73px; margin:14px 0 6px; letter-spacing:-.05em }
h1.proof { font-size:55px; margin:23px 0 16px }
h2 { font-size:26px; line-height:1.2; margin:20px 0 12px; letter-spacing:-.02em }
h3 { font-size:20px; margin-bottom:3px; line-height:1.25; letter-spacing:-.02em }
p { color:#4a423c }
.blurb { font-size:16px; margin:0 0 15px }
.art { width:712px; height:298.15px; background:#07090e; position:relative }
.art>svg,.outline,.outline>svg { width:100%;height:100%;display:block }
.outline { position:absolute; inset:0; clip-path:inset(0 0 0 49%) }
.outline path { fill:none; stroke:#f4c77d;stroke-width:3.1;stroke-linecap:round;stroke-linejoin:round }
.artNote { color:#6b5d52;font:12px/1.6 "SFMono-Regular",Menlo,monospace; margin-top:7px }
a { color:#774411; font-weight:550; text-decoration:none; border-bottom:1px solid #a07343 }
a span { font-size:.88em }
.links { margin:17px 0 0; padding-bottom:16px; border-bottom:1px solid #bfb09d }
.links a {font-size:16px}
.grid {display:grid;grid-template-columns:1fr 1fr;column-gap:32px;row-gap:12px}
section {display:flex;gap:13px}
.num {font:14px/1.6 Menlo,monospace; color:#956223 }
section p,.minor {font-size:14.5px; line-height:1.36}
.note {font-size:13px; color:#6b5d52; margin:14px 0 0}
.page:first-child h2 {margin:13px 0 8px}
.page:first-child .links {padding-bottom:11px;margin-top:11px}
.steps {display:flex;flex-direction:column;gap:11px}
.steps p {font-size:15px}
.values {align-items:flex-start; border-top:1px solid #bfb09d; border-bottom:1px solid #bfb09d; margin:20px 0 12px; padding:12px 0 13px }
.value {font-variant-numeric:tabular-nums;font-size:28px; color:#211b18;display:block;letter-spacing:-.025em;line-height:1.25}
.label {font-size:13px;color:#64564d}
.digest {font:13.5px/1.6 Menlo,monospace;letter-spacing:.012em;display:block;overflow-wrap:anywhere;margin-bottom:12px}
.smalllinks {display:flex;justify-content:space-between; margin-top:18px;font-size:14px}
"""
p1=f"""
<div class="page">
{header(1)}
<h1>Free Bird</h1>
<p class="blurb">The church sequence from <i>Kingsman: The Secret Service</i>, traced as 11,023 SVG drawings.</p>
<div class="art">{image(cover,'cover')}</div>
<div class="artNote"><span>02780.svg</span><span>7 min 39.75 s &nbsp;·&nbsp; 23.976 fps</span></div>
<div class="links">{link(SITE,'Watch the film')}{link(SITE+'proof/','Inspect the drawings')}{link(REPO+'/releases/tag/v1.0.0','Download the release')}</div>
<h2>Inside the Drive folder</h2>
<div class="grid">
{group(1,'Movies','4K, 8K and 16K landscape masters. Portrait keeps the whole shot on a dark 9:16 canvas. Start with 4K.')}
{group(2,'Editable SVGs and audio','Unzip <i>Free Bird - SVG.zip</i>. Open Frames for the drawings. Keep the folder intact to use the player.')}
{group(3,'Proof','The proof ZIP contains only drawings, code and records. A separate silent rebuild tests the 4K video track.')}
{group(4,'Web editions','Smaller 4K and 8K landscape MP4s. The portrait files are in Movies.')}
{group(5,'Code and documentation','Project source, website and checks. Read <i>README.md</i> first, then <i>agents.md</i> for the full process.')}
{group(6,'Reference and comparisons','The HDR source and labeled comparisons include live action. The SVG renders use BT.709 SDR.')}
</div>
<p class="note">The full-size MP4s retain both AAC tracks. The closing stereo inserts play through the front left and right of the 5.1 mix. 8K and 16K require HEVC support. The 16K file is intended for offline inspection.</p>
{footer(1)}
</div>"""
p2=f"""
<div class="page">
{header(2)}
<h1 class="proof">Inside one frame</h1>
<div class="art">{image(door,'left')}<div class="outline">{image(door,'right')}</div></div>
<div class="artNote"><span>09100.svg &nbsp;·&nbsp; 6:19.546</span><span>41 paths &nbsp;·&nbsp; 9,867 closed contours</span></div>
<h2>Three ways to check the artwork</h2>
<div class="steps">
<p><b>Take it apart.</b> Open the {link(SITE+'proof/','SVG inspector')}. Choose <b>Outlines</b>, then <b>Hide paths</b>. Only one solid rectangle remains. Drag the slider back to rebuild the light, color and fine detail.</p>
<p><b>See it move.</b> Open the {link(SITE+'proof/doorway-motion.svg','quarter-speed sample')} in a browser. It shows 24 consecutive drawings. Each picture uses its original filled paths. The file contains no images, scripts or video.</p>
<p><b>Check the whole film.</b> An independent XML reader examined every SVG. A separate render had no access to movie files. A byte comparison verified the compressed pictures and timestamps against the current 4K landscape master.</p>
</div>
<div class="values"><div class="label"><span class="value">11,023</span>Distinct drawings</div><div class="label"><span class="value">435,257</span>Filled paths</div><div class="label"><span class="value">0</span>Embedded images</div><div class="label"><span class="value">{count}</span>Identical H.264 pictures</div></div>
<p class="minor">SHA-256 of the compressed 4K picture data in decode order</p>
<code class="digest">{digest}</code>
<p class="minor">The source video guided the automated tracing. The drawings are vectors. The MP4 stores the rendered pixels. Its original soundtrack and file metadata are outside the picture comparison.</p>
<div class="smalllinks">{link(SITE+'proof/09100-layers.svg','Watch the layers')}{link(REPO+'/tree/v1.0.0/checks/rebuild','Repeat the test')}{link(SITE+'proof/check/','Check your movies')}</div>
{footer(2)}
</div>"""
with sync_playwright() as pw:
    b=pw.chromium.launch(channel='chrome',headless=True)
    page=b.new_page(viewport={'width':816,'height':1056})
    page.context.set_offline(True)
    page.set_content('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Free Bird · Project guide</title><style>'+css+'</style></head><body>'+p1+p2+'</body></html>')
    page.emulate_media(media='print')
    page.evaluate('()=>document.fonts.ready')
    gaps=page.evaluate("""()=>Array.from(document.querySelectorAll('.page'),p=>p.querySelector('footer').getBoundingClientRect().top-p.querySelector('footer').previousElementSibling.getBoundingClientRect().bottom)""")
    print('Space above footer',gaps)
    assert min(gaps)>4
    page.pdf(path=target,print_background=True,prefer_css_page_size=True,tagged=True)
    assert len(re.findall(br'/Type\s*/Page\b',target.read_bytes()))==2
    b.close()
print(target,target.stat().st_size,hashlib.sha256(target.read_bytes()).hexdigest())
