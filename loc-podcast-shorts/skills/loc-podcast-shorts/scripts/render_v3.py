"""Cinematic podcast-short renderer (9:16).
Usage: python3 render_v3.py START END      -> renders frames [START, END) into chunks/c_START.mp4
Reads: timeline.json (aligned beats), voice.wav (for the audio-reactive waveform), beats.py, episode.json (optional)
"""
import json, math, sys, os, re, time, subprocess, hashlib, wave, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from beats import B, WHITE, RED, YELLOW, GREY, GREEN
from common import assets_path, work_path

W, H, FPS = 1080, 1920, 30
CFG = dict(brand="Loc Cao", series="VÔ DỤNG 2030", episode="EP.01", brand_y=104, word_highlight=True)
_EP_PATH = work_path("episode.json")
if os.path.exists(_EP_PATH):
    with open(_EP_PATH, encoding="utf-8") as f:
        CFG.update(json.load(f))
with open(work_path("timeline.json"), encoding="utf-8") as f:
    TL = json.load(f)
TOTAL, beats = TL["total"], TL["beats"]

# ------------------------------------------------------------------ word-level ASR timings for kinetic highlight
def _load_asr_words():
    p = work_path("asr_tokens.json")
    if not os.path.exists(p):
        return []
    try:
        raw = json.load(open(p, encoding="utf-8"))
    except Exception:
        return []
    words = []
    for item in raw:
        tok, ts = (item[0], float(item[1])) if isinstance(item, (list, tuple)) else (item.get("w", ""), float(item.get("t", 0.0)))
        if not tok:
            continue
        if tok.startswith(" ") or not words:
            words.append([tok.strip().upper(), ts])
        else:
            words[-1][0] += tok.strip().upper()
    return [(re.sub(r"[^\w]", "", w), ts) for w, ts in words if w.strip()]

_ASR_WORDS = _load_asr_words()
_WORD_TIME_CACHE = {}

def word_timings(bi):
    """Return list of (t_start, t_end) relative to beat start for every display word in B[bi]['lines']."""
    if bi in _WORD_TIME_CACHE:
        return _WORD_TIME_CACHE[bi]
    b = B[bi]
    lines = b.get("lines") or []
    disp = [clean_text(w) for ln in lines for w in clean_text(ln).split() if w.strip()]
    n = len(disp)
    if n == 0:
        _WORD_TIME_CACHE[bi] = []
        return []
    bt = beats[bi]
    t0_b, dur = bt["start"], max(0.25, bt["dur"])
    t_span = max(0.22, dur * 0.88)

    # Slice ASR words overlapping this beat
    asr_sl = [(w, max(0.0, ts - t0_b)) for w, ts in _ASR_WORDS if t0_b - 0.08 <= ts <= t0_b + dur + 0.04]
    norm_disp = [re.sub(r"[^\w]", "", w.upper()) for w in disp]
    anchors = {}
    cursor = 0
    for idx, dw in enumerate(norm_disp):
        if not dw:
            continue
        for j in range(cursor, len(asr_sl)):
            aw, ats = asr_sl[j]
            if aw == dw or (len(dw) >= 3 and len(aw) >= 3 and (dw in aw or aw in dw)):
                anchors[idx] = ats
                cursor = j + 1
                break

    # Monotonic interpolation across all display words (anchored on ASR matches, weighted fallback otherwise)
    starts = [0.0] * n
    if anchors:
        pts = sorted(anchors.items())
        # Fill before first anchor
        fi, ft = pts[0]
        for k in range(fi):
            starts[k] = ft * (k / max(1, fi))
        # Fill between consecutive anchors
        for (i1, t1), (i2, t2) in zip(pts, pts[1:]):
            starts[i1] = t1
            for k in range(i1 + 1, i2):
                starts[k] = t1 + (t2 - t1) * ((k - i1) / (i2 - i1))
        # Fill after last anchor
        li, lt = pts[-1]
        starts[li] = lt
        rem = n - 1 - li
        if rem > 0:
            end_t = max(lt + 0.14 * rem, t_span)
            for k in range(li + 1, n):
                starts[k] = lt + (end_t - lt) * ((k - li) / (rem + 0.5))
    else:
        weights = [max(2, len(w)) for w in disp]
        tot_w = sum(weights)
        acc = 0.0
        for k, wt in enumerate(weights):
            starts[k] = 0.04 + t_span * (acc / tot_w)
            acc += wt

    out = []
    for k in range(n):
        s_k = starts[k]
        e_k = starts[k + 1] if k + 1 < n else min(dur, max(s_k + 0.24, t_span))
        if e_k <= s_k + 0.06:
            e_k = s_k + 0.16
        out.append((s_k, e_k))
    _WORD_TIME_CACHE[bi] = out
    return out

# ------------------------------------------------------------------ fonts
FD = assets_path("fonts")
_f = {}
def _first_font(candidates):
    for c in candidates:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(f"No usable font found in {candidates}")

def F(weight, size):
    k = (weight, int(size))
    if k not in _f:
        p = _first_font([
            os.path.join(FD, f"BeVietnamPro-{weight}.ttf"),
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
        ])
        _f[k] = ImageFont.truetype(p, int(size))
    return _f[k]
def MONO(size):
    k = ("mono", int(size))
    if k not in _f:
        p = _first_font([
            os.path.join(FD, "JetBrainsMono-Regular.ttf"),
            "C:/Windows/Fonts/consola.ttf",
            "C:/Windows/Fonts/lucon.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            os.path.join(FD, "BeVietnamPro-SemiBold.ttf"),
        ])
        _f[k] = ImageFont.truetype(p, int(size))
    return _f[k]

# ------------------------------------------------------------------ colours
CYAN, PURPLE, REDC, GREENC, GOLD, BLUE = (50, 150, 255), (140, 90, 255), (255, 60, 80), (60, 220, 130), (255, 190, 40), (70, 110, 230)
SCENE_COLOR = {0: CYAN, 1: GOLD, 2: BLUE, 3: PURPLE, 4: PURPLE, 10: GREENC, 11: GOLD, 12: CYAN, 13: BLUE, 14: GREENC, 15: GOLD,
               16: REDC, 17: REDC, 18: REDC, 19: BLUE, 20: GOLD, 21: REDC, 22: GREENC, 23: GREENC, 24: BLUE, 25: GOLD, 26: GREENC,
               27: REDC, 28: CYAN, 29: REDC, 30: GREENC, 31: CYAN, 32: GOLD}
for _i in range(5, 10): SCENE_COLOR[_i] = PURPLE
COLOR_NAMES = {"cyan": CYAN, "purple": PURPLE, "red": REDC, "green": GREENC, "gold": GOLD, "blue": BLUE}
def scene_color(bi):
    c = B[bi].get("color")
    if c: return COLOR_NAMES[c] if isinstance(c, str) else tuple(c)
    return SCENE_COLOR.get(bi) or SCENE_COLOR[max(k for k in SCENE_COLOR if k <= bi)]

# ------------------------------------------------------------------ math helpers
def clamp01(x): return max(0.0, min(1.0, x))
def ease_out(x): x = clamp01(x); return 1 - (1 - x) ** 3
def ease_back(x): x = clamp01(x); c1 = 1.70158; c3 = c1 + 1; return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def ease_io(x): x = clamp01(x); return 3 * x * x - 2 * x ** 3
def tri(x): return 1 - abs((x % 2) - 1)

