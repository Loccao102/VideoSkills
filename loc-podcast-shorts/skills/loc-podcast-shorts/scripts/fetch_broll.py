#!/usr/bin/env python3
"""Automatic copyright-safe editorial real-photo B-roll fetcher for loc-podcast-shorts (v2.2).

Fetches high-resolution open-licensed photography (CC0 / Unsplash-mirror / CC-BY via Wikimedia Commons API,
no API key needed), saves optimized JPEGs into WORKDIR/uploads/broll_<name>.jpg, and logs attribution in
WORKDIR/uploads/broll_credits.json. Always visually inspect downloaded images before rendering.

Usage:
    python fetch_broll.py --query "laptop workspace night" --name hook
    python fetch_broll.py --query "team strategy discussion office" --name trust --pick 0
    python fetch_broll.py --query "coding screen developer" --name ai --list-only
"""
import argparse
import io
import json
import os
import re
import urllib.parse
import urllib.request

from PIL import Image

from common import work_path

UA = "LocPodcastShorts/2.2 (editorial-broll-fetcher; https://commons.wikimedia.org)"
ALLOWED_LICENSES = ("cc0", "pd", "public domain", "cc-by", "cc by", "unsplash")
BAD_TITLE_WORDS = ("logo", "icon", "flag", "diagram", "chart", "map", "screenshot", "wikipedia", "pdf", "svg", "meme", "coat of arms", "portrait of")


def _clean_html(s):
    return re.sub(r"<[^>]+>", "", str(s or "")).strip()


def search_commons(query, limit=12):
    params = urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrnamespace": 6,
        "gsrsearch": f"filetype:bitmap {query}",
        "gsrlimit": limit,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1600,
        "format": "json",
    })
    url = f"https://commons.wikimedia.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    pages = list((data.get("query") or {}).get("pages", {}).values())
    results = []
    for p in pages:
        title = p.get("title", "")
        low_t = title.lower()
        if any(bad in low_t for bad in BAD_TITLE_WORDS):
            continue
        ii = (p.get("imageinfo") or [{}])[0]
        mime = ii.get("mime", "")
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            continue
        w, h = int(ii.get("width", 0)), int(ii.get("height", 0))
        if min(w, h) < 720 or max(w, h) < 1000:
            continue
        meta = ii.get("extmetadata") or {}
        lic = _clean_html((meta.get("LicenseShortName") or {}).get("value", ""))
        lic_low = lic.lower()
        if lic and not any(ok in lic_low for ok in ALLOWED_LICENSES):
            continue
        artist = _clean_html((meta.get("Artist") or {}).get("value", ""))[:120]
        dl_url = ii.get("thumburl") or ii.get("url")
        if not dl_url:
            continue
        # Score editorial quality: prefer Unsplash mirrors, portrait/square friendly ratios, high resolution
        ratio = h / max(1, w)
        score = 0.0
        if "unsplash" in low_t or "unsplash" in lic_low:
            score += 4.0
        if "cc0" in lic_low or "public domain" in lic_low:
            score += 2.0
        if 0.65 <= ratio <= 1.85:
            score += 1.5
        score += min(2.0, min(w, h) / 1200.0)
        results.append({
            "title": title,
            "width": w,
            "height": h,
            "license": lic or "Open",
            "artist": artist,
            "url": dl_url,
            "page_url": ii.get("descriptionurl", ""),
            "score": round(score, 2),
        })
    results.sort(key=lambda x: x["score"], reverse=True)
    return results


def download_image(url, out_path):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if max(im.size) > 1800:
        im.thumbnail((1800, 1800), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    im.save(out_path, "JPEG", quality=90, optimize=True)
    return im.size


def save_credit(name, rel_path, item):
    cred_path = work_path("uploads", "broll_credits.json")
    creds = {}
    if os.path.isfile(cred_path):
        try:
            creds = json.load(open(cred_path, encoding="utf-8"))
        except Exception:
            pass
    creds[name] = {
        "file": rel_path,
        "title": item["title"],
        "license": item["license"],
        "artist": item["artist"],
        "source_page": item["page_url"],
    }
    with open(cred_path, "w", encoding="utf-8") as f:
        json.dump(creds, f, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="Fetch real editorial open-licensed B-roll photos for 9:16 beats.")
    parser.add_argument("--query", required=True, help="English descriptive search query (e.g. 'dark laptop desk workspace')")
    parser.add_argument("--name", default="scene", help="Output tag -> uploads/broll_<name>.jpg")
    parser.add_argument("--pick", type=int, default=0, help="Candidate index to download (default: 0 = best scored)")
    parser.add_argument("--no-unsplash-boost", action="store_true", help="Skip Unsplash-first pass")
    parser.add_argument("--list-only", action="store_true", help="Only list candidates without downloading")
    args = parser.parse_args()

    cands = []
    if not args.no_unsplash_boost:
        cands = search_commons(f"Unsplash {args.query}", limit=10)
    if len(cands) < 3:
        extra = search_commons(args.query, limit=12)
        seen = {c["title"] for c in cands}
        for e in extra:
            if e["title"] not in seen:
                cands.append(e)
        cands.sort(key=lambda x: x["score"], reverse=True)

    if not cands:
        raise SystemExit(f"No suitable real photo found for query={args.query!r}")

    print(f"[B-ROLL] Found {len(cands)} candidates for {args.query!r}:")
    for idx, c in enumerate(cands[:6]):
        print(f"  [{idx}] score={c['score']} | {c['width']}x{c['height']} | {c['license']} | {c['title'][:70]}")

    if args.list_only:
        return

    chosen = cands[min(args.pick, len(cands) - 1)]
    rel_path = f"uploads/broll_{args.name}.jpg"
    out_path = work_path("uploads", f"broll_{args.name}.jpg")
    sz = download_image(chosen["url"], out_path)
    save_credit(args.name, rel_path, chosen)
    print(f"Saved -> {out_path} ({sz[0]}x{sz[1]}) | license={chosen['license']} | title={chosen['title']}")


if __name__ == "__main__":
    main()
