#!/usr/bin/env python3
"""Reelzyn URL video downloader: any public video link.
Direct files, Drive/Dropbox, TikTok/Instagram/Facebook/Pinterest and other
public video pages. No login/cookies, no DRM/private bypass.
Own/permitted content only.
Run: .venv/bin/python app.py  -> http://localhost:8765

Environment:
  SITE_URL             Public base URL for canonical/sitemap/robots
                       (default: the live Railway URL).
  DMCA_CONTACT_EMAIL   Public takedown contact shown on /dmca when set.
  ANALYTICS_ID         Google Analytics measurement ID (G-XXXXXXX); the
                       gtag snippet is only injected when this is set.
"""
import binascii, html, io, ipaddress, json, os, re, socket, ssl, struct, subprocess, tempfile, mimetypes, time, zlib
from http.client import HTTPResponse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, urljoin, quote, unquote

ALLOWED = ("tiktok.com", "instagram.com", "facebook.com", "fb.watch", "pinterest.com", "pin.it")
YTDLP = os.path.join(os.path.dirname(__file__), ".venv/bin/yt-dlp")
if not os.path.exists(YTDLP):
    YTDLP = "yt-dlp"

SITE_URL = os.environ.get(
    "SITE_URL", "https://reelzyn.chigodz.com"
).rstrip("/")
DMCA_CONTACT_EMAIL = os.environ.get("DMCA_CONTACT_EMAIL", "").strip()
ANALYTICS_ID = os.environ.get("ANALYTICS_ID", "").strip()

FAVICON = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' "
    "viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='20' "
    "fill='%230aa37e'/%3E%3Cpolygon points='38,28 38,72 74,50' fill='white'/%3E%3C/svg%3E"
)

CSS = """*{box-sizing:border-box}html{min-height:100%}
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#fff;margin:0;padding:24px 18px 40px;line-height:1.55;min-height:100vh;
background:radial-gradient(900px 500px at 15% -5%,rgba(255,214,10,.35),transparent 60%),radial-gradient(800px 520px at 90% 0%,rgba(0,212,255,.32),transparent 60%),radial-gradient(700px 600px at 50% 110%,rgba(255,45,149,.28),transparent 60%),linear-gradient(160deg,#120826 0%,#1b0f3b 45%,#071a33 100%);background-attachment:fixed}
main{max-width:760px;margin:auto}h1{font-size:34px;line-height:1.15;margin:.2em 0}h2{margin-top:30px}
.brand{display:inline-flex;gap:8px;align-items:center;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.25);backdrop-filter:blur(8px);padding:7px 14px;border-radius:999px;font-weight:800;text-decoration:none;color:#fff}
.hero{position:relative;overflow:hidden;isolation:isolate;text-align:center;padding:38px 22px 30px;margin:18px 0 8px;border-radius:24px;background:linear-gradient(135deg,rgba(255,214,10,.22),rgba(255,45,149,.20) 55%,rgba(0,212,255,.22));border:1px solid rgba(255,255,255,.28);box-shadow:0 18px 50px rgba(0,0,0,.35);backdrop-filter:blur(10px)}
.hero>*{position:relative;z-index:1}.hero .threeui-dot-matrix{position:absolute;inset:0;width:100%;height:100%;z-index:0;pointer-events:none;opacity:.85}
@media(prefers-reduced-motion:reduce){.hero .threeui-dot-matrix{opacity:.45}button,.grid a{transition:none!important}}
.hero h1{font-size:clamp(38px,8vw,58px);margin:10px 0 8px;letter-spacing:-.5px}
.hero h1 span{background:linear-gradient(90deg,#ffd60a,#ff7ab6,#4dd8ff);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero p{font-size:18px;color:#f2efff;max-width:560px;margin:0 auto}
.badges{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin-top:18px}
.badges span{background:rgba(0,0,0,.28);border:1px solid rgba(255,255,255,.25);padding:6px 12px;border-radius:999px;font-size:14px;font-weight:600}
.card{background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.18);backdrop-filter:blur(10px);border-radius:18px;padding:20px;margin:16px 0;box-shadow:0 10px 30px rgba(0,0,0,.25)}
input,textarea,select{width:100%;padding:14px;border-radius:12px;border:2px solid transparent;font-size:16px;background:#fff;color:#111}
input:focus,textarea:focus,select:focus{outline:none;border-color:#ffd60a;box-shadow:0 0 0 4px rgba(255,214,10,.25)}
button{width:100%;padding:15px;margin-top:10px;border:0;border-radius:12px;background:linear-gradient(90deg,#ffd60a,#ff9f1a);color:#1a1200;font-weight:800;font-size:16px;cursor:pointer;box-shadow:0 8px 20px rgba(255,159,26,.35)}
button:hover{filter:brightness(1.06)}button:active{transform:translateY(1px)}
small{color:#d8d2f0}img{max-width:100%;border-radius:12px}a{color:#ffd60a}
footer{margin-top:34px;font-size:14px;text-align:center;background:rgba(0,0,0,.22);border:1px solid rgba(255,255,255,.14);border-radius:18px;padding:18px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.grid a{background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.16);padding:16px;border-radius:14px;text-decoration:none;color:#fff;font-weight:600}
.grid a:hover{background:rgba(255,255,255,.16);border-color:rgba(255,214,10,.6)}
label{display:block;margin:12px 0 4px}input[type=file]{background:#fff;color:#000}
@media(max-width:520px){.grid{grid-template-columns:1fr}.hero{padding:30px 16px 24px}}
/* Soft Light default + Dark toggle (Dec 22) */
:root{color-scheme:light}
body{color:#12312b;background:linear-gradient(180deg,#eef7f4,#f7fbf9 45%,#e8f3ef);background-attachment:fixed}
.site-header{display:flex;align-items:center;min-height:48px;margin:0 0 18px;padding-right:184px}
.brand{display:inline-flex;gap:10px;align-items:center;background:transparent;border:0;color:#12312b;box-shadow:none;padding:0;border-radius:0;font-size:25px;line-height:1;letter-spacing:-.5px}
.brand-mark{width:43px;height:43px;flex:0 0 43px;display:grid;place-items:center;border-radius:13px;background:linear-gradient(145deg,#0bb58d,#07856e);box-shadow:0 7px 18px rgba(10,163,126,.28)}
.brand-mark svg{width:18px;height:18px;display:block;margin-left:2px}
.hero{background:linear-gradient(135deg,#ffffff,#e6f4ef);border-color:#cfe5dd;box-shadow:0 18px 50px rgba(18,49,43,.12)}
.hero h1 span{background:linear-gradient(90deg,#0aa37e,#0b7f6e);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero p{color:#3d5a53}.badges span{background:#fff;border-color:#cfe5dd;color:#12312b}
.card{background:#fff;border-color:#d9eae3;box-shadow:0 10px 30px rgba(18,49,43,.08)}
input,textarea,select{background:#f4faf7;color:#12312b;border-color:#cfe5dd}
input:focus,textarea:focus,select:focus{border-color:#0aa37e;box-shadow:0 0 0 4px rgba(10,163,126,.18)}
button{background:linear-gradient(90deg,#0aa37e,#0b8f73);color:#fff;box-shadow:0 8px 20px rgba(10,163,126,.30)}
small{color:#5a726a}a{color:#0b7f6e}
footer{background:#fff;border-color:#d9eae3;color:#3d5a53}
.grid a{background:#fff;border-color:#d9eae3;color:#12312b;box-shadow:0 6px 18px rgba(18,49,43,.06)}
.grid a:hover{background:#eef7f4;border-color:#0aa37e}
#theme-toggle{position:fixed;top:22px;right:16px;z-index:99998;display:flex;gap:2px;max-width:calc(100vw - 32px);padding:4px;border-radius:999px;background:#fff;border:1px solid #d9eae3;box-shadow:0 8px 24px rgba(18,49,43,.13)}
#theme-toggle button{width:auto;margin:0;padding:7px 13px;border-radius:999px;background:transparent;color:#5a726a;box-shadow:none;font-size:14px;line-height:1.2;white-space:nowrap}
#theme-toggle button.active{background:#0aa37e;color:#fff}
@media(max-width:390px){.site-header{padding-right:164px}.brand{font-size:22px;gap:8px}.brand-mark{width:39px;height:39px;flex-basis:39px;border-radius:12px}#theme-toggle{right:12px}#theme-toggle button{padding:7px 10px;font-size:13px}}
html[data-theme=dark]{color-scheme:dark}
html[data-theme=dark] body{color:#eafff7;background:radial-gradient(900px 500px at 15% -5%,rgba(10,163,126,.28),transparent 60%),linear-gradient(160deg,#04120e,#07231c 55%,#03100c)}
html[data-theme=dark] .brand{background:transparent;border:0;color:#eafff7;box-shadow:none}
html[data-theme=dark] .hero{background:linear-gradient(135deg,#0a2a22,#04120e);border-color:rgba(255,255,255,.16)}
html[data-theme=dark] .hero h1{color:#fff}html[data-theme=dark] .hero h1 span{background:linear-gradient(90deg,#35d6ae,#7ff0d4);-webkit-background-clip:text;background-clip:text;color:transparent}
html[data-theme=dark] .hero p{color:#cfeee4}html[data-theme=dark] .badges span{background:rgba(0,0,0,.30);border-color:rgba(255,255,255,.18);color:#eafff7}
html[data-theme=dark] .card{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.14)}
html[data-theme=dark] input,html[data-theme=dark] textarea,html[data-theme=dark] select{background:#0a2a22;color:#eafff7;border-color:rgba(255,255,255,.18)}
html[data-theme=dark] small{color:#a9cabe}html[data-theme=dark] a{color:#35d6ae}
html[data-theme=dark] footer{background:rgba(0,0,0,.28);border-color:rgba(255,255,255,.12);color:#cfeee4}
html[data-theme=dark] .grid a{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.14);color:#eafff7}
html[data-theme=dark] #theme-toggle{background:#0a2a22;border-color:rgba(255,255,255,.20)}
html[data-theme=dark] #theme-toggle button{color:#a9cabe}
html[data-theme=dark] #theme-toggle button.active{background:#0aa37e;color:#fff}
"""

TOOL_JS = """<script>
function esc(s){let d=document.createElement('div');d.textContent=s||'';return d.innerHTML.replace(/"/g,'&quot;')}
let checkedUrl='',infoBusy=false,dlBusy=false;
async function info(){if(infoBusy)return;let v=u.value.trim();
 if(!v){out.textContent='❌ Paste any public video link first.';return}
 infoBusy=true;out.textContent='Loading…';
 try{
 let r=await fetch('/api/info',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:v})});
 let d=await r.json().catch(()=>({error:'Server error, try again'}));
 if(d.error){out.textContent='❌ '+d.error;return}
 checkedUrl=v;
 out.innerHTML=`<p><b>${esc(d.title)}</b> ${d.duration?'• '+esc(String(d.duration))+'s':''}</p>${d.thumbnail&&/^https:\\/\\//.test(d.thumbnail)?`<img src="${esc(d.thumbnail)}" alt="">`:''}
 <button onclick="dl()">Download MP4</button>`}
 catch(e){out.textContent='❌ Connection failed. Check your internet and try again.'}finally{infoBusy=false}}
async function dl(){if(dlBusy)return;
 if(u.value.trim()!==checkedUrl){out.textContent='Link changed — tap Get video again so we download the right video.';return}
 dlBusy=true;let started=false;
 try{if(window.chigodzAdGate&&!(await window.chigodzAdGate('download')))return;
 let url='/api/download?url='+encodeURIComponent(checkedUrl);
 let box=document.createElement('div');box.id='dl-progress';
 box.innerHTML='<p role=status style="font-weight:800;margin:14px 0 8px">⬇ Downloading… keep this page open</p>'
 +'<div aria-hidden=true style="height:8px;border-radius:99px;background:rgba(10,163,126,.18);overflow:hidden"><div style="height:100%;width:40%;border-radius:99px;background:#0aa37e;animation:dlslide 1.1s ease-in-out infinite alternate"></div></div>'
 +'<style>@keyframes dlslide{from{transform:translateX(-60%)}to{transform:translateX(210%)}}</style>'
 +'<div id=dl-ad style="visibility:hidden;height:0;text-align:center;margin:14px auto 4px;max-width:100%;overflow:hidden"><small style="display:block;margin-bottom:6px;letter-spacing:.14em;text-transform:uppercase;opacity:.65">Ad</small><div id=dl-ad-box style="display:grid;place-items:center;overflow:hidden"></div></div>'
 +'<p><small>Not started? <a href="'+url+'">Tap here to download</a></small></p>';
 out.appendChild(box);started=true;
 /* Mini ad under download progress (same 320 unit as gate/strip).
    Fire-and-forget: download starts now, ad never blocks it; slot
    stays hidden unless a real creative fills it (no bare AD hole). */
 try{let slot=box.querySelector('#dl-ad'),inner=box.querySelector('#dl-ad-box');
 window.atOptions={key:'c9a6057fb2e10a7c8bf5948ca635f963',format:'iframe',height:50,width:320,params:{}};
 let sc=document.createElement('script');sc.async=true;
 sc.src='https://bellnewyork.org/22/c9a6057fb2e10a7c8bf5948ca635f963';inner.appendChild(sc);
 let tries=0,iv=setInterval(function(){let f=inner.querySelector('iframe');
  if(inner.querySelector('a[href],img')||(f&&f.clientWidth>0&&f.clientHeight>0)){slot.style.visibility='visible';slot.style.height='auto';clearInterval(iv)}
  else if(++tries>40)clearInterval(iv)},300);}catch(e){}
 let fr=document.createElement('iframe');fr.style.display='none';fr.src=url;document.body.appendChild(fr);
 setTimeout(function(){dlBusy=false},4000)}catch(e){}finally{if(!started)dlBusy=false}}
</script>"""

