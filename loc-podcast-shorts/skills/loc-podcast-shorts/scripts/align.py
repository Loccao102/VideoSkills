import json, re, unicodedata, difflib, wave, subprocess
import numpy as np
from beats import B

from common import find_voice, work_path
VOICE = find_voice()
TOKENS_PATH = work_path("asr_tokens.json")
V16_PATH = work_path("v16.wav")
ALIGNED_PATH = work_path("timeline_aligned.json")
TAIL = 0.7      # hold after last word
LEAD = 0.10     # visual changes slightly before the voice
TOK_BIAS = 0.0 # ASR emits tokens a bit after their onset

def norm(s):
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")

# ---- ASR words ----
with open(TOKENS_PATH, encoding="utf-8") as f:
    tok = json.load(f)
asr = []
for t, ts in tok:
    if t[:1] in (" ", "▁") or not asr:
        asr.append([t.replace("▁", "").strip(), ts])
    else:
        asr[-1][0] += t
asr_n = [norm(w) for w, _ in asr]

# ---- script syllables ----
syl, owner = [], []
voiced = [i for i, b in enumerate(B) if b["say"]]
for i in voiced:
    for w in re.findall(r"[^\W_]+", B[i]["say"], flags=re.UNICODE):
        n = norm(w)
        for p in (["a", "i"] if n == "ai" else [n]):
            syl.append(p); owner.append(i)

sm = difflib.SequenceMatcher(None, syl, asr_n, autojunk=False)
anchors = []
for a, b, size in sm.get_matching_blocks():
    for k in range(size):
        anchors.append((a + k, asr[b + k][1]))
print("matched", len(anchors), "of", len(syl), "script syllables")
ai = np.array([a for a, _ in anchors], float); at = np.array([t for _, t in anchors], float)
at = np.maximum.accumulate(at)
syl_t = np.interp(np.arange(len(syl)), ai, at) - TOK_BIAS

# ---- energy envelope for snapping ----
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", VOICE, "-ar", "16000", "-ac", "1", V16_PATH], check=True)
with wave.open(V16_PATH) as w:
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768
    sr = w.getframerate()
DUR = len(x) / sr
hop = int(0.01 * sr)
rms = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2) + 1e-12) for i in range(0, len(x) - hop, hop)])
db = 20 * np.log10(rms)
speech = db > -38
ons = [i * 0.01 for i in range(1, len(speech)) if speech[i] and not speech[i - 1]]
offs = [i * 0.01 for i in range(1, len(speech)) if not speech[i] and speech[i - 1]]
print("speech onsets", len(ons), "offsets", len(offs))

def snap(t, cands, lo, hi):
    c = [v for v in cands if t - lo <= v <= t + hi]
    return min(c, key=lambda v: abs(v - t)) if c else None

# silence intervals (speech offset -> next onset), gap >= 0.12 s
sil = []
for off in offs:
    nxt = [o for o in ons if o > off]
    if nxt and nxt[0] - off >= 0.12:
        sil.append((off, nxt[0]))

first_idx = {i: [k for k, o in enumerate(owner) if o == i][0] for i in voiced}
last_idx = {i: [k for k, o in enumerate(owner) if o == i][-1] for i in voiced}
starts, ends = {}, {}
first_onset = ons[0] if ons else 0.0
starts[voiced[0]] = max(0.0, first_onset - 0.02)
for n in range(1, len(voiced)):
    p, i = voiced[n - 1], voiced[n]
    t_last = float(syl_t[last_idx[p]]); t_first = float(syl_t[first_idx[i]])
    cands = [(o, on) for (o, on) in sil if o >= t_last - 0.45 and o <= t_first + 0.35 and on <= t_first + 0.9]
    if cands:
        o, on = min(cands, key=lambda c: abs(c[1] - t_first))
        ends[p], starts[i] = o, on - 0.02
    else:  # continuous speech: fall back to ASR timing
        starts[i] = t_first - 0.04
        ends[p] = starts[i] - 0.05
ends[voiced[-1]] = DUR - 0.1
prev = -1
for i in voiced:
    starts[i] = max(starts[i], prev + 0.2); prev = starts[i]

# ---- visual timeline over all 33 beats ----
TOTAL = DUR + TAIL
vstart = {}
for n, i in enumerate(voiced):
    vstart[i] = 0.0 if n == 0 else max(0.0, starts[i] - LEAD)
for i, b in enumerate(B):
    if not b["say"]:  # blank twist beat begins when previous voiced line ends
        pv = max(k for k in voiced if k < i)
        vstart[i] = min(ends[pv] + 0.02, vstart[min(k for k in voiced if k > i)] - 0.4)
order = sorted(vstart, key=lambda k: vstart[k])
assert order == list(range(len(B))), order
tl = []
for i in range(len(B)):
    s = vstart[i]; e = vstart[i + 1] if i + 1 < len(B) else TOTAL
    tl.append(dict(i=i, start=s, dur=e - s, voice_start=starts.get(i, s), voice_dur=(ends[i] - starts[i]) if i in ends else 0.0))
with open(ALIGNED_PATH, "w", encoding="utf-8") as f:
    json.dump(dict(total=TOTAL, beats=tl, voice_dur=DUR), f)
print("TOTAL", round(TOTAL, 2))
for t_ in tl:
    b = B[t_["i"]]
    print(f'{t_["i"]:2d} {t_["start"]:6.2f} +{t_["dur"]:5.2f} | {(b["say"] or "<im lặng>")[:58]}')
