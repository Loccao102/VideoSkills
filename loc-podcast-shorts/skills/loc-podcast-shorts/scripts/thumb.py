#!/usr/bin/env python3
"""Minimalist editorial series cover generator (1080x1920, 9:16, 3:4 grid-safe) for loc-podcast-shorts.

Clean, human-designed Swiss/magazine aesthetic — NO neon glow, NO bokeh blobs, NO AI clutter:
  - Matte deep editorial ink background with ultra-subtle film grain (or optional real photo via bg_image)
  - Crisp top Series Masthead ("VÔ DỤNG 2030") + flat solid PART badge ("PART 02") + 5-part progress bar (P1..P5)
  - Subtle oversized Swiss chapter numeral ("02") in the negative space
  - Massive left-aligned high-contrast Vietnamese typography with a single editorial accent color
  - Clean short accent rule + concise human sub-line
  - Minimal bottom signature bar ("LOC CAO" + flat audio bars)
All critical elements stay strictly inside the center 3:4 profile-grid safe zone (y = 285..1635).
"""
import argparse
import json
import os
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common import assets_path, work_path

W, H = 1080, 1920

COLORS = {
    "white": (248, 250, 252),
    "red": (239, 58, 74),
    "yellow": (255, 210, 63),
    "gold": (245, 190, 56),
    "green": (54, 211, 130),
    "cyan": (56, 178, 255),
    "purple": (156, 112, 255),
    "blue": (72, 130, 245),
    "grey": (156, 166, 184),
    "dark": (11, 13, 19),
}

FD = assets_path("fonts")
_fonts = {}


def _first_font(candidates):
    for c in candidates:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(f"No usable font found in {candidates}")


def F(weight, size):
    k = (weight, int(size))
    if k not in _fonts:
        p = _first_font([
            os.path.join(FD, f"BeVietnamPro-{weight}.ttf"),
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
        ])
        _fonts[k] = ImageFont.truetype(p, int(size))
    return _fonts[k]


def resolve_color(c, default=(248, 250, 252)):
    if isinstance(c, str):
        return COLORS.get(c.lower(), default)
    if isinstance(c, (list, tuple)) and len(c) == 3:
        return tuple(int(v) for v in c)
    return default


def is_light(col):
    return (0.299 * col[0] + 0.587 * col[1] + 0.114 * col[2]) > 155


def make_backdrop(bg_image=None, bg_shift_y=0):
    # Clean matte editorial ink (#0B0D13 -> #10131C subtle vertical tone)
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[..., 0] = 11 + 5 * yy
    arr[..., 1] = 13 + 6 * yy
    arr[..., 2] = 19 + 8 * yy
    base = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")

    # Optional real user photo background (desaturated, dark editorial wash)
    if bg_image and os.path.exists(bg_image):
        im = Image.open(bg_image).convert("RGB")
        s = max(W / im.width, H / im.height)
        im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
        im = im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width - W) // 2 + W, (im.height - H) // 2 + H))
        if bg_shift_y != 0:
            canvas = Image.new("RGB", (W, H), (11, 13, 19))
            canvas.paste(im, (0, int(bg_shift_y)))
            im = canvas
        p_arr = np.asarray(im).astype(np.float32)
        lum = (0.299 * p_arr[..., 0] + 0.587 * p_arr[..., 1] + 0.114 * p_arr[..., 2])[..., None]
        p_arr = p_arr * 0.35 + lum * 0.65  # moody desaturated editorial grade
        p_arr = p_arr * 0.28 + arr * 0.72
        base = Image.fromarray(np.clip(p_arr, 0, 255).astype(np.uint8)).convert("RGBA")

    return base