def paste(img, im, x, y, alpha=1.0):
    x, y = int(x), int(y)
    sx, sy = max(0, -x), max(0, -y)
    ex, ey = min(im.width, W - x), min(im.height, H - y)
    if ex <= sx or ey <= sy or alpha <= 0: return
    part = im.crop((sx, sy, ex, ey))
    if alpha < 1: part.putalpha(part.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(part, (x + sx, y + sy))

def aa_layer(w, h, fn, ss=2):
    big = Image.new("RGBA", (int(w * ss), int(h * ss)), (0, 0, 0, 0))
    fn(ImageDraw.Draw(big), ss)
    return big.resize((int(w), int(h)), Image.LANCZOS)

def fast_blur(im, r):
    if r < 0.5: return im
    s = 4
    return im.resize((W // s, H // s), Image.BILINEAR).filter(ImageFilter.GaussianBlur(r / s)).resize((W, H), Image.BILINEAR)

# ------------------------------------------------------------------ safe glyph sanitizer
_GLYPH_MAP = str.maketrans({
    "→": "->", "←": "<-", "↓": "", "↑": "",
    "✓": "", "✔": "", "✕": "x", "✦": "", "✎": "", "▶": "",
})
def clean_text(s):
    if not isinstance(s, str): return s
    return " ".join(s.translate(_GLYPH_MAP).split()) if any(ch in s for ch in "→←↓↑✓✔✕✦✎▶") else s

# ------------------------------------------------------------------ background: studio obsidian + architectural grid + fine motes
yy, xx = np.mgrid[0:H, 0:W]
_tg = yy / H
_grad = np.zeros((H, W, 3), dtype=np.float32)
_grad[..., 0] = 6 + 9 * _tg; _grad[..., 1] = 8 + 10 * _tg; _grad[..., 2] = 15 + 18 * _tg
_dd = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
BASE = Image.fromarray((_grad * np.clip(1.16 - 0.44 * _dd, 0.46, 1.0)[..., None]).astype(np.uint8)).convert("RGBA")
EXTRA = 384

def _make_arch_grid():
    """Subtle editorial architectural hairline grid + intersection dots, radially vignetted."""
    gh = H + EXTRA
    im = Image.new("RGBA", (W, gh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    step = 64
    for gx in range(32, W, step):
        d.line((gx, 0, gx, gh), fill=(215, 228, 255, 11), width=1)
    for gy_ in range(0, gh, step):
        d.line((0, gy_, W, gy_), fill=(215, 228, 255, 11), width=1)
    for gx in range(32, W, step):
        for gy_ in range(0, gh, step):
            d.rectangle((gx - 1, gy_ - 1, gx + 1, gy_ + 1), fill=(225, 236, 255, 24))
    # Fade edges cleanly so grid sits gently behind center composition
    gy_arr, gx_arr = np.mgrid[0:gh, 0:W]
    ex = np.abs((gx_arr - W / 2) / (W / 2))
    mask = np.clip(1.08 - 0.85 * ex ** 1.6, 0.0, 1.0)
    arr = np.asarray(im).copy()
    arr[..., 3] = (arr[..., 3].astype(np.float32) * mask).astype(np.uint8)
    return Image.fromarray(arr)

def _make_motes(n, rmin, rmax, alpha, seed, blur):
    """Fine luminous dust motes / micro-sparks (replaces heavy pastel bokeh blobs)."""
    rng = np.random.default_rng(seed)
    pal = [(210, 228, 255), (160, 200, 255), (255, 225, 180), (140, 240, 210)]
    im = Image.new("RGBA", (W, H + EXTRA), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _ in range(n):
        r = rng.uniform(rmin, rmax); x = rng.uniform(24, W - 24); y = rng.uniform(0, H + EXTRA)
        c = pal[rng.integers(len(pal))]; a = int(rng.uniform(0.30, 0.95) * alpha)
        d.ellipse((x - r, y - r, x + r, y + r), fill=c + (a,))
    return im.filter(ImageFilter.GaussianBlur(blur)) if blur > 0.4 else im

GRID_LAYER = _make_arch_grid()
FAR = _make_motes(42, 1.6, 3.8, 52, 11, 1.2)
NEAR = _make_motes(24, 2.2, 5.2, 68, 22, 0.6)
rng_g = np.random.default_rng(5)
GRAIN = [rng_g.normal(0, 3.2, (H, W)).astype(np.int8) for _ in range(5)]
_tint = {}
def tint_layer(c, a):
    k = (c, a)
    if k not in _tint: _tint[k] = Image.new("RGBA", (W, H), c + (a,))
    return _tint[k]
_glow = {}
def glow(color, size=900, peak=108):
    k = (color, size, peak)
    if k not in _glow:
        n = size; gy, gx = np.mgrid[0:n, 0:n]
        r = np.sqrt(((gx - n / 2) / (n / 2)) ** 2 + ((gy - n / 2) / (n / 2)) ** 2)
        arr = np.zeros((n, n, 4), dtype=np.uint8)
        arr[..., 0], arr[..., 1], arr[..., 2] = color
        arr[..., 3] = (np.clip(1 - r, 0, 1) ** 2.4 * peak).astype(np.uint8)
        _glow[k] = Image.fromarray(arr)
    return _glow[k]

BLOOM_BI = next((i for i, b in enumerate(B) if b.get("bloom")), len(B))

_btint = {}
def tinted_base(color, tint):
    k = (color, tint)
    if k not in _btint:
        b = BASE.copy(); b.alpha_composite(tint_layer(color, tint)); _btint[k] = b
    return _btint[k]
def background(tg, color, gy=650, tint=16, bright=False, pulse=0.0):
    img = tinted_base(color, tint + (8 if bright else 0)).copy()
    if bright:
        img.alpha_composite(tint_layer((242, 248, 255), 8))
    # Subtle drifting architectural micro-grid
    gy_off = int((tg * 12) % 64)
    img.alpha_composite(GRID_LAYER.crop((0, gy_off, W, gy_off + H)))
    # Dual anamorphic studio light-wash (primary center spotlight + subtle corner rim wash)
    paste(img, glow(color, 960, 112), W // 2 - 480, gy - 480, min(1.0, (0.95 if bright else 0.78) + 0.22 * pulse))
    rim_c = (70, 150, 255) if color == REDC else ((255, 195, 70) if bright else (100, 90, 220))
    paste(img, glow(rim_c, 760, 66), W - 440, H - 620, 0.52)
    # Fine luminous depth motes
    oy = int(EXTRA * tri(tg * 10 / EXTRA)); img.alpha_composite(FAR.crop((0, oy, W, oy + H)))
    oy2 = int(EXTRA * tri(tg * 26 / EXTRA + 0.37)); img.alpha_composite(NEAR.crop((0, oy2, W, oy2 + H)))
    return img

# ------------------------------------------------------------------ real footage / photo layer (optional)
_bcache = {}
def broll_layer(img, spec, t, dur, col=CYAN):
    """spec: {"path": "...jpg|png|mp4|mov", "zoom": 1.12, "dim": 0.44}. Dark documentary editorial photo/clip grade."""
    path = spec["path"]
    if not os.path.isabs(path):
        path = work_path(path)
    if not os.path.exists(path):
        return
    ext = path.lower().rsplit(".", 1)[-1]
    if ext in ("mp4", "mov", "webm", "m4v"):
        key = hashlib.md5(path.encode()).hexdigest()[:10]; d = os.path.join(tempfile.gettempdir(), f"broll_{key}")
        if not os.path.isdir(d):
            os.makedirs(d)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-t", "12", "-r", str(FPS), "-vf",
                            f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", "-q:v", "3", f"{d}/%04d.jpg"], check=True)
        n = len(os.listdir(d)); fi = int((t * FPS) % max(1, n)) + 1
        k = (d, fi)
        if k not in _bcache: _bcache.clear(); _bcache[k] = Image.open(f"{d}/{fi:04d}.jpg").convert("RGB")
        im = _bcache[k]
    else:
        if path not in _bcache:
            raw_im = Image.open(path).convert("RGB")
            s = max(W / raw_im.width, H / raw_im.height)
            raw_im = raw_im.resize((int(raw_im.width * s) + 1, int(raw_im.height * s) + 1), Image.LANCZOS)
            _bcache[path] = raw_im.crop(((raw_im.width - W) // 2, (raw_im.height - H) // 2, (raw_im.width - W) // 2 + W, (raw_im.height - H) // 2 + H))
        im = _bcache[path]
    z = 1.0 + (spec.get("zoom", 1.12) - 1.0) * clamp01(t / max(0.5, dur))
    if z > 1.001:
        w2, h2 = int(W / z), int(H / z); x0, y0 = (W - w2) // 2, (H - h2) // 2
        im = im.crop((x0, y0, x0 + w2, y0 + h2)).resize((W, H), Image.BICUBIC)
    arr = np.asarray(im).astype(np.float32)
    # Desaturate slightly + punch editorial contrast + moody dark studio wash so captions pop effortlessly
    lum = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2])[..., None]
    arr = arr * 0.68 + lum * 0.32
    arr = np.clip((arr - 128.0) * 1.16 + 128.0, 0, 255)
    dim = float(spec.get("dim", 0.44))
    vg = np.clip(1.08 - 0.52 * _dd, 0.32, 1.0)[..., None]
    # Keep upper-middle slightly clearer, darken caption zone (y=980..1450) and top bar
    leg = (0.34 + 0.66 * np.clip(1.0 - np.abs(yy / H - 0.36) * 2.1, 0, 1))[..., None]
    tint_rgb = np.array(col, dtype=np.float32)[None, None, :]
    out = arr * dim * vg * leg + tint_rgb * 0.08
    img.paste(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).convert("RGBA"), (0, 0))
    # Subtle studio grid continuity over photo
    img.alpha_composite(GRID_LAYER.crop((0, 0, W, H)))

# ------------------------------------------------------------------ text (Kinetic Editorial Typography v2.1 + Word-Level Highlight)
def draw_lines(img, lines, cy, colors=None, size=120, t=0.0, t_in=0.0, max_w=920, shake=0.0, static=False, weight="ExtraBold", underline=False, word_times=None, accent=None):
    lines = [clean_text(l) for l in lines]
    s = size
    while s > 30 and max(F(weight, s).getlength(l) for l in lines) > max_w: s -= 4
    lh = s * 1.20; total = lh * len(lines); hh = int(total + 280)
    layer = Image.new("RGBA", (W, hh), (0, 0, 0, 0)); dl = ImageDraw.Draw(layer)
    gl = Image.new("RGBA", (W, hh), (0, 0, 0, 0)); dg = ImageDraw.Draw(gl); has_glow = False; seen = False
    sx = math.sin(t * 90) * shake if t < 0.45 else 0
    use_kw = bool(word_times) and (not static) and CFG.get("word_highlight", True)
    w_cursor = 0
    for i, line in enumerate(lines):
        u = t - t_in - 0.065 * i
        a = 1.0 if static else clamp01(u / 0.12)
        words_in_line = [w for w in line.split() if w]
        if a <= 0:
            w_cursor += len(words_in_line)
            continue
        seen = True
        pi = 1.0 if static else ease_back(u / 0.26)
        sn = s if static else s * (0.84 + 0.16 * min(1.06, pi))
        f = F(weight, sn); col = colors[i] if colors else WHITE
        x = W / 2 + sx; y = 136 + i * lh + (0 if static else (1 - clamp01(pi)) * 42)
        # Optional animated editorial accent underline on punchline line (clears Vietnamese nặng diacritics)
        if underline and i == len(lines) - 1 and col not in (WHITE, GREY):
            uw = f.getlength(line) * ease_out((u - 0.10) / 0.30)
            if uw > 8:
                uy = y + sn * 1.18
                dl.rounded_rectangle((x - uw / 2, uy, x + uw / 2, uy + 7), radius=4, fill=col + (int(235 * a),))
        if use_kw and words_in_line and (w_cursor + len(words_in_line) <= len(word_times)):
            sp_w = f.getlength(" ")
            w_widths = [f.getlength(w) for w in words_in_line]
            line_w = sum(w_widths) + sp_w * max(0, len(words_in_line) - 1)
            cur_x = x - line_w / 2.0
            ac_col = tuple(accent) if accent else (col if col not in (WHITE, GREY) else YELLOW)
            for j, wd in enumerate(words_in_line):
                wt0, wt1 = word_times[w_cursor + j]
                wcx = cur_x + w_widths[j] / 2.0
                if t < wt0:
                    # Soft preview for upcoming word (keeps full phrase legible while eyes track active word)
                    w_alpha = int(122 * a)
                    w_col = tuple(int(col[k] * 0.72 + 130 * 0.28) for k in range(3))
                    dl.text((wcx + 2, y + 6), wd, font=f, fill=(0, 0, 0, int(110 * a)), anchor="ma")
                    dl.text((wcx, y), wd, font=f, fill=w_col + (w_alpha,), anchor="ma")
                elif t < wt1:
                    # Active spoken word: subtle editorial scale pop + luminous focus glow
                    p_act = clamp01((t - wt0) / max(0.06, min(0.14, wt1 - wt0)))
                    sc_pop = 1.0 + 0.065 * math.sin(p_act * math.pi * 0.85)
                    fa = F(weight, sn * sc_pop)
                    y_pop = y - (sn * (sc_pop - 1.0)) * 0.55
                    # Bright active color (pure white lifts to warm accent, colored lines pop brighter)
                    act_c = ac_col if col == WHITE else tuple(min(255, int(c * 1.08 + 18)) for c in col)
                    dl.text((wcx + 3, y_pop + 8), wd, font=fa, fill=(0, 0, 0, int(230 * a)), anchor="ma")
                    dl.text((wcx, y_pop), wd, font=fa, fill=act_c + (int(255 * a),), anchor="ma")
                    dg.text((wcx, y_pop), wd, font=fa, fill=act_c + (int(175 * a),), anchor="ma"); has_glow = True
                else:
                    # Already spoken word: full crisp contrast
                    dl.text((wcx + 3, y + 8), wd, font=f, fill=(0, 0, 0, int(215 * a)), anchor="ma")
                    dl.text((wcx, y + 3), wd, font=f, fill=(0, 0, 0, int(130 * a)), anchor="ma")
                    dl.text((wcx, y), wd, font=f, fill=col + (int(255 * a),), anchor="ma")
                    if col not in (WHITE, GREY):
                        dg.text((wcx, y), wd, font=f, fill=col + (int(115 * a),), anchor="ma"); has_glow = True
                cur_x += w_widths[j] + sp_w
            w_cursor += len(words_in_line)
        else:
            # Crisp double shadow for high-contrast readability without muddy blur
            dl.text((x + 3, y + 8), line, font=f, fill=(0, 0, 0, int(215 * a)), anchor="ma")
            dl.text((x, y + 3), line, font=f, fill=(0, 0, 0, int(130 * a)), anchor="ma")
            dl.text((x, y), line, font=f, fill=col + (int(255 * a),), anchor="ma")
            if col not in (WHITE, GREY):
                dg.text((x, y), line, font=f, fill=col + (int(125 * a),), anchor="ma"); has_glow = True
            w_cursor += len(words_in_line)
    if not seen: return
    top = int(cy - total / 2 - 136)
    if has_glow: paste(img, gl.filter(ImageFilter.GaussianBlur(14)), 0, top)
    paste(img, layer, 0, top)

def text_c(img, s, cx, cy, size, color, weight="ExtraBold", alpha=1.0, anchor="mm", shadow=True):
    if size < 8 or alpha <= 0: return
    s = clean_text(s)
    layer = Image.new("RGBA", (W, 420), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    if shadow: d.text((cx + 3, 210 + 5), s, font=F(weight, size), fill=(0, 0, 0, int(175 * alpha)), anchor=anchor)
    d.text((cx, 210), s, font=F(weight, size), fill=tuple(color) + (int(255 * alpha),), anchor=anchor)
    paste(img, layer, 0, cy - 210)

# ------------------------------------------------------------------ studio dark glass panels v2
_mask, _shadow, _sheen = {}, {}, {}
def rr_mask(w, h, r):
    k = (w, h, r)
    if k not in _mask:
        m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=r * 2, fill=255)
        _mask[k] = m.resize((w, h), Image.LANCZOS)
    return _mask[k]
def shadow_img(w, h, r):
    k = (w, h, r)
    if k not in _shadow:
        pad = 72; im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle((pad, pad, pad + w, pad + h), radius=r, fill=(0, 0, 0, 195))
        _shadow[k] = im.filter(ImageFilter.GaussianBlur(30))
    return _shadow[k]
def sheen_img(w, h, r, border, tint=None):
    k = (w, h, r, border, tint)
    if k not in _sheen:
        g = np.zeros((h, w, 4), dtype=np.uint8)
        g[..., :3] = tint if tint else (235, 242, 255)
        g[..., 3] = (np.clip(1 - np.linspace(0, 1, h) * 2.2, 0, 1) ** 2.2 * 34)[:, None]
        im = Image.fromarray(g); a = ImageChops_multiply(im.getchannel("A"), rr_mask(w, h, r)); im.putalpha(a)
        bcol = tint if tint else (235, 242, 255)
        # Subtle perimeter glass border + crisp top specular rim light-catch
        def _draw_rim(d, ss):
            d.rounded_rectangle((2, 2, w * ss - 3, h * ss - 3), radius=r * ss, outline=(255, 255, 255, min(255, border)), width=2 * ss)
            d.line((int(r * 1.1 * ss), 2 * ss, int((w - r * 1.1) * ss), 2 * ss), fill=bcol + (min(255, border + 95),), width=2 * ss)
        im.alpha_composite(aa_layer(w, h, _draw_rim))
        _sheen[k] = im
    return _sheen[k]
def ImageChops_multiply(a, b):
    return Image.fromarray((np.asarray(a).astype(np.uint16) * np.asarray(b).astype(np.uint16) // 255).astype(np.uint8))

def panel(img, x, y, w, h, r=32, dark=0.48, alpha=1.0, border=68, tint=None):
    x, y, w, h = int(x), int(y), int(w), int(h)
    if alpha <= 0: return
    paste(img, shadow_img(w, h, r), x - 72, y - 72 + 26, alpha)
    if x >= 0 and y >= 0 and x + w <= W and y + h <= H:
        reg = img.crop((x, y, x + w, y + h)).convert("RGB")
        reg = reg.resize((max(2, w // 8), max(2, h // 8)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2)).resize((w, h), Image.BILINEAR)
        reg = Image.blend(reg, Image.new("RGB", (w, h), (9, 13, 24)), min(0.82, dark + 0.20))
        if tint: reg = Image.blend(reg, Image.new("RGB", (w, h), tint), 0.14)
        lay = reg.convert("RGBA"); lay.putalpha(rr_mask(w, h, r).point(lambda v: int(v * alpha)))
        img.alpha_composite(lay, (x, y))
    paste(img, sheen_img(w, h, r, border, tint=tint), x, y, alpha)

def show_panel(img, x, y, w, h, t, drawer, t_in=0.0, dark=0.45, r=32, rise=58, tint=None, **kw):
    p = ease_out((t - t_in) / 0.34)
    if p <= 0: return
    yy_ = y + (1 - p) * rise
    panel(img, x, yy_, w, h, r=r, dark=dark, alpha=p, tint=tint)
    lay = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
    drawer(ImageDraw.Draw(lay), int(w), int(h), max(0.0, t - t_in), lay, **kw)
    paste(img, lay, x, yy_, p)

# ------------------------------------------------------------------ UI content drawers
PUR, BLU, GRN, YEL, GRY, WHT = (197, 134, 255), (110, 180, 255), (130, 230, 150), (255, 214, 10), (125, 135, 160), (228, 233, 245)
def ai_badge(d, w, text="AI"):
    d.rounded_rectangle((w - 150, 22, w - 26, 66), radius=22, fill=(124, 92, 255, 255))
    d.text((w - 88, 44), text, font=F("Bold", 26), fill=(255, 255, 255, 255), anchor="mm")

def ui_code(d, w, h, t, lay, **kw):
    p = ease_out(t / 0.55)
    for k, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse((30 + k * 36, 28, 50 + k * 36, 48), fill=c + (255,))
    d.text((w / 2, 40), "agent.py", font=F("Regular", 26), fill=(170, 180, 205, 255), anchor="mm")
    ai_badge(d, w)
    L = [[("def ", PUR), ("viet_ung_dung", BLU), ("(yeu_cau):", WHT)],
         [("    ma = ", WHT), ("AI", YEL), (".sinh_ma(yeu_cau)", WHT)],
         [("    ma.", WHT), ("kiem_tra", BLU), ("()", WHT)],
         [("    return ", PUR), ("ma", WHT)],
         [("", WHT)],
         [("# hoàn thành trong 12 giây", GRY)]]
    total = sum(len(s) for ln in L for s, _ in ln); shown = int(total * p)
    f = MONO(38); y = 110
    for i, ln in enumerate(L):
        x = 40; d.text((w - 70, y + 4), "", font=f)
        d.text((14, y), str(i + 1), font=MONO(26), fill=(80, 90, 115, 255))
        for s, c in ln:
            if shown <= 0: break
            part = s[:shown]; shown -= len(s)
            d.text((x + 36, y), part, font=f, fill=c + (255,)); x += f.getlength(part)
        y += 70
    if int(t * 3) % 2 == 0 and p < 1: d.rectangle((x + 40, y - 66, x + 56, y - 14), fill=(255, 255, 255, 230))

_land = {}
def landscape(w, h):
    k = (w, h)
    if k in _land: return _land[k]
    f = np.linspace(0, 1, h)
    top, mid, hor = np.array([18, 26, 88.]), np.array([214, 88, 92.]), np.array([255, 196, 120.])
    col = np.stack([np.interp(f, [0, 0.60, 0.78], [top[c], mid[c], hor[c]]) for c in range(3)], 1)
    arr = np.repeat(col[:, None, :], w, 1)
    gy, gx = np.mgrid[0:h, 0:w]
    sun = np.exp(-(((gx - 0.34 * w) ** 2) + ((gy - 0.60 * h) ** 2)) / (2 * (0.13 * h) ** 2))
    arr += sun[..., None] * np.array([255, 225, 160.]) * 0.85
    rng = np.random.default_rng(9)
    for k_, (base, amp, c) in enumerate([(0.60, 0.07, (92, 62, 112)), (0.67, 0.08, (52, 40, 84)), (0.74, 0.07, (26, 22, 48))]):
        xs = np.arange(w) / w
        ridge = base + amp * (0.5 * np.sin(xs * (6 + 3 * k_) + rng.uniform(0, 6)) + 0.3 * np.sin(xs * (17 + 5 * k_) + rng.uniform(0, 6)) + 0.2 * np.sin(xs * 41 + rng.uniform(0, 6)))
        m = gy > (ridge * h)[None, :]
        arr[m] = np.array(c, float) * (1 - 0.25 * sun[m][:, None]) + 0 * arr[m]
    wy = int(h * 0.80)
    refl = arr[:wy][::-1][: h - wy] * 0.55 + np.array([10, 18, 40.]) * 0.45
    ripple = (1 + 0.10 * np.sin(np.arange(h - wy)[:, None] * 0.9 + gx[: h - wy] * 0.03))[..., None]
    arr[wy:wy + len(refl)] = refl[: h - wy] * ripple[: len(refl)]
    arr += rng.normal(0, 2.2, arr.shape)
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGB")
    _land[k] = im
    return im

def ui_image(d, w, h, t, lay, **kw):
    p = ease_out(t / 0.6)
    ph, pw = h - 170, w - 60
    im = landscape(pw, ph)
    r = 30 * (1 - p) ** 2
    shown = im.filter(ImageFilter.GaussianBlur(r)) if r > 0.4 else im
    if p < 1:
        noise = Image.fromarray(np.random.default_rng(int(t * 30)).integers(0, 255, (ph, pw, 3), dtype=np.uint8))
        shown = Image.blend(shown, noise, 0.5 * (1 - p) ** 2)
    m = rr_mask(pw, ph, 26); lay.paste(shown.convert("RGBA"), (30, 30), m)
    ai_badge(d, w)
    d.rounded_rectangle((30, h - 120, w - 30, h - 40), radius=40, fill=(18, 22, 40, 235), outline=(255, 255, 255, 40), width=2)
    prompt = "hoàng hôn trên núi, phong cách điện ảnh"
    d.text((64, h - 80), prompt[: int(len(prompt) * clamp01(t / 0.3))], font=F("Regular", 28), fill=(210, 218, 240, 255), anchor="lm")
    d.text((w - 62, h - 80), f"{int(p * 100)}%", font=F("Bold", 28), fill=(124, 92, 255, 255), anchor="rm")

def ui_video(d, w, h, t, lay, **kw):
    p = ease_out(t / 0.7)
    pw, ph = w - 60, 280
    pic = landscape(pw, ph); lay.paste(pic.convert("RGBA"), (30, 30), rr_mask(pw, ph, 22))
    d.ellipse((w / 2 - 38, 30 + ph / 2 - 38, w / 2 + 38, 30 + ph / 2 + 38), fill=(0, 0, 0, 130))
    d.polygon([(w / 2 - 12, 30 + ph / 2 - 22), (w / 2 - 12, 30 + ph / 2 + 22), (w / 2 + 24, 30 + ph / 2)], fill=(255, 255, 255, 240))
    ai_badge(d, w, "AI")
    ty = 30 + ph + 36
    for k in range(9): d.line((30 + k * (pw / 8), ty, 30 + k * (pw / 8), ty + 14), fill=(120, 130, 160, 255), width=2)
    tracks = [((92, 150, 255), [(0.00, 0.30), (0.32, 0.58), (0.60, 1.0)]), ((70, 200, 130), [(0.04, 0.50), (0.54, 0.96)]), ((190, 110, 255), [(0.12, 0.30), (0.40, 0.70)])]
    for i, (c, cl) in enumerate(tracks):
        y0 = ty + 30 + i * 58
        for a, b in cl:
            d.rounded_rectangle((30 + a * pw, y0, 30 + b * pw - 6, y0 + 46), radius=10, fill=c + (255,))
    px = 30 + pw * (0.08 + 0.7 * p)
    d.line((px, ty - 8, px, ty + 30 + 3 * 58), fill=(255, 70, 80, 255), width=4)
    d.polygon([(px - 12, ty - 8), (px + 12, ty - 8), (px, ty + 10)], fill=(255, 70, 80, 255))
    d.text((w - 36, ty - 8), f"00:{int(p * 24):02d}:{int(p * 1000) % 30:02d}", font=MONO(26), fill=(200, 210, 235, 255), anchor="rm")

def ui_doc(d, w, h, t, lay, **kw):
    p = ease_out(t / 0.75)
    d.rounded_rectangle((26, 26, w - 26, h - 26), radius=28, fill=(246, 248, 253, 250))
    ai_badge(d, w)
    d.text((70, 82), "Báo cáo tuần", font=F("ExtraBold", 44), fill=(24, 30, 52, 255), anchor="lm")
    d.line((70, 122, w - 70, 122), fill=(215, 220, 235, 255), width=3)
    txt = "AI đã tổng hợp 120 phản hồi của khách hàng thành 5 ý chính, kèm đề xuất hành động cho tuần tới và cảnh báo hai rủi ro cần xử lý sớm."
    shown = txt[: int(len(txt) * p)]; f = F("Regular", 33)
    lines, cur = [], ""
    for wd in shown.split(" "):
        if f.getlength(cur + wd) > w - 150: lines.append(cur); cur = wd + " "
        else: cur += wd + " "
    lines.append(cur)
    for i, ln in enumerate(lines): d.text((70, 160 + i * 52), ln, font=f, fill=(40, 48, 72, 255))
    for i in range(3):
        bw = (w - 140) * (0.9 - 0.18 * i) * p
        d.rounded_rectangle((70, 160 + 52 * 5 + i * 30, 70 + bw, 160 + 52 * 5 + i * 30 + 14), radius=7, fill=(222, 228, 242, 255))

def ui_dash(d, w, h, t, lay, **kw):
    p = ease_out(t / 0.8)
    ai_badge(d, w)
    d.text((40, 46), "Doanh thu quý", font=F("Bold", 34), fill=(235, 240, 252, 255), anchor="lm")
    for k, (txt, c) in enumerate([("+24%", GRN), ("1.2 tỷ", WHT)]):
        d.rounded_rectangle((40 + k * 170, 92, 190 + k * 170, 150), radius=20, fill=(255, 255, 255, 28))
        d.text((115 + k * 170, 121), txt, font=F("ExtraBold", 30), fill=c + (255,), anchor="mm")
    vals = [0.38, 0.52, 0.45, 0.66, 0.58, 0.82, 0.95]; cw = (w - 100) / len(vals); base = h - 50; mh = h - 270
    for i, v in enumerate(vals):
        bh = mh * v * clamp01(p * 1.4 - i * 0.07)
        d.rounded_rectangle((50 + i * cw + 8, base - bh, 50 + (i + 1) * cw - 8, base), radius=12, fill=(80, 140, 255, 255) if i < 6 else (130, 100, 255, 255))
    pts = [(50 + (i + .5) * cw, base - mh * (v * 0.9 + 0.08) * clamp01(p * 1.4 - i * 0.07)) for i, v in enumerate(vals)]
    d.line(pts, fill=(255, 214, 10, 255), width=5)
    for x, y in pts: d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=(255, 214, 10, 255))

def ui_content(d, w, h, t, lay, **kw):
    p = ease_out(t / 0.65)
    ai_badge(d, w)
    d.text((54, 48), "Bài viết · Mạng xã hội", font=F("Bold", 30), fill=(195, 205, 232, 255), anchor="lm")
    d.line((54, 86, w - 54, 86), fill=(255, 255, 255, 36), width=2)
    title = "5 bài học thực chiến khi dùng AI…"
    d.text((54, 134), title[:max(1, int(len(title) * min(1.0, p * 1.4)))], font=F("ExtraBold", 38), fill=(255, 255, 255, 255), anchor="lm")
    for k in range(3):
        u = clamp01((p - 0.15 * k) / 0.45)
        y0 = 200 + k * 96
        d.rounded_rectangle((54, y0, 54 + int((w - 108) * (0.95 - 0.12 * k) * u), y0 + 26), radius=13, fill=(130, 175, 255, 190))
        d.rounded_rectangle((54, y0 + 40, 54 + int((w - 108) * (0.76 - 0.08 * k) * u), y0 + 62), radius=11, fill=(255, 255, 255, 75))
    if p > 0.7:
        d.rounded_rectangle((54, h - 88, 300, h - 38), radius=25, fill=(60, 220, 130, 235))
        d.text((177, h - 63), "ĐÃ VIẾT XONG", font=F("Bold", 24), fill=(14, 24, 18, 255), anchor="mm")

ITEM_UI = [ui_code, ui_image, ui_video, ui_doc, ui_dash, ui_content]
ITEMS = ["VIẾT CODE", "VẼ ẢNH", "DỰNG VIDEO", "VIẾT CONTENT", "PHÂN TÍCH DỮ LIỆU"]

# ---- 3D-looking AI orb
_orb = None
def orb_img():
    global _orb
    if _orb is None:
        n = 520; yv, xv = np.mgrid[0:n, 0:n]; x = (xv - n / 2) / (n / 2); y = (yv - n / 2) / (n / 2); r2 = x * x + y * y
        z = np.sqrt(np.clip(1 - r2, 0, 1)); L = np.array([-0.45, -0.55, 0.70]); L /= np.linalg.norm(L)
        diff = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1)
        t_ = np.clip(0.5 + 0.5 * (x * 0.6 + y * 0.8), 0, 1)[..., None]
        base = np.array([60, 140, 255.]) * (1 - t_) + np.array([170, 70, 255.]) * t_
        col = base * (0.22 + 0.95 * diff[..., None])
        Hh = L + np.array([0, 0, 1.]); Hh /= np.linalg.norm(Hh)
        spec = np.clip(x * Hh[0] + y * Hh[1] + z * Hh[2], 0, 1) ** 70
        col += spec[..., None] * 255 * 0.9 + ((1 - z) ** 3)[..., None] * np.array([120, 200, 255.]) * 0.9 + np.exp(-r2 * 5)[..., None] * np.array([200, 230, 255.]) * 0.35
        alpha = np.clip((1 - np.sqrt(r2)) * n / 2, 0, 1)
        _orb = Image.fromarray(np.dstack([np.clip(col, 0, 255), alpha * 255]).astype(np.uint8))
    return _orb
def vis_orb(img, t, cx=540, cy=640):
    s = 1.0 + 0.03 * math.sin(t * 3.0); e = ease_back(t / 0.5)
    sz = int(430 * s * e)
    if sz < 8: return
    paste(img, glow((120, 90, 255)), cx - 450, cy - 450, 0.9)
    paste(img, orb_img().resize((sz, sz), Image.LANCZOS), cx - sz // 2, cy - sz // 2)
    def rings(d, ss):
        for k, (tilt, rot, col) in enumerate([(0.30, 0.5, (130, 200, 255)), (0.30, 2.2, (190, 140, 255)), (0.22, 3.6, (255, 255, 255))]):
            pts = []
            for a in np.linspace(0, 2 * math.pi, 120):
                px, py = 330 * math.cos(a), 330 * tilt * math.sin(a)
                th = rot + t * (0.5 + 0.2 * k)
                pts.append(((360 + px * math.cos(th) - py * math.sin(th)) * ss, (360 + px * math.sin(th) + py * math.cos(th)) * ss))
            d.line(pts, fill=col + (150,), width=2 * ss)
    paste(img, aa_layer(720, 720, rings), cx - 360, cy - 360, e)

# ---- gauge, price, skyline, ecg, choices, vs, comments, stat, ep2
def ring(img, cx, cy, r, wd, frac, color):
    n = int((r + wd) * 2 + 40)
    def fn(d, ss):
        c = n * ss / 2; bb = (c - r * ss, c - r * ss, c + r * ss, c + r * ss)
        d.arc(bb, 0, 360, fill=(255, 255, 255, 30), width=int(wd * ss))
        if frac > 0.003: d.arc(bb, -90, -90 + 360 * frac, fill=color + (255,), width=int(wd * ss))
    lay = aa_layer(n, n, fn)
    paste(img, lay.filter(ImageFilter.GaussianBlur(14)), cx - n / 2, cy - n / 2, 0.9)
    paste(img, lay, cx - n / 2, cy - n / 2)

def chip(img, cx, cy, text, color=(255, 255, 255), size=34, alpha=1.0):
    f = F("Bold", size); w = int(f.getlength(text) + 70); h = int(size * 2.0)
    panel(img, cx - w / 2, cy - h / 2, w, h, r=h // 2, dark=0.25, alpha=alpha, border=90)
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(lay).text((w / 2, h / 2 + 1), text, font=f, fill=tuple(color) + (255,), anchor="mm")
    paste(img, lay, cx - w / 2, cy - h / 2, alpha)

def vis_gauge(img, t):
    f = 0.8 * ease_out(t / 1.5)
    ring(img, 540, 640, 250, 46, f, (255, 92, 70))
    text_c(img, f"{int(round(f * 100))}%", 540, 650, 168, WHITE)
    text_c(img, "CÔNG VIỆC BỊ AI LÀM", 540, 778, 30, (170, 180, 205), weight="SemiBold")
    for k, tx in enumerate(["</> Code", "Content", "Video"]):
        ang = t * 0.9 + k * 2.094 - 1.57
        chip(img, 540 + 400 * math.cos(ang) * 0.95, 640 + 380 * math.sin(ang) * 0.92, tx, size=30, alpha=ease_out((t - 0.2 * k) / 0.4))

def vis_price(img, t):
    def d1(d, w, h, tt, lay, **kw):
        d.text((w / 2, h / 2 - 20), "1.000.000đ", font=F("ExtraBold", 108), fill=(150, 160, 185, 255), anchor="mm")
        k = ease_io((tt - 0.45) / 0.35)
        if k > 0: d.line((w / 2 - 330, h / 2 - 20, w / 2 - 330 + 660 * k, h / 2 - 20), fill=(255, 70, 80, 255), width=10)
    show_panel(img, 90, 470, 900, 230, t, d1)
    s = ease_back((t - 0.9) / 0.4)
    if s > 0:
        paste(img, glow(GREENC), 540 - 450, 860 - 450, 0.9)
        text_c(img, "0 đ", 540, 860, int(250 * s), (90, 235, 150))

_sky = None
def vis_skyline(img, t, dur):
    global _sky
    if _sky is None:
        rng = np.random.default_rng(21); layers = []
        for li, (hmin, hmax, wmin, wmax, col) in enumerate([(240, 420, 70, 150, (20, 30, 56)), (320, 560, 80, 170, (14, 22, 42)), (200, 640, 90, 190, (9, 14, 30))]):
            x = -20; bl = []
            while x < W:
                bw = int(rng.integers(wmin, wmax)); bh = int(rng.integers(hmin, hmax)); wins = []
                for wx in range(x + 14, x + bw - 22, 26):
                    for wy in range(1010 - bh + 20, 1000, 34):
                        wins.append((wx, wy, rng.uniform(0.3, 0.92), rng.random() < 0.55))
                bl.append((x, bw, bh, wins)); x += bw + int(rng.integers(0, 14))
            layers.append((col, bl))
        _sky = layers
    d = ImageDraw.Draw(img)
    for li, (col, bl) in enumerate(_sky):
        for (x, bw, bh, wins) in bl:
            d.rectangle((x, 1010 - bh, x + bw, 1030), fill=col + (255,))
            if li >= 1:
                for (wx, wy, off, lit) in wins:
                    if lit and (t < off * dur * 0.9 or (li == 2 and wx == 662 % 1000)):
                        d.rectangle((wx, wy, wx + 12, wy + 18), fill=(255, 206, 120, 230))
    # the one window that never goes dark
    d.rectangle((600, 640, 628, 678), fill=(255, 226, 150, 255))
    paste(img, glow((255, 190, 100)), 614 - 450, 659 - 450, 0.35 + 0.15 * math.sin(t * 6))

def ecg_wave(p):
    g = lambda c, s: np.exp(-((p - c) / s) ** 2)
    return 0.12 * g(0.15, 0.04) - 0.15 * g(0.30, 0.012) + 1.0 * g(0.33, 0.012) - 0.25 * g(0.36, 0.012) + 0.3 * g(0.55, 0.07)
def vis_ecg(img, t, dur, bpm0, bpm1, flat_at=None):
    bpm = bpm0 + (bpm1 - bpm0) * clamp01(t / dur)
    xs = np.arange(0, W, 3); period = 330 * 70 / bpm
    ph = ((xs - t * 420 * bpm / 70) / period) % 1.0
    amp = 1.0
    if flat_at is not None: amp = 1 - ease_io((t - flat_at) / 0.35)
    ys = 640 - ecg_wave(ph) * 150 * amp
    pts = list(zip(xs.tolist(), ys.tolist()))
    col = (255, 80, 90)
    lay = Image.new("RGBA", (W, 420), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    sh = [(x, y - 430) for x, y in pts]
    d.line(sh, fill=col + (255,), width=14)
    paste(img, lay.filter(ImageFilter.GaussianBlur(14)), 0, 430)
    lay2 = Image.new("RGBA", (W, 420), (0, 0, 0, 0)); d2 = ImageDraw.Draw(lay2)
    d2.line(sh, fill=(255, 235, 235, 255), width=5)
    paste(img, lay2, 0, 430)
    text_c(img, f"{int(bpm)} BPM" if amp > 0.2 else "0 BPM", 900, 440, 36, col, weight="Bold")

def vis_stat(img, t, big, small, color, source="", count_to=None, fmt=None):
    def dr(d, w, h, tt, lay, **kw):
        by = h / 2 - (36 if source else 22)
        sy = h - (84 if source else 62)
        shown = big
        if count_to is not None and fmt:
            v = float(count_to) * ease_out(tt / 0.55)
            shown = fmt.format(v)
        fs = 150
        while fs > 58 and F("ExtraBold", fs).getlength(shown) > w - 80:
            fs -= 6
        d.text((w / 2, by), shown, font=F("ExtraBold", fs), fill=color + (255,), anchor="mm")
        fs_sm = 34
        while fs_sm > 20 and F("SemiBold", fs_sm).getlength(small) > w - 64:
            fs_sm -= 2
        d.text((w / 2, sy), small, font=F("SemiBold", fs_sm), fill=(190, 200, 225, 255), anchor="mm")
        if source:
            d.text((w / 2, h - 38), source, font=F("Regular", 24), fill=(155, 165, 192, 230), anchor="mm")
    show_panel(img, 140, 480, 800, 345 if source else 330, t, dr)

def vis_compare(img, st, t, dur):
    fa = 0.46 * ease_out(t / max(0.5, dur * 0.95)) if st == 0 else 0.46 + 0.04 * min(1, t / 3)
    gf = 0 if st == 0 else (ease_out((t - 0.2) / 0.9) if st == 1 else 1.0)
    def rowA(d, w, h, tt, lay, **kw):
        mins = int(fa / 0.5 * 240)
        d.text((44, 42), "KHÔNG DÙNG AI", font=F("Bold", 32), fill=(190, 200, 225, 255), anchor="lm")
        d.text((44, 118), f"{mins // 60}h {mins % 60:02d}m", font=F("ExtraBold", 84), fill=(255, 255, 255, 255), anchor="lm")
        d.text((w - 215, 118), "mất cả buổi…", font=F("SemiBold", 34), fill=(255, 110, 120, 255), anchor="rm")
        ci = person_c(0.30, tt, "worried", shirt=(255, 110, 120)); lay.alpha_composite(ci[0], (int(w - 110 - ci[1]), int(h / 2 + 4 - ci[2])))
        d.rounded_rectangle((44, h - 58, w - 44, h - 30), radius=14, fill=(255, 255, 255, 36))
        if fa > 0.02: d.rounded_rectangle((44, h - 58, 44 + (w - 88) * fa / 0.5, h - 30), radius=14, fill=(255, 84, 96, 255))
    show_panel(img, 80, 400, 920, 230, t, rowA, t_in=0.0 if st == 0 else -9, dark=0.4)
    if st >= 1:
        def rowB(d, w, h, tt, lay, **kw):
            m = int(25 * gf)
            d.text((44, 42), "CÓ DÙNG AI", font=F("Bold", 32), fill=(190, 200, 225, 255), anchor="lm")
            d.text((44, 118), f"{m}m", font=F("ExtraBold", 84), fill=(255, 255, 255, 255), anchor="lm")
            if gf >= 0.99: d.text((w - 300, 118), "XONG!", font=F("ExtraBold", 38), fill=(90, 235, 150, 255), anchor="rm")
            c1 = person_c(0.28, tt, "happy", shirt=(70, 130, 255), arms="up"); lay.alpha_composite(c1[0], (int(w - 215 - c1[1]), int(h / 2 + 4 - c1[2])))
            c2 = robot_c(0.27, tt, "happy"); lay.alpha_composite(c2[0], (int(w - 95 - c2[1]), int(h / 2 + 4 - c2[2])))
            d.rounded_rectangle((44, h - 58, w - 44, h - 30), radius=14, fill=(255, 255, 255, 36))
            if gf > 0.02: d.rounded_rectangle((44, h - 58, 44 + (w - 88) * gf, h - 30), radius=14, fill=(70, 220, 130, 255))
        show_panel(img, 80, 680, 920, 230, t, rowB, t_in=0.0 if st == 1 else -9, dark=0.4)
    if st == 0: draw_lines(img, ["Người không dùng AI", "mất cả buổi"], 1160, [WHITE, RED], size=84, t=t, t_in=0.3)
    if st == 1: draw_lines(img, ["Người biết dùng AI", "xong trong vài chục phút"], 1160, [WHITE, GREEN], size=76, t=t, t_in=0.4)
    if st == 2: draw_lines(img, ["Nếu bạn là sếp,", "bạn sẽ giữ ai?"], 1160, [WHITE, YELLOW], size=100, t=t, t_in=0.1)

def vis_choices(img, t, focus):
    for k, (x, col, num, title, tin) in enumerate([(70, GREENC, "1", "HỌC & DÙNG AI", 0.1), (560, REDC, "2", "ĐỨNG YÊN", 0.5 if focus is None else 0.0)]):
        on = (focus == k + 1); dim = (focus is not None and not on)
        def dr(d, w, h, tt, lay, num=num, col=col, title=title, on=on, dim=dim, **kw):
            a = 90 if dim else 255
            d.ellipse((w / 2 - 82, 70, w / 2 + 82, 234), fill=col + (a,))
            d.text((w / 2, 154), num, font=F("ExtraBold", 120), fill=(255, 255, 255, a), anchor="mm")
            if on or focus is None: d.text((w / 2, h - 80), title if on else "", font=F("ExtraBold", 38), fill=(255, 255, 255, 255), anchor="mm")
        show_panel(img, x, 480 - (14 if on else 0), 450, 380, t, dr, t_in=tin, tint=col if on else None)
        if on: paste(img, glow(col), x + 225 - 450, 670 - 450, 0.7)

def vis_vs(img, t, left, right, rc=REDC):
    for x, txt, tin in [(60, left, 0.0), (570, right, 0.12)]:
        show_panel(img, x, 500, 450, 300, t, lambda d, w, h, tt, lay, txt=txt, **kw: d.multiline_text((w / 2, h / 2), txt, font=F("ExtraBold", 52), fill=(255, 255, 255, 255), anchor="mm", align="center", spacing=8), t_in=tin)
    s = ease_back((t - 0.25) / 0.35)
    if s > 0:
        paste(img, glow(rc), 540 - 450, 650 - 450, 0.9 * clamp01(s))
        text_c(img, "VS", 540, 650, int(120 * s), (255, 255, 255))

def vis_comments(img, t, prompt="Nghề của mình là…"):
    jobs = ["Kế toán", "Designer", "Lập trình viên", "Giáo viên", "Marketing", "Bán hàng"]
    pos = [(300, 480), (760, 520), (260, 620), (790, 660), (330, 760), (740, 800)]
    for i, (j, (x, y)) in enumerate(zip(jobs, pos)):
        chip(img, x, y + 8 * math.sin(t * 2 + i), j, size=30, alpha=ease_out((t - 0.12 * i) / 0.35))
    def box(d, w, h, tt, lay, **kw):
        d.ellipse((30, 28, 94, 92), fill=(124, 92, 255, 255)); d.text((62, 60), "B", font=F("ExtraBold", 34), fill=(255, 255, 255, 255), anchor="mm")
        s = prompt; shown = s[: int(len(s) * clamp01((tt - 0.3) / 0.8))]
        d.text((124, 60), shown, font=F("Regular", 36), fill=(225, 232, 248, 255), anchor="lm")
        if int(tt * 2.5) % 2 == 0: d.rectangle((124 + F("Regular", 36).getlength(shown) + 4, 36, 130 + F("Regular", 36).getlength(shown), 84), fill=(255, 255, 255, 230))
    show_panel(img, 90, 920, 900, 120, t, box, t_in=0.4, r=60)

def vis_next(img, t, badge="TẬP 2", title="Bằng đại học\ncòn đáng tiền không?"):
    def dr(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((44, 40, 210, 92), radius=26, fill=(255, 190, 40, 255)); d.text((127, 66), badge, font=F("ExtraBold", 28), fill=(30, 24, 8, 255), anchor="mm")
        d.multiline_text((44, 136), title, font=F("ExtraBold", 54), fill=(255, 255, 255, 255), spacing=8)
        d.ellipse((w - 150, h - 150, w - 50, h - 50), fill=(255, 255, 255, 255)); d.polygon([(w - 114, h - 128), (w - 114, h - 72), (w - 70, h - 100)], fill=(30, 30, 40, 255))
    show_panel(img, 90, 480, 900, 400, t, dr)

def shockwave(img, cx, cy, t, color=(255, 255, 255)):
    if t < 0 or t > 0.7: return
    p = t / 0.7; r = 80 + 760 * ease_out(p); a = int(200 * (1 - p) ** 1.5)
    n = int(r * 2 + 40)
    lay = aa_layer(n, n, lambda d, ss: d.ellipse((20 * ss, 20 * ss, (n - 20) * ss, (n - 20) * ss), outline=color + (a,), width=int(10 * ss * (1 - p) + 2 * ss)))
    paste(img, lay, cx - n / 2, cy - n / 2)

from chars import person_img, robot_img
from functools import lru_cache
@lru_cache(maxsize=120)
def _person_cached(s, tq, kw): return person_img(s, tq, **dict(kw))
@lru_cache(maxsize=120)
def _robot_cached(s, tq, kw): return robot_img(s, tq, **dict(kw))
def person_c(s, t, mood="neutral", **kw):
    kw["mood"] = mood; return _person_cached(round(s, 2), round(t * 15) / 15, tuple(sorted(kw.items())))
def robot_c(s, t, mood="happy", **kw):
    kw["mood"] = mood; return _robot_cached(round(s, 2), round(t * 15) / 15, tuple(sorted(kw.items())))
def put_char(img, ci, cx, cy, alpha=1.0):
    im, ax, ay = ci; paste(img, im, cx - ax, cy - ay, alpha)
def pop(t, delay=0.0, dur=0.45): return ease_back((t - delay) / dur)
def sparkle(img, x, y, size, alpha, color=(255, 226, 150)):
    n = int(size * 2 + 8); pts = [(0, -1), (.22, -.22), (1, 0), (.22, .22), (0, 1), (-.22, .22), (-1, 0), (-.22, -.22)]
    lay = aa_layer(n, n, lambda d, ss: d.polygon([(n * ss / 2 + px * size * ss, n * ss / 2 + py * size * ss) for px, py in pts], fill=color + (255,)))
    paste(img, lay, x - n / 2, y - n / 2, clamp01(alpha))
def desk(img, y, alpha=1.0):
    lay = Image.new("RGBA", (W, 230), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((30, 30, W - 30, 220), radius=44, fill=(30, 36, 60, 255)); d.rounded_rectangle((30, 30, W - 30, 62), radius=30, fill=(74, 88, 128, 255))
    paste(img, shadow_img(W - 60, 190, 44), -40, y - 40, 0.8); paste(img, lay, 0, y, alpha)
def vs_label(img, t, rc=REDC, cx=540, cy=700):
    s = ease_back((t - 0.25) / 0.35)
    if s > 0:
        paste(img, glow(rc), cx - 450, cy - 450, 0.9 * clamp01(s)); text_c(img, "VS", cx, cy, int(130 * s), (255, 255, 255))

# ------------------------------------------------------------------ per-beat visuals
VISUAL = {0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 21, 22, 24, 25, 26, 27, 29, 30, 31, 32}
CAPTION_Y_VISUAL = 1160

def _v_crowd(img, t, dur, **a):   # a crowd of worried people
    for (x, y, sc, sh, dl, ph) in [(240, 790, .62, (255, 110, 120), .08, .0), (840, 790, .62, (80, 200, 140), .16, 1.3), (540, 740, .84, (70, 130, 255), .0, .6)]:
        pp = pop(t, dl)
        if pp > 0.02: put_char(img, person_c(sc * max(0.05, pp), t, "worried", shirt=sh, phase=ph), x, y)

def _v_swap(img, t, dur, **a):    # the robot takes your place
    e = ease_out(t / 0.9)
    put_char(img, person_c(0.84 - 0.18 * e, t, "worried" if e < .6 else "sad", grey=e > .55), 540 - 240 * e, 740, alpha=1 - 0.2 * e)
    rx = 1400 - 640 * ease_back((t - 0.1) / 0.8)
    put_char(img, robot_c(0.88, t, "happy", arms="up"), rx, 730)

def _v_unmask(img, t, dur, **a):  # the "thief" mask comes off: AI is not the villain
    mt = clamp01((t - 0.5) / 0.5)
    mask = (-260 * mt, -300 * mt - 90 * math.sin(mt * math.pi), 1 - mt) if mt < 1 else None
    put_char(img, robot_c(0.98, t, "neutral" if t < 0.5 else "happy", mask=mask), 540, 700)
    if t > 0.5:
        for k, (dx, dy) in enumerate([(-230, -150), (240, -120), (-200, 120), (230, 150)]):
            sparkle(img, 540 + dx, 700 + dy, 20 + 6 * math.sin(t * 8 + k), clamp01((t - 0.55 - 0.05 * k) / 0.2) * (0.6 + 0.4 * math.sin(t * 7 + k)))

def _v_seat(img, t, dur, **a):    # the one who knows AI takes the seat
    lx = 320 - 760 * ease_io((t - 0.12) / 0.85)
    if lx > -260: put_char(img, person_c(0.66, t, "sad", grey=True, item="box"), lx, 730)
    px = 470 + 760 * (1 - ease_back((t - 0.22) / 0.7)); rx = 760 + 760 * (1 - ease_back((t - 0.32) / 0.7))
    put_char(img, person_c(0.74, t, "happy", arms="up", shirt=(70, 130, 255), phase=0.4), px, 720)
    put_char(img, robot_c(0.72, t, "happy", phase=0.8), rx, 725)
    desk(img, 900)
    if t > 1.0:
        for k, (dx, dy) in enumerate([(-170, -230), (150, -260), (330, -170), (-30, -330)]):
            sparkle(img, 600 + dx, 700 + dy, 18, (0.6 + 0.4 * math.sin(t * 7 + k)) * clamp01((t - 1.0 - 0.06 * k) / 0.2))

def _v_sleep(img, t, dur, **a):   # stopped learning = asleep at the desk
    put_char(img, person_c(0.92, t, "sleepy", shirt=(110, 112, 160)), 540, 700)
    desk(img, 900)
    d = ImageDraw.Draw(img); d.rounded_rectangle((360, 846, 700, 906), radius=10, fill=(190, 64, 84, 255)); d.rounded_rectangle((372, 854, 690, 868), radius=6, fill=(235, 235, 245, 255))
    for k in range(3):
        tt = (t * 0.8 + k * 0.33) % 1.0
        text_c(img, "Z", 760 + k * 44 + 30 * tt, 560 - 200 * tt - k * 10, 50 + 22 * k, (190, 205, 255), alpha=1 - tt, weight="Bold")

def _v_versus(img, t, dur, kind="person_robot", **a):
    if kind == "person_robot":
        pp, rp = pop(t, 0.0), pop(t, 0.12)
        put_char(img, person_c(0.80 * max(0.05, pp), t, "determined", arms="cross"), 260, 740)
        put_char(img, robot_c(0.80 * max(0.05, rp), t, "determined"), 820, 740)
        vs_label(img, t)
    else:
        pp, rp = pop(t, 0.0), pop(t, 0.14)
        put_char(img, person_c(0.74 * max(0.05, pp), t, "determined", arms="cross"), 200, 740)
        put_char(img, person_c(0.64 * max(0.05, rp), t, "happy", arms="up", shirt=(80, 200, 140)), 720, 750)
        put_char(img, robot_c(0.56 * max(0.05, pop(t, 0.3)), t, "happy"), 910, 770)
        vs_label(img, t, GREENC, cx=460)

def _draw_diploma_icon(d, cx, cy, sc=1.0, col=(80, 190, 255), ribbon=(255, 190, 40)):
    w, h = 150 * sc, 96 * sc
    d.rounded_rectangle((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), radius=int(18 * sc), fill=(28, 38, 66, 255), outline=col + (255,), width=max(2, int(5 * sc)))
    d.line((cx - w * 0.30, cy - h * 0.14, cx + w * 0.30, cy - h * 0.14), fill=(230, 238, 255, 230), width=max(2, int(6 * sc)))
    d.line((cx - w * 0.30, cy + h * 0.12, cx + w * 0.16, cy + h * 0.12), fill=(180, 195, 225, 200), width=max(2, int(5 * sc)))
    r = 22 * sc
    sx, sy = cx + w * 0.25, cy + h * 0.20
    d.polygon([(sx - r * 0.45, sy), (sx - r * 0.75, sy + r * 1.45), (sx, sy + r * 1.05)], fill=ribbon + (235,))
    d.polygon([(sx + r * 0.45, sy), (sx + r * 0.75, sy + r * 1.45), (sx, sy + r * 1.05)], fill=ribbon + (235,))
    d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=ribbon + (255,), outline=(255, 248, 210, 255), width=max(1, int(3 * sc)))

def _v_diploma_cost(img, t, dur, simple=False, **a):
    def dr(d, w, h, tt, lay, **kw):
        _draw_diploma_icon(d, w / 2, 130, sc=1.35, col=GOLD if simple else CYAN, ribbon=GOLD)
        d.text((w / 2, 265), "CHỈ CẦN TẤM BẰNG?" if simple else "TẤM BẰNG ĐẠI HỌC", font=F("ExtraBold", 40), fill=(240, 245, 255, 255), anchor="mm")
    show_panel(img, 140, 450 if simple else 420, 800, 340, t, dr, dark=0.40)
    if not simple:
        for k, (tx, cx, col) in enumerate([("4 NĂM", 220, CYAN), ("TRĂM TRIỆU", 540, GOLD), ("KỲ VỌNG", 860, PURPLE)]):
            chip(img, cx, 860, tx, color=col, size=32, alpha=ease_out((t - 0.12 * k) / 0.35))

def _v_years_counter(img, t, dur, **a):
    p = ease_out(t / 0.65)
    ring(img, 540, 620, 225, 42, p, CYAN)
    val = int(round(4 * p))
    text_c(img, f"{val}", 540, 595, 180, WHITE)
    text_c(img, "NĂM ĐẠI HỌC", 540, 725, 32, CYAN, weight="Bold")
    for k in range(4):
        lit = p >= (k + 0.5) / 4.0
        cx = 420 + k * 80
        d = ImageDraw.Draw(img)
        d.ellipse((cx - 14, 900, cx + 14, 928), fill=(GOLD if lit else (65, 75, 105)) + (255,))

def _v_money_stack(img, t, dur, **a):
    paste(img, glow(GOLD), 540 - 450, 620 - 450, 0.8)
    def dr(d, w, h, tt, lay, **kw):
        p = ease_out(tt / 0.55)
        amt = int(round(300 * p))
        d.text((w / 2, 115), f"{amt}TR+", font=F("ExtraBold", 136), fill=GOLD + (255,), anchor="mm")
        d.text((w / 2, 210), "HỌC PHÍ · SINH HOẠT · CƠ HỘI", font=F("Bold", 28), fill=(220, 228, 245, 255), anchor="mm")
        for k, h_frac in enumerate((0.42, 0.65, 0.85, 1.0)):
            bx = 190 + k * 120
            bh = int(95 * h_frac * clamp01(p * 1.2 - k * 0.08))
            d.rounded_rectangle((bx, h - 38 - bh, bx + 78, h - 38), radius=12, fill=GOLD + (235,))
    show_panel(img, 120, 420, 840, 410, t, dr, dark=0.40, tint=GOLD)

def _v_diploma_dream(img, t, dur, **a):
    def dr(d, w, h, tt, lay, **kw):
        _draw_diploma_icon(d, w / 2, 115, sc=1.15, col=CYAN, ribbon=GOLD)
        d.text((w / 2, 220), "KỲ VỌNG TƯƠNG LAI", font=F("ExtraBold", 34), fill=(230, 240, 255, 255), anchor="mm")
    show_panel(img, 200, 390, 680, 265, t, dr, dark=0.38, tint=CYAN)
    pp = pop(t, 0.08)
    if pp > 0.02:
        put_char(img, person_c(0.72 * max(0.05, pp), t, "happy", shirt=CYAN, arms="up"), 540, 815)
    for k, (dx, dy) in enumerate([(-340, -110), (340, -100), (-290, 120), (290, 130)]):
        sparkle(img, 540 + dx, 630 + dy, 18 + 5 * math.sin(t * 7 + k), clamp01((t - 0.1 - 0.05 * k) / 0.25))

def _v_door_locked(img, t, dur, **a):
    vis_skyline(img, t, dur)
    pp = pop(t, 0.0)
    if pp > 0.02:
        put_char(img, person_c(0.78 * max(0.05, pp), t, "worried", shirt=BLUE), 310, 770)
    def dr(d, w, h, tt, lay, **kw):
        cx, cy = w / 2, 128
        d.arc((cx - 46, cy - 86, cx + 46, cy + 4), 180, 360, fill=REDC + (255,), width=14)
        d.rounded_rectangle((cx - 64, cy - 34, cx + 64, cy + 64), radius=20, fill=REDC + (245,))
        d.ellipse((cx - 12, cy + 2, cx + 12, cy + 26), fill=(20, 22, 34, 255))
        d.text((w / 2, h - 48), "KHÔNG ĐẢM BẢO", font=F("ExtraBold", 34), fill=(255, 225, 228, 255), anchor="mm")
    show_panel(img, 530, 470, 420, 290, t, dr, dark=0.48, tint=REDC)

def _v_bars_4x(img, t, dur, **a):
    def dr(d, w, h, tt, lay, **kw):
        p = ease_out(tt / 0.65)
        base = h - 140
        h1, h2 = int(95 * p), int(350 * p)
        d.rounded_rectangle((170, base - h1, 330, base), radius=18, fill=CYAN + (255,))
        d.rounded_rectangle((530, base - h2, 690, base), radius=18, fill=REDC + (255,))
        d.text((250, base - h1 - 36), "~2%", font=F("ExtraBold", 44), fill=CYAN + (255,), anchor="mm")
        d.text((610, base - h2 - 36), ">9%", font=F("ExtraBold", 54), fill=REDC + (255,), anchor="mm")
        d.text((250, base + 34), "CHUNG", font=F("Bold", 28), fill=(195, 205, 230, 255), anchor="mm")
        d.text((610, base + 34), "15–24 TUỔI", font=F("Bold", 28), fill=(255, 190, 195, 255), anchor="mm")
        d.text((w / 2, h - 38), "Nguồn: Cục Thống kê, Quý III/2026", font=F("Regular", 24), fill=(155, 165, 192, 230), anchor="mm")
    show_panel(img, 110, 410, 860, 560, t, dr, dark=0.42)
    sc = ease_back((t - 0.35) / 0.35)
    if sc > 0.05:
        paste(img, glow(REDC), 510 - 450, 520 - 450, 0.7 * clamp01(sc))
        chip(img, 510, 520, "×4 LẦN", color=GOLD, size=36, alpha=clamp01(sc))

def _v_mismatch(img, t, dur, **a):
    pp = pop(t, 0.0)
    if pp > 0.02:
        put_char(img, person_c(0.76 * max(0.05, pp), t, "worried", shirt=(90, 140, 255)), 255, 760)
    def dr_left(d, w, h, tt, lay, **kw):
        _draw_diploma_icon(d, w / 2, 105, sc=0.85, col=(140, 155, 185), ribbon=(180, 185, 200))
        d.text((w / 2, 205), "4 NĂM HỌC", font=F("ExtraBold", 32), fill=(215, 222, 240, 255), anchor="mm")
        k = ease_io((tt - 0.25) / 0.35)
        if k > 0:
            d.line((55, 45, 55 + (w - 110) * k, 45 + (h - 90) * k), fill=REDC + (255,), width=10)
    show_panel(img, 90, 405, 360, 250, t, dr_left, t_in=0.05, dark=0.42)
    def dr_right(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((w / 2 - 64, 48, w / 2 + 64, 152), radius=20, fill=(55, 65, 95, 255), outline=(140, 150, 180, 200), width=4)
        d.rounded_rectangle((w / 2 - 26, 28, w / 2 + 26, 54), radius=10, outline=(140, 150, 180, 200), width=4)
        d.text((w / 2, 205), "VIỆC THỰC TẾ", font=F("ExtraBold", 32), fill=GOLD + (255,), anchor="mm")
    show_panel(img, 610, 480, 380, 250, t, dr_right, t_in=0.18, dark=0.42)
    k2 = ease_out((t - 0.22) / 0.35)
    if k2 > 0:
        chip(img, 530, 595, "≠", color=REDC, size=44, alpha=k2)

def _v_job_post(img, t, dur, cracked=False, **a):
    def dr(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((46, 40, 260, 88), radius=24, fill=(70, 130, 255, 235))
        d.text((153, 64), "TUYỂN DỤNG", font=F("Bold", 26), fill=(255, 255, 255, 255), anchor="mm")
        d.text((46, 152), "Yêu cầu: Bằng đại học", font=F("ExtraBold", 48), fill=(185, 195, 220, 255), anchor="lm")
        k = 1.0 if cracked else ease_io((tt - 0.35) / 0.40)
        if k > 0:
            d.line((46, 152, 46 + 610 * k, 152), fill=REDC + (255,), width=9)
        if cracked or tt > 0.55:
            a2 = 0.55 if cracked else ease_out((tt - 0.55) / 0.25)
            d.rounded_rectangle((46, 224, 420, 294), radius=35, fill=(60, 220, 130, int(245 * a2)))
            d.text((233, 259), "BỎ BẰNG CẤP ✓", font=F("ExtraBold", 34), fill=(12, 24, 18, int(255 * a2)), anchor="mm")
        if cracked:
            k_c = ease_io(tt / 0.30)
            if k_c > 0:
                d.line((46, 294, 46 + 374 * k_c, 224), fill=REDC + (255,), width=10)
            d.rounded_rectangle((455, 224, w - 46, 294), radius=35, fill=(255, 60, 80, 50), outline=REDC + (235,), width=4)
            d.text(((455 + w - 46) / 2, 259), "CHỈ TRÊN GIẤY!", font=F("ExtraBold", 30), fill=REDC + (255,), anchor="mm")
    show_panel(img, 100, 450, 880, 350, t, dr, dark=0.44 if cracked else 0.42, tint=REDC if cracked else None)

def _v_jd_reality(img, t, dur, **a):
    def dr(d, w, h, tt, lay, **kw):
        d.text((54, 70), "Tin tuyển: Không cần bằng", font=F("Bold", 34), fill=(135, 145, 175, 210), anchor="lm")
        d.line((54, 70, 520, 70), fill=(160, 170, 195, 190), width=4)
        sc = ease_back((tt - 0.10) / 0.32)
        if sc > 0.05:
            d.rounded_rectangle((54, 130, w - 54, 260), radius=24, fill=(255, 60, 80, 48), outline=REDC + (245,), width=5)
            d.text((w / 2, 195), "THỰC TẾ: VẪN ƯU TIÊN BẰNG", font=F("ExtraBold", 42), fill=REDC + (255,), anchor="mm")
        d.text((w / 2, h - 46), "HBS & Burning Glass (Mỹ), 2024 · < 1/700 thay đổi", font=F("Regular", 24), fill=(175, 185, 210, 240), anchor="mm")
    show_panel(img, 90, 450, 900, 370, t, dr, dark=0.46, tint=REDC)

def _v_diploma_glow(img, t, dur, **a):
    paste(img, glow(GREENC), 540 - 450, 620 - 450, 0.95)
    def dr(d, w, h, tt, lay, **kw):
        _draw_diploma_icon(d, w / 2, 145, sc=1.55, col=GREENC, ribbon=GOLD)
        d.text((w / 2, 290), "GIÁ TRỊ THẬT", font=F("ExtraBold", 46), fill=GREENC + (255,), anchor="mm")
    show_panel(img, 180, 430, 720, 365, t, dr, dark=0.35, tint=GREENC)
    for k, (dx, dy) in enumerate([(-340, -140), (340, -130), (-310, 140), (310, 150)]):
        sparkle(img, 540 + dx, 610 + dy, 20 + 6 * math.sin(t * 7 + k), clamp01((t - 0.10 - 0.05 * k) / 0.22))

def _v_cv_filter(img, t, dur, **a):
    def dr(d, w, h, tt, lay, **kw):
        for k, (y0, ok) in enumerate([(75, False), (145, False), (215, True), (285, False)]):
            u = ease_out((tt - 0.06 * k) / 0.30)
            col = GREENC if ok else (130, 140, 170)
            bw = int((340 if ok else 240) * u)
            d.rounded_rectangle((46, y0, 46 + max(20, bw), y0 + 42), radius=14, fill=col + (240 if ok else 110,))
            if ok and u > 0.55:
                d.text((70, y0 + 21), "HỒ SƠ CÓ KẾT QUẢ", font=F("Bold", 24), fill=(10, 22, 16, 255), anchor="lm")
        d.polygon([(435, 110), (505, 185), (435, 260)], fill=GREENC + (215,))
        d.rounded_rectangle((545, 75, w - 46, h - 55), radius=24, fill=(30, 68, 52, 225), outline=GREENC + (235,), width=4)
        d.text(((545 + w - 46) / 2, 120), "PHỎNG VẤN", font=F("ExtraBold", 32), fill=GREENC + (255,), anchor="mm")
    show_panel(img, 80, 430, 920, 390, t, dr, dark=0.40)
    pp = pop(t, 0.15)
    if pp > 0.02:
        put_char(img, person_c(0.56 * max(0.05, pp), t, "happy", shirt=GREENC, arms="up"), 765, 705)

def _v_interview_door(img, t, dur, **a):
    paste(img, glow(CYAN), 720 - 450, 620 - 450, 0.75)
    def dr(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((46, 46, w - 46, h - 46), radius=28, fill=(22, 52, 76, 210), outline=CYAN + (235,), width=5)
        d.rounded_rectangle((w - 110, h / 2 - 14, w - 78, h / 2 + 14), radius=12, fill=GOLD + (255,))
        d.text((w / 2, 108), "PHỎNG VẤN", font=F("ExtraBold", 42), fill=CYAN + (255,), anchor="mm")
        d.text((w / 2, h - 76), "MỞ CỬA CƠ HỘI", font=F("Bold", 30), fill=GREENC + (255,), anchor="mm")
    show_panel(img, 455, 420, 505, 420, t, dr, dark=0.35, tint=CYAN)
    px = 180 + 180 * ease_out(t / 0.55)
    put_char(img, person_c(0.76, t, "happy", shirt=GREENC, arms="up"), px, 745)
    for k, (dx, dy) in enumerate([(-200, -140), (220, -150), (250, 120)]):
        sparkle(img, 650 + dx, 610 + dy, 16 + 5 * math.sin(t * 8 + k), clamp01((t - 0.15 - 0.06 * k) / 0.25))

def _v_fast_bolt(img, t, dur, **a):
    paste(img, glow(GOLD), 540 - 450, 620 - 450, 0.85)
    def dr(d, w, h, tt, lay, **kw):
        p = ease_out(tt / 0.40)
        for k, (y0, x_len) in enumerate([(82, 230), (145, 290), (208, 200)]):
            u = clamp01(p * 1.4 - k * 0.15)
            d.rounded_rectangle((70, y0, 70 + int(x_len * u), y0 + 14), radius=7, fill=CYAN + (210,))
        cx, cy = w * 0.62, 142
        bolt = [(cx + 12, cy - 92), (cx - 46, cy + 8), (cx - 4, cy + 8), (cx - 22, cy + 92), (cx + 52, cy - 12), (cx + 6, cy - 12)]
        d.polygon(bolt, fill=GOLD + (255,))
        d.text((w / 2, h - 62), "TỐC ĐỘ XỬ LÝ AI", font=F("ExtraBold", 50), fill=GOLD + (255,), anchor="mm")
    show_panel(img, 140, 440, 800, 350, t, dr, dark=0.40, tint=GOLD)

def _v_pillars(img, t, dur, stage=3, **a):
    items = [
        ("01", "KHẢ NĂNG PHÁN ĐOÁN", CYAN),
        ("02", "TƯ DUY GIẢI QUYẾT VẤN ĐỀ", GREENC),
        ("03", "TRÁCH NHIỆM VỚI QUYẾT ĐỊNH", GOLD),
    ]
    for k, (num, label, col) in enumerate(items[:stage]):
        is_new = (k == stage - 1)
        def dr(d, w, h, tt, lay, num=num, label=label, col=col, is_new=is_new, **kw):
            d.rounded_rectangle((32, 28, 122, h - 28), radius=20, fill=col + (255 if is_new else 190,))
            d.text((77, h / 2), num, font=F("ExtraBold", 36), fill=(12, 16, 28, 255), anchor="mm")
            d.text((152, h / 2), label, font=F("ExtraBold", 36), fill=(255, 255, 255, 255 if is_new else 210), anchor="lm")
        show_panel(img, 90, 410 + k * 165, 900, 130, t, dr, t_in=0.0 if is_new else -9, dark=0.38 if is_new else 0.48, tint=col if is_new else None, r=30, rise=45)
        if is_new:
            paste(img, glow(col), 540 - 450, 475 + k * 165 - 450, 0.55 * ease_out(t / 0.3))

def _v_start_not_finish(img, t, dur, stage=1, **a):
    def dr(d, w, h, tt, lay, **kw):
        p = 0.0 if stage == 0 else ease_io((tt - 0.05) / 0.55)
        y = h / 2 - 10
        d.rounded_rectangle((110, y - 10, w - 110, y + 10), radius=10, fill=(255, 255, 255, 36))
        if p > 0.02:
            d.rounded_rectangle((110, y - 10, 110 + (w - 220) * p, y + 10), radius=10, fill=GREENC + (255,))
        d.ellipse((86, y - 34, 154, y + 34), fill=CYAN + (255,), outline=(255, 255, 255, 230), width=4)
        d.text((120, y + 72), "TẤM BẰNG", font=F("Bold", 28), fill=CYAN + (255,), anchor="mm")
        d.text((120, y - 66), "XUẤT PHÁT", font=F("ExtraBold", 26), fill=(220, 232, 255, 255), anchor="mm")
        d.ellipse((w - 154, y - 34, w - 86, y + 34), fill=GREENC + (255,) if p > 0.85 else (50, 60, 88, 255), outline=(255, 255, 255, 190), width=4)
        d.text((w - 120, y + 72), "NĂNG LỰC THẬT", font=F("Bold", 28), fill=GREENC + (255 if stage == 1 else 130,), anchor="mm")
        d.text((w - 120, y - 66), "ĐÍCH ĐẾN", font=F("ExtraBold", 26), fill=(200, 245, 220, 255 if stage == 1 else 130,), anchor="mm")
    show_panel(img, 90, 480, 900, 310, t, dr, t_in=0.0 if stage == 0 else -9, dark=0.42)
    if stage == 1:
        for k, (dx, dy) in enumerate([(-60, -85), (40, -100), (80, 85)]):
            sparkle(img, 820 + dx, 625 + dy, 16 + 5 * math.sin(t * 7 + k), clamp01((t - 0.25 - 0.05 * k) / 0.2))

def _v_tickets(img, t, dur, focus=None, **a):
    cards = [
        (70, GREENC, "VÉ VÀO CỬA", True, 0.05),
        (560, REDC, "VÉ HẾT HẠN", False, 0.15 if focus != 2 else 0.05),
    ]
    for idx, (x, col, title, is_ok, tin) in enumerate(cards):
        on = (focus == idx + 1)
        dim = (focus is not None and not on)
        def dr(d, w, h, tt, lay, col=col, title=title, is_ok=is_ok, dim=dim, **kw):
            a_ = 95 if dim else 255
            cx, cy = w / 2, 155
            d.ellipse((cx - 82, cy - 82, cx + 82, cy + 82), fill=col + (a_,))
            if is_ok:
                d.line([(cx - 34, cy + 4), (cx - 8, cy + 32), (cx + 38, cy - 26)], fill=(255, 255, 255, a_), width=14, joint="curve")
            else:
                d.line([(cx - 30, cy - 30), (cx + 30, cy + 30)], fill=(255, 255, 255, a_), width=14)
                d.line([(cx + 30, cy - 30), (cx - 30, cy + 30)], fill=(255, 255, 255, a_), width=14)
            d.text((w / 2, h - 76), title, font=F("ExtraBold", 38), fill=(255, 255, 255, a_), anchor="mm")
        y_top = 480 - (18 if on else 0)
        show_panel(img, x, y_top, 450, 380, t, dr, t_in=-9 if (focus == 2 and idx == 0) else tin, tint=col if on else None, dark=0.35 if on else 0.48)
        if on:
            paste(img, glow(col), x + 225 - 450, 660 - 450, 0.80 * ease_out((t - tin) / 0.30))

def _v_intern_wall(img, t, dur, stamped=False, **a):
    def dr(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((46, 38, 320, 86), radius=24, fill=CYAN + (235,))
        d.text((183, 62), "THỰC TẬP SINH", font=F("ExtraBold", 26), fill=(12, 20, 34, 255), anchor="mm")
        d.text((46, 145), "Vị trí: Fresher / Intern", font=F("Bold", 38), fill=(225, 232, 248, 255), anchor="lm")
        if stamped:
            sc = ease_back(tt / 0.30)
            if sc > 0.05:
                d.rounded_rectangle((46, 205, w - 46, 315), radius=22, fill=(255, 60, 80, 56), outline=REDC + (255,), width=5)
                d.text((w / 2, 260), "YÊU CẦU: 1–2 NĂM KINH NGHIỆM", font=F("ExtraBold", 38), fill=REDC + (255,), anchor="mm")
        else:
            d.text((46, 240), "Kinh nghiệm: Không yêu cầu…?", font=F("SemiBold", 34), fill=(155, 165, 192, 220), anchor="lm")
    show_panel(img, 90, 440, 900, 365, t, dr, t_in=-9 if stamped else 0.0, dark=0.44, tint=REDC if stamped else None)

def _v_three_nos(img, t, dur, **a):
    rows = ["KHÔNG VIỆC LÀM", "KHÔNG ĐI HỌC", "KHÔNG ĐÀO TẠO"]
    for k, tx in enumerate(rows):
        def dr(d, w, h, tt, lay, tx=tx, **kw):
            cx, cy = 74, h / 2
            d.ellipse((cx - 32, cy - 32, cx + 32, cy + 32), fill=REDC + (245,))
            d.line([(cx - 13, cy - 13), (cx + 13, cy + 13)], fill=(255, 255, 255, 255), width=7)
            d.line([(cx + 13, cy - 13), (cx - 13, cy + 13)], fill=(255, 255, 255, 255), width=7)
            d.text((134, cy), tx, font=F("ExtraBold", 38), fill=(248, 250, 255, 255), anchor="lm")
        show_panel(img, 120, 410 + k * 145, 840, 118, t, dr, t_in=0.10 * k, dark=0.42, tint=REDC, r=28, rise=36)
    text_c(img, "Nguồn: Cục Thống kê, Quý III/2026 (11,2% thanh niên)", 540, 892, 24, (170, 180, 205), weight="Regular")

def _v_ring_7pct(img, t, dur, **a):
    f = 0.07 * ease_out(t / 0.65)
    ring(img, 540, 625, 225, 42, f, REDC)
    text_c(img, f"{int(round(f * 100))}%", 540, 610, 168, WHITE)
    text_c(img, "NGƯỜI MỚI · BIG TECH MỸ", 540, 730, 28, (255, 150, 160), weight="Bold")
    text_c(img, "Nguồn: SignalFire (Mỹ), 2025 · Giảm >50% so với 2019", 540, 910, 24, (170, 180, 205), weight="Regular")

def _v_broken_ladder(img, t, dur, **a):
    def dr(d, w, h, tt, lay, **kw):
        # Two vertical ladder rails
        lx, rx = 250, w - 250
        d.rounded_rectangle((lx - 12, 42, lx + 12, h - 42), radius=8, fill=(140, 155, 190, 220))
        d.rounded_rectangle((rx - 12, 42, rx + 12, h - 42), radius=8, fill=(140, 155, 190, 220))
        # Upper rungs intact (Senior, Mid, Junior+)
        for idx, (ry, lbl) in enumerate([(92, "SENIOR"), (176, "MIDDLE"), (260, "CHUYÊN VIÊN")]):
            d.rounded_rectangle((lx, ry - 10, rx, ry + 10), radius=6, fill=(190, 205, 235, 220))
            d.text((w / 2, ry - 26), lbl, font=F("Bold", 24), fill=(185, 198, 225, 220), anchor="mm")
        # Bottom rung snapped in half in red!
        p = ease_out(tt / 0.45)
        y_b = 356
        gap = int(58 * p)
        drop = int(28 * p)
        d.line((lx + 8, y_b, w / 2 - gap, y_b + drop), fill=REDC + (255,), width=14)
        d.line((w / 2 + gap, y_b + drop, rx - 8, y_b), fill=REDC + (255,), width=14)
        d.text((w / 2, y_b + 58), "BẬC 1: VIỆC NHẬP MÔN (ĐÃ GÃY)", font=F("ExtraBold", 28), fill=REDC + (255,), anchor="mm")
    show_panel(img, 100, 415, 880, 460, t, dr, dark=0.46, tint=REDC)

def _v_step_card(img, t, dur, num="01", title="", sub="", col=GREENC, **a):
    col = tuple(col)
    paste(img, glow(col), 540 - 450, 635 - 450, 0.90)
    def dr(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((w / 2 - 110, 42, w / 2 + 110, 118), radius=38, fill=col + (255,))
        d.text((w / 2, 80), f"BƯỚC {num}", font=F("ExtraBold", 38), fill=(12, 18, 28, 255), anchor="mm")
        fs = 62
        while fs > 34 and F("ExtraBold", fs).getlength(title) > w - 80:
            fs -= 4
        d.text((w / 2, 204), title, font=F("ExtraBold", fs), fill=(255, 255, 255, 255), anchor="mm")
        if sub:
            d.text((w / 2, 290), sub, font=F("Bold", 32), fill=col + (255,), anchor="mm")
    show_panel(img, 100, 455, 880, 360, t, dr, dark=0.38, tint=col)

def _v_proof_of_work(img, t, dur, **a):
    def dr_l(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((w / 2 - 58, 52, w / 2 + 58, 188), radius=16, fill=(55, 62, 84, 220), outline=(140, 148, 172, 180), width=4)
        for k in range(3):
            d.rounded_rectangle((w / 2 - 36, 82 + k * 28, w / 2 + 36, 94 + k * 28), radius=5, fill=(125, 134, 158, 170))
        d.line((w / 2 - 74, 46, w / 2 + 74, 194), fill=REDC + (245,), width=10)
        d.text((w / 2, h - 68), "CV TRỐNG", font=F("ExtraBold", 36), fill=(165, 175, 200, 225), anchor="mm")
    show_panel(img, 70, 470, 420, 340, t, dr_l, dark=0.46)
    def dr_r(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((w / 2 - 76, 52, w / 2 + 76, 188), radius=18, fill=(24, 68, 50, 235), outline=GREENC + (255,), width=5)
        d.line([(w / 2 - 28, 122), (w / 2 - 4, 148), (w / 2 + 36, 98)], fill=GREENC + (255,), width=12, joint="curve")
        d.text((w / 2, h - 68), "BẰNG CHỨNG THẬT", font=F("ExtraBold", 34), fill=GREENC + (255,), anchor="mm")
    show_panel(img, 540, 455, 470, 355, t, dr_r, t_in=0.12, dark=0.36, tint=GREENC)
    paste(img, glow(GREENC), 775 - 450, 630 - 450, 0.70)

def _v_speed_4h_30m(img, t, dur, **a):
    def dr(d, w, h, tt, lay, **kw):
        p = ease_out(tt / 0.55)
        d.text((54, 62), "CÁCH CŨ · LÀM THỦ CÔNG", font=F("Bold", 26), fill=(185, 195, 220, 220), anchor="lm")
        d.rounded_rectangle((54, 100, w - 54, 154), radius=16, fill=(255, 255, 255, 30))
        d.rounded_rectangle((54, 100, 54 + int((w - 108) * 0.92 * p), 154), radius=16, fill=REDC + (235,))
        d.text((w - 72, 127), "4 TIẾNG", font=F("ExtraBold", 30), fill=(255, 255, 255, 255), anchor="rm")
        d.text((54, 218), "QUY TRÌNH DÙNG AI", font=F("Bold", 26), fill=GREENC + (255,), anchor="lm")
        d.rounded_rectangle((54, 256, w - 54, 310), radius=16, fill=(255, 255, 255, 30))
        d.rounded_rectangle((54, 256, 54 + max(180, int((w - 108) * 0.24 * p)), 310), radius=16, fill=GREENC + (255,))
        d.text((78, 283), "30 PHÚT", font=F("ExtraBold", 30), fill=(10, 22, 16, 255), anchor="lm")
        d.text((w - 60, 283), "NHANH GẤP 8×", font=F("ExtraBold", 34), fill=GOLD + (255,), anchor="rm")
    show_panel(img, 90, 445, 900, 365, t, dr, dark=0.40, tint=GREENC)

def _v_seven_day_trial(img, t, dur, **a):
    def dr(d, w, h, tt, lay, **kw):
        d.text((w / 2, 62), "THỬ THÁCH THỰC CHIẾN", font=F("Bold", 30), fill=GOLD + (255,), anchor="mm")
        p = ease_out(tt / 0.65)
        lit_n = int(round(7 * p))
        bw, gap = 96, 18
        x0 = (w - (7 * bw + 6 * gap)) / 2
        for k in range(7):
            bx = x0 + k * (bw + gap)
            on = k < lit_n
            col = GREENC if (k == 6 and on) else (GOLD if on else (65, 74, 102))
            d.rounded_rectangle((bx, 118, bx + bw, 232), radius=18, fill=col + (245 if on else 120,))
            d.text((bx + bw / 2, 175), f"N{k + 1}", font=F("ExtraBold", 32), fill=(14, 18, 28, 255) if on else (190, 200, 220, 210), anchor="mm")
        d.text((w / 2, 302), "7 NGÀY RA KẾT QUẢ THẬT", font=F("ExtraBold", 38), fill=GREENC + (255,), anchor="mm")
    show_panel(img, 80, 445, 920, 365, t, dr, dark=0.40, tint=GOLD)

def _v_wall_break(img, t, dur, **a):
    paste(img, glow(GREENC), 540 - 450, 620 - 450, 0.90)
    p = ease_out(t / 0.50)
    def dr_l(d, w, h, tt, lay, **kw):
        d.text((w / 2, h / 2), "2 NĂM", font=F("ExtraBold", 48), fill=(180, 190, 215, int(210 * (1 - 0.55 * p))), anchor="mm")
    show_panel(img, int(110 - 110 * p), 500, 330, 190, t, dr_l, dark=0.48)
    def dr_r(d, w, h, tt, lay, **kw):
        d.text((w / 2, h / 2), "KINH NGHIỆM", font=F("ExtraBold", 36), fill=(180, 190, 215, int(210 * (1 - 0.55 * p))), anchor="mm")
    show_panel(img, int(640 + 110 * p), 500, 330, 190, t, dr_r, dark=0.48)
    pp = pop(t, 0.08)
    if pp > 0.02:
        put_char(img, person_c(0.84 * max(0.05, pp), t, "happy", shirt=GREENC, arms="up"), 540, 755)
    for k, (dx, dy) in enumerate([(-230, -170), (230, -160), (-260, 80), (260, 90)]):
        sparkle(img, 540 + dx, 630 + dy, 20 + 6 * math.sin(t * 8 + k), clamp01((t - 0.12 - 0.04 * k) / 0.22))

def _v_save_badge(img, t, dur, **a):
    paste(img, glow(GOLD), 540 - 450, 620 - 450, 0.85)
    def dr(d, w, h, tt, lay, **kw):
        cx, cy = w / 2, 138
        bm = [(cx - 56, cy - 78), (cx + 56, cy - 78), (cx + 56, cy + 78), (cx, cy + 36), (cx - 56, cy + 78)]
        d.polygon(bm, fill=GOLD + (255,))
        d.text((w / 2, h - 68), "LƯU LẠI ĐỂ DÙNG NGAY", font=F("ExtraBold", 40), fill=(255, 255, 255, 255), anchor="mm")
    show_panel(img, 160, 445, 760, 355, t, dr, dark=0.38, tint=GOLD)

def _v_cv_stack(img, t, dur, rejected=False, **a):
    paste(img, glow(REDC if rejected else CYAN), 540 - 450, 625 - 450, 0.80)
    def dr(d, w, h, tt, lay, **kw):
        # Stacked resume sheets
        for k in range(3, -1, -1):
            ox, oy = 110 + k * 14, 52 + k * 12
            fill_c = (38, 46, 68, 220) if k > 0 else (28, 36, 56, 245)
            out_c = (REDC if rejected else CYAN) + (230 if k == 0 else 100,)
            d.rounded_rectangle((ox, oy, ox + 250, oy + 260), radius=18, fill=fill_c, outline=out_c, width=4 if k == 0 else 2)
        d.text((235, 118), "CV", font=F("ExtraBold", 56), fill=(240, 245, 255, 255), anchor="mm")
        for r_i in range(4):
            d.rounded_rectangle((146, 168 + r_i * 28, 326 - (r_i % 2) * 45, 180 + r_i * 28), radius=6, fill=(135, 148, 178, 170))
        d.text((625, 136), "50 CV", font=F("ExtraBold", 82), fill=(REDC if rejected else CYAN) + (255,), anchor="mm")
        if rejected:
            sc = ease_back(tt / 0.28)
            if sc > 0.05:
                d.rounded_rectangle((440, 215, 810, 305), radius=20, fill=(255, 60, 80, 60), outline=REDC + (255,), width=5)
                d.text((625, 260), "0 LỜI MỜI PHỎNG VẤN", font=F("ExtraBold", 30), fill=REDC + (255,), anchor="mm")
        else:
            d.text((625, 232), "ĐÃ GỬI ĐI…", font=F("Bold", 36), fill=(185, 198, 224, 230), anchor="mm")
    show_panel(img, 90, 430, 900, 380, t, dr, t_in=-9 if rejected else 0.0, dark=0.44, tint=REDC if rejected else CYAN)

def _v_timer_7s(img, t, dur, stage=1, **a):
    paste(img, glow(REDC if stage == 1 else GOLD), 540 - 450, 625 - 450, 0.85)
    def dr(d, w, h, tt, lay, **kw):
        p = ease_out(tt / 0.55) if stage == 1 else 0.35 * ease_out(tt / 0.5)
        val = 7.4 * p if stage == 1 else 3.2 * ease_out(tt / 0.5)
        col = REDC if stage == 1 else GOLD
        d.text((w / 2, 74), "THỜI GIAN NHÀ TUYỂN DỤNG LƯỚT 1 CV", font=F("Bold", 26), fill=(185, 198, 224, 230), anchor="mm")
        d.text((w / 2, 182), f"{val:.1f} GIÂY".replace(".", ","), font=F("ExtraBold", 118), fill=col + (255,), anchor="mm")
        d.rounded_rectangle((70, 272, w - 70, 302), radius=15, fill=(255, 255, 255, 32))
        d.rounded_rectangle((70, 272, 70 + int((w - 140) * max(0.06, p)), 302), radius=15, fill=col + (255,))
        d.text((w / 2, 344), "Nguồn: The Ladders Eye-Tracking (Mỹ)", font=F("Regular", 24), fill=(170, 180, 205, 235), anchor="mm")
    show_panel(img, 90, 425, 900, 395, t, dr, t_in=-9 if stage == 1 else 0.0, dark=0.42, tint=REDC if stage == 1 else GOLD)

def _v_clone_cvs(img, t, dur, **a):
    def dr(d, w, h, tt, lay, **kw):
        d.text((w / 2, 48), "CV VIẾT BẰNG AI · NA NÁ NHAU", font=F("Bold", 28), fill=REDC + (255,), anchor="mm")
        cw, ch, gx, gy = 235, 128, 32, 24
        x0 = (w - (3 * cw + 2 * gx)) / 2
        for k in range(6):
            r_i, c_i = divmod(k, 3)
            u = ease_out((tt - 0.05 * k) / 0.28)
            if u < 0.05: continue
            bx, by = x0 + c_i * (cw + gx), 88 + r_i * (ch + gy)
            d.rounded_rectangle((bx, by, bx + cw, by + ch), radius=18, fill=(46, 36, 54, int(230 * u)), outline=REDC + (int(220 * u),), width=3)
            d.text((bx + cw / 2, by + 44), f"CV AI #{k + 1}", font=F("ExtraBold", 26), fill=(255, 210, 215, int(255 * u)), anchor="mm")
            d.rounded_rectangle((bx + 28, by + 76, bx + cw - 28, by + 88), radius=5, fill=(180, 150, 165, int(170 * u)))
            d.rounded_rectangle((bx + 28, by + 98, bx + cw - 68, by + 110), radius=5, fill=(180, 150, 165, int(130 * u)))
    show_panel(img, 80, 425, 920, 405, t, dr, dark=0.44, tint=REDC)

def _v_ring_85pct(img, t, dur, **a):
    f = 0.85 * ease_out(t / 0.65)
    ring(img, 540, 625, 225, 42, f, GREENC)
    text_c(img, f"{int(round(f * 100))}%", 540, 610, 162, WHITE)
    text_c(img, "TUYỂN THEO KỸ NĂNG THẬT", 540, 730, 27, (140, 245, 190), weight="Bold")
    text_c(img, "Nguồn: TestGorilla State of Skills-Based Hiring, 2025–2026", 540, 910, 23, (170, 180, 205), weight="Regular")

def _v_seven_day_roadmap(img, t, dur, **a):
    paste(img, glow(GREENC), 540 - 450, 625 - 450, 0.90)
    def dr(d, w, h, tt, lay, **kw):
        d.text((w / 2, 62), "LỘ TRÌNH HỒ SƠ BẰNG CHỨNG", font=F("Bold", 30), fill=GREENC + (255,), anchor="mm")
        p = ease_out(tt / 0.60)
        lit_n = int(round(7 * p))
        bw, gap = 96, 18
        x0 = (w - (7 * bw + 6 * gap)) / 2
        for k in range(7):
            bx = x0 + k * (bw + gap)
            on = k < lit_n
            col = GREENC if (k >= 5 and on) else (CYAN if (k >= 2 and on) else (GOLD if on else (65, 74, 102)))
            d.rounded_rectangle((bx, 118, bx + bw, 232), radius=18, fill=col + (245 if on else 120,))
            d.text((bx + bw / 2, 175), f"N{k + 1}", font=F("ExtraBold", 32), fill=(14, 18, 28, 255) if on else (190, 200, 220, 210), anchor="mm")
        d.text((w / 2, 304), "7 NGÀY · CÔNG TY TỰ NHẮN TÌM BẠN", font=F("ExtraBold", 36), fill=(255, 255, 255, 255), anchor="mm")
    show_panel(img, 80, 445, 920, 365, t, dr, dark=0.38, tint=GREENC)

def _v_day_card(img, t, dur, tag="NGÀY 01–02", title="", sub="", col=GREENC, **a):
    col = tuple(col)
    paste(img, glow(col), 540 - 450, 635 - 450, 0.90)
    def dr(d, w, h, tt, lay, **kw):
        tw = max(260, int(F("ExtraBold", 36).getlength(tag) + 76))
        d.rounded_rectangle((w / 2 - tw / 2, 42, w / 2 + tw / 2, 118), radius=38, fill=col + (255,))
        d.text((w / 2, 80), tag, font=F("ExtraBold", 36), fill=(12, 18, 28, 255), anchor="mm")
        fs = 60
        while fs > 32 and F("ExtraBold", fs).getlength(title) > w - 80:
            fs -= 4
        d.text((w / 2, 204), title, font=F("ExtraBold", fs), fill=(255, 255, 255, 255), anchor="mm")
        if sub:
            sfs = 32
            while sfs > 22 and F("Bold", sfs).getlength(sub) > w - 80:
                sfs -= 2
            d.text((w / 2, 290), sub, font=F("Bold", sfs), fill=col + (255,), anchor="mm")
    show_panel(img, 100, 455, 880, 360, t, dr, dark=0.38, tint=col)

def _v_three_proofs(img, t, dur, **a):
    cards = [
        ("01", "THIẾT KẾ LẠI", "Giao diện / Hình ảnh", CYAN),
        ("02", "PHÂN TÍCH", "Dữ liệu / Chiến dịch", GOLD),
        ("03", "CODE CHẠY THẬT", "Tool / Demo sống", GREENC),
    ]
    for k, (num, title, sub, col) in enumerate(cards):
        def dr(d, w, h, tt, lay, num=num, title=title, sub=sub, col=col, **kw):
            d.rounded_rectangle((32, 24, 118, h - 24), radius=18, fill=col + (255,))
            d.text((75, h / 2), num, font=F("ExtraBold", 34), fill=(12, 18, 28, 255), anchor="mm")
            d.text((146, h / 2 - 18), title, font=F("ExtraBold", 34), fill=(255, 255, 255, 255), anchor="lm")
            d.text((146, h / 2 + 24), sub, font=F("SemiBold", 24), fill=col + (240,), anchor="lm")
        show_panel(img, 110, 405 + k * 150, 860, 124, t, dr, t_in=0.10 * k, dark=0.40, tint=col, r=28, rise=36)

def _v_one_page_portfolio(img, t, dur, **a):
    paste(img, glow(GOLD), 540 - 450, 625 - 450, 0.80)
    def dr(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((46, 36, 260, 84), radius=16, fill=(255, 255, 255, 235))
        d.text((153, 60), "NOTION · 1 TRANG", font=F("ExtraBold", 22), fill=(14, 18, 28, 255), anchor="mm")
        d.text((w - 46, 60), "HỒ SƠ BẰNG CHỨNG", font=F("Bold", 24), fill=GOLD + (255,), anchor="rm")
        rows = [
            ("01", "VẤN ĐỀ THẬT CỦA CÔNG TY", CYAN),
            ("02", "BẢN MẪU GIẢI PHÁP CHẠY THẬT", GREENC),
            ("03", "KẾT QUẢ ĐO ĐƯỢC TRƯỚC – SAU", GOLD),
        ]
        for k, (num, lbl, col) in enumerate(rows):
            y0 = 114 + k * 84
            u = ease_out((tt - 0.08 * k) / 0.30)
            d.rounded_rectangle((46, y0, 46 + int((w - 92) * max(0.15, u)), y0 + 66), radius=16, fill=(32, 42, 64, 230), outline=col + (225,), width=3)
            if u > 0.45:
                d.text((86, y0 + 33), num, font=F("ExtraBold", 28), fill=col + (255,), anchor="mm")
                d.text((130, y0 + 33), lbl, font=F("Bold", 27), fill=(245, 248, 255, 255), anchor="lm")
    show_panel(img, 90, 425, 900, 395, t, dr, dark=0.40, tint=GOLD)

def _v_video_60s(img, t, dur, **a):
    paste(img, glow(CYAN), 540 - 450, 625 - 450, 0.85)
    def dr(d, w, h, tt, lay, **kw):
        # Video viewport
        d.rounded_rectangle((62, 42, w - 62, 266), radius=24, fill=(18, 28, 46, 240), outline=CYAN + (235,), width=4)
        # Play button circle + vector triangle
        cx, cy = w / 2, 154
        d.ellipse((cx - 56, cy - 56, cx + 56, cy + 56), fill=CYAN + (245,))
        d.polygon([(cx - 16, cy - 26), (cx - 16, cy + 26), (cx + 28, cy)], fill=(12, 18, 30, 255))
        # Timeline bar
        p = ease_out(tt / 0.70)
        d.rounded_rectangle((62, 294, w - 180, 314), radius=10, fill=(255, 255, 255, 36))
        d.rounded_rectangle((62, 294, 62 + int((w - 242) * max(0.08, p)), 314), radius=10, fill=GREENC + (255,))
        d.text((w - 62, 304), "01:00", font=F("ExtraBold", 30), fill=GREENC + (255,), anchor="rm")
        d.text((w / 2, 356), "QUAY MÀN HÌNH 60 GIÂY · GIẢI THÍCH CÁCH LÀM", font=F("Bold", 26), fill=(235, 242, 255, 255), anchor="mm")
    show_panel(img, 90, 425, 900, 395, t, dr, dark=0.38, tint=CYAN)

def _v_inbound_dm(img, t, dur, replied=False, **a):
    paste(img, glow(GREENC), 540 - 450, 625 - 450, 0.90)
    def dr(d, w, h, tt, lay, **kw):
        # Outgoing link bubble
        d.rounded_rectangle((210, 46, w - 46, 156), radius=24, fill=(32, 68, 96, 235), outline=CYAN + (220,), width=3)
        d.text((242, 82), "BẠN · GỬI GIẢI PHÁP 1 TRANG", font=F("Bold", 22), fill=CYAN + (255,), anchor="lm")
        d.text((242, 122), "Em làm sẵn bản mẫu tối ưu mục này gửi anh xem…", font=F("SemiBold", 24), fill=(242, 248, 255, 255), anchor="lm")
        if replied:
            u = ease_back((tt - 0.10) / 0.32)
            if u > 0.05:
                d.rounded_rectangle((46, 192, w - 150, 336), radius=24, fill=(24, 78, 56, 245), outline=GREENC + (255,), width=4)
                d.text((78, 232), "TRƯỞNG BỘ PHẬN · VỪA XONG", font=F("ExtraBold", 24), fill=GREENC + (255,), anchor="lm")
                d.text((78, 274), "Anh xem bản mẫu rồi, rất ấn tượng!", font=F("Bold", 28), fill=(255, 255, 255, 255), anchor="lm")
                d.text((78, 310), "Tuần này em rảnh lúc nào trao đổi nhé?", font=F("Bold", 26), fill=GOLD + (255,), anchor="lm")
        else:
            d.rounded_rectangle((46, 210, w - 46, 316), radius=22, fill=(26, 62, 48, 215), outline=GREENC + (225,), width=3)
            d.text((w / 2, 263), "KHÔNG XIN VIỆC · CHỈ GỬI GIÁ TRỊ THẬT", font=F("ExtraBold", 32), fill=GREENC + (255,), anchor="mm")
    show_panel(img, 80, 430, 920, 380, t, dr, t_in=-9 if replied else 0.0, dark=0.38, tint=GREENC)
    if replied:
        for k, (dx, dy) in enumerate([(-340, -140), (350, -130), (-330, 145), (340, 150)]):
            sparkle(img, 540 + dx, 620 + dy, 18 + 5 * math.sin(t * 8 + k), clamp01((t - 0.14 - 0.05 * k) / 0.22))

# ---- Studio Editorial Data-Viz Library v2.0 (universal reusable templates) ----
def _v_big_stat_v2(img, t, dur, big="", small="", source="", delta="", pct=None, count_to=None, fmt=None, color=GREENC, **a):
    """Apple Keynote / Vox-style kinetic stat card with delta pill, progress meter, and source attribution."""
    col = tuple(color)
    paste(img, glow(col, 900, 96), 540 - 450, 625 - 450, 0.82)
    def dr(d, w, h, tt, lay, **kw):
        p = ease_out(tt / 0.55)
        # Top editorial accent rule + optional delta badge
        d.rounded_rectangle((48, 36, 136, 44), radius=4, fill=col + (255,))
        if delta:
            dtxt = clean_text(delta)
            dw = max(130, int(F("ExtraBold", 26).getlength(dtxt) + 46))
            d.rounded_rectangle((w - 48 - dw, 26, w - 48, 70), radius=22, fill=col + (42,), outline=col + (230,), width=2)
            d.text((w - 48 - dw / 2, 48), dtxt, font=F("ExtraBold", 26), fill=col + (255,), anchor="mm")
        shown = clean_text(big)
        if count_to is not None and fmt:
            shown = clean_text(fmt.format(float(count_to) * p)).replace(".", ",")
        fs = 152
        while fs > 58 and F("ExtraBold", fs).getlength(shown) > w - 96:
            fs -= 6
        d.text((w / 2, 162), shown, font=F("ExtraBold", fs), fill=col + (255,), anchor="mm")
        if pct is not None:
            py_ = 248
            d.rounded_rectangle((56, py_, w - 56, py_ + 16), radius=8, fill=(255, 255, 255, 28))
            d.rounded_rectangle((56, py_, 56 + max(24, int((w - 112) * clamp01(float(pct)) * p)), py_ + 16), radius=8, fill=col + (255,))
        sm_txt = clean_text(small)
        sfs = 32
        while sfs > 20 and F("Bold", sfs).getlength(sm_txt) > w - 88:
            sfs -= 2
        d.text((w / 2, 298 if pct is not None else 274), sm_txt, font=F("Bold", sfs), fill=(235, 240, 252, 255), anchor="mm")
        if source:
            src_txt = clean_text(source)
            d.text((w / 2, h - 38), src_txt, font=F("Regular", 23), fill=(155, 168, 196, 225), anchor="mm")
    show_panel(img, 90, 420, 900, 405, t, dr, dark=0.50, tint=col)

def _v_bar_chart(img, t, dur, title="", items=None, unit="%", max_val=100.0, source="", col=CYAN, **a):
    """Animated horizontal multi-bar chart for data comparisons (items=[(label, val, color), ...])."""
    items = items or [("Nhóm A", 75, GREENC), ("Nhóm B", 40, CYAN), ("Nhóm C", 18, REDC)]
    def dr(d, w, h, tt, lay, **kw):
        if title:
            d.text((48, 44), clean_text(title), font=F("ExtraBold", 28), fill=(220, 230, 248, 245), anchor="lm")
        y_start = 94 if title else 48
        row_h = min(92, int((h - y_start - (56 if source else 24)) / max(1, len(items))))
        for k, it in enumerate(items[:4]):
            lbl, val = clean_text(it[0]), float(it[1])
            c_bar = tuple(it[2]) if len(it) > 2 else tuple(col)
            u = ease_out((tt - 0.08 * k) / 0.45)
            y0 = y_start + k * row_h
            d.text((48, y0 + 14), lbl, font=F("Bold", 25), fill=(228, 236, 252, 245), anchor="lm")
            val_str = f"{val:.1f}{unit}".replace(".0", "").replace(".", ",") if unit else f"{val:g}"
            d.text((w - 48, y0 + 14), val_str, font=F("ExtraBold", 28), fill=c_bar + (255,), anchor="rm")
            by0 = y0 + 36
            d.rounded_rectangle((48, by0, w - 48, by0 + 24), radius=12, fill=(255, 255, 255, 26))
            frac = clamp01(val / max(1e-6, float(max_val))) * u
            if frac > 0.01:
                d.rounded_rectangle((48, by0, 48 + max(24, int((w - 96) * frac)), by0 + 24), radius=12, fill=c_bar + (245,))
        if source:
            d.text((w / 2, h - 30), clean_text(source), font=F("Regular", 22), fill=(155, 168, 196, 225), anchor="mm")
    show_panel(img, 80, 415, 920, 425, t, dr, dark=0.52, tint=tuple(col))

def _v_split_compare(img, t, dur, left_title="CÁCH CŨ", left_items=None, right_title="CÁCH MỚI", right_items=None, **a):
    """Crisp editorial Before/After split cards with vector-drawn X and checkmark icons."""
    left_items = left_items or ["Làm thủ công", "Chờ kinh nghiệm"]
    right_items = right_items or ["Tăng tốc bằng AI", "Nộp bằng chứng thật"]
    def dr_l(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((26, 26, w - 26, 78), radius=14, fill=(255, 60, 80, 42), outline=REDC + (200,), width=2)
        lt = clean_text(left_title); fs_l = 24
        while fs_l > 16 and F("ExtraBold", fs_l).getlength(lt) > w - 82: fs_l -= 2
        d.text((w / 2, 52), lt, font=F("ExtraBold", fs_l), fill=REDC + (255,), anchor="mm")
        for k, tx in enumerate(left_items[:3]):
            yy_ = 132 + k * 82
            d.ellipse((30, yy_ - 18, 66, yy_ + 18), fill=REDC + (225,))
            d.line((41, yy_ - 7, 55, yy_ + 7), fill=(255, 255, 255, 255), width=5)
            d.line((55, yy_ - 7, 41, yy_ + 7), fill=(255, 255, 255, 255), width=5)
            t_s = clean_text(tx); fs = 24
            while fs > 17 and F("SemiBold", fs).getlength(t_s) > w - 104: fs -= 2
            d.text((82, yy_), t_s, font=F("SemiBold", fs), fill=(195, 204, 224, 235), anchor="lm")
    show_panel(img, 64, 430, 456, 385, t, dr_l, dark=0.52, tint=REDC, r=28)

    def dr_r(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((26, 26, w - 26, 78), radius=14, fill=(60, 220, 130, 46), outline=GREENC + (235,), width=2)
        rt = clean_text(right_title); fs_r = 24
        while fs_r > 16 and F("ExtraBold", fs_r).getlength(rt) > w - 82: fs_r -= 2
        d.text((w / 2, 52), rt, font=F("ExtraBold", fs_r), fill=GREENC + (255,), anchor="mm")
        for k, tx in enumerate(right_items[:3]):
            yy_ = 132 + k * 82
            d.ellipse((30, yy_ - 18, 66, yy_ + 18), fill=GREENC + (245,))
            d.line([(39, yy_ + 1), (46, yy_ + 8), (58, yy_ - 7)], fill=(10, 22, 16, 255), width=5, joint="curve")
            t_s = clean_text(tx); fs = 24
            while fs > 17 and F("Bold", fs).getlength(t_s) > w - 104: fs -= 2
            d.text((82, yy_), t_s, font=F("Bold", fs), fill=(248, 250, 255, 255), anchor="lm")
    show_panel(img, 556, 430, 460, 385, t, dr_r, t_in=0.10, dark=0.46, tint=GREENC, r=28)
    paste(img, glow(GREENC, 760, 88), 786 - 380, 622 - 380, 0.72)

def _v_timeline_steps(img, t, dur, title="", steps=None, active=0, col=GREENC, **a):
    """Vertical connected roadmap highlighting the active step (steps=[(num, heading, sub), ...])."""
    steps = steps or [("01", "CHỌN VẤN ĐỀ", "1 bài toán thật"), ("02", "LÀM MẪU", "Có số liệu"), ("03", "GỬI THẲNG", "Ra kết quả")]
    col = tuple(col)
    def dr(d, w, h, tt, lay, **kw):
        if title:
            d.text((48, 42), clean_text(title), font=F("ExtraBold", 26), fill=col + (255,), anchor="lm")
        y0 = 96 if title else 54
        gap = min(102, int((h - y0 - 24) / max(1, len(steps))))
        # Vertical connector rail
        if len(steps) > 1:
            rx = 76
            d.line((rx, y0 + 26, rx, y0 + (len(steps) - 1) * gap + 26), fill=(255, 255, 255, 42), width=4)
            if active > 0:
                d.line((rx, y0 + 26, rx, y0 + min(active, len(steps) - 1) * gap + 26), fill=col + (220,), width=4)
        for k, st in enumerate(steps[:4]):
            num, hd = clean_text(st[0]), clean_text(st[1])
            sub = clean_text(st[2]) if len(st) > 2 else ""
            is_on = (k == active)
            is_done = (k < active)
            cy = y0 + k * gap + 26
            u = ease_out((tt - 0.07 * k) / 0.30)
            if is_on:
                d.rounded_rectangle((124, cy - 36, w - 42, cy + 36), radius=18, fill=col + (38,), outline=col + (225,), width=2)
            node_c = col if (is_on or is_done) else (54, 64, 90)
            d.ellipse((50, cy - 26, 102, cy + 26), fill=node_c + (int(255 * u),))
            d.text((76, cy), num, font=F("ExtraBold", 24), fill=(12, 18, 28, int(255 * u)) if (is_on or is_done) else (200, 210, 232, int(220 * u)), anchor="mm")
            d.text((146, cy - (12 if sub else 0)), hd, font=F("ExtraBold", 30 if is_on else 27), fill=(255, 255, 255, int((255 if is_on else 190) * u)), anchor="lm")
            if sub:
                d.text((146, cy + 18), sub, font=F("SemiBold", 22), fill=(col if is_on else (165, 178, 205)) + (int(235 * u),), anchor="lm")
    show_panel(img, 80, 405, 920, 445, t, dr, dark=0.52, tint=col)

def _v_checklist_card(img, t, dur, title="HÀNH ĐỘNG NGAY", items=None, col=GREENC, **a):
    """Animated 3-item actionable checklist with vector check circles popping in sequentially."""
    items = items or ["Chọn đúng 1 bài toán thật", "Chứng minh kết quả trước – sau", "Gửi kèm 1 video 60 giây"]
    col = tuple(col)
    def dr(d, w, h, tt, lay, **kw):
        d.rounded_rectangle((46, 34, 46 + max(240, int(F("ExtraBold", 24).getlength(clean_text(title)) + 52)), 78), radius=22, fill=col + (42,), outline=col + (220,), width=2)
        d.text((72, 56), clean_text(title), font=F("ExtraBold", 24), fill=col + (255,), anchor="lm")
        for k, tx in enumerate(items[:4]):
            u = ease_back((tt - 0.14 * k) / 0.34)
            if u <= 0.04: continue
            cy = 138 + k * 84
            d.rounded_rectangle((46, cy - 32, w - 46, cy + 32), radius=18, fill=(24, 34, 54, int(220 * clamp01(u))), outline=(255, 255, 255, int(36 * clamp01(u))), width=2)
            d.ellipse((68, cy - 19, 106, cy + 19), fill=col + (int(245 * clamp01(u)),))
            d.line([(78, cy + 1), (85, cy + 8), (97, cy - 7)], fill=(10, 22, 16, int(255 * clamp01(u))), width=5, joint="curve")
            t_s = clean_text(tx); fs = 29
            while fs > 20 and F("Bold", fs).getlength(t_s) > w - 180: fs -= 2
            d.text((126, cy), t_s, font=F("Bold", fs), fill=(248, 250, 255, int(255 * clamp01(u))), anchor="lm")
    show_panel(img, 80, 415, 920, 425, t, dr, dark=0.50, tint=col)

def _v_quote_card(img, t, dur, tag="GÓC NHÌN CỐT LÕI", quote="", author="", col=GOLD, **a):
    """High-contrast editorial pull-quote card with vertical accent bar."""
    col = tuple(col)
    paste(img, glow(col, 860, 88), 540 - 430, 625 - 430, 0.72)
    def dr(d, w, h, tt, lay, **kw):
        p = ease_out(tt / 0.42)
        d.rounded_rectangle((46, 46, 56, 46 + int((h - 92) * p)), radius=5, fill=col + (255,))
        d.text((84, 62), clean_text(tag), font=F("ExtraBold", 25), fill=col + (255,), anchor="lm")
        # Auto-wrap quote cleanly into <= 3 lines
        words = clean_text(quote).split()
        fq = F("ExtraBold", 44)
        qlines, cur = [], ""
        for wd in words:
            cand = (cur + " " + wd).strip()
            if fq.getlength(cand) <= w - 136: cur = cand
            else:
                if cur: qlines.append(cur)
                cur = wd
        if cur: qlines.append(cur)
        for k, ql in enumerate(qlines[:3]):
            d.text((84, 134 + k * 60), ql, font=fq, fill=(250, 252, 255, 255), anchor="lm")
        if author:
            d.text((84, h - 54), clean_text(author), font=F("SemiBold", 25), fill=(175, 188, 215, 235), anchor="lm")
    show_panel(img, 80, 425, 920, 390, t, dr, dark=0.52, tint=col)

def _v_line_chart(img, t, dur, title="", points=None, y_min=None, y_max=None, unit="%", highlight_idx=-1, delta="", source="", col=REDC, **a):
    """Animated editorial line & area trend chart (points=[(label, value), ...])."""
    points = points or [("2021", 100), ("2023", 96), ("2024", 89), ("2025", 84), ("2026", 81)]
    col = tuple(col)
    vals = [float(v) for _, v in points]
    lo = float(y_min) if y_min is not None else min(vals) - max(5.0, (max(vals) - min(vals)) * 0.28)
    hi = float(y_max) if y_max is not None else max(vals) + max(5.0, (max(vals) - min(vals)) * 0.22)
    hi_idx = highlight_idx if highlight_idx >= 0 else len(points) - 1
    paste(img, glow(col, 860, 88), 540 - 430, 620 - 430, 0.72)

    def dr(d, w, h, tt, lay, **kw):
        p = ease_out(tt / 0.68)
        if title:
            d.text((48, 42), clean_text(title), font=F("ExtraBold", 26), fill=(228, 236, 252, 245), anchor="lm")
        if delta:
            dtxt = clean_text(delta)
            dw = max(120, int(F("ExtraBold", 24).getlength(dtxt) + 42))
            d.rounded_rectangle((w - 48 - dw, 22, w - 48, 62), radius=20, fill=col + (42,), outline=col + (230,), width=2)
            d.text((w - 48 - dw / 2, 42), dtxt, font=F("ExtraBold", 24), fill=col + (255,), anchor="mm")

        x0, x1 = 92, w - 64
        y_top, y_bot = 98, h - (88 if source else 62)
        # Subtle horizontal grid lines
        for g_i in range(4):
            gy = y_top + (y_bot - y_top) * g_i / 3.0
            d.line((x0, gy, x1, gy), fill=(255, 255, 255, 26), width=1)
            gv = hi - (hi - lo) * g_i / 3.0
            d.text((x0 - 14, gy), f"{gv:.0f}{unit}", font=MONO(19), fill=(150, 162, 190, 210), anchor="rm")

        # Map data coordinates
        coords = []
        for k, (lbl, v) in enumerate(points):
            px = x0 + (x1 - x0) * (k / max(1, len(points) - 1))
            py = y_bot - (y_bot - y_top) * clamp01((float(v) - lo) / max(1e-6, hi - lo))
            coords.append((px, py, clean_text(lbl), float(v)))

        # Reveal polyline progressively left-to-right
        seg_pos = p * (len(coords) - 1)
        n_full = int(seg_pos)
        frac = seg_pos - n_full
        vis_pts = [(coords[k][0], coords[k][1]) for k in range(min(len(coords), n_full + 1))]
        if n_full + 1 < len(coords) and frac > 0.01:
            ax, ay = coords[n_full][0], coords[n_full][1]
            bx, by = coords[n_full + 1][0], coords[n_full + 1][1]
            vis_pts.append((ax + (bx - ax) * frac, ay + (by - ay) * frac))

        if len(vis_pts) >= 2:
            # Translucent area fill underneath trend line
            poly = vis_pts + [(vis_pts[-1][0], y_bot), (vis_pts[0][0], y_bot)]
            d.polygon(poly, fill=col + (34,))
            d.line(vis_pts, fill=col + (255,), width=7, joint="curve")

        # X-axis labels & data nodes
        for k, (px, py, lbl, v) in enumerate(coords):
            d.text((px, y_bot + 22), lbl, font=F("Bold", 22), fill=(180, 192, 218, 225), anchor="mm")
            if k <= n_full + (1 if frac > 0.85 else 0):
                is_hi = (k == hi_idx)
                if is_hi:
                    d.ellipse((px - 22, py - 22, px + 22, py + 22), fill=col + (55,))
                    d.ellipse((px - 11, py - 11, px + 11, py + 11), fill=(255, 255, 255, 255), outline=col + (255,), width=4)
                    v_str = f"{v:.1f}{unit}".replace(".0", "").replace(".", ",")
                    d.text((px - (24 if k == len(coords) - 1 else 0), py - 34), v_str, font=F("ExtraBold", 28), fill=col + (255,), anchor="mm")
                else:
                    d.ellipse((px - 7, py - 7, px + 7, py + 7), fill=col + (255,), outline=(14, 18, 30, 255), width=2)

        if source:
            d.text((w / 2, h - 24), clean_text(source), font=F("Regular", 22), fill=(155, 168, 196, 225), anchor="mm")
    show_panel(img, 76, 405, 928, 440, t, dr, dark=0.52, tint=col)

def _v_flow_diagram(img, t, dur, title="", nodes=None, col=CYAN, **a):
    """Animated 3-node studio process flow with vector arrows and moving energy pulse dot."""
    nodes = nodes or [("01", "PHÂN TÍCH", "Đọc review thật"), ("02", "DỰNG MẪU", "Tăng tốc AI"), ("03", "GỬI THẲNG", "Ra kết quả")]
    col = tuple(col)
    n_cnt = min(3, max(2, len(nodes)))
    paste(img, glow(col, 860, 84), 540 - 430, 625 - 430, 0.72)

    def dr(d, w, h, tt, lay, **kw):
        if title:
            d.text((w / 2, 46), clean_text(title), font=F("ExtraBold", 27), fill=col + (255,), anchor="mm")
        cw = 236 if n_cnt == 3 else 330
        gap = 64
        x0 = (w - (n_cnt * cw + (n_cnt - 1) * gap)) / 2
        cy = 220
        ch = 226
        # Draw vector connecting arrows + traveling luminous pulse
        for k in range(n_cnt - 1):
            ax0 = x0 + k * (cw + gap) + cw + 8
            ax1 = ax0 + gap - 18
            d.line((ax0, cy, ax1 - 10, cy), fill=(255, 255, 255, 75), width=5)
            d.polygon([(ax1, cy), (ax1 - 15, cy - 10), (ax1 - 15, cy + 10)], fill=col + (220,))
            # Traveling glowing dot
            pulse_p = ((tt * 1.15) - 0.35 * k) % 1.0
            px = ax0 + (ax1 - ax0 - 6) * pulse_p
            d.ellipse((px - 11, cy - 11, px + 11, cy + 11), fill=col + (95,))
            d.ellipse((px - 5, cy - 5, px + 5, cy + 5), fill=(255, 255, 255, 255))

        for k, nd in enumerate(nodes[:n_cnt]):
            num, hd = clean_text(nd[0]), clean_text(nd[1])
            sub = clean_text(nd[2]) if len(nd) > 2 else ""
            u = ease_back((tt - 0.12 * k) / 0.34)
            if u <= 0.04: continue
            bx = x0 + k * (cw + gap)
            by = cy - ch / 2 + (1 - clamp01(u)) * 28
            c_nd = GREENC if k == n_cnt - 1 else col
            d.rounded_rectangle((bx, by, bx + cw, by + ch), radius=24, fill=(20, 30, 48, int(235 * clamp01(u))), outline=c_nd + (int(225 * clamp01(u)),), width=3)
            # Number badge
            d.rounded_rectangle((bx + cw / 2 - 36, by + 22, bx + cw / 2 + 36, by + 64), radius=21, fill=c_nd + (int(255 * clamp01(u)),))
            d.text((bx + cw / 2, by + 43), num, font=F("ExtraBold", 25), fill=(12, 18, 28, int(255 * clamp01(u))), anchor="mm")
            fs = 29
            while fs > 19 and F("ExtraBold", fs).getlength(hd) > cw - 28: fs -= 2
            d.text((bx + cw / 2, by + 118), hd, font=F("ExtraBold", fs), fill=(252, 254, 255, int(255 * clamp01(u))), anchor="mm")
            if sub:
                sfs = 21
                while sfs > 15 and F("SemiBold", sfs).getlength(sub) > cw - 24: sfs -= 2
                d.text((bx + cw / 2, by + 170), sub, font=F("SemiBold", sfs), fill=(182, 196, 224, int(235 * clamp01(u))), anchor="mm")
    show_panel(img, 76, 425, 928, 395, t, dr, dark=0.50, tint=col)

VIS = {
    "gauge": lambda img, t, dur, **a: vis_gauge(img, t),
    "price": lambda img, t, dur, **a: vis_price(img, t),
    "skyline": lambda img, t, dur, **a: vis_skyline(img, t, dur),
    "orb": lambda img, t, dur, **a: vis_orb(img, t),
    "ui": lambda img, t, dur, i=0, **a: show_panel(img, 80, 400, 920, 620, t, ITEM_UI[i], dark=0.55 if i in (0, 2, 4, 5) else 0.35, rise=50),
    "stat": lambda img, t, dur, big="", small="", color=GREEN, source="", count_to=None, fmt=None, **a: vis_stat(img, t, big, small, tuple(color), source=source, count_to=count_to, fmt=fmt),
    "big_stat_v2": _v_big_stat_v2, "bar_chart": _v_bar_chart, "split_compare": _v_split_compare,
    "timeline_steps": _v_timeline_steps, "checklist_card": _v_checklist_card, "quote_card": _v_quote_card,
    "line_chart": _v_line_chart, "flow_diagram": _v_flow_diagram,
    "compare": lambda img, t, dur, stage=0, **a: vis_compare(img, stage, t, dur),
    "ecg": lambda img, t, dur, bpm0=70, bpm1=100, flat=None, **a: vis_ecg(img, t, dur, bpm0, bpm1, flat_at=(dur * flat if flat else None)),
    "choices": lambda img, t, dur, focus=None, **a: vis_choices(img, t, focus),
    "vs": lambda img, t, dur, left="", right="", rc=REDC, **a: vis_vs(img, t, left, right, tuple(rc)),
    "crowd": _v_crowd, "swap": _v_swap, "unmask": _v_unmask, "seat": _v_seat, "sleep": _v_sleep, "versus": _v_versus,
    "diploma_cost": _v_diploma_cost, "years_counter": _v_years_counter, "money_stack": _v_money_stack,
    "diploma_dream": _v_diploma_dream, "door_locked": _v_door_locked, "bars_4x": _v_bars_4x, "mismatch": _v_mismatch,
    "job_post": _v_job_post, "jd_reality": _v_jd_reality, "diploma_glow": _v_diploma_glow,
    "cv_filter": _v_cv_filter, "interview_door": _v_interview_door, "fast_bolt": _v_fast_bolt,
    "pillars": _v_pillars, "start_not_finish": _v_start_not_finish, "tickets": _v_tickets,
    "intern_wall": _v_intern_wall, "three_nos": _v_three_nos, "ring_7pct": _v_ring_7pct,
    "broken_ladder": _v_broken_ladder, "step_card": _v_step_card, "proof_of_work": _v_proof_of_work,
    "speed_4h_30m": _v_speed_4h_30m, "seven_day_trial": _v_seven_day_trial, "wall_break": _v_wall_break,
    "save_badge": _v_save_badge,
    "cv_stack": _v_cv_stack, "timer_7s": _v_timer_7s, "clone_cvs": _v_clone_cvs,
    "ring_85pct": _v_ring_85pct, "seven_day_roadmap": _v_seven_day_roadmap, "day_card": _v_day_card,
    "three_proofs": _v_three_proofs, "one_page_portfolio": _v_one_page_portfolio,
    "video_60s": _v_video_60s, "inbound_dm": _v_inbound_dm,
    "comments": lambda img, t, dur, prompt="Nghề của mình là…", **a: vis_comments(img, t, prompt=prompt),
    "next": lambda img, t, dur, badge="TẬP 2", title="Bằng đại học\ncòn đáng tiền không?", **a: vis_next(img, t, badge=badge, title=title),
}

def beat_visual(img, bi, t, dur):
    b = B[bi]; v = b.get("vis")
    if v: VIS[v](img, t, dur, **b.get("vis_args", {}))

def scene_frame(bi, t):
    b = B[bi]; bt = beats[bi]; dur = bt["dur"]; tg = bt["start"] + t
    col = scene_color(bi)
    visual = bool(b.get("vis")) or b["kind"] in ("items", "compare")
    gy = 650 if visual else 800
    fi = min(len(BARS) - 1, int(tg * FPS))
    pulse = float(BARS[fi].mean())
    img = background(tg, col, gy, tint=26 if b.get("color") == "red" else 18, bright=(bi >= BLOOM_BI), pulse=pulse)
    if b.get("broll"): broll_layer(img, b["broll"], t, dur, col=col)
    if b["kind"] == "blank": return img
    if visual: beat_visual(img, bi, t, dur)
    kind = b["kind"]
    if kind == "text":
        ul = bool(b.get("underline", False))
        wt = word_timings(bi) if b.get("kinetic", True) else None
        if visual:
            draw_lines(img, b["lines"], CAPTION_Y_VISUAL, b["colors"], size=min(b["start"], 104), t=t, shake=b["shake"], underline=ul, word_times=wt, accent=col)
        else:
            draw_lines(img, b["lines"], 800, b["colors"], size=b["start"], t=t, shake=b["shake"], underline=ul, word_times=wt, accent=col)
    elif kind == "items":
        first = b["item"] is None
        draw_lines(img, ["HÔM NAY, AI ĐÃ LÀM ĐƯỢC:"], 330, [GREY], size=50, t=t, static=not first, weight="SemiBold")
        if not first:
            i = b["item"]
            draw_lines(img, [ITEMS[i]], 1130, [YELLOW], size=112, t=t)
            d = ImageDraw.Draw(img)
            for k in range(len(ITEMS)):
                cx = W / 2 + (k - 2) * 46
                d.ellipse((cx - 10, 1260, cx + 10, 1280), fill=(YELLOW if k <= i else (70, 76, 100)) + (255,))
    if b["hit"]: shockwave(img, 540, 800 if not visual else 640, t, col)
    return zoom_img(img, 1 + 0.065 * ease_io(t / max(0.7, dur)))

# ------------------------------------------------------------------ transitions
UU = ((xx * 0.55 + yy * 0.83) / (W * 0.55 + H * 0.83)).astype(np.float32)
DD = np.sqrt((xx - 540.0) ** 2 + (yy - 800.0) ** 2).astype(np.float32)
def arr_rgb(im): return np.asarray(im.convert("RGB")).astype(np.float32)
def to_img(a): return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
def zoom_img(im, s):
    if s <= 1.001: return im
    w2, h2 = W / s, H / s; x0, y0 = (W - w2) / 2, (H - h2) / 2
    return im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + w2, y0 + h2))

def transition(prev, cur, kind, p, direction=1, seed=0):
    e = ease_io(p)
    if kind == "flash":
        out = zoom_img(cur, 1 + 0.07 * (1 - e)); a = int(210 * (1 - p) ** 2)
        out = out.copy(); out.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, a))); return out
    if kind == "fade": return Image.blend(prev, cur, e)
    if kind == "blur": return fast_blur(Image.blend(prev, cur, e), 30 * math.sin(math.pi * p))
    if kind == "zoom":
        a = zoom_img(prev, 1 + 0.55 * e); b = zoom_img(cur, 1 + 0.35 * (1 - e)); return Image.blend(a, b, e)
    if kind == "whip":
        off = int(W * e); canvas = Image.new("RGBA", (W, H))
        canvas.paste(prev, (-off * direction, 0)); canvas.paste(cur, ((W - off) * direction, 0))
        m = int(70 * math.sin(math.pi * p))
        if m > 3:
            a = arr_rgb(canvas); acc = np.zeros_like(a); ks = list(range(-m, m + 1, max(6, m // 5)))
            for s in ks: acc += np.roll(a, s, axis=1)
            return to_img(acc / len(ks))
        return canvas
    if kind == "glitch":
        rng = np.random.default_rng(seed * 997 + int(p * 40)); a = np.asarray((cur if p > 0.5 else prev).convert("RGB")).copy()
        for _ in range(10):
            y0 = int(rng.integers(0, H - 80)); hh = int(rng.integers(14, 120)); dx = int(rng.integers(-110, 110)); a[y0:y0 + hh] = np.roll(a[y0:y0 + hh], dx, axis=1)
        s = int(16 * (1 - abs(2 * p - 1))) + 4; a[..., 0] = np.roll(a[..., 0], s, axis=1); a[..., 2] = np.roll(a[..., 2], -s, axis=1)
        a[::4] = (a[::4] * 0.82).astype(np.uint8); return Image.fromarray(a).convert("RGBA")
    if kind == "wipe":
        thr = e * 1.18 - 0.09; m = np.clip((thr - UU) / 0.09, 0, 1)[..., None]
        out = arr_rgb(prev) * (1 - m) + arr_rgb(cur) * m
        band = np.exp(-((UU - thr) / 0.035) ** 2)[..., None]; out += band * np.array([255, 235, 190.]) * 0.75
        return to_img(out)
    if kind == "iris":
        r = e * 1500; m = np.clip((r - DD) / 40, 0, 1)[..., None]
        out = arr_rgb(prev) * (1 - m) + arr_rgb(cur) * m
        out += (np.exp(-((DD - r) / 18) ** 2))[..., None] * 200
        return to_img(out)
    return cur

TRANS = {}   # per-beat: add(..., trans=("whip", 0.25, 1)) in beats.py; kinds: cut flash fade blur zoom whip glitch wipe iris
TRANS.update(CFG.get("transitions", {}) if isinstance(CFG.get("transitions"), dict) else {})

# ------------------------------------------------------------------ podcast chrome v2 (studio pills + 36-bar spectrum + stage tag)
def spectrum_bars(path, nframes, nb=36):
    with wave.open(path) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    win = 2048; edges = np.geomspace(90, 7500, nb + 1); freqs = np.fft.rfftfreq(win, 1 / sr); hann = np.hanning(win)
    sel = [(freqs >= edges[b]) & (freqs < edges[b + 1]) for b in range(nb)]
    out = np.zeros((nframes, nb), np.float32)
    for i in range(nframes):
        c = int(i / FPS * sr); seg = x[max(0, c - win // 2): c + win // 2]
        if len(seg) < win: seg = np.pad(seg, (0, win - len(seg)))
        mag = np.abs(np.fft.rfft(seg * hann))
        out[i] = [mag[s].mean() if s.any() else 0 for s in sel]
    out = np.log1p(out * 40); out /= np.percentile(out, 98) + 1e-6; out = np.clip(out, 0, 1)
    for i in range(1, nframes): out[i] = np.maximum(out[i], out[i - 1] * 0.78)
    return out
BARS = spectrum_bars(work_path("voice.wav"), int(TOTAL * FPS) + 2, nb=36)

def _active_stage(bi):
    """Resolve current story stage tag (e.g., 'THỰC TRẠNG', 'GIẢI PHÁP') inherited from prior beats."""
    for k in range(bi, -1, -1):
        st = B[k].get("stage")
        if st is not None:
            return clean_text(st) if st else ""
    return ""

def chrome(img, t, bi):
    col = scene_color(bi)
    # Top editorial bar: frosted series pill (left) + crisp brand signature (right)
    top = Image.new("RGBA", (W, 230), (0, 0, 0, 0)); d = ImageDraw.Draw(top)
    y = CFG["brand_y"]
    pulse = 0.50 + 0.50 * math.sin(t * 5.2)
    tag_txt = f'{CFG["series"]} · {CFG["episode"]}'
    ftag = F("Bold", 24)
    pill_w = int(ftag.getlength(tag_txt) + 74)
    d.rounded_rectangle((48, y - 24, 48 + pill_w, y + 24), radius=24, fill=(14, 18, 32, 180), outline=(255, 255, 255, 42), width=2)
    d.ellipse((68, y - 7, 82, y + 7), fill=(255, 65, 82, int(255 * pulse)))
    d.text((96, y + 1), tag_txt, font=ftag, fill=(238, 243, 255, 225), anchor="lm")

    # Right brand lockup (fixed spec: small white "Loc Cao" top-right x=W-54, y=104)
    d.text((W - 54 + 2, y + 3), CFG["brand"], font=F("Bold", 36), fill=(0, 0, 0, 145), anchor="rm")
    d.text((W - 54, y), CFG["brand"], font=F("Bold", 36), fill=(255, 255, 255, 235), anchor="rm")

    # Optional narrative stage micro-pill (only shown when beats specify stage="THỰC TRẠNG" | "GIẢI PHÁP" | ...)
    st_lbl = _active_stage(bi)
    if st_lbl and B[bi]["kind"] != "blank":
        fst = F("ExtraBold", 21)
        sw = int(fst.getlength(st_lbl) + 44)
        sy = y + 66
        d.rounded_rectangle((W / 2 - sw / 2, sy - 18, W / 2 + sw / 2, sy + 18), radius=18, fill=col + (34,), outline=col + (185,), width=2)
        d.text((W / 2, sy + 1), st_lbl, font=fst, fill=col + (255,), anchor="mm")
    img.alpha_composite(top, (0, 0))

    # Bottom: 36-bar studio glass spectrum + sleek progress bar + tabular monospace timecodes
    bot = Image.new("RGBA", (W, 300), (0, 0, 0, 0)); d = ImageDraw.Draw(bot)
    fi = min(len(BARS) - 1, int(t * FPS)); bars = BARS[fi]; nb = len(bars); step = 20; x0 = (W - nb * step) / 2 + 10; cy = 72
    for i, v in enumerate(bars):
        # Taper outer bars gently for a sculpted studio silhouette
        taper = 0.55 + 0.45 * math.sin(math.pi * (i + 0.5) / nb)
        hgt = 5 + 72 * (v ** 0.85) * taper; x = x0 + i * step
        frac = abs(i - (nb - 1) / 2) / max(1.0, (nb - 1) / 2)
        c = tuple(int(248 * (1 - 0.65 * frac) + col[k] * (0.65 * frac)) for k in range(3))
        d.rounded_rectangle((x - 4.5, cy - hgt, x + 4.5, cy + hgt), radius=4, fill=c + (235,))
    py = 218; tot = TOTAL; cur = min(t, tot)
    d.text((76, py), f"{int(cur // 60):02d}:{int(cur % 60):02d}", font=MONO(24), fill=(225, 232, 248, 210), anchor="lm")
    d.text((W - 76, py), f"{int(tot // 60):02d}:{int(tot % 60):02d}", font=MONO(24), fill=(225, 232, 248, 210), anchor="rm")
    d.rounded_rectangle((172, py - 3, W - 172, py + 3), radius=3, fill=(255, 255, 255, 42))
    pw = (W - 344) * cur / tot
    d.rounded_rectangle((172, py - 3, 172 + pw, py + 3), radius=3, fill=col + (255,))
    d.ellipse((172 + pw - 8, py - 8, 172 + pw + 8, py + 8), fill=(255, 255, 255, 255))
    img.alpha_composite(bot, (0, 1370))

# ------------------------------------------------------------------ frame + chunk
def beat_at(t):
    for k, bt in enumerate(beats):
        if bt["start"] <= t < bt["start"] + bt["dur"]: return k
    return len(beats) - 1

def frame(t, fidx):
    bi = beat_at(t); bt = beats[bi]; local = t - bt["start"]
    cur = scene_frame(bi, local)
    spec = B[bi].get("trans") or TRANS.get(bi)
    if bi > 0 and spec and spec[0] != "cut" and local < spec[1]:
        pb = beats[bi - 1]; prev = scene_frame(bi - 1, t - pb["start"])
        cur = transition(prev, cur, spec[0], local / spec[1], spec[2], bi)
    chrome(cur, t, bi)
    a = np.asarray(cur.convert("RGB")).astype(np.int16) + GRAIN[fidx % 5][..., None]
    return np.clip(a, 0, 255).astype(np.uint8)

def render_chunk(start, end):
    chunks_dir = work_path("chunks")
    os.makedirs(chunks_dir, exist_ok=True)
    out = work_path("chunks", f"c_{start:05d}.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "19", "-g", "30", "-keyint_min", "30", "-sc_threshold", "0", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE); t0 = time.time()
    for i in range(start, end): p.stdin.write(frame(i / FPS, i).tobytes())
    p.stdin.close(); p.wait()
    print(f"chunk {start}-{end}: {time.time() - t0:.1f}s ({(time.time() - t0) / max(1, end - start) * 1000:.0f} ms/frame)", flush=True)

if __name__ == "__main__":
    n = int(TOTAL * FPS)
    render_chunk(int(sys.argv[1]), min(n, int(sys.argv[2])))