# ThreeUI Community "DotMatrixBackground" shader, adapted to raw WebGL
# (no three.js / CDN dependency). MIT License, Copyright (c) 2026 Meng To,
# https://github.com/MengTo/threeui — permission notice in THIRD_PARTY below.
# Full MIT text: https://github.com/MengTo/threeui/blob/main/LICENSE
THREEUI_JS = """<script>
/* ThreeUI Community DotMatrixBackground (MIT, Copyright (c) 2026 Meng To,
   github.com/MengTo/threeui), adapted: raw WebGL, brand colours, reduced-motion. */
(function(){
var hero=document.querySelector('.hero');if(!hero)return;
var canvas=document.createElement('canvas');canvas.className='threeui-dot-matrix';
canvas.setAttribute('aria-hidden','true');hero.insertBefore(canvas,hero.firstChild);
var gl=canvas.getContext('webgl',{alpha:true,antialias:false});if(!gl)return;
var vs='attribute vec2 p;varying vec2 vUv;void main(){vUv=p*.5+.5;gl_Position=vec4(p,0.,1.);}';
var fs=['precision mediump float;uniform float uTime;uniform vec2 uResolution;uniform vec2 uMouse;varying vec2 vUv;',
'void main(){vec2 uv=gl_FragCoord.xy/uResolution.xy;float aspect=uResolution.x/uResolution.y;uv.x*=aspect;',
'uv+=uMouse*0.04;vec2 grid=fract(uv*42.0);vec2 id=floor(uv*42.0);float dist=length(grid-vec2(0.5));',
'float pulse=sin(uTime*0.4+id.x*0.05+id.y*0.05)*0.5+0.5;float radius=0.08+pulse*0.15;',
'float alpha=smoothstep(radius,radius-0.05,dist);vec2 center=vec2(0.5*aspect,0.5);',
'float depthFade=smoothstep(1.2,0.1,length(uv-center));',
'vec3 color=mix(vec3(0.0,0.85,1.0),vec3(1.0,0.45,0.75),vUv.x)*pulse;',
'gl_FragColor=vec4(color,alpha*depthFade*0.35);}'].join('');
function sh(t,s){var o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);return o;}
var pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,vs));
gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,fs));gl.linkProgram(pr);
if(!gl.getProgramParameter(pr,gl.LINK_STATUS))return;gl.useProgram(pr);
var buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);
gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
var loc=gl.getAttribLocation(pr,'p');gl.enableVertexAttribArray(loc);
gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);
var uT=gl.getUniformLocation(pr,'uTime'),uR=gl.getUniformLocation(pr,'uResolution'),
uM=gl.getUniformLocation(pr,'uMouse'),mx=0,my=0,tx=0,ty=0,frame=0,visible=true,start=performance.now();
var reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
function resize(){var r=hero.getBoundingClientRect(),d=Math.min(window.devicePixelRatio||1,1.5);
canvas.width=Math.max(1,Math.round(r.width*d));canvas.height=Math.max(1,Math.round(r.height*d));
gl.viewport(0,0,canvas.width,canvas.height);gl.uniform2f(uR,canvas.width,canvas.height);}
function draw(now){mx+=(tx-mx)*0.05;my+=(ty-my)*0.05;
gl.uniform1f(uT,reduced?2.0:(now-start)*0.001);gl.uniform2f(uM,mx,my);
gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
frame=(!reduced&&visible&&!document.hidden)?requestAnimationFrame(draw):0;}
hero.addEventListener('pointermove',function(e){var r=hero.getBoundingClientRect();
tx=((e.clientX-r.left)/Math.max(1,r.width))*2-1;
ty=-(((e.clientY-r.top)/Math.max(1,r.height))*2-1);},{passive:true});
if(window.ResizeObserver)new ResizeObserver(function(){resize();if(reduced)draw(0);}).observe(hero);
if(window.IntersectionObserver)new IntersectionObserver(function(es){visible=es[0].isIntersecting;
if(visible&&!frame&&!reduced)frame=requestAnimationFrame(draw);
if(!visible&&frame){cancelAnimationFrame(frame);frame=0;}}).observe(hero);
document.addEventListener('visibilitychange',function(){
if(!document.hidden&&visible&&!frame&&!reduced)frame=requestAnimationFrame(draw);});
resize();frame=requestAnimationFrame(draw);
})();
</script>"""


def analytics_html():
    """Inject GA gtag only when a valid measurement ID is configured."""
    if not re.fullmatch(r"G-[A-Z0-9]+", ANALYTICS_ID):
        return ""
    return (
        f"<script async src='https://www.googletagmanager.com/gtag/js?id={ANALYTICS_ID}'></script>"
        "<script>window.dataLayer=window.dataLayer||[];"
        "function gtag(){dataLayer.push(arguments)}gtag('js',new Date());"
        f"gtag('config','{ANALYTICS_ID}')</script>"
    )


def head(title, description, path, schema=None):
    canonical = SITE_URL + (path if path != "/" else "/")
    t, d = html.escape(title), html.escape(description, quote=True)
    schema_html = ""
    if schema:
        schema_html = (
            "<script type='application/ld+json'>"
            + json.dumps(schema)
            + "</script>"
        )
    return (
        "<!doctype html><html lang=en><head><meta charset=utf-8>"
        "<meta name='google-site-verification' content='4EYszrhSCv8a0m49iUaVsxBiacjyoePdc3a19VkK4TQ'>"
        "<meta name=viewport content='width=device-width,initial-scale=1'>"
        f"<title>{t}</title><meta name=description content='{d}'>"
        f"<link rel=canonical href='{canonical}'>"
        f"<link rel=icon href=\"{FAVICON}\">"
        "<link rel=manifest href=/manifest.webmanifest>"
        "<meta name=theme-color id=theme-color content='#eef7f4'>"
        "<meta name=mobile-web-app-capable content=yes>"
        "<meta name=apple-mobile-web-app-capable content=yes>"
        "<meta name=apple-mobile-web-app-status-bar-style content=black-translucent>"
        "<meta name=apple-mobile-web-app-title content=Reelzyn>"
        "<link rel=apple-touch-icon href=/icons/apple-touch-icon.png>"
        "<meta property='og:type' content='website'>"
        f"<meta property='og:title' content='{t}'>"
        f"<meta property='og:description' content='{d}'>"
        f"<meta property='og:url' content='{canonical}'>"
        "<meta name='twitter:card' content='summary'>"
        f"<meta name='twitter:title' content='{t}'>"
        f"<meta name='twitter:description' content='{d}'>"
        f"{analytics_html()}{schema_html}<script>(function(){{try{{var t=localStorage.getItem('chigodz-theme');if(t==='dark'||t==='light')document.documentElement.dataset.theme=t;}}catch(e){{}}}})();</script><style>{CSS}</style></head>"
    )


DISCLAIMER_SHORT = (
    "<p style='margin:12px 2px 0;font-size:13px;line-height:1.55'>"
    "💚 Please use Reelzyn for videos you own or have permission / campaign "
    "rights to download. Anyone who downloads copyrighted content without "
    "rights does so on their own responsibility — Chigodz and Reelzyn are "
    "not liable for misuse. Respect creators and platform terms. "
    "Rights holders: see our <a href=/dmca>DMCA page</a>.</p>"
)

DISCLAIMER_FULL = (
    "Reelzyn is a tool for downloading videos you own or have permission "
    "or campaign rights to use — for example your own posts, footage a "
    "brand gave you to clip, or content licensed for reuse. "
    "By using Reelzyn you confirm you have the right to download the "
    "content you submit. Anyone who downloads copyrighted content without "
    "the necessary rights does so solely on their own responsibility, and "
    "Chigodz and Reelzyn are not liable for misuse of the tool or for any "
    "claims arising from content a user chooses to download, save, repost "
    "or distribute. Please respect creators, copyright law and each "
    "platform's terms of service. Private, login-only, paywalled or "
    "DRM-protected content cannot be downloaded. Rights holders can "
    "request blocking or removal via our DMCA page. Service provided as-is."
)


AD_NATIVE_HTML = (
    "<div class=adslot style='text-align:center;margin:20px auto;max-width:100%;overflow:hidden'>"
    "<small style='display:block;margin-bottom:6px;letter-spacing:.14em;"
    "text-transform:uppercase;opacity:.65'>Ad</small>"
    '<script async fetchpriority="high" data-cfasync="false" src="https://bellnewyork.org/21/e48b52415ab03de6dab384923bd403df"></script>'
    '<div id="container-e48b52415ab03de6dab384923bd403df"></div></div>'
)


def tool_html(placeholder):
    return (
        "<div class=card><label for=u>Video link</label>"
        "<input id=u type=url inputmode=url autocomplete=off "
        "aria-label='Paste a public video link' "
        "onkeydown=\"if(event.key==='Enter')info()\" placeholder='"
        + html.escape(placeholder, quote=True)
        + "'><button onclick=info()>Get video</button><div id=out></div>"
        + DISCLAIMER_SHORT
        + "</div>"
        + AD_NATIVE_HTML
    )


ADS_HTML = (
    "<div class=adslot style='text-align:center;margin:20px auto;max-width:100%;overflow:hidden'>"
    "<small style='display:block;margin-bottom:6px;letter-spacing:.14em;"
    "text-transform:uppercase;opacity:.65'>Ad</small>"
    "<script>atOptions={'key':'0c548a8b6549bf00bc2d43262785b9c1','format':'iframe','height':250,'width':300,'params':{}};</script>"
    "<script src='https://bellnewyork.org/22/0c548a8b6549bf00bc2d43262785b9c1'></script></div>"
)

AD_STRIP_HTML = (
    "<div class=adslot style='text-align:center;margin:20px auto;max-width:100%;overflow:hidden'>"
    "<small style='display:block;margin-bottom:6px;letter-spacing:.14em;"
    "text-transform:uppercase;opacity:.65'>Ad</small>"
    "<script>atOptions={'key':'c9a6057fb2e10a7c8bf5948ca635f963','format':'iframe','height':50,'width':320,'params':{}};</script>"
    "<script src='https://bellnewyork.org/22/c9a6057fb2e10a7c8bf5948ca635f963'></script></div>"
)

