"""Step 3 (v3.1): voice polish + 3 ORIGINAL stereo music presets + Cinema SFX + ducking (-14 LUFS).

Music presets (select via --preset, $MUSIC_PRESET, or episode.json["music_preset"]):
  1. cinematic_piano (default): slow melancholic Grand Piano + Cello -> dead-silence twist -> 116 BPM E Major Piano + Spiccato Strings climax
  2. tech_pulse:                sleek modern electronic editorial — pulsing sub-bass + filtered analog plucks -> twist -> 122 BPM bright synth-arpeggio + crisp drums
  3. warm_indie:                organic acoustic guitar + mellow Rhodes electric piano -> twist -> 112 BPM uplifting strumming + rimshot/kick groove
"""
import argparse
import json
import os
import subprocess
import wave

import numpy as np
from scipy import signal

from beats import B
from common import find_voice, work_path

_ep_cfg = {}
_ep_p = work_path("episode.json")
if os.path.exists(_ep_p):
    with open(_ep_p, encoding="utf-8") as _ef:
        _ep_cfg = json.load(_ef)

_ap = argparse.ArgumentParser(add_help=False)
_ap.add_argument("--preset", choices=("cinematic_piano", "tech_pulse", "warm_indie"), default=None)
_cli_args, _ = _ap.parse_known_args()
PRESET = _cli_args.preset or os.environ.get("MUSIC_PRESET") or _ep_cfg.get("music_preset") or "cinematic_piano"
if PRESET not in ("cinematic_piano", "tech_pulse", "warm_indie"):
    PRESET = "cinematic_piano"
print(f"mix_audio preset={PRESET}")

SR = 44100
VOICE = find_voice()
with open(work_path("timeline_aligned.json"), encoding="utf-8") as f:
    TLJ = json.load(f)
TOTAL = TLJ["total"]
timeline = [dict(t, wav=None) for t in TLJ["beats"]]
N = int((TOTAL + 0.3) * SR)


