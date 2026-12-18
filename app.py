#!/usr/bin/env python3
"""SaveClip URL video downloader: TikTok/Instagram/Facebook/Pinterest only.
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

CSS = """body{font-family:system-ui;background:#0f0f1a;color:#fff;margin:0;padding:24px;line-height:1.55}
main{max-width:720px;margin:auto}h1{font-size:32px}h2{margin-top:28px}
.card{background:#1b1b2e;border-radius:16px;padding:20px;margin:16px 0}
input{width:100%;box-sizing:border-box;padding:14px;border-radius:10px;border:0;font-size:16px}
button{width:100%;padding:14px;margin-top:10px;border:0;border-radius:10px;background:#ffd60a;font-weight:700;font-size:16px;cursor:pointer}
small{color:#aaa}img{max-width:100%;border-radius:10px}a{color:#ffd60a}
footer{margin-top:32px;font-size:14px}"""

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


FOOTER = (
    "<footer><p><a href=/>SaveClip home</a> · "
    "<a href=/tiktok-downloader>TikTok downloader</a> · "
    "<a href=/instagram-downloader>Instagram downloader</a> · "
    "<a href=/facebook-downloader>Facebook downloader</a> · "
    "<a href=/pinterest-downloader>Pinterest downloader</a></p>"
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
        "name": "SaveClip",
        "url": SITE_URL + "/",
        "applicationCategory": "MultimediaApplication",
        "operatingSystem": "Any",
        "description": "Paste a public TikTok, Instagram, Facebook or Pinterest "
                       "video URL and download MP4 of content you own or may use.",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }
    return (
        head(
            "SaveClip — TikTok, Instagram, Facebook & Pinterest Video Downloader",
            "SaveClip: paste a public TikTok, Instagram, Facebook or Pinterest "
            "video URL and download MP4. Own or permitted content only.",
            "/",
            schema,
        )
        + "<body><main><h1>⬇️ SaveClip</h1>"
        "<p>Download your own / permitted videos from TikTok, Instagram, "
        "Facebook &amp; Pinterest. Paste URL:</p>"
        + tool_html("https://www.tiktok.com/@you/video/...")
        + "<div class=card><b>How it works</b><ol>"
        "<li>Copy the link to your own public video.</li>"
        "<li>Paste it above and tap <b>Get video</b>.</li>"
        "<li>Tap <b>Download MP4</b> to save the file to your phone or computer.</li>"
        "</ol><p>No app install and no account. Back up your own videos before "
        "an account problem, repost your own MP4 to another platform, or keep a "
        "clean copy of your best work.</p></div>"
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
        "gone. SaveClip works from the public video link — no app install, no login.",
        ("How do I copy my TikTok video link?",
         "Open your video in TikTok, tap Share, then Copy link. Paste that link "
         "into the box above."),
    ),
    "/instagram-downloader": (
        "Instagram",
        "https://www.instagram.com/reel/...",
        "Save your own Instagram Reels and videos as MP4 files before you delete "
        "an account, change your feed, or repost your own work elsewhere. "
        "SaveClip works from the public Reel link — no app install, no login.",
        ("How do I copy my Instagram Reel link?",
         "Open the Reel, tap the share/paper-plane icon, then Copy link. Paste "
         "that link into the box above."),
    ),
    "/facebook-downloader": (
        "Facebook",
        "https://www.facebook.com/reel/...",
        "Save your own Facebook videos and Reels as MP4 files so you can keep a "
        "copy in your gallery or repost your own work on another platform. "
        "SaveClip works from the public video link — no app install, no login.",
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
        (f"Is SaveClip free for {name} videos?",
         "Yes. Paste a public link, tap Get video, then Download MP4. "
         "There is no account and nothing to install."),
        ("Which videos can I download?",
         "Only public videos you own or have permission to download. Private, "
         "login-only, paywalled or DRM-protected content is not supported, "
         "and YouTube links are rejected."),
        ("Does it work on my phone?",
         "Yes. SaveClip runs in your phone or desktop browser on Android, "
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
            f"{name} Video Downloader — Save Your Own {name} Videos as MP4 | SaveClip",
            f"Paste a public {name} video URL to save MP4 of content you own "
            "or have permission to use. Free, no app, no login.",
            path,
            schema,
        )
        + f"<body><main><h1>{name} Video Downloader</h1><p>{html.escape(intro)}</p>"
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
        "and proof of ownership to request blocking/removal. SaveClip does "
        "not host a public library of videos; it only processes a URL a "
        "visitor submits for content they own or may use."
    )


PAGES = {
    "/privacy": ("Privacy Policy",
                 "SaveClip does not require accounts. URLs submitted are processed "
                 "to fetch the requested public video and are not sold. "
                 "Hosting/analytics/ad partners may use cookies and logs. "
                 "Do not submit private links."),
    "/terms": ("Terms of Use",
               "Use SaveClip only for videos you own or have permission to "
               "download. No YouTube, private, login-only, DRM or paywalled "
               "content. You are responsible for respecting copyright and "
               "platform terms. Service provided as-is."),
    "/about": ("About SaveClip",
               "SaveClip is a simple URL-to-MP4 tool for public TikTok, "
               "Instagram, Facebook and Pinterest videos you own or may use. "
               "It exists so creators can back up and repost their own work "
               "without installing an app or handing over a login."),
}


def page_html(path, title, body):
    return (
        head(f"{title} — SaveClip", body[:155], path)
        + f"<body><main><h1>{html.escape(title)}</h1><p>{body}</p>"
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
            urls = ["/"] + list(PLATFORMS.keys()) + list(PAGES.keys()) + ["/dmca"]
            b = (
                "<?xml version='1.0' encoding='UTF-8'?>"
                "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"
                + "".join(f"<url><loc>{SITE_URL}{u}</loc></url>" for u in urls)
                + "</urlset>"
            ).encode()
            return self.send_body(b, "application/xml")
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
    print(f"SaveClip http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