PWA_HTML = '''<!-- PWA install -->
<div id="pwa-install" hidden style="position:fixed;left:16px;right:16px;bottom:16px;z-index:99999;max-width:430px;margin:auto;background:#151d27;color:#fff;border:1px solid #35d07f;border-radius:16px;padding:14px;font-family:system-ui,sans-serif;box-shadow:0 10px 35px rgba(0,0,0,.45);transform:translateY(140%);opacity:0;transition:transform .6s ease,opacity .6s ease">
<strong>Install Reelzyn</strong><div id="pwa-install-text" style="color:#b8c4d0;margin:6px 0 10px">Add it to your home screen like an app.</div>
<button id="pwa-install-btn" style="width:auto;background:#35d07f;color:#04120a;border:0;border-radius:999px;padding:10px 18px;font-weight:800">Install app</button>
<button id="pwa-install-close" aria-label="Close" style="width:auto;background:transparent;color:#fff;border:0;float:right;font-size:18px;padding:4px 8px;margin-top:0;box-shadow:none">×</button></div>
<script>
(function(){var deferred=null,box=document.getElementById('pwa-install'),btn=document.getElementById('pwa-install-btn'),txt=document.getElementById('pwa-install-text'),hideTimer=null,shown=false;
if('serviceWorker' in navigator){window.addEventListener('load',function(){navigator.serviceWorker.register('/sw.js').catch(function(){})})}
var standalone=window.matchMedia('(display-mode: standalone)').matches||window.navigator.standalone;
var dismissed=false;try{dismissed=!!localStorage.getItem('pwa-install-dismissed')}catch(e){}
if(standalone||dismissed)return;
function hideInstall(){if(hideTimer){clearTimeout(hideTimer);hideTimer=null}box.style.transform='translateY(140%)';box.style.opacity='0';setTimeout(function(){box.hidden=true},650)}
function showInstall(){if(shown||box.hidden===false)return;shown=true;box.hidden=false;requestAnimationFrame(function(){requestAnimationFrame(function(){box.style.transform='translateY(0)';box.style.opacity='1'})});hideTimer=setTimeout(hideInstall,5000)}
// Touching/focusing the popup cancels the auto-hide so it cannot slide
// away while the user is tapping Install or reading iOS instructions.
box.addEventListener('pointerdown',function(){if(hideTimer){clearTimeout(hideTimer);hideTimer=null}});
box.addEventListener('focusin',function(){if(hideTimer){clearTimeout(hideTimer);hideTimer=null}});
window.addEventListener('beforeinstallprompt',function(e){e.preventDefault();deferred=e;setTimeout(showInstall,45000)});
btn.addEventListener('click',function(){if(deferred){deferred.prompt();deferred.userChoice.then(function(){deferred=null;hideInstall()})}});
document.getElementById('pwa-install-close').addEventListener('click',function(){hideInstall();try{localStorage.setItem('pwa-install-dismissed','1')}catch(e){}});
window.addEventListener('appinstalled',function(){hideInstall()});
var ios=/iphone|ipad|ipod/i.test(navigator.userAgent);
if(ios){txt.textContent='Tap Share, then \u201cAdd to Home Screen\u201d.';btn.textContent='How to install';btn.addEventListener('click',function(){txt.textContent='In Safari: tap the Share button below, scroll, then tap \u201cAdd to Home Screen\u201d.'});setTimeout(showInstall,45000)}
})();
</script>
'''
BRAND_HTML = ("<header class=site-header><a class=brand href=/ aria-label='Reelzyn home'>"
              "<span class=brand-mark aria-hidden=true><svg viewBox='0 0 24 24' focusable=false>"
              "<path d='M7 4.5v15l13-7.5z' fill='#fff'/></svg></span><span>Reelzyn</span></a></header>")

THEME_HTML = """<div id=theme-toggle role=group aria-label='Colour mode'><button type=button data-theme-choice=light>☀ Light</button><button type=button data-theme-choice=dark>☾ Dark</button></div>
<script>(function(){var bs=document.querySelectorAll('[data-theme-choice]');function paint(){var d=document.documentElement.dataset.theme==='dark';bs.forEach(function(b){var on=(b.dataset.themeChoice==='dark')===d;b.classList.toggle('active',on);b.setAttribute('aria-pressed',on)});var m=document.getElementById('theme-color');if(m)m.content=d?'#04120e':'#eef7f4';}bs.forEach(function(b){b.addEventListener('click',function(){document.documentElement.dataset.theme=b.dataset.themeChoice;try{localStorage.setItem('chigodz-theme',b.dataset.themeChoice)}catch(e){}paint();})});paint();})();</script>"""

AD_GATE_HTML = '<script>\n/* Support-ad gate: a short ad before download/export, ONLY when a real\n   creative renders. No fill/blocker/slow network = continue anyway\n   (never trap the user). Frequency-capped: at most once per 30 minutes\n   and 3 times a day on this device. Skip opens after 5 seconds of a\n   filled ad; auto-continues at 10. No click is ever asked for. */\nwindow.chigodzAdGate=function(action){\n return new Promise(function(resolve){\n  var now=Date.now(), day=new Date().toDateString(), st={};\n  try{st=JSON.parse(localStorage.getItem(\'chigodz-support-ad\')||\'{}\')}catch(e){}\n  if(st.day!==day){st={day:day,count:0,last:0}}\n  if(now-(st.last||0)<30*60*1000||(st.count||0)>=3){resolve(true);return}\n  var done=false, filledAt=0, tick=null, wait=null;\n  var ov=document.createElement(\'div\');\n  ov.setAttribute(\'role\',\'dialog\');ov.setAttribute(\'aria-modal\',\'true\');\n  ov.setAttribute(\'aria-label\',\'Support Chigodz ad\');\n  ov.style.cssText=\'position:fixed;inset:0;z-index:100000;background:rgba(3,10,8,.72);display:grid;place-items:center;padding:16px;font-family:system-ui,sans-serif\';\n  ov.innerHTML=\'<div style="background:#fff;color:#10201a;border-radius:18px;max-width:430px;width:100%;max-height:92dvh;overflow:auto;padding:18px;text-align:center;box-shadow:0 18px 50px rgba(0,0,0,.4)">\'\n   +\'<div style="font-size:10.5px;font-weight:800;letter-spacing:.14em;color:#728397">AD</div>\'\n   +\'<h2 style="margin:6px 0 4px;font-size:19px">Support Chigodz</h2>\'\n   +\'<p style="margin:0 0 12px;font-size:13.5px;line-height:1.55;color:#43564d">Ads keep this tool free. Your \'+action+\' starts after this 10-second ad — or skip after 5 seconds.</p>\'\n   +\'<div id="cgGateAd" style="min-height:50px;display:grid;place-items:center;overflow:hidden;visibility:hidden"></div>\'\n   +\'<p id="cgGateStatus" role="status" style="margin:12px 0;font-size:13px;font-weight:700;color:#43564d">Loading ad…</p>\'\n   +\'<div style="display:flex;gap:10px;justify-content:center">\'\n   +\'<button id="cgGateCancel" type="button" style="padding:11px 18px;border-radius:999px;border:1px solid #cfdcd4;background:#fff;color:#10201a;font-weight:800;cursor:pointer">Cancel</button>\'\n   +\'<button id="cgGateSkip" type="button" disabled style="padding:11px 22px;border-radius:999px;border:0;background:#0aa37e;color:#fff;font-weight:800;cursor:pointer;opacity:.55">Please wait…</button>\'\n   +\'</div></div>\';\n  document.body.appendChild(ov);\n  var box=ov.querySelector(\'#cgGateAd\'), status=ov.querySelector(\'#cgGateStatus\'),\n      skip=ov.querySelector(\'#cgGateSkip\'), cancel=ov.querySelector(\'#cgGateCancel\');\n  window.atOptions={key:\'c9a6057fb2e10a7c8bf5948ca635f963\',format:\'iframe\',height:50,width:320,params:{}};\n  var s=document.createElement(\'script\'); s.async=true;\n  s.src=\'https://bellnewyork.org/22/c9a6057fb2e10a7c8bf5948ca635f963\'; box.appendChild(s);\n  function save(countIt){\n    st.last=Date.now(); if(countIt)st.count=(st.count||0)+1;\n    try{localStorage.setItem(\'chigodz-support-ad\',JSON.stringify(st))}catch(e){}\n  }\n  function finish(ok,countIt){\n    if(done)return; done=true;\n    clearInterval(tick); clearTimeout(wait);\n    ov.remove(); if(ok&&countIt)save(true); resolve(ok);\n  }\n  cancel.onclick=function(){finish(false,false)};\n  skip.onclick=function(){if(!skip.disabled)finish(true,true)};\n  ov.addEventListener(\'keydown\',function(e){if(e.key===\'Escape\')finish(false,false)});\n  skip.focus();\n  function isFilled(){\n    var f=box.querySelector(\'iframe\');\n    return !!(box.querySelector(\'a[href],img\')||(f&&f.clientWidth>0&&f.clientHeight>0)||\n      false);\n  }\n  wait=setTimeout(function(){\n    if(done||filledAt)return;\n    box.style.display=\'none\';status.textContent=\'No ad available — continuing…\';\n    setTimeout(function(){finish(true,false)},600);\n  },4000);\n  tick=setInterval(function(){\n    if(done)return;\n    if(!filledAt){\n      if(isFilled()){filledAt=Date.now();box.style.visibility=\'visible\';clearTimeout(wait);}\n      return;\n    }\n    if(document.hidden)return; // don\'t count down unseen\n    var elapsed=(Date.now()-filledAt)/1000;\n    var left=Math.max(0,Math.ceil(10-elapsed));\n    status.textContent=\'Your \'+action+\' starts in \'+left+\'s…\';\n    if(elapsed>=5){skip.disabled=false;skip.style.opacity=\'1\';skip.textContent=\'Skip ad →\';}\n    else skip.textContent=\'Skip in \'+Math.ceil(5-elapsed)+\'s\';\n    if(elapsed>=10)finish(true,true);\n  },200);\n });\n};\n</script>\n'
AD_GUARD_HTML = '<style>.adslot{visibility:hidden}.adslot.ad-filled{visibility:visible}.adslot.ad-empty{display:none!important}</style><script>\n/* Ad guard: never show a bare AD label. A slot stays invisible until a\n   real creative renders inside it; if nothing fills (no-fill, blocker,\n   dead unit, slow network) it collapses instead of leaving a hole.\n   Late fill still reveals it. */\n(function(){\n function filled(s){\n  if(s.querySelector(\'a[href],img\'))return true;\n  var f=s.querySelector(\'iframe\');\n  if(f&&f.clientWidth>0&&f.clientHeight>0)return true;\n  var c=s.querySelector(\'[id^="container-"]\');\n  return !!(c&&(c.children.length||c.textContent.trim()));\n }\n function check(s){\n  if(filled(s)){s.classList.add(\'ad-filled\');s.classList.remove(\'ad-empty\');return true}\n  return false;\n }\n document.querySelectorAll(\'.adslot\').forEach(function(s){\n  if(check(s))return;\n  var mo=new MutationObserver(function(){if(check(s))mo.disconnect()});\n  mo.observe(s,{childList:true,subtree:true,attributes:true});\n  [4000,9000,16000].forEach(function(at){setTimeout(function(){\n    if(!check(s)&&at>=9000)s.classList.add(\'ad-empty\');\n  },at)});\n });\n})();\n</script>\n'

FOOTER = (
    ADS_HTML + AD_GUARD_HTML + AD_GATE_HTML
    + "<footer><p><a href=/>Reelzyn home</a> · "
    "<a href=/tiktok-downloader>TikTok downloader</a> · "
    "<a href=/instagram-downloader>Instagram downloader</a> · "
    "<a href=/facebook-downloader>Facebook downloader</a> · "
    "<a href=/pinterest-downloader>Pinterest downloader</a></p>"
    "<p><a href=/qr-code-generator>QR generator</a> · "
    "<a href=/compress-image>Compress image</a> · "
    "<a href=/jpg-to-png>JPG to PNG</a> · <a href=/png-to-jpg>PNG to JPG</a> · "
    "<a href=/word-counter>Word counter</a> · <a href=/mp4-to-mp3>MP4 to MP3</a> · "
    "<a href=/merge-pdf>Merge PDF</a> · <a href=/pdf-to-text>PDF to text</a></p>"
    "<p><a href=/about>About</a> · <a href=/privacy>Privacy</a> · "
    "<a href=/terms>Terms</a> · <a href=/dmca>DMCA</a></p>"
    "<small>💚 Only download videos you own or have permission / campaign "
    "rights to use. Anyone who downloads copyrighted content without rights "
    "does so on their own responsibility — Chigodz and Reelzyn are not "
    "liable for misuse. Respect creators and platform terms. "
    "Rights holders: <a href=/dmca>DMCA</a>.</small>"
    "<p><small>© 2026 Chigodz. All rights reserved. Chigodz, Cutvyn and Reelzyn names, logos and software are owned by Chigodz.</small></p>"
    "<p><small>Hero animation adapted from ThreeUI Community "
    "(MIT, © 2026 Meng To).</small></p></footer>"
    + PWA_HTML
    + THEME_HTML
)


