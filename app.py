#!/usr/bin/env python3
"""SaveReelz URL video downloader: TikTok/Instagram/Facebook/Pinterest only.
No YouTube, no login/cookies, no DRM/private bypass. Own/permitted content only.
Run: .venv/bin/python app.py  -> http://localhost:8765

Environment:
  SITE_URL             Public base URL for canonical/sitemap/robots
                       (default: the live Railway URL).
  DMCA_CONTACT_EMAIL   Public takedown contact shown on /dmca when set.
  ANALYTICS_ID         Google Analytics measurement ID (G-XXXXXXX); the
                       gtag snippet is only injected when this is set.
"""
import html, json, os, re, subprocess, tempfile, mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ALLOWED = ("tiktok.com", "instagram.com", "facebook.com", "fb.watch", "pinterest.com", "pin.it")
YTDLP = os.path.join(os.path.dirname(__file__), ".venv/bin/yt-dlp")
if not os.path.exists(YTDLP):
    YTDLP = "yt-dlp"

SITE_URL = os.environ.get(
    "SITE_URL", "https://saveclip-production-0058f609.up.railway.app"
).rstrip("/")
DMCA_CONTACT_EMAIL = os.environ.get("DMCA_CONTACT_EMAIL", "").strip()
ANALYTICS_ID = os.environ.get("ANALYTICS_ID", "").strip()

FAVICON = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' "
    "viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='20' "
    "fill='%23ffd60a'/%3E%3Ctext x='50' y='68' font-size='60' "
    "text-anchor='middle' font-family='Arial' font-weight='bold'%3ES"
    "%3C/text%3E%3C/svg%3E"
)

CSS = """*{box-sizing:border-box}html{min-height:100%}
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#fff;margin:0;padding:24px 18px 40px;line-height:1.55;min-height:100vh;
background:radial-gradient(900px 500px at 15% -5%,rgba(255,214,10,.35),transparent 60%),radial-gradient(800px 520px at 90% 0%,rgba(0,212,255,.32),transparent 60%),radial-gradient(700px 600px at 50% 110%,rgba(255,45,149,.28),transparent 60%),linear-gradient(160deg,#120826 0%,#1b0f3b 45%,#071a33 100%);background-attachment:fixed}
main{max-width:760px;margin:auto}h1{font-size:34px;line-height:1.15;margin:.2em 0}h2{margin-top:30px}
.brand{display:inline-flex;gap:8px;align-items:center;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.25);backdrop-filter:blur(8px);padding:7px 14px;border-radius:999px;font-weight:800;text-decoration:none;color:#fff}
.hero{text-align:center;padding:38px 22px 30px;margin:18px 0 8px;border-radius:24px;background:linear-gradient(135deg,rgba(255,214,10,.22),rgba(255,45,149,.20) 55%,rgba(0,212,255,.22));border:1px solid rgba(255,255,255,.28);box-shadow:0 18px 50px rgba(0,0,0,.35);backdrop-filter:blur(10px)}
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
@media(max-width:520px){.grid{grid-template-columns:1fr}.hero{padding:30px 16px 24px}}"""