def wavwrite(path, x, ch=1):
    arr = np.asarray(x, dtype=np.float64)
    if ch == 2 and arr.ndim == 1:
        arr = np.column_stack([arr, arr])
    y = (np.clip(arr, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(y.tobytes())


def wavread(path):
    with wave.open(path) as w:
        y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
        return y.reshape(-1, w.getnchannels()).mean(axis=1) if w.getnchannels() > 1 else y


# Light polish only: preserve natural voice timbre, pitch, and speed
VOICE_WAV = work_path("voice.wav")
subprocess.run(
    [
        "ffmpeg", "-y", "-loglevel", "error", "-i", VOICE,
        "-ar", str(SR), "-ac", "1", "-af",
        "highpass=f=70,acompressor=threshold=-21dB:ratio=2.2:attack=6:release=120:makeup=2,alimiter=limit=0.9",
        VOICE_WAV,
    ],
    check=True,
)
v = wavread(VOICE_WAV)
voice_tr = np.zeros(N)
voice_tr[:min(N, len(v))] = v[:N]
print("voice samples", round(len(v) / SR, 2), "s; N", round(N / SR, 2))

# ---- DSP & Stereo Helpers ----
tt = np.arange(N) / SR
rng = np.random.default_rng(2030)


def lp(x, fc, order=2):
    sos = signal.butter(order, min(0.95, fc / (SR / 2)), btype="low", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def hp(x, fc, order=2):
    sos = signal.butter(order, min(0.95, fc / (SR / 2)), btype="high", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def bp(x, f1, f2, order=2):
    sos = signal.butter(order, [max(1e-4, f1 / (SR / 2)), min(0.95, f2 / (SR / 2))], btype="band", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def pan_stereo(mono, pan=0.0):
    ang = np.clip((pan + 1.0) * 0.25 * np.pi, 0.0, 0.5 * np.pi)
    return np.column_stack([mono * np.cos(ang), mono * np.sin(ang)])


def add_stereo(buf, x_lr, t0, gain=1.0):
    s_ = int(t0 * SR)
    if s_ >= len(buf) or s_ + len(x_lr) <= 0:
        return
    src_s = max(0, -s_)
    dst_s = max(0, s_)
    cnt = min(len(buf) - dst_s, len(x_lr) - src_s)
    if cnt > 0:
        buf[dst_s:dst_s + cnt] += x_lr[src_s:src_s + cnt] * gain


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ---- Phase Anchors from Timeline (supports music_cue="cello"|"build"|"climax"|"outro"|"fill") ----
def beat_start(idx, default_t):
    return timeline[idx]["start"] if idx < len(timeline) else default_t


def cue_time(name, fallback_t):
    for tl in timeline:
        if B[tl["i"]].get("music_cue") == name:
            return tl["start"]
    return fallback_t


twist_i = next(tl["i"] for tl in timeline if B[tl["i"]].get("twist_silence"))
twist_t = timeline[twist_i]["start"]
bloom_i = next((tl["i"] for tl in timeline if B[tl["i"]].get("bloom")), None)
twist_end = (timeline[bloom_i]["voice_start"] - 0.04) if bloom_i is not None else twist_t + timeline[twist_i]["dur"]

t_cello = cue_time("cello", beat_start(4, round(twist_t * 0.25, 2)))
t_build = cue_time("build", round(twist_t * 0.72, 2))
t_climax = cue_time("climax", min(TOTAL - 12.0, twist_end + 3.8))
t_outro = cue_time("outro", max(t_climax + 8.0, TOTAL - 10.5))

# ---- Studio Acoustic & Orchestral Primitives ----
_PIANO_HAMMER = bp(rng.standard_normal(int(0.03 * SR)), 150, 900) * np.exp(-np.arange(int(0.03 * SR)) / SR * 190) * 0.14


def grand_piano(midi, length=2.0, vel=0.85, bright=0.60):
    """Acoustic-style grand piano with inharmonic partials, dual-stage decay, unison detune, and felt hammer."""
    f0 = mtof(midi)
    n = int(length * SR)
    t_ = np.arange(n) / SR
    B_inh = 0.00018
    sig = np.zeros(n)
    max_h = 9
    for h in range(1, max_h + 1):
        fh = f0 * h * np.sqrt(1.0 + B_inh * h * h)
        if fh >= SR * 0.42:
            break
        amp = (1.0 / (h ** (1.35 - 0.35 * bright))) * (0.45 + 0.55 * vel)
        decay = (0.75 + 0.55 * (f0 / 261.63)) * (1.0 + 0.65 * (h - 1))
        env_h = 0.45 * np.exp(-t_ * decay * 2.4) + 0.55 * np.exp(-t_ * decay * 0.68)
        sig += amp * np.sin(2.0 * np.pi * fh * t_) * env_h
        if h <= 3:
            sig += 0.25 * amp * np.sin(2.0 * np.pi * fh * 1.0003 * t_) * env_h
    if n > len(_PIANO_HAMMER):
        sig[:len(_PIANO_HAMMER)] += _PIANO_HAMMER * (0.5 + 0.5 * vel)
    sig *= np.minimum(1.0, t_ / 0.004)
    sig *= np.clip((length - t_) / min(0.08, length * 0.25), 0, 1)
    pan = float(np.clip((midi - 60) / 30.0, -0.45, 0.45))
    return pan_stereo(sig * vel * 0.21, pan)


def warm_cello(midi, length, vel=0.85):
    f0 = mtof(midi)
    n = int(length * SR)
    t_ = np.arange(n) / SR
    vib_amp = 0.004 * np.clip((t_ - 0.25) / 0.4, 0, 1)
    ph = 2.0 * np.pi * np.cumsum(f0 * (1.0 + vib_amp * np.sin(2.0 * np.pi * 4.8 * t_))) / SR
    sig = 0.70 * np.sin(ph) + 0.36 * np.sin(2 * ph) + 0.16 * np.sin(3 * ph) + 0.07 * np.sin(4 * ph)
    sig = lp(np.tanh(sig * 1.1), 950.0)
    att = min(0.35, length * 0.35)
    rel = min(0.35, length * 0.35)
    env = np.clip(t_ / att, 0, 1) * np.clip((length - t_) / rel, 0, 1)
    return pan_stereo(sig * env * vel * 0.24, -0.22)


def bowed_strings_stereo(notes, length, cutoff=2400.0, vib_depth=0.0045, att=0.45):
    n = int(length * SR)
    t_ = np.arange(n) / SR
    out = np.zeros((n, 2))
    vib_ramp = np.clip((t_ - 0.25) / 0.45, 0, 1)
    for idx, m in enumerate(notes):
        f0 = mtof(m)
        pan = -0.55 + 1.10 * (idx / max(1, len(notes) - 1))
        vl = np.zeros(n)
        vr = np.zeros(n)
        for k, det in enumerate((-0.45, -0.15, 0.15, 0.45)):
            vib = 1.0 + vib_depth * vib_ramp * np.sin(2.0 * np.pi * (5.1 + 0.15 * k) * t_ + k * 0.9)
            fl = f0 * (1.0 + det / 100.0) * vib
            fr = f0 * (1.0 - det / 100.0) * vib
            ph_l = np.cumsum(fl) / SR
            ph_r = np.cumsum(fr) / SR + 0.17
            vl += 0.65 * (2.0 * (ph_l % 1.0) - 1.0) + 0.35 * np.sin(2.0 * np.pi * ph_l)
            vr += 0.65 * (2.0 * (ph_r % 1.0) - 1.0) + 0.35 * np.sin(2.0 * np.pi * ph_r)
        ang = np.clip((pan + 1.0) * 0.25 * np.pi, 0, 0.5 * np.pi)
        out[:, 0] += (vl / 4.0) * np.cos(ang)
        out[:, 1] += (vr / 4.0) * np.sin(ang)
    out = np.tanh(lp(out, cutoff) * 1.15) / max(1, len(notes)) * 0.62
    rel = min(0.50, length * 0.35)
    env = (np.clip(t_ / min(att, length * 0.4), 0, 1) * np.clip((length - t_) / rel, 0, 1))[:, None]
    return out * env


def spiccato_string(midi, vel=0.80, pan=0.0):
    """Crisp, urgent 16th-note bowed spiccato string chug for the climax."""
    f0 = mtof(midi)
    length = 0.135
    n = int(length * SR)
    t_ = np.arange(n) / SR
    saw = 2.0 * ((t_ * f0) % 1.0) - 1.0
    saw2 = 2.0 * ((t_ * f0 * 1.003) % 1.0) - 1.0
    body = bp(0.5 * (saw + saw2), 350, 2700)
    bite = bp(rng.standard_normal(n), 1100, 3600) * np.exp(-t_ * 140.0) * 0.28
    env = np.minimum(1.0, t_ / 0.007) * np.exp(-t_ * 22.0)
    return pan_stereo((body + bite) * env * vel * 0.28, pan)


def sub_bass(midi, length, punch=False):
    f0 = max(36.0, mtof(midi))
    n = int(length * SR)
    t_ = np.arange(n) / SR
    sig = np.sin(2.0 * np.pi * f0 * t_) + 0.24 * np.sin(2.0 * np.pi * f0 * 2 * t_) * np.exp(-t_ * (5.5 if punch else 2.2))
    sig = lp(np.tanh(sig * 1.35), 420.0) * np.minimum(1.0, t_ / 0.015)
    sig *= np.exp(-t_ * (3.2 if punch else 0.55)) * np.clip((length - t_) / 0.06, 0, 1)
    return pan_stereo(sig * 0.34, 0.0)


# ---- Modern Cinematic Drums (pre-rendered hits) ----
_kt = np.arange(int(0.28 * SR)) / SR
KICK_CIN = (
    np.sin(2.0 * np.pi * np.cumsum(50.0 + 115.0 * np.exp(-_kt * 36.0)) / SR) * np.exp(-_kt * 11.5)
    + hp(rng.standard_normal(len(_kt)), 2400) * np.exp(-_kt * 170.0) * 0.12
) * 0.62

_ttm = np.arange(int(0.45 * SR)) / SR
TIMP_HIT = lp(
    np.sin(2.0 * np.pi * np.cumsum(52.0 + 28.0 * np.exp(-_ttm * 16.0)) / SR) * np.exp(-_ttm * 5.2)
    + bp(rng.standard_normal(len(_ttm)), 120, 600) * np.exp(-_ttm * 30.0) * 0.25,
    480.0,
) * 0.45

_st = np.arange(int(0.22 * SR)) / SR
_sn_body = np.sin(2.0 * np.pi * (195.0 - 45.0 * np.exp(-_st * 40.0)) * _st) * np.exp(-_st * 26.0) * 0.32
_sn_env = (
    np.exp(-_st * 55.0)
    + 0.65 * np.exp(-np.maximum(0.0, _st - 0.008) * 48.0) * (_st >= 0.008)
    + 0.45 * np.exp(-np.maximum(0.0, _st - 0.016) * 26.0) * (_st >= 0.016)
)
_sn_l = bp(rng.standard_normal(len(_st)), 1100, 6500) * _sn_env * 0.24 + _sn_body
_sn_r = bp(rng.standard_normal(len(_st)), 1150, 6600) * _sn_env * 0.24 + _sn_body
SNARE_ST = np.column_stack([_sn_l, _sn_r])

_ht = np.arange(int(0.055 * SR)) / SR
HAT_MONO = hp(rng.standard_normal(len(_ht)), 8000) * np.exp(-_ht * 95.0)


def cymbal_swell(t_peak, length=1.6, gain=0.22):
    n = int(length * SR)
    t_ = np.arange(n) / SR
    noise_l = bp(rng.standard_normal(n), 2800, 10500)
    noise_r = bp(rng.standard_normal(n), 3000, 10800)
    env = (np.linspace(0.0, 1.0, n) ** 2.8) * np.clip((length - t_) / 0.15, 0, 1)
    return np.column_stack([noise_l, noise_r]) * env[:, None] * gain


# ---- Additional Studio Synth & Acoustic Instruments (tech_pulse & warm_indie) ----
def synth_pluck(midi, length=0.45, bright=0.65, pan=0.0):
    f0 = mtof(midi)
    n = int(length * SR)
    t_ = np.arange(n) / SR
    saw = 2.0 * ((t_ * f0) % 1.0) - 1.0
    saw2 = 2.0 * ((t_ * f0 * 1.004) % 1.0) - 1.0
    tri_w = 2.0 * np.abs(2.0 * ((t_ * f0 * 0.5) % 1.0) - 1.0) - 1.0
    raw = 0.48 * saw + 0.34 * saw2 + 0.18 * tri_w
    bright_part = lp(raw, 1800.0 + 3800.0 * bright) * np.exp(-t_ * 14.0)
    warm_part = lp(raw, 720.0 + 450.0 * bright) * np.exp(-t_ * 4.5)
    sig = (0.65 * bright_part + 0.55 * warm_part) * np.minimum(1.0, t_ / 0.004)
    sig *= np.clip((length - t_) / min(0.05, length * 0.25), 0, 1)
    return pan_stereo(sig * 0.24, pan)


def synth_pad_stereo(notes, length, cutoff=1800.0, att=0.35):
    n = int(length * SR)
    t_ = np.arange(n) / SR
    out = np.zeros((n, 2))
    for idx, m in enumerate(notes):
        f0 = mtof(m)
        pan = -0.5 + 1.0 * (idx / max(1, len(notes) - 1))
        vl = np.sin(2.0 * np.pi * f0 * 0.997 * t_) * 0.55 + (2.0 * ((t_ * f0 * 1.003) % 1.0) - 1.0) * 0.25
        vr = np.sin(2.0 * np.pi * f0 * 1.003 * t_) * 0.55 + (2.0 * ((t_ * f0 * 0.997) % 1.0) - 1.0) * 0.25
        ang = np.clip((pan + 1.0) * 0.25 * np.pi, 0, 0.5 * np.pi)
        out[:, 0] += vl * np.cos(ang)
        out[:, 1] += vr * np.sin(ang)
    out = np.tanh(lp(out, cutoff) * 1.1) / max(1, len(notes)) * 0.54
    env = (np.clip(t_ / min(att, length * 0.4), 0, 1) * np.clip((length - t_) / min(0.45, length * 0.35), 0, 1))[:, None]
    return out * env


def acoustic_pluck(midi, length=1.5, vel=0.80, pan=0.0):
    f0 = mtof(midi)
    n = int(length * SR)
    t_ = np.arange(n) / SR
    sig = np.zeros(n)
    for h in range(1, 8):
        fh = f0 * h
        if fh >= SR * 0.42:
            break
        amp = 1.0 / (h ** 1.48)
        dec = (1.6 + 0.8 * (f0 / 220.0)) * (1.0 + 0.55 * (h - 1))
        sig += amp * np.sin(2.0 * np.pi * fh * t_ + h * 0.3) * np.exp(-t_ * dec)
    pick_n = min(n, int(0.014 * SR))
    sig[:pick_n] += bp(rng.standard_normal(pick_n), 900, 3200) * np.exp(-np.arange(pick_n) / SR * 240.0) * 0.16
    sig = lp(sig, 3600.0) * np.minimum(1.0, t_ / 0.003) * np.clip((length - t_) / 0.06, 0, 1)
    return pan_stereo(sig * vel * 0.24, pan)


def rhodes_ep(midi, length=2.0, vel=0.75, pan=0.0):
    f0 = mtof(midi)
    n = int(length * SR)
    t_ = np.arange(n) / SR
    body = np.sin(2.0 * np.pi * f0 * t_) * np.exp(-t_ * 0.95) + 0.22 * np.sin(2.0 * np.pi * f0 * 2.0 * t_) * np.exp(-t_ * 2.1)
    tine = np.sin(2.0 * np.pi * f0 * 7.0 * t_) * np.exp(-t_ * 28.0) * 0.10
    trem = 0.88 + 0.12 * np.sin(2.0 * np.pi * 4.2 * t_)
    sig = (body + tine) * trem * np.minimum(1.0, t_ / 0.006) * np.clip((length - t_) / 0.08, 0, 1)
    return pan_stereo(sig * vel * 0.22, pan)


_rmt = np.arange(int(0.07 * SR)) / SR
RIM_HIT = bp(
    np.sin(2.0 * np.pi * 920.0 * _rmt) * np.exp(-_rmt * 95.0)
    + rng.standard_normal(len(_rmt)) * np.exp(-_rmt * 140.0) * 0.35,
    550, 3800,
) * 0.42


# ---- Track Buffers ----
piano_pre = np.zeros((N, 2))
strings_pre = np.zeros((N, 2))
bass_pre = np.zeros((N, 2))
drums_pre = np.zeros((N, 2))

piano_post = np.zeros((N, 2))
strings_post = np.zeros((N, 2))
spicc_post = np.zeros((N, 2))
bass_post = np.zeros((N, 2))
drums_post = np.zeros((N, 2))


def _compose_tech_pulse():
    """PRESET: tech_pulse (84 BPM Am9 sleek synth tension -> twist -> 122 BPM A Major bright synth-arpeggio + electronic groove)."""
    bpm1, bpm2 = 84.0, 122.0
    beat1, beat2 = 60.0 / bpm1, 60.0 / bpm2
    e1, s1, bar1 = beat1 / 2.0, beat1 / 4.0, beat1 * 4.0
    e2, s2, bar2 = beat2 / 2.0, beat2 / 4.0, beat2 * 4.0

    tp_pre = [
        (45, [57, 60, 64, 67, 71], [64, 67, 71, 76, 71, 67, 64, 60]),
        (41, [53, 57, 60, 64, 67], [60, 64, 67, 72, 67, 64, 60, 57]),
        (36, [48, 52, 55, 59, 62], [55, 59, 62, 67, 64, 62, 59, 55]),
        (43, [55, 59, 62, 67, 69], [59, 62, 67, 71, 67, 62, 59, 55]),
    ]
    tc, ci = 0.0, 0
    while tc < twist_t - 0.08:
        root, notes, arp = tp_pre[ci % len(tp_pre)]
        seg_end = min(tc + 2 * bar1, twist_t - 0.05)
        L = seg_end - tc
        if L > 0.25:
            in_b = tc >= t_build - 0.4
            in_m = tc >= t_cello - 0.3
            add_stereo(strings_pre, synth_pad_stereo(notes[:4], L + 0.15, cutoff=1900.0 if in_b else 1200.0), tc, 0.72 if in_m else 0.45)
            add_stereo(bass_pre, sub_bass(root, L, punch=False), tc, 0.85 if in_m else 0.55)
            steps, dt_ = (16, s1) if in_b else (8, e1)
            for bk in range(2):
                b0 = tc + bk * bar1
                for k_ in range(steps):
                    tp = b0 + k_ * dt_
                    if tp >= seg_end - 0.03:
                        break
                    m = arp[k_ % len(arp)] + (12 if (in_b and k_ % 4 == 3) else 0)
                    add_stereo(piano_pre, synth_pluck(m, 0.35 if in_b else 0.55, bright=0.72 if in_b else 0.42, pan=-0.3 + 0.6 * ((k_ % 4) / 3.0)), tp, 0.82 if in_b else 0.65)
                if in_m:
                    for kb in ((0.0, 1.0, 2.0, 3.0) if in_b else (0.0, 2.0)):
                        tk = b0 + kb * beat1
                        if tk < seg_end:
                            add_stereo(drums_pre, pan_stereo(KICK_CIN, 0.0), tk, 0.75 if in_b else 0.45)
        tc += 2 * bar1
        ci += 1

    tp_post = [
        (45, [69, 73, 76, 80], [69, 73, 76, 81, 85, 81, 76, 73]),
        (40, [64, 68, 71, 76], [64, 68, 71, 76, 80, 76, 71, 68]),
        (42, [66, 69, 73, 76], [66, 69, 73, 78, 81, 78, 73, 69]),
        (38, [62, 66, 69, 73], [62, 66, 69, 74, 78, 74, 69, 66]),
    ]
    tc, ci = twist_end, 0
    while tc < TOTAL + 0.15:
        root, notes, arp2 = tp_post[ci % len(tp_post)]
        bar_end = min(tc + bar2, TOTAL + 0.2)
        L = bar_end - tc
        if L > 0.15:
            in_cl = (tc >= t_climax - 0.3) and (tc < t_outro - 0.2)
            in_ou = tc >= t_outro - 0.2
            add_stereo(strings_post, synth_pad_stereo(notes, L + 0.2, cutoff=2800.0 if in_cl else 2000.0, att=0.16), tc, 0.85 if in_cl else 0.58)
            for bs in ((0.0, 1.0, 2.0, 3.0) if in_cl else (0.0, 2.0)):
                tb_ = tc + bs * beat2
                if tb_ < bar_end - 0.04:
                    add_stereo(bass_post, sub_bass(root, 0.38 if in_cl else 0.75, punch=True), tb_, 0.95 if not in_ou else 0.55)
            steps, dt_ = (8, e2) if in_ou else (16, s2)
            for k_ in range(steps):
                tp = tc + k_ * dt_
                if tp < bar_end - 0.03:
                    m = arp2[k_ % len(arp2)]
                    add_stereo(piano_post, synth_pluck(m, 0.28 if in_cl else 0.50, bright=0.90 if in_cl else 0.62, pan=-0.4 + 0.8 * ((k_ % 4) / 3.0)), tp, 0.96 if in_cl else 0.78)
                    if in_cl and k_ % 2 == 0:
                        add_stereo(spicc_post, synth_pluck(m - 12, 0.18, bright=0.75, pan=0.28 if (k_ // 2) % 2 else -0.28), tp, 0.65)
            if not in_ou:
                for kb in ((0.0, 1.0, 2.0, 3.0) if in_cl else (0.0, 2.0)):
                    tk = tc + kb * beat2
                    if tk < bar_end:
                        add_stereo(drums_post, pan_stereo(KICK_CIN, 0.0), tk, 0.95 if in_cl else 0.72)
                for sb in (1.0, 3.0):
                    ts = tc + sb * beat2
                    if ts < bar_end:
                        add_stereo(drums_post, SNARE_ST, ts, 0.85 if in_cl else 0.55)
                for sk in range(16 if in_cl else 8):
                    thh = tc + sk * (s2 if in_cl else e2)
                    if thh < bar_end:
                        add_stereo(drums_post, pan_stereo(HAT_MONO, -0.25 if sk % 2 == 0 else 0.25), thh, 0.22 if (sk % 4 == 2) else 0.11)
        tc += bar2
        ci += 1
    return s2


def _compose_warm_indie():
    """PRESET: warm_indie (80 BPM Dm9 acoustic guitar + Rhodes -> twist -> 112 BPM G Major uplifting strum + rim groove)."""
    bpm1, bpm2 = 80.0, 112.0
    beat1, beat2 = 60.0 / bpm1, 60.0 / bpm2
    e1, bar1 = beat1 / 2.0, beat1 * 4.0
    e2, s2, bar2 = beat2 / 2.0, beat2 / 4.0, beat2 * 4.0

    wi_pre = [
        (38, [50, 57, 60, 64, 65], [57, 60, 64, 69, 64, 60, 57, 53]),
        (46, [58, 62, 65, 69, 72], [62, 65, 69, 74, 69, 65, 62, 58]),
        (41, [53, 57, 60, 64, 67], [57, 60, 64, 69, 64, 60, 57, 53]),
        (48, [60, 64, 67, 71, 74], [60, 64, 67, 72, 67, 64, 60, 55]),
    ]
    tc, ci = 0.0, 0
    while tc < twist_t - 0.08:
        root, notes, arp = wi_pre[ci % len(wi_pre)]
        seg_end = min(tc + 2 * bar1, twist_t - 0.05)
        L = seg_end - tc
        if L > 0.25:
            in_b = tc >= t_build - 0.4
            in_m = tc >= t_cello - 0.3
            for ni, mn in enumerate(notes[:4]):
                add_stereo(strings_pre, rhodes_ep(mn, L + 0.15, vel=0.58 if in_m else 0.42, pan=-0.35 + 0.24 * ni), tc + 0.015 * ni, 0.80)
            if in_m:
                add_stereo(bass_pre, sub_bass(root, L, punch=False), tc, 0.72)
            for bk in range(2):
                b0 = tc + bk * bar1
                steps, dt_ = (8, e1) if in_b else (4, beat1)
                for k_ in range(steps):
                    tp = b0 + k_ * dt_
                    if tp < seg_end - 0.04:
                        add_stereo(piano_pre, acoustic_pluck(arp[k_ % len(arp)], 1.4, vel=0.82 if in_b else 0.68, pan=-0.22 if k_ % 2 == 0 else 0.22), tp, 0.92)
                if in_b:
                    for rb in (1.0, 3.0):
                        tr = b0 + rb * beat1
                        if tr < seg_end:
                            add_stereo(drums_pre, pan_stereo(RIM_HIT, 0.15), tr, 0.70)
        tc += 2 * bar1
        ci += 1

    wi_post = [
        (43, [55, 59, 62, 66, 69], [59, 62, 67, 71, 74, 71, 67, 62]),
        (38, [50, 57, 62, 66, 69], [57, 62, 66, 69, 74, 69, 66, 62]),
        (40, [52, 59, 64, 67, 71], [59, 64, 67, 71, 76, 71, 67, 64]),
        (48, [60, 64, 67, 71, 74], [60, 64, 67, 72, 76, 72, 67, 64]),
    ]
    tc, ci = twist_end, 0
    while tc < TOTAL + 0.15:
        root, notes, arp2 = wi_post[ci % len(wi_post)]
        bar_end = min(tc + bar2, TOTAL + 0.2)
        L = bar_end - tc
        if L > 0.15:
            in_cl = (tc >= t_climax - 0.3) and (tc < t_outro - 0.2)
            in_ou = tc >= t_outro - 0.2
            for ni, mn in enumerate(notes[:4]):
                add_stereo(strings_post, rhodes_ep(mn, L + 0.2, vel=0.72 if in_cl else 0.56, pan=-0.40 + 0.26 * ni), tc + 0.012 * ni, 0.86)
            add_stereo(bass_post, sub_bass(root, L, punch=False), tc, 0.85 if not in_ou else 0.52)
            steps, dt_ = (16, s2) if in_cl else (8, e2)
            for k_ in range(steps):
                tp = tc + k_ * dt_
                if tp < bar_end - 0.04:
                    m = arp2[k_ % len(arp2)]
                    add_stereo(piano_post, acoustic_pluck(m, 1.1, vel=0.90 if k_ % 4 == 0 else 0.66, pan=-0.28 if k_ % 2 == 0 else 0.28), tp, 0.95)
            if in_cl:
                for sb in (0.0, 2.0):
                    ts = tc + sb * beat2
                    if ts < bar_end - 0.05:
                        for si, mn in enumerate(notes[:4]):
                            add_stereo(spicc_post, acoustic_pluck(mn, 1.2, vel=0.72, pan=-0.2 + 0.15 * si), ts + 0.012 * si, 0.62)
            if not in_ou:
                for kb in ((0.0, 1.5, 2.0, 3.0) if in_cl else (0.0, 2.5)):
                    tk = tc + kb * beat2
                    if tk < bar_end:
                        add_stereo(drums_post, pan_stereo(KICK_CIN, 0.0), tk, 0.86 if in_cl else 0.65)
                for rb in (1.0, 3.0):
                    tr = tc + rb * beat2
                    if tr < bar_end:
                        add_stereo(drums_post, pan_stereo(RIM_HIT, 0.15), tr, 0.92 if in_cl else 0.65)
                        if in_cl:
                            add_stereo(drums_post, SNARE_ST, tr, 0.42)
                for ek in range(16 if in_cl else 8):
                    thh = tc + ek * (s2 if in_cl else e2)
                    if thh < bar_end:
                        add_stereo(drums_post, pan_stereo(HAT_MONO, -0.2 if ek % 2 == 0 else 0.2), thh, 0.15 if ek % 2 == 0 else 0.08)
        tc += bar2
        ci += 1
    return s2

# ====================================================================
# SECTION 1 (0 -> twist_t - 0.05): Slow & Emotional -> Accelerating Build
# Key: F minor (Fm9 - Dbmaj9 - Abmaj9 - Ebadd9) at 74 BPM
# ====================================================================
BPM1 = 74.0
BEAT1 = 60.0 / BPM1
EIGHTH1 = BEAT1 / 2.0
SIXTEENTH1 = BEAT1 / 4.0
BAR1 = BEAT1 * 4.0

CH1 = {
    "Fm9":    (41, [53, 56, 60, 63, 67], [60, 63, 67, 72, 75, 79, 75, 72]),
    "Dbmaj9": (37, [49, 53, 56, 60, 63], [56, 60, 63, 68, 72, 75, 72, 68]),
    "Abmaj9": (44, [56, 60, 63, 67, 70], [56, 60, 63, 67, 72, 75, 72, 67]),
    "Ebadd9": (39, [51, 55, 58, 62, 65], [58, 62, 65, 70, 74, 77, 74, 70]),
}
ORDER1 = ["Fm9", "Dbmaj9", "Abmaj9", "Ebadd9"]

t_cur, c_idx = 0.0, 0
while PRESET == "cinematic_piano" and t_cur < twist_t - 0.08:
    name = ORDER1[c_idx % len(ORDER1)]
    root, notes, arp_seq = CH1[name]
    seg_end = min(t_cur + 2 * BAR1, twist_t - 0.05)
    L = seg_end - t_cur
    if L > 0.25:
        # Expressive warm cello & dark strings enter at Phase 1B (t_cello)
        if seg_end > t_cello:
            s_t = max(t_cur, t_cello)
            s_len = seg_end - s_t
            if s_len > 0.25:
                in_build = s_t >= t_build - 0.5
                cutoff = 2400.0 if in_build else 1250.0
                add_stereo(strings_pre, bowed_strings_stereo(notes[:4], s_len + 0.4, cutoff=cutoff, att=0.55), s_t, 0.72 if in_build else 0.48)
                add_stereo(strings_pre, warm_cello(root + 12, s_len, 0.85), s_t, 0.90)
                if in_build:
                    # High tension violin note swelling toward twist
                    add_stereo(strings_pre, bowed_strings_stereo([notes[-1] + 12], s_len + 0.3, cutoff=2800.0, att=0.7), s_t, 0.36)
        # Bass root note
        add_stereo(bass_pre, sub_bass(root, L, punch=False), t_cur, 0.85 if t_cur >= t_cello else 0.55)

        # Piano phrasing: Phase 1A slow quarter/8th broken notes -> Phase 1B gentle 8ths -> Phase 2 rippling 16ths!
        for bar_k in range(2):
            bt0 = t_cur + bar_k * BAR1
            if bt0 >= seg_end - 0.05:
                break
            if bt0 < t_cello:
                # Phase 1A: slow, spacious, melancholic solo piano (rubato micro-timing)
                slow_offsets = [0.0, 1.0 * BEAT1, 2.0 * BEAT1, 2.5 * BEAT1, 3.0 * BEAT1]
                slow_notes = [notes[0], notes[2], notes[4], notes[3], notes[1] + 12]
                for si, off in enumerate(slow_offsets):
                    tp = bt0 + off + rng.uniform(-0.010, 0.010)
                    if 0.0 <= tp < seg_end - 0.06:
                        vel = 0.72 if si in (0, 4) else 0.58
                        add_stereo(piano_pre, grand_piano(slow_notes[si], 2.2, vel=vel, bright=0.45), tp, 0.95)
            elif bt0 < t_build:
                # Phase 1B: flowing 8th-note piano arpeggio
                for e_k in range(8):
                    tp = bt0 + e_k * EIGHTH1 + rng.uniform(-0.005, 0.005)
                    if tp < seg_end - 0.05:
                        m = arp_seq[e_k % len(arp_seq)]
                        vel = 0.76 if e_k % 4 == 0 else 0.58
                        add_stereo(piano_pre, grand_piano(m, 1.6, vel=vel, bright=0.52), tp, 0.92)
                add_stereo(drums_pre, pan_stereo(TIMP_HIT, -0.1), bt0, 0.65)
            else:
                # Phase 2: Chopin-esque rippling 16th-note piano cascade building into twist!
                for s_k in range(16):
                    tp = bt0 + s_k * SIXTEENTH1
                    if tp < seg_end - 0.04:
                        prog = np.clip((tp - t_build) / max(1.0, twist_t - t_build), 0.0, 1.0)
                        m = arp_seq[s_k % len(arp_seq)]
                        vel = (0.64 + 0.28 * prog) * (1.0 if s_k % 4 == 0 else 0.76)
                        add_stereo(piano_pre, grand_piano(m, 1.25, vel=vel, bright=0.55 + 0.25 * prog), tp, 0.95)
                # Rising heartbeat kick & timpani pulse
                add_stereo(drums_pre, pan_stereo(TIMP_HIT, -0.1), bt0, 0.85)
                add_stereo(drums_pre, pan_stereo(KICK_CIN, 0.0), bt0, 0.65)
                if bt0 > twist_t - 7.5:
                    for hk in (1.5, 2.5, 3.0):
                        tk = bt0 + hk * BEAT1
                        if tk < seg_end - 0.25:
                            add_stereo(drums_pre, pan_stereo(KICK_CIN, 0.0), tk, 0.55)
    t_cur += 2 * BAR1
    c_idx += 1

# ====================================================================
# SECTION 2 (twist_end -> end): Bright E Major Bloom -> "Nhanh & Dồn Dập" Climax -> Warm Outro
# Key: E Major (Emaj9 - Badd9 - C#m9 - Amaj9) at 116 BPM
# ====================================================================
BPM2 = 116.0
BEAT2 = 60.0 / BPM2
EIGHTH2 = BEAT2 / 2.0
SIXTEENTH2 = BEAT2 / 4.0
BAR2 = BEAT2 * 4.0

CH2 = {
    "Emaj9": (40, [64, 68, 71, 75, 78], [64, 68, 71, 76, 80, 83, 88, 83, 80, 76, 71, 68], 88),
    "Badd9": (47, [59, 63, 66, 73],     [59, 63, 66, 71, 75, 78, 83, 78, 75, 71, 66, 63], 85),
    "C#m9":  (49, [61, 64, 68, 71, 75], [61, 64, 68, 73, 76, 80, 85, 80, 76, 73, 68, 64], 85),
    "Amaj9": (45, [57, 61, 64, 68, 71], [57, 61, 64, 69, 73, 76, 81, 76, 73, 69, 64, 61], 83),
}
ORDER2 = ["Emaj9", "Badd9", "C#m9", "Amaj9"]
SPICC_ACCENTS = [1.0, 0.52, 0.58, 0.88, 0.50, 0.55, 0.88, 0.52, 0.95, 0.50, 0.58, 0.88, 0.52, 0.62, 0.90, 0.65]

t_cur, c_idx = twist_end, 0
while PRESET == "cinematic_piano" and t_cur < TOTAL + 0.15:
    name = ORDER2[c_idx % len(ORDER2)]
    root, notes, arp2, top_mel = CH2[name]
    bar_end = min(t_cur + BAR2, TOTAL + 0.2)
    L = bar_end - t_cur
    if L > 0.15:
        in_climax = (t_cur >= t_climax - 0.3) and (t_cur < t_outro - 0.2)
        in_outro = t_cur >= t_outro - 0.2

        # Soaring Orchestral Strings (brighter & higher in Climax; shimmering warm in Outro)
        str_cut = 3300.0 if in_climax else (2700.0 if not in_outro else 2200.0)
        str_gain = 0.88 if in_climax else (0.72 if not in_outro else 0.56)
        add_stereo(strings_post, bowed_strings_stereo(notes[:4], L + 0.25, cutoff=str_cut, att=0.18), t_cur, str_gain)
        if in_climax:
            add_stereo(strings_post, bowed_strings_stereo([top_mel, top_mel + 4], L + 0.2, cutoff=3500.0, att=0.22), t_cur, 0.42)

        # Bass: steady warm in 4A/5, bouncy urgent punch in Climax
        if in_climax:
            for bs in (0.0, 1.5, 2.5, 3.0):
                tb_ = t_cur + bs * BEAT2
                if tb_ < bar_end - 0.05:
                    add_stereo(bass_post, sub_bass(root + (12 if bs in (1.5, 2.5) else 0), 0.42, punch=True), tb_, 1.0)
        else:
            add_stereo(bass_post, sub_bass(root, L, punch=False), t_cur, 0.85 if not in_outro else 0.55)

        # Grand Piano Arpeggios: fast cascading 16ths in 4A & 4B, gentle flowing 8ths in Outro
        if in_outro:
            for e_k in range(8):
                tp = t_cur + e_k * EIGHTH2
                if tp < bar_end - 0.04:
                    m = arp2[e_k % len(arp2)]
                    vel = 0.72 if e_k % 4 == 0 else 0.54
                    add_stereo(piano_post, grand_piano(m, 1.8, vel=vel, bright=0.60), tp, 0.90)
        else:
            for s_k in range(16):
                tp = t_cur + s_k * SIXTEENTH2
                if tp < bar_end - 0.03:
                    m = arp2[s_k % len(arp2)]
                    vel = (0.94 if in_climax else 0.84) * (1.0 if s_k % 4 == 0 else 0.76)
                    add_stereo(piano_post, grand_piano(m, 1.1 if in_climax else 1.35, vel=vel, bright=0.80 if in_climax else 0.70), tp, 0.96)

        # Urgent 16th-Note Spiccato String Ostinato during Climax ("dồn dập"!)
        if in_climax:
            for s_k in range(16):
                tp = t_cur + s_k * SIXTEENTH2
                if tp < bar_end - 0.03:
                    smidi = notes[s_k % 3]
                    s_pan = -0.35 if s_k % 2 == 0 else 0.35
                    add_stereo(spicc_post, spiccato_string(smidi, vel=SPICC_ACCENTS[s_k], pan=s_pan), tp, 0.90)

        # Drums: 4A light pop-cinematic pulse -> 4B driving full drums + 16th hi-hats -> 5 pull-back
        if not in_outro:
            kick_beats = (0.0, 1.0, 2.0, 3.0) if in_climax else (0.0, 2.5)
            for kb in kick_beats:
                tk = t_cur + kb * BEAT2
                if tk < bar_end:
                    add_stereo(drums_post, pan_stereo(KICK_CIN, 0.0), tk, 0.98 if in_climax else 0.80)
            for sb in (1.0, 3.0):
                ts = t_cur + sb * BEAT2
                if ts < bar_end:
                    add_stereo(drums_post, SNARE_ST, ts, 0.90 if in_climax else 0.62)
            if in_climax:
                for s_k in range(16):
                    thh = t_cur + s_k * SIXTEENTH2
                    if thh < bar_end:
                        hv = 0.24 if s_k % 4 == 2 else (0.16 if s_k % 2 == 0 else 0.10)
                        add_stereo(drums_post, pan_stereo(HAT_MONO, -0.22 if s_k % 2 == 0 else 0.22), thh, hv)
            else:
                for e_k in range(8):
                    thh = t_cur + e_k * EIGHTH2
                    if thh < bar_end and c_idx >= 1:
                        add_stereo(drums_post, pan_stereo(HAT_MONO, 0.2), thh, 0.11 if e_k % 2 else 0.07)

    t_cur += BAR2
    c_idx += 1

if PRESET == "tech_pulse":
    SIXTEENTH2 = _compose_tech_pulse()
elif PRESET == "warm_indie":
    SIXTEENTH2 = _compose_warm_indie()

# Rapid 16th-note Snare/Timpani Fills into key post-climax beats (music_cue="fill", else auto-spaced)
fill_times = [tl["start"] for tl in timeline if B[tl["i"]].get("music_cue") == "fill"]
if not fill_times:
    span = max(0.0, t_outro - t_climax)
    if span > 12.0:
        fill_times = [t_climax + span * 0.35, t_climax + span * 0.70]
for tk_land in fill_times:
    for fk in range(8):
        tf = tk_land - (8 - fk) * SIXTEENTH2
        if tf > twist_end:
            gain_f = 0.25 + 0.65 * (fk / 7.0)
            add_stereo(drums_post, SNARE_ST, tf, gain_f * 0.45)
            add_stereo(drums_post, pan_stereo(TIMP_HIT, 0.0), tf, gain_f * 0.26)
    add_stereo(drums_post, cymbal_swell(tk_land, 0.9, 0.22), tk_land - 0.9, 1.0)

# Cymbal swells at Climax entry & Outro pullback
add_stereo(drums_post, cymbal_swell(t_climax, 1.3, 0.24), t_climax - 1.3, 1.0)
add_stereo(drums_post, cymbal_swell(t_outro, 1.0, 0.16), t_outro - 1.0, 1.0)

# ---- Concert Hall Stereo Reverb (controlled wet so 16th piano/spiccato stay crisp) ----
ir_n = int(2.2 * SR)
ir_t = np.arange(ir_n) / SR
ir_l = lp(rng.standard_normal(ir_n), 4600.0) * np.exp(-ir_t * 2.5)
ir_r = lp(rng.standard_normal(ir_n), 4600.0) * np.exp(-ir_t * 2.5)
ir_l /= max(1e-9, np.sqrt(np.sum(ir_l ** 2)))
ir_r /= max(1e-9, np.sqrt(np.sum(ir_r ** 2)))

dry_pre = piano_pre * 0.95 + strings_pre * 0.85
wet_pre = np.column_stack([
    signal.fftconvolve(dry_pre[:, 0], ir_l, mode="full")[:N],
    signal.fftconvolve(dry_pre[:, 1], ir_r, mode="full")[:N],
])
sec1 = dry_pre * 0.78 + wet_pre * 0.34 + bass_pre + drums_pre

dry_post = piano_post * 0.95 + strings_post * 0.82 + spicc_post * 0.95
wet_post = np.column_stack([
    signal.fftconvolve(dry_post[:, 0], ir_l, mode="full")[:N],
    signal.fftconvolve(dry_post[:, 1], ir_r, mode="full")[:N],
])
sec2 = dry_post * 0.84 + wet_post * 0.24 + bass_post + drums_post

# Envelopes & 3.2s Air/String Tension Riser into Twist
env_pre = np.where(tt < twist_t - 0.05, 0.78 + 0.22 * np.clip(tt / max(1.0, twist_t), 0, 1), 0.0)
env_pre *= np.clip((twist_t - 0.05 - tt) / 0.20, 0, 1)
env_post = np.where(tt >= twist_end, np.clip((tt - twist_end) / 0.22, 0, 1), 0.0)

music = sec1 * env_pre[:, None] + sec2 * (env_post[:, None] * 1.12)

rs, re_ = max(0.0, twist_t - 3.2), twist_t - 0.05
ri, rj = int(rs * SR), int(re_ * SR)
if rj > ri:
    r_env = (np.linspace(0, 1, rj - ri) ** 2.3)[:, None]
    riser_lr = np.column_stack([
        bp(rng.standard_normal(rj - ri), 1200, 6800),
        bp(rng.standard_normal(rj - ri), 1250, 7000),
    ]) * r_env * 0.22
    music[ri:rj] += riser_lr

# Enforce strict digital silence during twist_silence window
ti_s, ti_e = int((twist_t - 0.02) * SR), int(twist_end * SR)
if ti_e > ti_s:
    music[max(0, ti_s):min(N, ti_e)] = 0.0

music /= max(1e-9, np.max(np.abs(music)))

# ---- Modern Stereo SFX ----
sfx = np.zeros((N, 2))


def whoosh(t0, length=0.25, gain=0.13):
    n = int(length * SR)
    x_l = bp(rng.standard_normal(n), 600, 5200)
    x_r = bp(rng.standard_normal(n), 650, 5400)
    env = (np.sin(np.linspace(0, np.pi, n)) ** 1.8)[:, None]
    add_stereo(sfx, np.column_stack([x_l, x_r]) * env, t0 - length * 0.50, gain)


def impact(t0, gain=0.65):
    n = int(1.0 * SR)
    k_ = np.arange(n) / SR
    body = np.sin(2.0 * np.pi * np.cumsum(52 + 115 * np.exp(-k_ * 16)) / SR) * np.exp(-k_ * 5.0)
    tail = np.column_stack([lp(rng.standard_normal(n), 900), lp(rng.standard_normal(n), 900)]) * np.exp(-k_ * 5.2)[:, None] * 0.35
    add_stereo(sfx, pan_stereo(body, 0.0) + tail, t0, gain)


def ui_tick(t0, gain=0.14, pan=0.0):
    n = int(0.08 * SR)
    k_ = np.arange(n) / SR
    tick = np.sin(2.0 * np.pi * 1350 * k_) * np.exp(-k_ * 55) + np.sin(2.0 * np.pi * 2700 * k_) * np.exp(-k_ * 90) * 0.4
    add_stereo(sfx, pan_stereo(tick, pan), t0, gain)


def chime_bright(t0, gain=0.22, pan=0.0):
    """Crystalline glass chime for positive proof/checklist/DM reveals."""
    n = int(0.55 * SR)
    k_ = np.arange(n) / SR
    sig = (
        np.sin(2.0 * np.pi * 1318.5 * k_) * np.exp(-k_ * 7.5)
        + 0.55 * np.sin(2.0 * np.pi * 1975.5 * k_) * np.exp(-k_ * 11.0)
        + 0.25 * np.sin(2.0 * np.pi * 2637.0 * k_) * np.exp(-k_ * 16.0)
    ) * np.minimum(1.0, k_ / 0.004)
    add_stereo(sfx, pan_stereo(sig, pan), t0, gain)


def stamp_snap(t0, gain=0.34):
    """Crisp mechanical stamp / shutter snap for warnings & comparisons."""
    n = int(0.14 * SR)
    k_ = np.arange(n) / SR
    thump = np.sin(2.0 * np.pi * (175.0 - 90.0 * np.exp(-k_ * 45.0)) * k_) * np.exp(-k_ * 34.0) * 0.55
    crisp = bp(rng.standard_normal(n), 1800, 7200) * np.exp(-k_ * 95.0) * 0.45
    add_stereo(sfx, pan_stereo(thump + crisp, 0.0), t0, gain)


def sub_riser(t_land, length=0.60, gain=0.28):
    """Short sub-bass tension swell landing right on a major stat/chart reveal."""
    n = int(length * SR)
    k_ = np.arange(n) / SR
    freq = np.linspace(48.0, 125.0, n)
    sw = np.sin(2.0 * np.pi * np.cumsum(freq) / SR) * (np.linspace(0.0, 1.0, n) ** 2.1) * np.clip((length - k_) / 0.025, 0, 1)
    add_stereo(sfx, pan_stereo(sw, 0.0), t_land - length, gain)


def tape_drop(t0, length=0.22, gain=0.24):
    """Subtle trailer-style pitch-down power cut entering twist silence."""
    n = int(length * SR)
    k_ = np.arange(n) / SR
    freq = 240.0 * np.exp(-k_ * 9.5) + 38.0
    sig = lp(np.sin(2.0 * np.pi * np.cumsum(freq) / SR) + 0.3 * np.sin(4.0 * np.pi * np.cumsum(freq) / SR), 900.0)
    env = np.minimum(1.0, k_ / 0.01) * np.clip((length - k_) / 0.04, 0, 1)
    add_stereo(sfx, pan_stereo(sig * env, 0.0), t0 - length, gain)


for tl in timeline:
    b = B[tl["i"]]
    if b.get("twist_silence"):
        tape_drop(tl["start"], 0.22, 0.22)
        continue
    if b.get("trans", ("",))[0] == "whip":
        whoosh(tl["start"], 0.19, 0.10)
    else:
        whoosh(tl["start"], 0.26, 0.12)
    vis_k = b.get("vis") or ""
    va = b.get("vis_args") or {}
    sfx_tag = b.get("sfx") or ""
    if vis_k == "ui":
        ui_tick(tl["start"], 0.15, 0.25 if tl["i"] % 2 else -0.25)
    if sfx_tag == "chime" or vis_k in ("checklist_card", "proof_of_work", "save_badge", "flow_diagram") or (vis_k == "inbound_dm" and va.get("replied")):
        chime_bright(tl["start"] + 0.04, 0.20, 0.18 if tl["i"] % 2 else -0.18)
    if sfx_tag == "snap" or vis_k == "split_compare" or (vis_k == "cv_stack" and va.get("rejected")) or (vis_k == "intern_wall" and va.get("stamped")):
        stamp_snap(tl["start"] + 0.02, 0.32)
    if sfx_tag == "riser" or (vis_k in ("big_stat_v2", "line_chart", "bar_chart") and b.get("hit")):
        sub_riser(tl["start"], 0.55, 0.24)
    if b["hit"]:
        impact(tl["start"], 0.40)

if bloom_i is not None:
    bt_bloom = timeline[bloom_i]["voice_start"]
    impact(bt_bloom, 0.88)
    if PRESET == "tech_pulse":
        for ci, cm in enumerate((69, 73, 76, 81)):
            add_stereo(sfx, synth_pluck(cm, 1.4, bright=0.92, pan=-0.3 + 0.2 * ci), bt_bloom + 0.020 * ci, 0.95)
    elif PRESET == "warm_indie":
        for ci, cm in enumerate((67, 71, 74, 79)):
            add_stereo(sfx, acoustic_pluck(cm, 1.8, vel=0.90, pan=-0.3 + 0.2 * ci), bt_bloom + 0.024 * ci, 0.95)
    else:
        for ci, cm in enumerate((76, 80, 83, 88)):
            add_stereo(sfx, grand_piano(cm, 2.2, vel=0.90, bright=0.85), bt_bloom + 0.022 * ci, 0.95)

# ---- Smooth Sidechain Ducking ----
mask = (np.abs(voice_tr) > 0.02).astype(float)
mask = np.convolve(mask, np.ones(int(0.06 * SR)) / int(0.06 * SR), mode="same")
mask = (mask > 0.2).astype(float)
duck = np.clip(lp(mask, 6, order=1), 0, 1)
shape = (1.0 - 0.46 * duck)[:, None]

active = mask > 0.5
v_rms = np.sqrt(np.mean(voice_tr[active] ** 2))
m_rms = np.sqrt(np.mean((music * shape)[active] ** 2))
music_gain = v_rms * 10 ** (-14.2 / 20.0) / max(1e-9, m_rms)
music_final = music * shape * music_gain
print("music gain", round(music_gain, 3), "voice rms", round(v_rms, 3))

voice_st = np.column_stack([voice_tr, voice_tr])


def finish(sig, path):
    sig = sig / max(1.0, np.max(np.abs(sig)) / 0.95)
    mix_pre = work_path("mix_pre.wav")
    wavwrite(mix_pre, sig, ch=2)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", mix_pre, "-af",
            "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", "44100", "-ac", "2", path,
        ],
        check=True,
    )


finish(voice_st + music_final + sfx * 0.55, work_path("final_audio.wav"))
finish(voice_st + sfx * 0.45, work_path("final_audio_nomusic.wav"))
wavwrite(work_path("music_only.wav"), music * music_gain, ch=2)

for tl in timeline:
    tl.pop("wav")
with open(work_path("timeline.json"), "w", encoding="utf-8") as f:
    json.dump(dict(total=TOTAL, beats=timeline), f)
print(f"audio done (v3.1 preset={PRESET})")