def render_thumbnail(cfg, out_path):
    brand = cfg.get("brand", "Loc Cao")
    series = cfg.get("series", "VÔ DỤNG 2030")
    episode = cfg.get("episode", "EP.01")
    th = cfg.get("thumb", {}) if isinstance(cfg.get("thumb"), dict) else {}

    m = re.search(r"(\d+)", str(episode))
    ep_num = int(m.group(1)) if m else 1

    accent = resolve_color(th.get("accent", "red"), COLORS["red"])
    part_label = th.get("part_label") or f"PART {ep_num:02d}"
    total_parts = max(int(th.get("total_parts", 5)), ep_num, 3)
    lines = th.get("lines") or [series, part_label]
    colors = [resolve_color(c) for c in th.get("colors", ["white", "white", "yellow"])]
    sub = th.get("sub", "")
    kicker = th.get("kicker", "")
    bg_image = th.get("bg_image")
    bg_shift_y = int(th.get("bg_shift_y", 0))
    if bg_image and not os.path.isabs(bg_image):
        bg_image = work_path(bg_image)

    img = make_backdrop(bg_image=bg_image, bg_shift_y=bg_shift_y)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)

    M = 84  # clean editorial margin

    # 1. Subtle oversized Swiss chapter numeral in upper-right negative space (pure flat typography, zero AI)
    d.text((W - M + 16, 615), f"{ep_num:02d}", font=F("ExtraBold", 420), fill=(255, 255, 255, 13), anchor="rm")

    # 2. Top Series Masthead inside 3:4 safe zone (y = 330..490)
    d.line((M, 332, W - M, 332), fill=(255, 255, 255, 45), width=2)

    # Left: red live dot + crisp SERIES name
    d.ellipse((M, 366, M + 16, 382), fill=accent + (255,))
    d.text((M + 30, 374), "SERIES", font=F("Bold", 24), fill=(156, 166, 184, 235), anchor="lm")
    f_ser = F("ExtraBold", 46)
    while f_ser.getlength(series) > 540:
        f_ser = F("ExtraBold", int(f_ser.size) - 2)
    d.text((M, 424), series, font=f_ser, fill=COLORS["white"] + (255,), anchor="lm")

    # Right: Clean flat sharp PART block badge (editorial magazine stamp — zero neon glow!)
    f_part = F("ExtraBold", 44)
    pw = max(230, int(f_part.getlength(part_label) + 54))
    px0, px1 = W - M - pw, W - M
    py0, py1 = 362, 446
    d.rounded_rectangle((px0, py0, px1, py1), radius=10, fill=accent + (255,))
    pt_col = COLORS["dark"] if is_light(accent) else COLORS["white"]
    d.text(((px0 + px1) / 2, (py0 + py1) / 2 + 1), part_label, font=f_part, fill=pt_col + (255,), anchor="mm")

    # Clean flat Series Part Progress Track (y = 488..524)
    track_y = 492
    seg_gap = 12
    seg_w = (W - 2 * M - seg_gap * (total_parts - 1)) / total_parts
    for k in range(1, total_parts + 1):
        sx0 = M + (k - 1) * (seg_w + seg_gap)
        sx1 = sx0 + seg_w
        if k < ep_num:
            bar_col = (225, 230, 240, 170)
            lbl_col = (180, 188, 204, 185)
            h_bar = 5
        elif k == ep_num:
            bar_col = accent + (255,)
            lbl_col = accent + (255,)
            h_bar = 8
        else:
            bar_col = (255, 255, 255, 36)
            lbl_col = (255, 255, 255, 85)
        d.rounded_rectangle((sx0, track_y - h_bar / 2, sx1, track_y + h_bar / 2), radius=3, fill=bar_col)
        d.text(((sx0 + sx1) / 2, track_y + 24), f"P{k}", font=F("ExtraBold" if k == ep_num else "SemiBold", 21), fill=lbl_col, anchor="mm")

    # 3. Optional small clean editorial kicker above headline (e.g. ">9% THANH NIÊN THẤT NGHIỆP")
    if kicker:
        fk = F("Bold", 32)
        while fk.getlength(kicker) > W - 2 * M:
            fk = F("Bold", int(fk.size) - 2)
        d.text((M, 668), kicker, font=fk, fill=accent + (255,), anchor="lm")

    # 4. Massive Left-Aligned Magazine Headline (clean, crisp, zero outline clutter!)
    max_w = W - 2 * M
    s = 136 if len(lines) <= 3 else 112
    while s > 56 and max(F("ExtraBold", s).getlength(ln) for ln in lines) > max_w:
        s -= 4
    f_h = F("ExtraBold", s)
    lh = s * 1.24
    total_h = lh * len(lines)
    # Place cleanly in upper-middle editorial zone (centered around y = 965 when kicker+sub exist)
    block_cy = 975 if kicker else 945
    y0 = block_cy - total_h / 2
    for i, ln in enumerate(lines):
        col = colors[i] if i < len(colors) else COLORS["white"]
        ly = y0 + i * lh + lh / 2
        d.text((M, ly), ln, font=f_h, fill=col + (255,), anchor="lm")

    # 5. Short Crisp Editorial Accent Rule + Concise Human Sub-line
    rule_y = int(y0 + total_h + 52)
    d.rounded_rectangle((M, rule_y, M + 108, rule_y + 8), radius=4, fill=accent + (255,))

    if sub:
        fs = 36
        f_sub = F("SemiBold", fs)
        # Auto-wrap sub cleanly into up to 2 lines within max_w
        words = sub.split()
        sub_lines, cur = [], ""
        for wd in words:
            cand = (cur + " " + wd).strip()
            if f_sub.getlength(cand) <= max_w:
                cur = cand
            else:
                if cur:
                    sub_lines.append(cur)
                cur = wd
        if cur:
            sub_lines.append(cur)
        for j, sl in enumerate(sub_lines[:2]):
            d.text((M, rule_y + 52 + j * 50), sl, font=f_sub, fill=(195, 203, 220, 235), anchor="lm")

    # 6. Minimal Editorial Footer inside 3:4 safe zone (y = 1520..1605)
    d.line((M, 1528, W - M, 1528), fill=(255, 255, 255, 45), width=2)
    fy = 1578
    d.text((M, fy), brand.upper(), font=F("ExtraBold", 36), fill=COLORS["white"] + (245,), anchor="lm")

    # Flat minimal 7-bar audio icon + subtle series tag on right
    bar_h = [10, 22, 34, 18, 28, 16, 10]
    bx_start = W - M - len(bar_h) * 14 + 6
    for i, bh in enumerate(bar_h):
        bx = bx_start + i * 14
        bc = accent if i in (2, 4) else (220, 226, 240)
        d.rounded_rectangle((bx - 3, fy - bh // 2, bx + 3, fy + bh // 2), radius=3, fill=bc + (235,))

    img.alpha_composite(lay)

    # Very subtle matte print/film texture (keeps dark ink looking tactile, never flat plastic)
    rng_g = np.random.default_rng(7)
    arr = np.asarray(img.convert("RGB")).astype(np.int16) + rng_g.normal(0, 2.2, (H, W, 1)).astype(np.int16)
    final_im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    final_im.save(out_path, "PNG")
    print("thumbnail saved ->", out_path)


def main():
    parser = argparse.ArgumentParser(description="Generate minimalist editorial 9:16 series cover thumbnail.")
    parser.add_argument("--out", default=None, help="Output PNG path (defaults to outputs/AI-vo-dung-tap<n>-thumb.png)")
    args = parser.parse_args()

    cfg = dict(brand="Loc Cao", series="VÔ DỤNG 2030", episode="EP.01", brand_y=104)
    ep_path = work_path("episode.json")
    if os.path.exists(ep_path):
        with open(ep_path, encoding="utf-8") as f:
            cfg.update(json.load(f))

    if args.out:
        out_path = args.out
    else:
        m = re.search(r"(\d+)", str(cfg.get("episode", "1")))
        ep_num = str(int(m.group(1))) if m else "1"
        out_path = work_path("outputs", f"AI-vo-dung-tap{ep_num}-thumb.png")

    render_thumbnail(cfg, out_path)


if __name__ == "__main__":
    main()
