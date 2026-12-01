"""Studio-grade vector motion graphics characters (2x supersampled for razor-sharp edges).
person_img(s, t, mood=..., arms=..., item=...) / robot_img(s, t, mood=..., mask=...) -> (RGBA image, anchor_x, anchor_y)
anchor = pixel in the returned image corresponding to visual centre (design point (0, 330)).
"""
import math
import numpy as np
from PIL import Image, ImageDraw


def _grey(c):
    g = int(0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2])
    return (g, g, g)


def _shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def _mix(c1, c2, t):
    return tuple(max(0, min(255, int(c1[i] * (1 - t) + c2[i] * t))) for i in range(3))


class _Pen:
    def __init__(self, d, k, ox, oy):
        self.d, self.k, self.ox, self.oy = d, k, ox, oy

    def X(self, x):
        return self.ox + x * self.k

    def Y(self, y):
        return self.oy + y * self.k

    def rr(self, box, r, fill, outline=None, w=0):
        x0, y0, x1, y1 = box
        self.d.rounded_rectangle(
            (self.X(x0), self.Y(y0), self.X(x1), self.Y(y1)),
            radius=r * self.k, fill=fill, outline=outline, width=max(0, int(w * self.k)),
        )

    def el(self, box, fill, outline=None, w=0):
        x0, y0, x1, y1 = box
        self.d.ellipse(
            (self.X(x0), self.Y(y0), self.X(x1), self.Y(y1)),
            fill=fill, outline=outline, width=max(0, int(w * self.k)),
        )

    def ln(self, pts, w, fill, caps=True):
        P = [(self.X(x), self.Y(y)) for x, y in pts]
        self.d.line(P, fill=fill, width=max(1, int(w * self.k)), joint="curve")
        if caps:
            r = w * self.k / 2
            for x, y in (P[0], P[-1]):
                self.d.ellipse((x - r, y - r, x + r, y + r), fill=fill)

    def arc(self, box, a0, a1, w, fill):
        x0, y0, x1, y1 = box
        self.d.arc(
            (self.X(x0), self.Y(y0), self.X(x1), self.Y(y1)),
            a0, a1, fill=fill, width=max(1, int(w * self.k)),
        )

    def poly(self, pts, fill):
        self.d.polygon([(self.X(x), self.Y(y)) for x, y in pts], fill=fill)


def _eyes_brows(p, hy, mood, openness, ink, eye_x=36):
    slope = {"worried": 13, "angry": -12, "sad": 11, "happy": -2, "neutral": 0, "sleepy": 0, "determined": -8}.get(mood, 0)
    for sgn in (-1, 1):
        ex = sgn * eye_x
        if mood == "sleepy" or openness < 0.25:
            p.arc((ex - 15, hy - 6, ex + 15, hy + 14), 10, 170, 5.5, ink)
        else:
            p.el((ex - 10, hy - 14.5 * openness, ex + 10, hy + 14.5 * openness), (252, 253, 255))
            p.el((ex - 6, hy - 9.5 * openness, ex + 6, hy + 9.5 * openness), ink)
            # Crisp specular eye catchlight
            p.el((ex - 3.5, hy - 7.0 * openness, ex + 0.5, hy - 3.0 * openness), (255, 255, 255))
        inner_y = hy - 41 - slope
        outer_y = hy - 41 + slope * 0.2
        p.ln([(ex - sgn * 20, outer_y), (ex + sgn * 14, inner_y)], 7, ink)


def _mouth(p, hy, mood, t):
    y = hy + 52
    ink = (68, 34, 38)
    if mood in ("happy", "determined"):
        p.arc((-28, y - 20, 28, y + 20), 15, 165, 6.5, ink)
    elif mood in ("worried", "sad"):
        p.arc((-22, y - 2, 22, y + 28), 200, 340, 6.5, ink)
    elif mood == "sleepy":
        r = 6 + 2.5 * math.sin(t * 2.2)
        p.el((-r, y - 2, r, y + 2 + r), (110, 60, 60))
    else:
        p.ln([(-16, y + 6), (16, y + 6)], 6.5, ink)


