#!/usr/bin/env python3
"""Prototype URL video downloader: TikTok/Instagram/Facebook/Pinterest only.
No YouTube, no login/cookies, no DRM/private bypass. Own/permitted content only.
Run: .venv/bin/python app.py  -> http://localhost:8765
"""
import json, os, re, subprocess, tempfile, mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ALLOWED = ("tiktok.com","instagram.com","facebook.com","fb.watch","pinterest.com","pin.it")
YTDLP = os.path.join(os.path.dirname(__file__), ".venv/bin/yt-dlp")
if not os.path.exists(YTDLP): YTDLP = "yt-dlp"

HTML = """<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>
<title>SaveClip — TikTok, Instagram, Facebook & Pinterest Video Downloader</title><meta name=description content='SaveClip: paste a public TikTok, Instagram, Facebook or Pinterest video URL and download MP4. Own or permitted content only.'><meta property='og:title' content='SaveClip Video Downloader'><meta property='og:description' content='Paste URL, get MP4. No YouTube.'>
<style>body{font-family:system-ui;background:#0f0f1a;color:#fff;margin:0;padding:24px}main{max-width:640px;margin:auto}
h1{font-size:32px}.card{background:#1b1b2e;border-radius:16px;padding:20px;margin:16px 0}
input{width:100%;box-sizing:border-box;padding:14px;border-radius:10px;border:0;font-size:16px}
button{width:100%;padding:14px;margin-top:10px;border:0;border-radius:10px;background:#ffd60a;font-weight:700;font-size:16px;cursor:pointer}
.ad{border:2px dashed #555;color:#aaa;text-align:center;padding:28px;border-radius:12px}
small{color:#aaa}img{max-width:100%;border-radius:10px}</style>
<main><h1>⬇️ SaveClip</h1><p>Download your own / permitted videos from TikTok, Instagram, Facebook & Pinterest. Paste URL:</p>
<div class=card><input id=u placeholder='https://www.tiktok.com/@you/video/...'>
<button onclick=info()>Get video</button><div id=out></div></div>
<div class=ad>AD SLOT — AdSense / ad network here</div>
<div class=card><b>Premium ⭐</b><p>No ads • HD • batch downloads — coming soon</p><button disabled>Go Premium</button></div>
<small>Only download content you own or have permission for. No YouTube, private, login-only or DRM content. Respect creators & platform terms.</small><p><a style=color:#ffd60a href=/tiktok-downloader>TikTok downloader</a> · <a style=color:#ffd60a href=/instagram-downloader>Instagram</a> · <a style=color:#ffd60a href=/facebook-downloader>Facebook</a> · <a style=color:#ffd60a href=/pinterest-downloader>Pinterest</a> · <a style=color:#ffd60a href=/privacy>Privacy</a> · <a style=color:#ffd60a href=/terms>Terms</a> · <a style=color:#ffd60a href=/dmca>DMCA</a></p></main>
<script>
async function info(){out.innerHTML='Loading…';
 let r=await fetch('/api/info',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:u.value})});
 let d=await r.json(); if(d.error){out.innerHTML='❌ '+d.error;return}
 out.innerHTML=`<p><b>${d.title||''}</b> ${d.duration?'• '+d.duration+'s':''}</p>${d.thumbnail?`<img src="${d.thumbnail}">`:''}
 <button onclick="dl()">Download MP4</button>`}
function dl(){location='/api/download?url='+encodeURIComponent(u.value)}
</script>"""