TOOL_JS = """<script>
async function info(){out.innerHTML='Loading…';
 let r=await fetch('/api/info',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:u.value})});
 let d=await r.json(); if(d.error){out.innerHTML='❌ '+d.error;return}
 out.innerHTML=`<p><b>${d.title||''}</b> ${d.duration?'• '+d.duration+'s':''}</p>${d.thumbnail?`<img src="${d.thumbnail}">`:''}
 <button onclick="dl()">Download MP4</button>`}
function dl(){location='/api/download?url='+encodeURIComponent(u.value)}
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
        "<meta property='og:type' content='website'>"
        f"<meta property='og:title' content='{t}'>"
        f"<meta property='og:description' content='{d}'>"
        f"<meta property='og:url' content='{canonical}'>"
        "<meta name='twitter:card' content='summary'>"
        f"<meta name='twitter:title' content='{t}'>"
        f"<meta name='twitter:description' content='{d}'>"
        f"{analytics_html()}{schema_html}<style>{CSS}</style></head>"
    )


def tool_html(placeholder):
    return (
        "<div class=card><input id=u placeholder='"
        + html.escape(placeholder, quote=True)
        + "'><button onclick=info()>Get video</button><div id=out></div></div>"
    )


ADS_HTML = (
    "<div style='text-align:center;margin:20px auto;max-width:100%;overflow:hidden'>"
    "<script async data-cfasync='false' src='https://bauval.org/21/774458b1e5b3669dde23b3aa9c867a26'></script>"
    "<div id='container-774458b1e5b3669dde23b3aa9c867a26'></div></div>"
    "<div style='text-align:center;margin:20px auto;max-width:100%;overflow:hidden'>"
    "<script>atOptions={'key':'44a34db1e2e027e3cf1481a896e22e3f','format':'iframe','height':250,'width':300,'params':{}};</script>"
    "<script src='https://bauval.org/22/44a34db1e2e027e3cf1481a896e22e3f'></script></div>"
    "<div style='text-align:center;margin:20px auto;max-width:100%;overflow:hidden'>"
    "<script>atOptions={'key':'d54ab6a12bae1e5dbd586dcacd1a18ed','format':'iframe','height':50,'width':320,'params':{}};</script>"
    "<script src='https://bauval.org/22/d54ab6a12bae1e5dbd586dcacd1a18ed'></script></div>"
)

FOOTER = (
    ADS_HTML
    + "<footer><p><a href=/>SaveReelz home</a> · "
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
    "<small>Only download content you own or have permission for. "
    "No YouTube, private, login-only or DRM content. "
    "Respect creators &amp; platform terms.</small></footer>"
)


def home_html():
    schema = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "SaveReelz",
        "url": SITE_URL + "/",
        "applicationCategory": "MultimediaApplication",
        "operatingSystem": "Any",
        "description": "Paste a public TikTok, Instagram, Facebook or Pinterest "
                       "video URL and download MP4 of content you own or may use.",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }
    return (
        head(
            "SaveReelz — TikTok, Instagram, Facebook & Pinterest Video Downloader",
            "SaveReelz: paste a public TikTok, Instagram, Facebook or Pinterest "
            "video URL and download MP4. Own or permitted content only.",
            "/",
            schema,
        )
        + "<body><main><section class=hero><a class=brand href=/>⬇️ SaveReelz</a>"
        "<h1>Save your videos.<br><span>Keep them forever.</span></h1>"
        "<p>Download your own / permitted videos from TikTok, Instagram, "
        "Facebook &amp; Pinterest — paste the link, get the MP4.</p>"
        "<div class=badges><span>🎵 TikTok</span><span>📸 Instagram</span>"
        "<span>👍 Facebook</span><span>📌 Pinterest</span>"
        "<span>✨ Free · No signup · No app</span></div></section>"
        + tool_html("https://www.tiktok.com/@you/video/...")
        + "<div class=card><b>How it works</b><ol>"
        "<li>Copy the link to your own public video.</li>"
        "<li>Paste it above and tap <b>Get video</b>.</li>"
        "<li>Tap <b>Download MP4</b> to save the file to your phone or computer.</li>"
        "</ol><p>No app install and no account. Back up your own videos before "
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
        + "</body></html>"
    )


# path -> (platform name, example placeholder, intro, platform-specific FAQ)
PLATFORMS = {
    "/tiktok-downloader": (
        "TikTok",
        "https://www.tiktok.com/@you/video/...",
        "Back up your own TikTok videos as MP4 files. If your account is ever "
        "restricted or a video is removed, a saved copy means your work is not "
        "gone. SaveReelz works from the public video link — no app install, no login.",
        ("How do I copy my TikTok video link?",
         "Open your video in TikTok, tap Share, then Copy link. Paste that link "
         "into the box above."),
    ),
    "/instagram-downloader": (
        "Instagram",
        "https://www.instagram.com/reel/...",
        "Save your own Instagram Reels and videos as MP4 files before you delete "
        "an account, change your feed, or repost your own work elsewhere. "
        "SaveReelz works from the public Reel link — no app install, no login.",
        ("How do I copy my Instagram Reel link?",
         "Open the Reel, tap the share/paper-plane icon, then Copy link. Paste "
         "that link into the box above."),
    ),
    "/facebook-downloader": (
        "Facebook",
        "https://www.facebook.com/reel/...",
        "Save your own Facebook videos and Reels as MP4 files so you can keep a "
        "copy in your gallery or repost your own work on another platform. "
        "SaveReelz works from the public video link — no app install, no login.",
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
        (f"Is SaveReelz free for {name} videos?",
         "Yes. Paste a public link, tap Get video, then Download MP4. "
         "There is no account and nothing to install."),
        ("Which videos can I download?",
         "Only public videos you own or have permission to download. Private, "
         "login-only, paywalled or DRM-protected content is not supported, "
         "and YouTube links are rejected."),
        ("Does it work on my phone?",
         "Yes. SaveReelz runs in your phone or desktop browser on Android, "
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
            f"{name} Video Downloader — Save Your Own {name} Videos as MP4 | SaveReelz",
            f"Paste a public {name} video URL to save MP4 of content you own "
            "or have permission to use. Free, no app, no login.",
            path,
            schema,
        )
        + f"<body><main><a class=brand href=/>⬇️ SaveReelz</a><h1>{name} Video Downloader</h1><p>{html.escape(intro)}</p>"
        + tool_html(placeholder)
        + f"<h2>How to save your own {name} video</h2><ol>{steps}</ol>"
        "<p>Creators use this to back up their catalogue before an account "
        "problem, keep a clean master copy of a post, and repost their own "
        "work to other platforms without screen-recording. Only download "
        "videos you own or have permission to use, and respect the "
        "platform's terms.</p>"
        f"<h2>{name} downloader FAQ</h2>{faq_html}"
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
        "and proof of ownership to request blocking/removal. SaveReelz does "
        "not host a public library of videos; it only processes a URL a "
        "visitor submits for content they own or may use."
    )


PAGES = {
    "/privacy": ("Privacy Policy",
                 "SaveReelz does not require accounts. URLs submitted are processed "
                 "to fetch the requested public video and are not sold. "
                 "Hosting/analytics/ad partners may use cookies and logs. "
                 "Do not submit private links."),
    "/terms": ("Terms of Use",
               "Use SaveReelz only for videos you own or have permission to "
               "download. No YouTube, private, login-only, DRM or paywalled "
               "content. You are responsible for respecting copyright and "
               "platform terms. Service provided as-is."),
    "/about": ("About SaveReelz",
               "SaveReelz is a simple URL-to-MP4 tool for public TikTok, "
               "Instagram, Facebook and Pinterest videos you own or may use. "
               "It exists so creators can back up and repost their own work "
               "without installing an app or handing over a login."),
}


def page_html(path, title, body):
    return (
        head(f"{title} — SaveReelz", body[:155], path)
        + f"<body><main><a class=brand href=/>⬇️ SaveReelz</a><h1>{html.escape(title)}</h1><p>{body}</p>"
        + FOOTER
        + "</main></body></html>"
    )


def valid(url):
    p = urlparse(url.strip())
    if p.scheme not in ("http", "https"):
        return "Paste a full https URL"
    h = (p.hostname or "").lower()
    if "youtube" in h or "youtu.be" in h:
        return "YouTube not supported"
    if not any(h == a or h.endswith("." + a) for a in ALLOWED):
        return "Only TikTok, Instagram, Facebook, Pinterest URLs"
    return None


def run_ytdlp(args, timeout=120):
    return subprocess.run(
        [YTDLP, "--no-playlist", "--no-warnings", "--max-filesize", "200M"] + args,
        capture_output=True, text=True, timeout=timeout,
    )


# ---------- Free tools (mostly client-side: files stay on device) ----------
TOOLS = {
 "/qr-code-generator": ("QR Code Generator",
   "Create a free QR code for a link, Wi-Fi, WhatsApp or text. Download PNG, no signup, no watermark.",
   """<div class=card><label>Text or URL</label><input id=t placeholder="https://example.com">
   <button onclick=make()>Create QR code</button><div id=out style="text-align:center;margin-top:16px"></div></div>
   <script src="https://cdn.jsdelivr.net/npm/qrcode@1.5.3/build/qrcode.min.js"></script><script>
   async function make(){if(!t.value)return alert('Enter text or URL');
   let url=await QRCode.toDataURL(t.value,{width:512,margin:2});
   out.innerHTML=`<img src="${url}" style="background:#fff;padding:12px"><br><a href="${url}" download="qrcode.png"><button>Download PNG</button></a>`}
   </script>""",
   [("Is this QR generator free?","Yes, unlimited QR codes with no watermark or signup."),
    ("Do QR codes expire?","No. The code contains your text/link directly and works forever.")]),
 "/word-counter": ("Word Counter",
   "Count words, characters, sentences and reading time instantly. Free online word counter, text stays in your browser.",
   """<div class=card><textarea id=t rows=10 placeholder="Paste your text here..." oninput=count()></textarea>
   <p id=out><b>0</b> words · <b>0</b> characters</p></div><script>
   function count(){let v=t.value,w=(v.trim().match(/\S+/g)||[]).length,
   s=(v.match(/[.!?]+/g)||[]).length;
   out.innerHTML=`<b>${w}</b> words · <b>${v.length}</b> characters · <b>${s}</b> sentences · ~<b>${Math.max(1,Math.round(w/200))}</b> min read`}
   </script>""",
   [("Is my text uploaded?","No, counting happens in your browser."),
    ("What counts as a word?","Groups of characters separated by spaces.")]),
 "/compress-image": ("Compress Image",
   "Compress JPG, PNG and WebP images free online. Reduce image file size in your browser, no upload, no signup.",
   """<div class=card><label>Choose image</label><input type=file id=f accept="image/*">
   <label>Quality <span id=qv>70</span>%</label><input type=range id=q min=10 max=95 value=70 oninput=qv.textContent=q.value>
   <button onclick=go()>Compress & download</button><p id=out></p></div><script>
   async function go(){let file=f.files[0];if(!file)return alert('Choose image');
   let img=new Image();img.src=URL.createObjectURL(file);await img.decode();
   let c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;
   c.getContext('2d').drawImage(img,0,0);
   c.toBlob(b=>{out.textContent=`${(file.size/1024).toFixed(0)}KB → ${(b.size/1024).toFixed(0)}KB`;
   let a=document.createElement('a');a.href=URL.createObjectURL(b);
   a.download=file.name.replace(/\.[^.]+$/,'')+'-compressed.jpg';a.click()},'image/jpeg',q.value/100)}
   </script>""",
   [("Are images uploaded?","No, compression happens on your device."),
    ("Which formats?","JPG, PNG, WebP and most phone photos. Output is JPG.")]),
 "/mp4-to-mp3": ("MP4 to MP3 Converter",
   "Convert MP4 video to MP3 audio free online. Upload a video you own, download the MP3. Max 50MB.",
   """<div class=card><form method=post action=/api/mp4-to-mp3 enctype=multipart/form-data>
   <label>Choose MP4 video (max 50MB)</label><input type=file name=file accept="video/mp4,video/*" required>
   <button>Convert to MP3</button></form><p><small>Only convert videos you own or may use. Files are processed then deleted.</small></p></div>""",
   [("Is MP4 to MP3 free?","Yes for files up to 50MB."),
    ("What quality is the MP3?","192kbps stereo MP3.")]),
 "/merge-pdf": ("Merge PDF",
   "Merge PDF files into one free online. Combine PDFs in your browser — files are not uploaded. No signup.",
   """<div class=card><label>Choose 2+ PDF files</label><input type=file id=f accept="application/pdf" multiple>
   <button onclick=go()>Merge & download</button><p id=out></p></div>
   <script src="https://cdn.jsdelivr.net/npm/pdf-lib@1.17.1/dist/pdf-lib.min.js"></script><script>
   async function go(){if(f.files.length<2)return alert('Choose at least 2 PDFs');out.textContent='Merging…';
   const {PDFDocument}=PDFLib,doc=await PDFDocument.create();
   for(let file of f.files){let src=await PDFDocument.load(await file.arrayBuffer());
   (await doc.copyPages(src,src.getPageIndices())).forEach(p=>doc.addPage(p))}
   let bytes=await doc.save(),a=document.createElement('a');
   a.href=URL.createObjectURL(new Blob([bytes],{type:'application/pdf'}));
   a.download='merged.pdf';a.click();out.textContent='Done ✓'}
   </script>""",
   [("Are PDFs uploaded?","No, merging happens in your browser."),
    ("How many PDFs can I merge?","As many as your device can handle.")]),
 "/pdf-to-text": ("PDF to Text",
   "Extract text from a PDF free online in your browser. Copy the text or download as .txt. No upload, no signup.",
   """<div class=card><label>Choose PDF</label><input type=file id=f accept="application/pdf">
   <button onclick=go()>Extract text</button><textarea id=t rows=12 placeholder="Extracted text appears here"></textarea>
   <button onclick="let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([t.value],{type:'text/plain'}));a.download='extracted.txt';a.click()">Download .txt</button></div>
   <script src="https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js"></script><script>
   pdfjsLib.GlobalWorkerOptions.workerSrc='https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js';
   async function go(){let file=f.files[0];if(!file)return alert('Choose PDF');t.value='Reading…';
   let pdf=await pdfjsLib.getDocument({data:await file.arrayBuffer()}).promise,out=[];
   for(let i=1;i<=pdf.numPages;i++){let page=await pdf.getPage(i),c=await page.getTextContent();
   out.push(c.items.map(x=>x.str).join(' '))}
   t.value=out.join('\n\n')}
   </script>""",
   [("Is the PDF uploaded?","No, text extraction happens in your browser."),
    ("Does it work on scanned PDFs?","Scanned image PDFs need OCR, which this basic tool does not do.")]),
}
for _alias,_fmt,_to in [("/jpg-to-png","JPG","PNG"),("/png-to-jpg","PNG","JPG")]:
    TOOLS[_alias]=(f"{_fmt} to {_to} Converter",
      f"Convert {_fmt} to {_to} free online in your browser. No upload, no signup, no watermark.",
      f"""<div class=card><label>Choose {_fmt} image</label><input type=file id=f accept="image/*">
      <button onclick=go()>Convert to {_to} & download</button></div><script>
      async function go(){{let file=f.files[0];if(!file)return alert('Choose image');
      let img=new Image();img.src=URL.createObjectURL(file);await img.decode();
      let c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;
      let x=c.getContext('2d');{'x.fillStyle="#fff";x.fillRect(0,0,c.width,c.height);' if _to=="JPG" else ''}
      x.drawImage(img,0,0);
      c.toBlob(b=>{{let a=document.createElement('a');a.href=URL.createObjectURL(b);
      a.download=file.name.replace(/\.[^.]+$/,'')+'.{_to.lower()}';a.click()}},
      'image/{'jpeg' if _to=='JPG' else 'png'}',0.92)}}
      </script>""",
      [("Are images uploaded?","No, conversion happens on your device."),
       ("Is it free?","Yes, unlimited with no watermark.")])

def tool_page(path):
    title, desc, body, faqs = TOOLS[path]
    schema={"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
        {"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faqs]}
    faq="".join(f"<h3>{html.escape(q)}</h3><p>{html.escape(a)}</p>" for q,a in faqs)
    others=" · ".join(f"<a href={p}>{t}</a>" for p,(t,*_r) in TOOLS.items() if p!=path)
    return (head(f"{title} — Free Online | SaveReelz", desc, path, schema)
      + f"<body><main><a class=brand href=/>⬇️ SaveReelz</a><h1>{html.escape(title)}</h1><p>{html.escape(desc)}</p>"
      + body + f"<h2>FAQ</h2>{faq}<p>More free tools: {others}</p>"
      + FOOTER + "</main></body></html>")

def parse_multipart(body, content_type):
    m=re.search(r"boundary=(.+)", content_type or "")
    if not m: return None,None
    boundary=("--"+m.group(1).strip().strip('"')).encode()
    for part in body.split(boundary):
        if b'filename="' in part:
            head_b,_,data=part.partition(b"\r\n\r\n")
            name=re.search(rb'filename="([^"]*)"',head_b)
            return (name.group(1).decode() if name else "video.mp4"), data[:-2] if data.endswith(b"\r\n") else data
    return None,None

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def send_body(self, b, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/health":
            return self.send_json({"ok": True})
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
        if path == "/api/download":
            url = parse_qs(urlparse(self.path).query).get("url", [""])[0]
            err = valid(url)
            if err:
                return self.send_json({"error": err}, 400)
            with tempfile.TemporaryDirectory() as td:
                r = run_ytdlp(["-f", "mp4/best", "-o", os.path.join(td, "video.%(ext)s"), url], 300)
                files = [os.path.join(td, f) for f in os.listdir(td)]
                if r.returncode or not files:
                    return self.send_json(
                        {"error": "Download failed. Public/permitted video only; login/private blocked."}, 502)
                f = files[0]
                data = open(f, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", mimetypes.guess_type(f)[0] or "video/mp4")
                self.send_header("Content-Disposition", f'attachment; filename="{os.path.basename(f)}"')
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            return
        return self.send_body(home_html().encode(), "text/html")

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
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
        body = json.loads(self.rfile.read(n) or b"{}")
        url = body.get("url", "")
        err = valid(url)
        if err:
            return self.send_json({"error": err}, 400)
        try:
            r = run_ytdlp(["-j", "--skip-download", url], 90)
        except subprocess.TimeoutExpired:
            return self.send_json({"error": "Timed out"}, 504)
        if r.returncode:
            return self.send_json(
                {"error": "Could not fetch. Public/permitted video only; login/private blocked."}, 502)
        d = json.loads(r.stdout.splitlines()[0])
        self.send_json({"title": d.get("title"), "duration": d.get("duration"),
                        "thumbnail": d.get("thumbnail"), "extractor": d.get("extractor")})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print(f"SaveReelz http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