def person_img(s, t, mood="neutral", skin=(255, 210, 176), shirt=(70, 130, 255), hair=(40, 30, 32), grey=False,
               phase=0.0, arms="down", item=None, ss=2):
    cw, ch = int(560 * s), int(700 * s)
    k = ss * s
    im = Image.new("RGBA", (cw * ss, ch * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    p = _Pen(d, k, cw * ss / 2, 0)
    col = (lambda c: _grey(c) if grey else c)
    skin_c, shirt_c, hair_c = col(skin), col(shirt), col(hair)
    shirt_hi = _mix(shirt_c, (255, 255, 255), 0.18)
    shirt_sh = _shade(shirt_c, 0.78)
    shirt_deep = _shade(shirt_c, 0.64)
    skin_d = _shade(skin_c, 0.86)
    hair_hi = _mix(hair_c, (170, 180, 220), 0.18)
    ink = (34, 28, 42)

    bob = 5.5 * math.sin((t + phase) * 3.2) if mood != "sleepy" else 9 * math.sin((t + phase) * 1.6)
    p.oy = bob * k

    # Torso with layered studio shading + shoulder highlight rim + collar detail
    p.rr((-156, 262, 156, 720), 108, shirt_c)
    p.rr((-150, 268, -22, 680), 96, shirt_hi)      # soft left studio rim light
    p.rr((-138, 274, 148, 720), 100, shirt_c)      # core fill
    p.rr((70, 282, 156, 720), 84, shirt_sh)        # right shadow falloff
    # Structured crew-neck collar + chin shadow
    p.el((-66, 244, 66, 336), shirt_deep)
    p.el((-54, 246, 54, 320), shirt_sh)
    p.rr((-27, 220, 27, 282), 14, skin_d)

    # Arms with subtle sleeve depth
    if arms == "down":
        for sg in (-1, 1):
            sc = shirt_c if sg < 0 else shirt_sh
            p.ln([(sg * 138, 332), (sg * 160, 558)], 54, sc)
            p.el((sg * 160 - 29, 540, sg * 160 + 29, 598), skin_c)
    elif arms == "up":
        sw = 12 * math.sin(t * 7 + phase)
        p.ln([(-138, 332), (-160, 558)], 54, shirt_c)
        p.el((-189, 540, -131, 598), skin_c)
        p.ln([(138, 332), (212 + sw, 192)], 54, shirt_c)
        p.el((183 + sw, 134, 241 + sw, 192), skin_c)
    elif arms == "cross":
        p.ln([(-148, 340), (-98, 470), (70, 430)], 52, shirt_c)
        p.ln([(148, 340), (98, 480), (-70, 440)], 52, shirt_sh)
        p.el((42, 402, 98, 458), skin_c)
        p.el((-98, 412, -42, 468), skin_c)
    elif arms == "hold":
        p.ln([(-138, 332), (-148, 470), (-80, 558)], 52, shirt_c)
        p.ln([(138, 332), (148, 470), (80, 558)], 52, shirt_sh)
        p.el((-110, 530, -52, 588), skin_c)
        p.el((52, 530, 110, 588), skin_c)

    # Head with subtle rim highlight & jaw shadow
    hy = 150 + bob * 0.5 + (20 if mood == "sleepy" else 0)
    p.el((-112, hy - 12, -84, hy + 34), skin_d)
    p.el((84, hy - 12, 112, hy + 34), skin_d)
    p.el((-100, hy - 100, 100, hy + 100), skin_d)
    p.el((-98, hy - 100, 92, hy + 94), skin_c)

    # Layered hair silhouette + soft top highlight sheen
    d.pieslice((p.X(-108), p.Y(hy - 108), p.X(108), p.Y(hy + 100)), 188, 352, fill=hair_c)
    p.el((-104, hy - 74, -26, hy - 18), hair_c)
    p.el((-12, hy - 102, 92, hy - 44), hair_c)
    p.arc((-84, hy - 94, 72, hy - 22), 205, 315, 7, hair_hi)

    openness = 0.08 if ((t + phase) % 3.4) < 0.13 else 1.0
    _eyes_brows(p, hy, mood, openness, ink)
    _mouth(p, hy, mood, t)

    # Soft cheek blush
    blush = _mix(skin_c, (255, 128, 128), 0.35) if not grey else (172, 172, 172)
    p.el((-70, hy + 24, -40, hy + 42), blush)
    p.el((40, hy + 24, 70, hy + 42), blush)

    if mood == "worried":
        dy = (t * 70 + phase * 40) % 90
        p.poly([(96, hy - 70 + dy), (84, hy - 40 + dy), (108, hy - 40 + dy)], (120, 200, 255))
        p.el((84, hy - 48 + dy, 108, hy - 22 + dy), (120, 200, 255))
    if item == "box":
        p.rr((-132, 430, 132, 700), 16, (176, 128, 82))
        p.rr((-132, 430, 132, 472), 12, (150, 106, 66))
        p.rr((-26, 430, 26, 520), 4, (218, 198, 160))
        p.el((-174, 470, -116, 528), skin_c)
        p.el((116, 470, 174, 528), skin_c)
    if item == "book":
        p.poly([(-150, 520), (0, 490), (0, 640), (-150, 670)], (245, 247, 252))
        p.poly([(150, 520), (0, 490), (0, 640), (150, 670)], (224, 230, 244))
        p.ln([(0, 490), (0, 640)], 6, (150, 160, 190), caps=False)
    return im.resize((cw, ch), Image.LANCZOS), cw // 2, int(330 * s)


def robot_img(s, t, mood="happy", body=(116, 138, 255), eye=(80, 238, 255), phase=0.0, mask=None, arms="down", grey=False, ss=2):
    """Studio-shaded AI robot character with luminous visor & rim-light depth."""
    cw, ch = int(560 * s), int(700 * s)
    k = ss * s
    im = Image.new("RGBA", (cw * ss, ch * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    p = _Pen(d, k, cw * ss / 2, 0)
    col = (lambda c: _grey(c) if grey else c)
    b, e = col(body), col(eye)
    b_hi = _mix(b, (255, 255, 255), 0.28)
    b_sh = _shade(b, 0.74)

    bob = 5.5 * math.sin((t + phase) * 3.0)
    p.oy = (bob + 80) * k

    # Torso with glowing core ring
    p.rr((-120, 262, 120, 560), 78, b_sh)
    p.rr((-116, 266, 98, 550), 74, _shade(b, 0.86))
    p.rr((-82, 300, 82, 420), 34, _shade(b, 1.08), outline=b_hi, w=3)
    pulse = 0.65 + 0.35 * math.sin(t * 4 + phase)
    p.el((-32, 322, 32, 386), tuple(int(c * 0.25) for c in e))
    p.el((-22, 332, 22, 376), tuple(min(255, int(c * pulse + 40)) for c in e))

    # Arms
    for sg in (-1, 1):
        if arms == "up" and sg == 1:
            p.ln([(sg * 126, 320), (sg * 198, 230)], 38, _shade(b, 0.9))
            p.el((sg * 198 - 25, 192, sg * 198 + 25, 242), b_hi)
        else:
            p.ln([(sg * 126, 320), (sg * 158, 470)], 38, _shade(b, 0.9))
            p.el((sg * 158 - 25, 450, sg * 158 + 25, 500), b_hi)

    # Neck + helmet with specular rim
    p.rr((-22, 236, 22, 276), 8, _shade(b, 0.68))
    p.rr((-128, 36, 128, 246), 70, b_sh)
    p.rr((-126, 38, 118, 238), 68, b)
    p.rr((-114, 44, 56, 102), 46, b_hi)
    p.el((-146, 110, -118, 176), b_sh)
    p.el((118, 110, 146, 176), b_sh)

    # Glass visor with crisp inner border
    p.rr((-104, 84, 104, 202), 48, (12, 16, 32), outline=tuple(int(c * 0.55) for c in e), w=4)
    openness = 0.1 if ((t + phase) % 3.1) < 0.12 else 1.0
    if mood == "sleepy":
        openness = 0.1
    for sg in (-1, 1):
        ex = sg * 44
        p.el((ex - 40, 112, ex + 40, 192), tuple(int(c * 0.26) for c in e))
        p.rr((ex - 16, 143 - 24 * openness, ex + 16, 143 + 24 * openness), 14, e)
        if openness > 0.5:
            p.el((ex - 8, 127, ex + 2, 137), (255, 255, 255))
    if mood in ("happy", "determined"):
        p.arc((-26, 150, 26, 192), 20, 160, 6, e)
    elif mood in ("sad", "worried"):
        p.arc((-24, 168, 24, 204), 200, 340, 6, e)
    else:
        p.ln([(-18, 176), (18, 176)], 6, e)

    # Antenna with glowing beacon
    bounce = 9 * math.sin(t * 6 + phase)
    p.ln([(0, 36), (0, -28 + bounce * 0.4)], 8, b_sh)
    p.el((-16, -45 + bounce, 16, -13 + bounce), (255, 86, 108) if not grey else (150, 150, 150))

    if mask is not None:
        mdx, mdy, ma = mask
        ml = Image.new("RGBA", im.size, (0, 0, 0, 0))
        md = ImageDraw.Draw(ml)
        mp = _Pen(md, k, cw * ss / 2 + mdx * k, p.oy + mdy * k)
        mp.rr((-112, 100, 112, 182), 34, (12, 12, 16, int(255 * ma)))
        holes = Image.new("L", im.size, 255)
        hd = ImageDraw.Draw(holes)
        for sg in (-1, 1):
            hd.ellipse((mp.X(sg * 44 - 24), mp.Y(122), mp.X(sg * 44 + 24), mp.Y(162)), fill=0)
        a = ml.getchannel("A")
        ml.putalpha(Image.fromarray(np.minimum(np.asarray(a), np.asarray(holes))))
        im.alpha_composite(ml)
    return im.resize((cw, ch), Image.LANCZOS), cw // 2, int(330 * s)