def home_html():
    schema = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Reelzyn",
        "url": SITE_URL + "/",
        "applicationCategory": "MultimediaApplication",
        "operatingSystem": "Any",
        "description": "Paste any public video link — TikTok, Instagram, Facebook, "
                       "Pinterest, Drive, Dropbox or direct MP4 — and download "
                       "content you own or may use.",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }
    return (
        head(
            "Reelzyn — Download Any Public Video Link as MP4",
            "Reelzyn: paste any public video link — TikTok, Drive, Dropbox, "
            "direct MP4 and more — and download it. Own or permitted content only.",
            "/",
            schema,
        )
        + "<body><main>" + BRAND_HTML + "<section class=hero>"
        "<h1>Save your videos.<br><span>Keep them forever.</span></h1>"
        "<p>Download your own / permitted videos from anywhere — paste any "
        "public video link, get the MP4.</p>"
        "<div class=badges><span>🎵 TikTok</span><span>📸 Instagram</span>"
        "<span>👍 Facebook</span><span>📌 Pinterest</span>"
        "<span>📁 Drive</span><span>🗂️ Dropbox</span><span>🎬 Direct MP4</span>"
        "<span>✨ Free · No signup · No app</span></div></section>"
        + tool_html("Paste any public video link…")
        + "<div class=card><b>How it works</b><ol>"
        "<li>Copy the link to your own public video.</li>"
        "<li>Paste it above and tap <b>Get video</b>.</li>"
        "<li>Tap <b>Download MP4</b> to save the file to your phone or computer.</li>"
        "</ol>" + AD_STRIP_HTML + "<p>No app install and no account. Back up your own videos before "
        "an account problem, repost your own MP4 to another platform, or keep a "
        "clean copy of your best work.</p></div>"
        "<h2>Free tools</h2><div class=grid>"
        "<a href=/qr-code-generator>🔳 QR code generator</a>"
        "<a href=/compress-image>🗜️ Compress image</a>"
        "<a href=/jpg-to-png>🖼️ JPG to PNG</a>"
        "<a href=/png-to-jpg>🖼️ PNG to JPG</a>"
        "<a href=/word-counter>🔢 Word counter</a>"
        "<a href=/mp4-to-mp3>🎵 MP4 to MP3</a>"
        "<a href=/merge-pdf>📄 Merge PDF</a>"
        "<a href=/pdf-to-text>📝 PDF to text</a></div>"
        + FOOTER
        + "</main>"
        + TOOL_JS
        + THREEUI_JS
        + "</body></html>"
    )


# path -> (platform name, example placeholder, intro, platform-specific FAQ)
PLATFORMS = {
    "/tiktok-downloader": (
        "TikTok",
        "https://www.tiktok.com/@you/video/...",
        "Back up your own TikTok videos as MP4 files. If your account is ever "
        "restricted or a video is removed, a saved copy means your work is not "
        "gone. Reelzyn works from the public video link — no app install, no login.",
        ("How do I copy my TikTok video link?",
         "Open your video in TikTok, tap Share, then Copy link. Paste that link "
         "into the box above."),
    ),
    "/instagram-downloader": (
        "Instagram",
        "https://www.instagram.com/reel/...",
        "Save your own Instagram Reels and videos as MP4 files before you delete "
        "an account, change your feed, or repost your own work elsewhere. "
        "Reelzyn works from the public Reel link — no app install, no login.",
        ("How do I copy my Instagram Reel link?",
         "Open the Reel, tap the share/paper-plane icon, then Copy link. Paste "
         "that link into the box above."),
    ),
    "/facebook-downloader": (
        "Facebook",
        "https://www.facebook.com/reel/...",
        "Save your own Facebook videos and Reels as MP4 files so you can keep a "
        "copy in your gallery or repost your own work on another platform. "
        "Reelzyn works from the public video link — no app install, no login.",
        ("How do I copy my Facebook video link?",
         "Open the video or Reel, tap Share, then Copy link. Paste that link "
         "into the box above. Share links (facebook.com/share/...) also work."),
    ),
    "/pinterest-downloader": (
        "Pinterest",
        "https://www.pinterest.com/pin/...",
        "Save video pins you own or have permission to use as MP4 files. "
        "Pinterest does not offer a direct MP4 save for video pins, so paste "
        "the public pin link above and download the file — no app install, no login.",
        ("How do I copy a Pinterest video pin link?",
         "Open the pin, tap the share icon, then Copy link. Paste that link "
         "into the box above."),
    ),
}


def platform_faqs(name, specific):
    return [
        specific,
        (f"Is Reelzyn free for {name} videos?",
         "Yes. Paste a public link, tap Get video, then Download MP4. "
         "There is no account and nothing to install."),
        ("Which videos can I download?",
         "Only public videos you own or have permission to download. Private, "
         "login-only, paywalled or DRM-protected content cannot be downloaded."),
        ("Does it work on my phone?",
         "Yes. Reelzyn runs in your phone or desktop browser on Android, "
         "iPhone and computer. The MP4 saves to your downloads/gallery."),
        ("Why did my link fail?",
         "The video may be private, deleted, age-restricted or login-only. "
         "Check the link opens publicly in a browser where you are signed out, "
         "then try again."),
        ("What format do I get?",
         "An MP4 file you can play, back up, or repost where you have the "
         "right to use it."),
    ]


def platform_html(path):
    name, placeholder, intro, specific = PLATFORMS[path]
    faqs = platform_faqs(name, specific)
    schema = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in faqs
        ],
    }
    steps = "".join(
        f"<li>{s}</li>"
        for s in (
            f"Copy the link to your own public {name} video.",
            "Paste it into the box above and tap <b>Get video</b>.",
            "Check the title/thumbnail, then tap <b>Download MP4</b>.",
            "Find the MP4 in your phone downloads/gallery or computer Downloads folder.",
        )
    )
    faq_html = "".join(
        f"<h3>{html.escape(q)}</h3><p>{html.escape(a)}</p>" for q, a in faqs
    )
    others = " · ".join(
        f"<a href={p}>{n} downloader</a>"
        for p, (n, *_rest) in PLATFORMS.items() if p != path
    )
    return (
        head(
            f"{name} Video Downloader — Save Your Own {name} Videos as MP4 | Reelzyn",
            f"Paste a public {name} video URL to save MP4 of content you own "
            "or have permission to use. Free, no app, no login.",
            path,
            schema,
        )
        + "<body><main>" + BRAND_HTML + f"<h1>{name} Video Downloader</h1><p>{html.escape(intro)}</p>"
        + tool_html(placeholder)
        + f"<h2>How to save your own {name} video</h2><ol>{steps}</ol>"
        "<p>Creators use this to back up their catalogue before an account "
        "problem, keep a clean master copy of a post, and repost their own "
        "work to other platforms without screen-recording. Only download "
        "videos you own or have permission to use, and respect the "
        "platform's terms.</p>"
        + AD_STRIP_HTML
        + f"<h2>{name} downloader FAQ</h2>{faq_html}"
        f"<p>Also try: {others}</p>"
        + FOOTER
        + "</main>"
        + TOOL_JS
        + "</body></html>"
    )


def dmca_body():
    if DMCA_CONTACT_EMAIL:
        contact = (
            "email <a href='mailto:"
            + html.escape(DMCA_CONTACT_EMAIL, quote=True)
            + "'>"
            + html.escape(DMCA_CONTACT_EMAIL)
            + "</a>"
        )
    else:
        # Set DMCA_CONTACT_EMAIL in the host environment to publish a
        # takedown address here; no personal email is hardcoded.
        contact = "contact the site operator"
    return (
        f"Rights holders: {contact} with the video URL, your contact details, "
        "and proof of ownership to request blocking/removal. Reelzyn does "
        "not host a public library of videos; it only processes a URL a "
        "visitor submits for content they own or may use."
    )


PAGES = {
    "/privacy": ("Privacy Policy",
                 "Reelzyn does not require accounts. URLs submitted are processed "
                 "to fetch the requested public video and are not sold. "
                 "Files sent to the QR, MP3 and PDF tools are processed to "
                 "produce your download and are not stored. "
                 "Hosting/analytics/ad partners may use cookies and logs. "
                 "Do not submit private links."),
    "/terms": ("Terms of Use", DISCLAIMER_FULL),
    "/about": ("About Reelzyn",
               "Reelzyn is a simple URL-to-MP4 tool for any public video link — "
               "TikTok, Drive, Dropbox, direct MP4 and more — that you own or may use. "
               "It exists so creators can back up and repost their own work "
               "without installing an app or handing over a login."),
}


def page_html(path, title, body):
    return (
        head(f"{title} — Reelzyn", body[:155], path)
        + "<body><main>" + BRAND_HTML + f"<h1>{html.escape(title)}</h1><p>{body}</p>"
        + FOOTER
        + "</main></body></html>"
    )


def valid(url):
    """Any public http/https video link; private hosts rejected (SSRF)."""
    if not isinstance(url, str) or not url.strip():
        return "Paste any public video link first."
    try:
        _clip_validate(normalize_clip_url(url.strip()))
    except ClipFetchError as e:
        return str(e)
    except ValueError:
        return "That link does not look like a valid URL."
    return None


def run_ytdlp(args, timeout=120):
    return subprocess.run(
        [YTDLP, "--no-playlist", "--no-warnings", "--max-filesize", "500M",
         "--retries", "3", "--fragment-retries", "3",
         "--socket-timeout", "30"] + args,
        capture_output=True, text=True, timeout=timeout,
    )


# ---------- QR code (self-contained: no CDN, no dependency) ----------
# The QR page used to load qrcode.min.js from jsDelivr; when that CDN is
# blocked (Brave Shields, ad-blockers, some networks) the button silently
# did nothing. So QR codes are now drawn here and served as PNG from
# POST /api/qr. Byte mode, error-correction level M, versions 1-10
# (max 213 UTF-8 bytes). Text is processed in memory, never stored/logged.
_QR_M = {  # version: (total codewords, EC codewords/block, blocks)
    1: (26, 10, 1), 2: (44, 16, 1), 3: (70, 26, 1), 4: (100, 18, 2),
    5: (134, 24, 2), 6: (172, 16, 4), 7: (196, 18, 4), 8: (242, 22, 4),
    9: (292, 22, 5), 10: (346, 26, 5),
}
_QR_ALIGN = {
    1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34],
    7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50],
}
_QR_REMAINDER = {1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 7, 7: 0, 8: 0, 9: 0, 10: 0}
_QR_MAX_BYTES = 213

_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a, b):
    return 0 if a == 0 or b == 0 else _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_divisor(degree):
    result = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(len(result)):
            result[j] = _gf_mul(result[j], root)
            if j + 1 < len(result):
                result[j] ^= result[j + 1]
        root = _gf_mul(root, 0x02)
    return result


def _rs_remainder(data, divisor):
    result = [0] * len(divisor)
    for b in data:
        factor = b ^ result.pop(0)
        result.append(0)
        for i, coef in enumerate(divisor):
            result[i] ^= _gf_mul(coef, factor)
    return result


