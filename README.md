# Reelzyn
Any-public-video-link downloader (TikTok/Instagram/Facebook/Pinterest,
Drive/Dropbox, direct MP4 and other public video pages) plus free tools.
Own/permitted content only; no login/cookies/DRM/private bypass.
Copyright disclaimer + Chigodz ownership line are in the footer of every
page; wording is "Free", never "Free forever".

## Run
```
cd ~/workspace/goals/1k-a-month-online/reelzyn-repo
python3 app.py
# http://localhost:8765  (PORT env overrides)
```
Stdlib HTTP server (no Flask). Dependencies (requirements.txt): yt-dlp
(with curl-cffi impersonation) and pypdf; MP4-to-MP3 needs ffmpeg
(installed in the Dockerfile).

## Environment
- `SITE_URL` — public base URL for canonical/sitemap/robots.
- `DMCA_CONTACT_EMAIL` — takedown contact shown on /dmca when set.
- `ANALYTICS_ID` — GA measurement ID; gtag only injected when set.

## Limits
- Platforms block datacenter IPs / age-gated / private / login posts often; Instagram/Facebook frequently require login (not bypassed).
- 500MB max, no playlist, MP4/best. SSRF-hardened fetch: public IPs only,
  standard ports, pinned connections, every redirect/media host revalidated.
- Platform ToS + copyright risk remains even with disclaimer; app stores often reject downloaders.
- Monetization: Adsterra slots live. Payout route still to finish (see
  project memory); never click own ads.