PAGES={
"/tiktok-downloader":("TikTok Video Downloader","Paste a public TikTok video URL to save MP4 of content you own or have permission to use."),
"/instagram-downloader":("Instagram Video Downloader","Paste a public Instagram reel/video URL to save MP4 of content you own or have permission to use."),
"/facebook-downloader":("Facebook Video Downloader","Paste a public Facebook video/reel URL to save MP4 of content you own or have permission to use."),
"/pinterest-downloader":("Pinterest Video Downloader","Paste a public Pinterest video pin URL to save MP4 of content you own or have permission to use."),
"/privacy":("Privacy Policy","SaveClip does not require accounts. URLs submitted are processed to fetch the requested public video and are not sold. Hosting/analytics/ad partners may use cookies and logs. Do not submit private links."),
"/terms":("Terms of Use","Use SaveClip only for videos you own or have permission to download. No YouTube, private, login-only, DRM or paywalled content. You are responsible for respecting copyright and platform terms. Service provided as-is."),
"/dmca":("DMCA / Takedown","Rights holders: contact the site operator with the URL and proof of ownership to request blocking/removal. SaveClip does not host a public library of videos."),
"/about":("About SaveClip","SaveClip is a simple URL-to-MP4 tool for public TikTok, Instagram, Facebook and Pinterest videos you own or may use."),
}
def page_html(title,body):
    return f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{title} — SaveClip</title><meta name=description content='{body}'><style>body{{font-family:system-ui;background:#0f0f1a;color:#fff;margin:0;padding:24px}}main{{max-width:720px;margin:auto}}a{{color:#ffd60a}}.ad{{border:2px dashed #555;color:#aaa;text-align:center;padding:28px;border-radius:12px;margin:20px 0}}</style><main><h1>{title}</h1><p>{body}</p><div class=ad>AD SLOT</div><p><a href=/>← Use SaveClip</a> · <a href=/privacy>Privacy</a> · <a href=/terms>Terms</a></p></main>"

def valid(url):
    p=urlparse(url.strip())
    if p.scheme not in ("http","https"): return "Paste a full https URL"
    h=(p.hostname or "").lower()
    if "youtube" in h or "youtu.be" in h: return "YouTube not supported"
    if not any(h==a or h.endswith("."+a) for a in ALLOWED): return "Only TikTok, Instagram, Facebook, Pinterest URLs"
    return None

def run_ytdlp(args, timeout=120):
    return subprocess.run([YTDLP,"--no-playlist","--no-warnings","--max-filesize","200M"]+args,
        capture_output=True,text=True,timeout=timeout)

class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send_json(self,obj,code=200):
        b=json.dumps(obj).encode(); self.send_response(code)
        self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        path=urlparse(self.path).path
        if path=="/health": return self.send_json({"ok":True})
        if path=="/robots.txt":
            b=b"User-agent: *\nAllow: /\nSitemap: /sitemap.xml\n"; self.send_response(200); self.send_header("Content-Type","text/plain"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b); return
        if path=="/sitemap.xml":
            urls=["/"]+list(PAGES.keys()); b=("<?xml version='1.0'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"+"".join(f"<url><loc>{u}</loc></url>" for u in urls)+"</urlset>").encode(); self.send_response(200); self.send_header("Content-Type","application/xml"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b); return
        if path in PAGES:
            t,body=PAGES[path]; b=page_html(t,body).encode(); self.send_response(200); self.send_header("Content-Type","text/html"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b); return
        if self.path.startswith("/api/download"):
            from urllib.parse import parse_qs
            url=parse_qs(urlparse(self.path).query).get("url",[""])[0]
            err=valid(url)
            if err: return self.send_json({"error":err},400)
            with tempfile.TemporaryDirectory() as td:
                r=run_ytdlp(["-f","mp4/best","-o",os.path.join(td,"video.%(ext)s"),url],300)
                files=[os.path.join(td,f) for f in os.listdir(td)]
                if r.returncode or not files:
                    return self.send_json({"error":"Download failed. Public/permitted video only; login/private blocked."},502)
                f=files[0]; data=open(f,"rb").read()
                self.send_response(200); self.send_header("Content-Type",mimetypes.guess_type(f)[0] or "video/mp4")
                self.send_header("Content-Disposition",f'attachment; filename="{os.path.basename(f)}"')
                self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
            return
        b=HTML.encode(); self.send_response(200); self.send_header("Content-Type","text/html"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        n=int(self.headers.get("Content-Length",0)); body=json.loads(self.rfile.read(n) or b"{}")
        url=body.get("url",""); err=valid(url)
        if err: return self.send_json({"error":err},400)
        try: r=run_ytdlp(["-j","--skip-download",url],90)
        except subprocess.TimeoutExpired: return self.send_json({"error":"Timed out"},504)
        if r.returncode: return self.send_json({"error":"Could not fetch. Public/permitted video only; login/private blocked."},502)
        d=json.loads(r.stdout.splitlines()[0])
        self.send_json({"title":d.get("title"),"duration":d.get("duration"),"thumbnail":d.get("thumbnail"),"extractor":d.get("extractor")})

if __name__=="__main__":
    port=int(os.environ.get("PORT","8765")); print(f"SaveClip http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0",port),H).serve_forever()