def _qr_codewords(data, version):
    total, ec_len, num_blocks = _QR_M[version]
    data_cw = total - ec_len * num_blocks
    bits = []

    def put(val, n):
        bits.extend((val >> i) & 1 for i in range(n - 1, -1, -1))

    put(0b0100, 4)  # byte mode
    put(len(data), 8 if version <= 9 else 16)
    for b in data:
        put(b, 8)
    put(0, min(4, data_cw * 8 - len(bits)))  # terminator
    while len(bits) % 8:
        bits.append(0)
    codewords = [int("".join(map(str, bits[i:i + 8])), 2)
                 for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(codewords) < data_cw:
        codewords.append(pad)
        pad ^= 0xEC ^ 0x11
    # Split into blocks (short blocks first), EC each, then interleave.
    short_len = total // num_blocks
    long_blocks = total % num_blocks
    blocks, pos = [], 0
    for i in range(num_blocks):
        n = short_len - ec_len + (1 if i >= num_blocks - long_blocks else 0)
        block = codewords[pos:pos + n]
        pos += n
        blocks.append((block, _rs_remainder(block, _rs_divisor(ec_len))))
    out = []
    for i in range(max(len(b) for b, _ in blocks)):
        out.extend(b[i] for b, _ in blocks if i < len(b))
    for i in range(ec_len):
        out.extend(e[i] for _, e in blocks)
    return out


def _qr_matrix(data):
    version = next(
        (v for v in range(1, 11)
         if 4 + (8 if v <= 9 else 16) + 8 * len(data)
         <= (_QR_M[v][0] - _QR_M[v][1] * _QR_M[v][2]) * 8),
        None)
    if version is None:
        raise ValueError(f"Text too long: max {_QR_MAX_BYTES} bytes")
    size = 17 + 4 * version
    codewords = _qr_codewords(data, version)
    databits = []
    for b in codewords:
        databits.extend((b >> i) & 1 for i in range(7, -1, -1))
    databits.extend([0] * _QR_REMAINDER[version])

    def build(mask):
        grid = [[None] * size for _ in range(size)]  # grid[y][x], None=data

        def setf(x, y, val):
            if 0 <= x < size and 0 <= y < size:
                grid[y][x] = val

        for i in range(size):  # timing
            setf(i, 6, i % 2 == 0)
            setf(6, i, i % 2 == 0)
        for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):  # finders
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    dist = max(abs(dx), abs(dy))
                    setf(cx + dx, cy + dy, dist != 2 and dist != 4)
        centers = _QR_ALIGN[version]  # alignment patterns
        for cy in centers:
            for cx in centers:
                if (cx, cy) in ((6, 6), (6, size - 7), (size - 7, 6)):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        setf(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)
        # Reserve format-info cells (filled in below, once mask is known).
        for i in range(6):
            setf(8, i, False)
            setf(i, 8, False)
        setf(8, 7, False); setf(8, 8, False); setf(7, 8, False)
        for i in range(8):  # second format copy: 8 across, 8 down (incl. dark)
            setf(size - 1 - i, 8, False)
            setf(8, size - 1 - i, False)
        if version >= 7:  # version information
            rem = version
            for _ in range(12):
                rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
            vbits = version << 12 | rem
            for i in range(18):
                bit = (vbits >> i) & 1 == 1
                setf(size - 11 + i % 3, i // 3, bit)
                setf(i // 3, size - 11 + i % 3, bit)

        def masked(x, y):
            if mask == 0:
                return (x + y) % 2 == 0
            if mask == 1:
                return y % 2 == 0
            if mask == 2:
                return x % 3 == 0
            if mask == 3:
                return (x + y) % 3 == 0
            if mask == 4:
                return (y // 2 + x // 3) % 2 == 0
            if mask == 5:
                return (x * y) % 2 + (x * y) % 3 == 0
            if mask == 6:
                return ((x * y) % 2 + (x * y) % 3) % 2 == 0
            return ((x + y) % 2 + (x * y) % 3) % 2 == 0

        i, upward, x = 0, True, size - 1  # zigzag data placement
        while x >= 1:
            if x == 6:
                x -= 1
            for vert in range(size):
                y = size - 1 - vert if upward else vert
                for xx in (x, x - 1):
                    if grid[y][xx] is None:
                        bit = databits[i] == 1 if i < len(databits) else False
                        grid[y][xx] = bit ^ masked(xx, y)
                        i += 1
            x -= 2
            upward = not upward
        assert i == len(databits), (i, len(databits))
        # Format information: EC level M indicator bits are 00.
        fdata = mask
        rem = fdata
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        fbits = ((fdata << 10) | rem) ^ 0x5412

        def fbit(n):
            return (fbits >> n) & 1 == 1

        for n in range(6):
            setf(8, n, fbit(n))
            setf(n, 8, fbit(14 - n))
        setf(8, 7, fbit(6)); setf(8, 8, fbit(7)); setf(7, 8, fbit(8))
        for n in range(8):
            setf(size - 1 - n, 8, fbit(n))
        for n in range(7):
            setf(8, size - 7 + n, fbit(8 + n))
        setf(8, size - 8, True)  # dark module
        return grid

    def penalty(g):
        score = 0
        lines = g + [list(col) for col in zip(*g)]
        for line in lines:  # long runs + finder-like patterns
            run, prev = 1, line[0]
            for cell in line[1:] + [None]:
                if cell == prev:
                    run += 1
                else:
                    if run >= 5:
                        score += 3 + run - 5
                    run, prev = 1, cell
            s = "".join("1" if c else "0" for c in line)
            score += 40 * (s.count("10111010000") + s.count("00001011101"))
        for y in range(size - 1):  # 2x2 blocks
            for x in range(size - 1):
                if g[y][x] == g[y][x + 1] == g[y + 1][x] == g[y + 1][x + 1]:
                    score += 3
        dark = sum(sum(row) for row in g)
        score += abs(dark * 100 // (size * size) - 50) // 5 * 10
        return score

    return min((build(m) for m in range(8)), key=penalty)


def qr_png(text):
    """Render text as a QR PNG (bytes). Raises ValueError if too long."""
    grid = _qr_matrix(text.encode("utf-8"))
    n = len(grid)
    border, scale = 4, max(1, -(-512 // (n + 8)))
    dim = (n + 2 * border) * scale
    raw = bytearray()
    for y in range(dim):
        raw.append(0)  # PNG filter: none
        gy = y // scale - border
        for x in range(dim):
            gx = x // scale - border
            dark = 0 <= gx < n and 0 <= gy < n and grid[gy][gx]
            raw.append(0 if dark else 255)

    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload
                + struct.pack(">I", binascii.crc32(kind + payload) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", dim, dim, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# ---------- Free tools ----------
# Image/word tools run on-device. QR, MP4-to-MP3 and the PDF tools run on
# the server (no CDN scripts: jsDelivr is blocked by Brave Shields and some
# networks, which silently broke QR and would break the PDF tools too).
# Server-side files are processed in memory / temp and not stored.
TOOLS = {
 "/qr-code-generator": ("QR Code Generator",
   "Create a free QR code for a link, Wi-Fi, WhatsApp or text. Download PNG, no signup, no watermark.",
   """<div class=card><label>Text or URL</label><input id=t maxlength=213 placeholder="https://example.com" onkeydown="if(event.key==='Enter')make()">
   <button onclick=make()>Create QR code</button><div id=out style="text-align:center;margin-top:16px"></div></div>
   <script>
   let qrUrl=null;
   async function make(){let v=t.value.trim();if(!v){out.textContent='Enter text or URL first.';return}
   out.textContent='Creating…';
   try{let r=await fetch('/api/qr',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:v})});
   if(!r.ok){let d=await r.json().catch(()=>({}));throw new Error(d.error||'Could not create QR code')}
   let b=await r.blob();if(qrUrl)URL.revokeObjectURL(qrUrl);qrUrl=URL.createObjectURL(b);
   out.innerHTML=`<img src="${qrUrl}" alt="Your QR code" style="background:#fff;padding:12px;width:min(320px,100%)"><br><a href="${qrUrl}" download="qrcode.png"><button>Download PNG</button></a>`}
   catch(e){out.textContent='❌ '+e.message}}
   </script>""",
   [("Is this QR generator free?","Yes, unlimited QR codes with no watermark or signup."),
    ("Do QR codes expire?","No. The code contains your text/link directly and works forever."),
    ("Is my text stored?","No. It is sent to Reelzyn only to draw the QR image and is not stored.")]),
 "/word-counter": ("Word Counter",
   "Count words, characters, sentences and reading time instantly. Free online word counter, text stays in your browser.",
   """<div class=card><textarea id=t rows=10 placeholder="Paste your text here..." oninput=count()></textarea>
   <p id=out><b>0</b> words · <b>0</b> characters · <b>0</b> sentences · ~<b>0</b> min read</p></div><script>
   function count(){let v=t.value,w=(v.trim().match(/\\S+/g)||[]).length,
   s=(v.match(/[.!?]+/g)||[]).length;
   out.innerHTML=`<b>${w}</b> words · <b>${v.length}</b> characters · <b>${s}</b> sentences · ~<b>${w?Math.max(1,Math.round(w/200)):0}</b> min read`}
   </script>""",
   [("Is my text uploaded?","No, counting happens in your browser."),
    ("What counts as a word?","Groups of characters separated by spaces.")]),
 "/compress-image": ("Compress Image",
   "Compress JPG, PNG and WebP images free online. Reduce image file size in your browser, no upload, no signup.",
   """<div class=card><label>Choose image</label><input type=file id=f accept="image/*">
   <label>Quality <span id=qv>70</span>%</label><input type=range id=q min=10 max=95 value=70 oninput=qv.textContent=q.value>
   <button onclick=go()>Compress & download</button><p id=out></p></div><script>
   async function go(){let file=f.files[0];if(!file)return alert('Choose image');out.textContent='Compressing…';
   try{
   let img=new Image();img.src=URL.createObjectURL(file);await img.decode();
   let c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;
   let x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);x.drawImage(img,0,0);
   c.toBlob(b=>{if(!b){out.textContent='❌ Could not compress that image. Try a JPG or PNG.';return}
   out.textContent=`${(file.size/1024).toFixed(0)}KB → ${(b.size/1024).toFixed(0)}KB`;
   let a=document.createElement('a');a.href=URL.createObjectURL(b);
   a.download=file.name.replace(/\\.[^.]+$/,'')+'-compressed.jpg';a.click()},'image/jpeg',q.value/100)}
   catch(e){out.textContent='❌ Could not read that image. HEIC may not work in this browser — try JPG or PNG.'}}
   </script>""",
   [("Are images uploaded?","No, compression happens on your device."),
    ("Which formats?","JPG, PNG, WebP and most phone photos. Output is JPG.")]),
 "/mp4-to-mp3": ("MP4 to MP3 Converter",
   "Convert MP4 video to MP3 audio free online. Upload a video you own, download the MP3. Max 50MB.",
   """<div class=card><label>Choose MP4 video (max 50MB)</label><input type=file id=f accept="video/mp4,video/*">
   <button onclick=go()>Convert to MP3</button><p id=out></p>
   <p><small>Only convert videos you own or may use. Files are processed then deleted.</small></p></div>
   <script>
   async function go(){let file=f.files[0];if(!file)return alert('Choose MP4 video');
   if(file.size>50000000){out.textContent='❌ File too large, max 50MB';return}
   out.textContent='Converting…';
   try{let fd=new FormData();fd.append('file',file);
   let r=await fetch('/api/mp4-to-mp3',{method:'POST',body:fd});
   if(!r.ok){let d=await r.json().catch(()=>({}));throw new Error(d.error||'Conversion failed, try again')}
   let b=await r.blob(),a=document.createElement('a');
   a.href=URL.createObjectURL(b);a.download='audio.mp3';a.click();out.textContent='Done ✓'}
   catch(e){out.textContent='❌ '+e.message}}
   </script>""",
   [("Is MP4 to MP3 free?","Yes for files up to 50MB."),
    ("What quality is the MP3?","192kbps stereo MP3.")]),
 "/merge-pdf": ("Merge PDF",
   "Merge PDF files into one free online. Combine up to 20 PDFs (50MB total), no signup, files are processed in memory and not stored.",
   """<div class=card><label>Choose 2+ PDF files</label><input type=file id=f accept="application/pdf" multiple>
   <button onclick=go()>Merge & download</button><p id=out></p></div>
   <script>
   async function go(){if(f.files.length<2)return alert('Choose at least 2 PDFs');out.textContent='Merging…';
   try{let fd=new FormData();for(let file of f.files)fd.append('file',file);
   let r=await fetch('/api/merge-pdf',{method:'POST',body:fd});
   if(!r.ok){let d=await r.json().catch(()=>({}));throw new Error(d.error||'Merge failed, try again')}
   let b=await r.blob(),a=document.createElement('a');
   a.href=URL.createObjectURL(b);a.download='merged.pdf';a.click();out.textContent='Done ✓'}
   catch(e){out.textContent='❌ '+e.message}}
   </script>""",
   [("Are PDFs stored?","No. Files are sent to Reelzyn, merged in memory, and not stored."),
    ("How many PDFs can I merge?","Up to 20 PDFs, 50MB total per merge.")]),
 "/pdf-to-text": ("PDF to Text",
   "Extract text from a PDF free online. Copy the text or download as .txt. No signup, files are processed in memory and not stored.",
   """<div class=card><label>Choose PDF</label><input type=file id=f accept="application/pdf">
   <button onclick=go()>Extract text</button><textarea id=t rows=12 placeholder="Extracted text appears here"></textarea>
   <button onclick="if(!t.value.trim())return alert('Extract text first');let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([t.value],{type:'text/plain'}));a.download='extracted.txt';a.click()">Download .txt</button></div>
   <script>
   async function go(){let file=f.files[0];if(!file)return alert('Choose PDF');t.value='Reading…';
   try{let fd=new FormData();fd.append('file',file);
   let r=await fetch('/api/pdf-to-text',{method:'POST',body:fd});
   let d=await r.json().catch(()=>({error:'Server error, try again'}));
   if(!r.ok||d.error)throw new Error(d.error||'Could not read that PDF');
   t.value=d.text&&d.text.trim()?d.text:'No text found. This looks like a scanned/image PDF — it needs OCR, which this tool does not do.'}
   catch(e){t.value='❌ '+e.message}}
   </script>""",
   [("Is the PDF stored?","No. It is sent to Reelzyn, read in memory, and not stored."),
    ("Does it work on scanned PDFs?","Scanned image PDFs need OCR, which this basic tool does not do.")]),
}
for _alias,_fmt,_to in [("/jpg-to-png","JPG","PNG"),("/png-to-jpg","PNG","JPG")]:
    TOOLS[_alias]=(f"{_fmt} to {_to} Converter",
      f"Convert {_fmt} to {_to} free online in your browser. No upload, no signup, no watermark.",
      f"""<div class=card><label>Choose {_fmt} image</label><input type=file id=f accept="image/*">
      <button onclick=go()>Convert to {_to} & download</button><p id=out></p></div><script>
      async function go(){{let file=f.files[0];if(!file)return alert('Choose image');out.textContent='Converting…';
      try{{
      let img=new Image();img.src=URL.createObjectURL(file);await img.decode();
      let c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;
      let x=c.getContext('2d');{'x.fillStyle="#fff";x.fillRect(0,0,c.width,c.height);' if _to=="JPG" else ''}
      x.drawImage(img,0,0);
      c.toBlob(b=>{{if(!b){{out.textContent='❌ Could not convert that image. Try a JPG or PNG.';return}}
      out.textContent='Done ✓';let a=document.createElement('a');a.href=URL.createObjectURL(b);
      a.download=file.name.replace(/\\.[^.]+$/,'')+'.{_to.lower()}';a.click()}},
      'image/{'jpeg' if _to=='JPG' else 'png'}',0.92)}}
      catch(e){{out.textContent='❌ Could not read that image. HEIC may not work in this browser — try JPG or PNG.'}}}}
      </script>""",
      [("Are images uploaded?","No, conversion happens on your device."),
       ("Is it free?","Yes, unlimited with no watermark.")])

def tool_page(path):
    title, desc, body, faqs = TOOLS[path]
    schema={"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
        {"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faqs]}
    faq="".join(f"<h3>{html.escape(q)}</h3><p>{html.escape(a)}</p>" for q,a in faqs)
    others=" · ".join(f"<a href={p}>{t}</a>" for p,(t,*_r) in TOOLS.items() if p!=path)
    return (head(f"{title} — Free Online | Reelzyn", desc, path, schema)
      + "<body><main>" + BRAND_HTML + f"<h1>{html.escape(title)}</h1><p>{html.escape(desc)}</p>"
      + body + f"<h2>FAQ</h2>{faq}<p>More free tools: {others}</p>"
      + FOOTER + "</main></body></html>")

def parse_multipart_files(body, content_type):
    """Return [(filename, bytes), ...] for every file part in a
    multipart/form-data body. Empty list if the body is not multipart."""
    m = re.search(r"boundary=([^;]+)", content_type or "")
    if not m:
        return []
    boundary = re.escape(("--" + m.group(1).strip().strip('"')).encode())
    # A real delimiter is "--boundary" followed by CRLF or "--" (end);
    # boundary-like bytes inside a file must not split it.
    parts = re.split(boundary + rb"(?=\r\n|--)", body)
    files = []
    for part in parts:
        if part.startswith(b"\r\n"):
            part = part[2:]
        head_b, sep, data = part.partition(b"\r\n\r\n")
        if not sep:
            continue
        name = re.search(rb'filename="([^"]*)"', head_b)
        if not name or not name.group(1):
            continue
        if data.endswith(b"\r\n"):
            data = data[:-2]
        files.append((name.group(1).decode("utf-8", "replace"), data))
    return files


def parse_multipart(body, content_type):
    files = parse_multipart_files(body, content_type)
    return files[0] if files else (None, None)


# ---------- PDF tools (server-side pypdf: no CDN, works in Brave) ----------
# The PDF pages used to load pdf-lib/pdf.js from jsDelivr, the same CDN
# whose blocking silently broke the QR tool. Files are processed in
# memory and never stored. Limits keep one request from eating the host.
PDF_MAX_FILES = 20
PDF_MAX_PAGES = 500


class PdfError(Exception):
    pass


def _pdf_reader(filename, data):
    try:
        from pypdf import PdfReader
    except ImportError:
        raise PdfError("PDF tools unavailable on server")
    if not data[:1024].lstrip().startswith(b"%PDF-"):
        raise PdfError(f"“{filename}” is not a PDF file")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise PdfError(f"“{filename}” is password-protected")
        _ = len(reader.pages)
    except PdfError:
        raise
    except Exception:
        raise PdfError(f"Could not read “{filename}”. It may be damaged.")
    return reader


def merge_pdfs(files):
    """files: [(filename, bytes)] -> merged PDF bytes."""
    from pypdf import PdfWriter
    writer, pages = PdfWriter(), 0
    for filename, data in files:
        reader = _pdf_reader(filename, data)
        pages += len(reader.pages)
        if pages > PDF_MAX_PAGES:
            raise PdfError(f"Too many pages: max {PDF_MAX_PAGES} per merge")
        for page in reader.pages:
            writer.add_page(page)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def pdf_to_text(filename, data):
    """-> (text, page_count). Text is '' for scanned/image PDFs."""
    reader = _pdf_reader(filename, data)
    if len(reader.pages) > PDF_MAX_PAGES:
        raise PdfError(f"Too many pages: max {PDF_MAX_PAGES}")
    parts = []
    for page in reader.pages:
        try:
            parts.append(page.extract_text() or "")
        except Exception:
            parts.append("")
    return "\n\n".join(parts).strip(), len(reader.pages)

# --- Cutvyn Clipper campaign-link fetch (server-side fallback) ---
# Fetches a direct video / Google Drive / Dropbox campaign link for
# cutvyn.chigodz.com when the browser is blocked by CORS. SSRF-hardened:
# http/https only, no credentials, standard ports only, every resolved IP
# must be public, and we connect to the validated IP directly (pinned, so
# DNS cannot rebind to a private address between check and connect).
# Redirects are followed manually with the same checks on every hop.
# No cookies or auth headers are ever forwarded.
CLIP_FETCH_MAX = 500 * 1024 * 1024
CLIP_FETCH_ORIGINS = ("https://cutvyn.chigodz.com", "https://cutroom.chigodz.com")
CLIP_VIDEO_TYPES = ("video/", "application/octet-stream", "binary/octet-stream",
                    "application/x-mp4", "application/mp4")

class ClipFetchError(Exception):
    def __init__(self, message, code=502):
        super().__init__(message)
        self.code = code

def normalize_clip_url(raw):
    """Drive/Dropbox share links -> direct-download URLs; else unchanged."""
    try:
        u = urlparse((raw or "").strip())
    except ValueError:  # e.g. malformed IPv6 literal; validator rejects it
        return (raw or "").strip()
    host = (u.hostname or "").lower()
    if host in ("drive.google.com", "docs.google.com"):
        m = re.search(r"/(?:file/)?d/([^/]+)", u.path)
        fid = (m.group(1) if m else None) or parse_qs(u.query).get("id", [None])[0]
        if fid:
            return ("https://drive.usercontent.google.com/download?id="
                    + quote(fid, safe="") + "&export=download&confirm=t")
    if host in ("www.dropbox.com", "dropbox.com"):
        q = [(k, v) for k, v in parse_qs(u.query).items() if k not in ("dl", "st")]
        qs = "&".join(k + "=" + quote(v[0], safe="") for k, v in q)
        return "https://dl.dropboxusercontent.com" + u.path + ("?" + qs if qs else "")
    return (raw or "").strip()

def _clip_validate(url):
    try:
        u = urlparse(url)
        # .port/.hostname raise ValueError on malformed ports/IPv6/NFKC
        # netlocs; that must be a clean 400, not a dropped connection.
        username, password, host, raw_port = (
            u.username, u.password, (u.hostname or "").lower(), u.port)
    except ValueError:
        raise ClipFetchError("That link does not look like a valid URL.", 400)
    if u.scheme not in ("http", "https"):
        raise ClipFetchError("Only http/https video links are supported.", 400)
    if username or password:
        raise ClipFetchError("Links with embedded logins are not supported.", 400)
    if not host or host == "localhost" or host.endswith(".local"):
        raise ClipFetchError("That link host is not allowed.", 400)
    port = raw_port or (443 if u.scheme == "https" else 80)
    if port not in (80, 443):
        raise ClipFetchError("Only standard web ports are supported.", 400)
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        raise ClipFetchError("Could not resolve that link's host.", 502)
    ips = []
    for info in infos:
        ip = info[4][0]
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            raise ClipFetchError("That link host is not allowed.", 400)
        if not addr.is_global:
            raise ClipFetchError("That link points to a private address.", 400)
        if ip not in ips:
            ips.append(ip)
    if not ips:
        raise ClipFetchError("Could not resolve that link's host.", 502)
    return u, host, port, ips

CLIP_DESKTOP_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/131.0.0.0 Safari/537.36")
CLIP_MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                  "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                  "Version/17.0 Mobile/15E148 Safari/604.1")

def _clip_safe_headers(headers):
    """Allowlist extractor headers for CDN fetches (no header injection)."""
    out = {}
    for k, v in (headers or {}).items():
        lk = str(k).lower()
        if lk in ("user-agent", "referer", "accept-language", "accept", "cookie"):
            v = str(v).replace("\r", "").replace("\n", "")[:2000]
            if v:
                out[lk.title() if lk != "user-agent" else "User-Agent"] = v
    return out

def _clip_open(url, headers=None):
    """Open one validated hop. Returns (HTTPResponse, socket)."""
    u, host, port, ips = _clip_validate(url)
    # Quote spaces/non-ASCII/control chars: a raw target would corrupt
    # the request line (and could smuggle extra headers).
    target = quote(u.path or "/", safe="/%:@&=%+$,;~*'()!-._")
    if u.query:
        target += "?" + quote(u.query, safe="/%:@&=%+$,;~*'()!-._?")
    if ":" in host:
        host_hdr = f"[{host}]"
    else:
        try:
            host_hdr = host.encode("idna").decode()
        except (UnicodeError, ValueError):
            raise ClipFetchError("That link host is not allowed.", 400)
    hdrs = {"User-Agent": CLIP_DESKTOP_UA,
            "Accept": "video/*,application/octet-stream;q=0.9,*/*;q=0.5",
            "Accept-Language": "en-US,en;q=0.9"}
    hdrs.update(_clip_safe_headers(headers))
    lines = [f"GET {target} HTTP/1.1", f"Host: {host_hdr}"]
    lines += [f"{k}: {v}" for k, v in hdrs.items()]
    lines += ["Accept-Encoding: identity", "Connection: close", "", ""]
    req = "\r\n".join(lines).encode()
    last = None
    for ip in ips:
        try:
            family = socket.AF_INET6 if ":" in ip else socket.AF_INET
            sock = socket.socket(family, socket.SOCK_STREAM)
            sock.settimeout(30)
            sock.connect((ip, port))
            if u.scheme == "https":
                ctx = ssl.create_default_context()
                sock = ctx.wrap_socket(sock, server_hostname=host)
            sock.sendall(req)
            resp = HTTPResponse(sock)
            resp.begin()
            return resp, sock
        except (OSError, ssl.SSLError) as e:
            last = e
            try:
                sock.close()
            except Exception:
                pass
    raise ClipFetchError("Could not connect to that link's host.", 502) from last

def _clip_fetch_direct(raw_url, headers=None):
    """Follow redirects with validation; return (resp, sock, final_url)."""
    url = normalize_clip_url(raw_url)
    if not url:
        raise ClipFetchError("Paste a video link first.", 400)
    for _ in range(6):
        resp, sock = _clip_open(url, headers)
        if resp.status in (301, 302, 303, 307, 308):
            loc = resp.getheader("Location")
            try:
                resp.close(); sock.close()
            except Exception:
                pass
            if not loc:
                raise ClipFetchError("That link redirected without a destination.")
            url = normalize_clip_url(urljoin(url, loc))
            continue
        if resp.status != 200:
            try:
                resp.close(); sock.close()
            except Exception:
                pass
            if resp.status in (401, 403):
                raise ClipFetchError(
                    "That link needs sign-in or permission. Make it public "
                    "('anyone with the link') or upload the file.", 403)
            if resp.status == 404:
                raise ClipFetchError("That link was not found (404).", 404)
            raise ClipFetchError(f"That link answered HTTP {resp.status}.")
        ctype = (resp.getheader("Content-Type") or "").split(";")[0].strip().lower()
        if ctype and not ctype.startswith(CLIP_VIDEO_TYPES):
            try:
                resp.close(); sock.close()
            except Exception:
                pass
            raise ClipFetchError(
                "Couldn't find a playable video at that link. It may be private, "
                "login-only or DRM-protected.", 415)
        length = resp.getheader("Content-Length")
        if length:
            try:
                if int(length) > CLIP_FETCH_MAX:
                    resp.close(); sock.close()
                    raise ClipFetchError("That video is over the 500MB limit.", 413)
            except ValueError:
                pass
        return resp, sock, url
    raise ClipFetchError("That link redirected too many times.")


CLIP_PAGE_HOSTS = ALLOWED + ("youtube.com", "youtu.be", "vimeo.com",
                             "dailymotion.com", "twitch.tv", "x.com",
                             "twitter.com", "reddit.com", "streamable.com")

def _clip_is_direct(url):
    try:
        u = urlparse(url)
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    if host in ("drive.google.com", "docs.google.com", "drive.usercontent.google.com",
                "www.dropbox.com", "dropbox.com", "dl.dropboxusercontent.com"):
        return True
    return bool(re.search(r"\.(mp4|webm|mov|m4v)$", u.path, re.I))

def _clip_classify_error(text):
    t = (text or "").lower()
    if "drm" in t:
        return "That video is DRM-protected, so it can't be downloaded from a link."
    if "not a bot" in t or "confirm you" in t or "429" in t or "too many requests" in t:
        return ("That platform blocked the server's first try. "
                "Tap Load link again in a moment, or upload the file.")
    if any(k in t for k in ("private", "login required", "log in", "age-restricted",
                            "age restricted", "not available in your country")):
        return ("That video looks private or needs sign-in. Make it public "
                "('anyone with the link') and try again.")
    return None

def _ytdlp_strategies(url):
    """Extractor attempts, best first. TikTok/CDNs often block plain
    datacenter requests, so impersonation and mobile UA are tried."""
    host = (urlparse(url).hostname or "").lower()
    strategies = []
    try:
        import curl_cffi  # noqa: F401  (yt-dlp --impersonate backend)
        strategies.append(["--impersonate", "chrome"])
    except Exception:
        pass
    strategies.append([])  # plain: Reelzyn /api/info path, often passes
    strategies.append(["--user-agent", CLIP_DESKTOP_UA, "--referer", url])
    strategies.append(["--user-agent", CLIP_MOBILE_UA, "--referer", url])
    if host.endswith(("youtube.com", "youtu.be")):
        # YouTube's "Sign in to confirm you're not a bot" wall hits some
        # player clients and not others; android_vr/ios usually pass and
        # still offer a progressive MP4.
        for client in ("android_vr", "ios", "tv_embedded", "web_safari"):
            strategies.append(["--extractor-args",
                               f"youtube:player_client={client}"])
    if host.endswith("tiktok.com"):
        strategies.append([
            "--extractor-args",
            "tiktok:api_hostname=api16-normal-c-useast1a.tiktokv.com",
            "--user-agent", CLIP_MOBILE_UA, "--referer", url])
    return strategies

CLIP_FORMAT = "b[ext=mp4]/mp4/best[ext=mp4]/best"

def _clip_ytdlp_resolve(url):
    """Resolve a public video-page link via yt-dlp.
    Returns dict(media, headers, title, ext, size, strategy) or None."""
    _clip_validate(url)  # SSRF: page host must be public before extractor runs
    last_reason = None
    for strategy in _ytdlp_strategies(url):
        try:
            r = run_ytdlp(strategy + ["-j", "--skip-download", "-f",
                                      CLIP_FORMAT, url], 90)
        except subprocess.TimeoutExpired:
            raise ClipFetchError("That link took too long to resolve. Try again, or upload the file.", 504)
        except FileNotFoundError:
            return None
        if r.returncode:
            last_reason = _clip_classify_error(r.stderr) or last_reason
            continue
        try:
            d = json.loads(r.stdout.splitlines()[0])
        except (ValueError, IndexError):
            continue
        size = d.get("filesize") or d.get("filesize_approx")
        if size and size > CLIP_FETCH_MAX:
            raise ClipFetchError("That video is over the 500MB limit.", 413)
        media, headers = d.get("url"), d.get("http_headers") or {}
        if not media:
            for req in d.get("requested_downloads") or []:
                if req.get("url"):
                    media = req["url"]
                    headers = req.get("http_headers") or headers
                    break
        if not media:
            for fmt in reversed(d.get("formats") or []):
                if fmt.get("url") and (fmt.get("vcodec") not in (None, "none")):
                    media = fmt["url"]
                    headers = fmt.get("http_headers") or headers
                    break
        if media:
            # SSRF: yt-dlp will fetch this media URL itself when piping,
            # so its host must pass the same public-address check as a
            # direct link (an extractor/redirect must not aim us inside).
            _clip_validate(media)
            return {"media": media, "headers": headers,
                    "title": d.get("title"), "ext": d.get("ext") or "mp4",
                    "size": size, "strategy": strategy,
                    "duration": d.get("duration"),
                    "thumbnail": d.get("thumbnail")}
    if last_reason:
        raise ClipFetchError(last_reason, 403)
    return None

def _clip_page_html(url, headers=None):
    """Fetch a page (validated, redirects followed) as text, or None."""
    for _ in range(5):
        try:
            resp, sock = _clip_open(url, headers or {
                "User-Agent": CLIP_DESKTOP_UA, "Referer": url,
                "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
        except ClipFetchError:
            return None, url
        try:
            if resp.status in (301, 302, 303, 307, 308):
                loc = resp.getheader("Location")
                if not loc:
                    return None, url
                url = urljoin(url, loc)
                continue
            if resp.status != 200:
                return None, url
            ctype = (resp.getheader("Content-Type") or "").lower()
            if "text/html" not in ctype and "json" not in ctype:
                return None, url
            return resp.read(4 * 1024 * 1024).decode("utf-8", "ignore"), url
        finally:
            try:
                resp.close(); sock.close()
            except Exception:
                pass
    return None, url

def _clip_tiktok_scrape(url):
    """Fallback: playAddr/downloadAddr from TikTok page JSON."""
    body, final = _clip_page_html(url)
    if not body:
        return None
    # JSON-escaped URLs inside __UNIVERSAL_DATA__ / SIGI_STATE blobs
    text = body.replace("\\u0026", "&").replace("\\/", "/")
    text = html.unescape(text)
    for key in ("playAddr", "downloadAddr", "play_addr", "download_addr"):
        for m in re.finditer(r'"' + key + r'"\s*:\s*"([^"]+)"', text):
            cand = m.group(1).replace("\\u0026", "&")
            if cand.startswith("http"):
                return {"media": cand,
                        "headers": {"User-Agent": CLIP_DESKTOP_UA,
                                    "Referer": final},
                        "title": None, "ext": "mp4", "size": None,
                        "strategy": None}
    return None

def _clip_og_resolve(url):
    """Fallback: scrape og:video / twitter:player:stream from the page."""
    body, final = _clip_page_html(url)
    if not body:
        return None
    for pat in (r'property=["\']og:video(?::secure_url|:url)?["\'][^>]*content=["\']([^"\']+)',
                r'content=["\']([^"\']+)["\'][^>]*property=["\']og:video',
                r'name=["\']twitter:player:stream["\'][^>]*content=["\']([^"\']+)'):
        m = re.search(pat, body, re.I)
        if m:
            return {"media": urljoin(final, html.unescape(m.group(1))),
                    "headers": {"User-Agent": CLIP_DESKTOP_UA,
                                "Referer": final},
                    "title": None, "ext": "mp4", "size": None,
                    "strategy": None}
    return None

class ClipStream:
    """Uniform readable stream: direct HTTP response or yt-dlp stdout."""
    def __init__(self, filename, ctype, length, read_fn, close_fn):
        self.filename, self.ctype, self.length = filename, ctype, length
        self._read, self._close = read_fn, close_fn
        self._buf = b""
    def read(self, n=-1):
        if self._buf:
            out, self._buf = self._buf[:n], self._buf[n:]
            if len(out) < n:
                out += self._read(n - len(out))
            return out
        return self._read(n)
    def close(self):
        try:
            self._close()
        except Exception:
            pass

def _direct_stream(raw_url, headers=None):
    resp, sock, final_url = _clip_fetch_direct(raw_url, headers)
    name = _clip_filename(resp, final_url)
    ctype = (resp.getheader("Content-Type") or "video/mp4").split(";")[0].strip()
    if not ctype.startswith("video/"):
        ctype = "video/webm" if name.lower().endswith(".webm") else "video/mp4"
    length = resp.getheader("Content-Length")
    def close():
        try:
            resp.close(); sock.close()
        except Exception:
            pass
    return ClipStream(name, ctype,
                      int(length) if length and length.isdigit() else None,
                      resp.read, close)

def _ytdlp_stream(url, info):
    """Let yt-dlp itself fetch the media and pipe it to us. TikTok CDN
    signed URLs 403 our raw socket fetch (TLS/session binding) even with
    browser headers, while yt-dlp's own download succeeds."""
    cmd = [YTDLP, "--no-playlist", "--no-warnings",
           "--max-filesize", "500M", "--retries", "3",
           "--fragment-retries", "3", "--socket-timeout", "30",
           "--no-part", "-f", CLIP_FORMAT, "-o", "-"]
    cmd += (info.get("strategy") or [])
    cmd.append(url)
    # stderr to a temp file, not a pipe: nobody drains a pipe while we
    # stream stdout, so a chatty yt-dlp could fill it and deadlock.
    err_file = tempfile.TemporaryFile()
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                stderr=err_file)
    except FileNotFoundError:
        err_file.close()
        return None
    first = proc.stdout.read(65536)
    if not first:
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait()
        err_file.seek(0)
        err = err_file.read().decode("utf-8", "ignore")
        err_file.close()
        reason = _clip_classify_error(err)
        if reason:
            raise ClipFetchError(reason, 403)
        return None
    title = re.sub(r"[^A-Za-z0-9._ -]", "_",
                   (info.get("title") or "video")).strip()[:100].rstrip(". ") or "video"
    ext = info.get("ext") if info.get("ext") in ("mp4", "webm", "mov") else "mp4"
    def close():
        try:
            proc.kill()
        except Exception:
            pass
        try:
            proc.wait(timeout=10)
        except Exception:
            pass
        err_file.close()
    # No Content-Length: info["size"] may be filesize_approx, and a
    # wrong declared length makes browsers hang or truncate the file.
    stream = ClipStream(f"{title}.{ext}",
                        "video/webm" if ext == "webm" else "video/mp4",
                        None, proc.stdout.read, close)
    stream._buf = first
    return stream

def clip_fetch_open(raw_url):
    url = normalize_clip_url(raw_url)
    if not url:
        raise ClipFetchError("Paste a video link first.", 400)
    if _clip_is_direct(url):
        return _direct_stream(url)
    info = _clip_ytdlp_resolve(url)
    if info:
        stream = _ytdlp_stream(url, info)
        if stream:
            return stream
        # yt-dlp pipe failed: try its resolved CDN URL with its headers
        return _direct_stream(info["media"], info.get("headers"))
    host = (urlparse(url).hostname or "").lower()
    info = _clip_tiktok_scrape(url) if host.endswith("tiktok.com") else None
    info = info or _clip_og_resolve(url)
    if info:
        return _direct_stream(info["media"], info.get("headers"))
    raise ClipFetchError(
        "Couldn't find a playable video at that link. It may be private, "
        "login-only or DRM-protected.", 415)

def _clip_filename(resp, final_url):
    disp = resp.getheader("Content-Disposition") or ""
    m = re.search(r"filename\*=UTF-8''([^;]+)", disp) or \
        re.search(r'filename="?([^";]+)"?', disp)
    name = unquote(m.group(1)) if m else unquote(urlparse(final_url).path.rsplit("/", 1)[-1])
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip()[:120]
    if not re.search(r"\.(mp4|webm|mov|m4v)$", name, re.I):
        ctype = (resp.getheader("Content-Type") or "").lower()
        ext = ".webm" if "webm" in ctype else ".mov" if "quicktime" in ctype else ".mp4"
        name = (name or "campaign-video") + ext
    return name or "campaign-video.mp4"

class H(BaseHTTPRequestHandler):
    _head_only = False

    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        if not self._head_only:
            self.wfile.write(b)

    def send_body(self, b, content_type, code=200, cache_control=None):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("X-Content-Type-Options", "nosniff")
        if cache_control:
            self.send_header("Cache-Control", cache_control)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        if not self._head_only:
            self.wfile.write(b)

    def _clip_cors(self):
        origin = self.headers.get("Origin", "")
        if origin in CLIP_FETCH_ORIGINS or re.match(
                r"http://(localhost|127\.0\.0\.1)(:\d+)?$", origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Expose-Headers",
                             "Content-Length, Content-Disposition, X-Clip-Filename")

    def stream_video(self, attachment=False):
        url = parse_qs(urlparse(self.path).query).get("url", [""])[0]
        try:
            stream = clip_fetch_open(url)
        except Exception as e:  # never drop the connection without a reply
            if not isinstance(e, ClipFetchError):
                e = ClipFetchError(
                    "Couldn't fetch that link. Check it is public and try again.")
            b = json.dumps({"error": str(e)}).encode()
            self.send_response(e.code)
            self._clip_cors()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        self.send_response(200)
        self._clip_cors()
        self.send_header("Content-Type", stream.ctype)
        self.send_header("Content-Disposition",
                         ("attachment" if attachment else "inline")
                         + "; filename*=UTF-8''" + quote(stream.filename))
        self.send_header("X-Clip-Filename", quote(stream.filename))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if stream.length:
            self.send_header("Content-Length", str(stream.length))
        self.end_headers()
        sent = 0
        try:
            while True:
                chunk = stream.read(256 * 1024)
                if not chunk:
                    break
                sent += len(chunk)
                if sent > CLIP_FETCH_MAX:
                    break
                self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            stream.close()

    def do_HEAD(self):
        # Uptime/health checkers use HEAD; BaseHTTPRequestHandler would
        # otherwise answer 501. Never trigger a download for HEAD.
        if urlparse(self.path).path.startswith("/api/"):
            self._head_only = True
            return self.send_json({"error": "Method not allowed"}, 405)
        self._head_only = True
        return self.do_GET()

    def do_GET(self):
        path = urlparse(self.path).path
        if path != "/" and path.endswith("/"):
            stripped = path.rstrip("/")
            if stripped in TOOLS or stripped in PLATFORMS or stripped in PAGES \
                    or stripped in ("/dmca", "/health", "/robots.txt",
                                    "/sitemap.xml", "/manifest.webmanifest",
                                    "/sw.js"):
                self.send_response(301)
                self.send_header("Location", stripped)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        if path == "/health":
            return self.send_json({"ok": True})
        if path in ("/manifest.webmanifest", "/sw.js",
                    "/icons/icon-192.png", "/icons/icon-512.png",
                    "/icons/apple-touch-icon.png"):
            fp = os.path.join(os.path.dirname(__file__), "pwa", path.lstrip("/"))
            try:
                data = open(fp, "rb").read()
            except OSError:
                return self.send_body(b"Not found", "text/plain", 404)
            ctype = ("application/manifest+json" if path.endswith(".webmanifest")
                     else "application/javascript" if path.endswith(".js")
                     else "image/png")
            # sw.js/manifest must revalidate or PWA updates can sit in
            # the browser HTTP cache long after a deploy.
            cache = ("no-cache" if path in ("/sw.js", "/manifest.webmanifest")
                     else "public, max-age=604800")
            return self.send_body(data, ctype, cache_control=cache)
        if path == "/robots.txt":
            b = f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n".encode()
            return self.send_body(b, "text/plain")
        if path == "/sitemap.xml":
            urls = ["/"] + list(TOOLS.keys()) + list(PLATFORMS.keys()) + list(PAGES.keys()) + ["/dmca"]
            b = (
                "<?xml version='1.0' encoding='UTF-8'?>"
                "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"
                + "".join(f"<url><loc>{SITE_URL}{u}</loc></url>" for u in urls)
                + "</urlset>"
            ).encode()
            return self.send_body(b, "application/xml")
        if path in TOOLS:
            return self.send_body(tool_page(path).encode(), "text/html")
        if path in PLATFORMS:
            return self.send_body(platform_html(path).encode(), "text/html")
        if path == "/dmca":
            return self.send_body(
                page_html(path, "DMCA / Takedown", dmca_body()).encode(), "text/html"
            )
        if path in PAGES:
            t, body = PAGES[path]
            return self.send_body(
                page_html(path, t, html.escape(body)).encode(), "text/html"
            )
        if path == "/api/clip-fetch":
            return self.stream_video()
        if path == "/api/download":
            # Any public video link, streamed via the safe clip-fetch path
            # (direct/Drive/Dropbox + yt-dlp/og:video page resolution).
            return self.stream_video(attachment=True)
        if path in ("/", "/index.html"):
            return self.send_body(home_html().encode(), "text/html")
        return self.send_body(
            page_html(path, "Page not found",
                      "That page does not exist. Use the links below.").encode(),
            "text/html", 404)

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
        except ValueError:
            return self.send_json({"error": "Invalid request"}, 400)
        if n < 0:
            return self.send_json({"error": "Invalid request"}, 400)
        if urlparse(self.path).path == "/api/mp4-to-mp3":
            if n > 52_000_000:
                return self.send_json({"error": "File too large, max 50MB"}, 413)
            raw = self.rfile.read(n)
            fname, data = parse_multipart(raw, self.headers.get("Content-Type",""))
            if not data:
                return self.send_json({"error": "No file received"}, 400)
            with tempfile.TemporaryDirectory() as td:
                src=os.path.join(td,"in.mp4"); dst=os.path.join(td,"audio.mp3")
                open(src,"wb").write(data)
                try:
                    r=subprocess.run(["ffmpeg","-y","-i",src,"-vn","-codec:a","libmp3lame","-b:a","192k",dst],
                                     capture_output=True,timeout=180)
                except FileNotFoundError:
                    return self.send_json({"error":"MP3 converter unavailable on server"},503)
                except subprocess.TimeoutExpired:
                    return self.send_json({"error":"Conversion timed out"},504)
                if r.returncode or not os.path.exists(dst):
                    return self.send_json({"error":"Could not convert. Use a valid MP4 with audio."},422)
                out=open(dst,"rb").read()
            self.send_response(200)
            self.send_header("Content-Type","audio/mpeg")
            self.send_header("Content-Disposition",'attachment; filename="audio.mp3"')
            self.send_header("Content-Length",str(len(out)));self.end_headers()
            self.wfile.write(out);return
        if urlparse(self.path).path in ("/api/merge-pdf", "/api/pdf-to-text"):
            if n > 52_000_000:
                return self.send_json(
                    {"error": "Files too large, max 50MB total"}, 413)
            files = parse_multipart_files(
                self.rfile.read(n), self.headers.get("Content-Type", ""))
            files = [(name, data) for name, data in files if data]
            try:
                if urlparse(self.path).path == "/api/merge-pdf":
                    if len(files) < 2:
                        return self.send_json(
                            {"error": "Choose at least 2 PDFs"}, 400)
                    if len(files) > PDF_MAX_FILES:
                        return self.send_json(
                            {"error": f"Too many files: max {PDF_MAX_FILES}"}, 400)
                    out = merge_pdfs(files)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/pdf")
                    self.send_header(
                        "Content-Disposition", 'attachment; filename="merged.pdf"')
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(out)))
                    self.end_headers()
                    self.wfile.write(out)
                    return
                if len(files) != 1:
                    return self.send_json({"error": "Choose one PDF"}, 400)
                text, pages = pdf_to_text(*files[0])
                return self.send_json({"text": text, "pages": pages})
            except PdfError as e:
                code = 503 if "unavailable" in str(e) else 422
                return self.send_json({"error": str(e)}, code)
        if urlparse(self.path).path == "/api/qr":
            if n > 4096:
                return self.send_json({"error": "Text too long"}, 413)
            try:
                text = json.loads(self.rfile.read(n) or b"{}").get("text", "")
            except (ValueError, AttributeError):
                return self.send_json({"error": "Invalid request"}, 400)
            if not isinstance(text, str) or not text.strip():
                return self.send_json({"error": "Enter text or URL first"}, 400)
            try:
                png = qr_png(text.strip())
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Disposition", 'inline; filename="qrcode.png"')
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(png)))
            self.end_headers()
            self.wfile.write(png)
            return
        if urlparse(self.path).path != "/api/info":
            return self.send_json({"error": "Not found"}, 404)
        if n > 8192:
            return self.send_json({"error": "Invalid request"}, 413)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.send_json({"error": "Invalid request"}, 400)
        url = body.get("url", "") if isinstance(body, dict) else ""
        if not isinstance(url, str):
            return self.send_json({"error": "Paste a full https URL"}, 400)
        err = valid(url)
        if err:
            return self.send_json({"error": err}, 400)
        url = url.strip()
        if _clip_is_direct(normalize_clip_url(url)):
            name = unquote(urlparse(normalize_clip_url(url)).path.rsplit("/", 1)[-1])
            return self.send_json({"title": name if name not in ("", "download", "uc") else "Your video",
                                   "duration": None, "thumbnail": None,
                                   "extractor": "direct"})
        # Same extractor strategies as the download path (impersonation,
        # YouTube player clients, TikTok API host): plain yt-dlp alone
        # failed links here that Download would have fetched fine, so
        # the user never even saw the Download button.
        try:
            info = _clip_ytdlp_resolve(url)
        except ClipFetchError as e:
            return self.send_json({"error": str(e)}, e.code)
        if info:
            return self.send_json({"title": info.get("title") or "Your video",
                                   "duration": info.get("duration"),
                                   "thumbnail": info.get("thumbnail"),
                                   "extractor": "yt-dlp"})
        # og:video fallback: page carries a playable stream
        try:
            if _clip_og_resolve(url):
                host = (urlparse(url).hostname or "video").removeprefix("www.")
                return self.send_json({"title": f"Video from {host}",
                                       "duration": None, "thumbnail": None,
                                       "extractor": "og:video"})
        except Exception:
            pass
        return self.send_json(
            {"error": "Couldn't find a playable video at that link. It may be "
                      "private, login-only or DRM-protected."}, 415)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print(f"Reelzyn http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
