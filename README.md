# SaveClip prototype
TikTok/Instagram/Facebook/Pinterest URL downloader. No YouTube.
Own/permitted content only; no login/cookies/DRM/private bypass.

## Run
```
cd ~/workspace/goals/1k-a-month-online/downloader
.venv/bin/python app.py
# http://localhost:8765
```
yt-dlp 2026.12.12 in .venv (with curl-cffi impersonation).

## Tested 2026-12-18
- UI loads, YouTube URL rejected.
- Public TikTok info fetch works (yt-dlp -j).
- Own Curiosity Cut Dune TikTok was age-gated/login-required -> correctly blocked, no bypass.

## Limits
- Platforms block datacenter IPs / age-gated / private / login posts often; Instagram/Facebook frequently require login (not bypassed).
- 200MB max, no playlist, MP4/best.
- Platform ToS + copyright risk remains even with disclaimer; app stores often reject downloaders.
- Hosting: needs VPS (bandwidth heavy), domain, HTTPS, rate-limit, abuse/DMCA page. Free hosts may block yt-dlp/IP.
- Monetization: ad slot + premium placeholders in UI. AdSense may reject downloader sites; alternatives are lower-quality ad networks. Premium needs payment processor (Stripe/Paystack/Flutterwave) + accounts.
- Traffic is the hard part: SEO "tiktok downloader" is saturated; tutorial Shorts/TikToks needed.
