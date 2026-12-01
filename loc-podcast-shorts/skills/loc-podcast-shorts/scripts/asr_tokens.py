"""Step 1: Vietnamese ASR (offline) -> word timestamps. Cuts the voice at long pauses so every chunk starts right at speech."""
import json
import os
import subprocess
import wave

import numpy as np
import sherpa_onnx

from common import assets_path, find_voice, work_path

M = assets_path("tts", "sherpa-onnx-zipformer-vi-int8-2025-04-20")
V16_PATH = work_path("v16.wav")
TOKENS_PATH = work_path("asr_tokens.json")

subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", find_voice(), "-ar", "16000", "-ac", "1", V16_PATH], check=True)
rec = sherpa_onnx.OfflineRecognizer.from_transducer(
    encoder=os.path.join(M, "encoder-epoch-12-avg-8.int8.onnx"),
    decoder=os.path.join(M, "decoder-epoch-12-avg-8.onnx"),
    joiner=os.path.join(M, "joiner-epoch-12-avg-8.int8.onnx"),
    tokens=os.path.join(M, "tokens.txt"),
    num_threads=min(4, os.cpu_count() or 1),
    sample_rate=16000,
    feature_dim=80,
    decoding_method="greedy_search",
)
with wave.open(V16_PATH) as w:
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    sr = w.getframerate()
hop = int(0.01 * sr)
db = np.array([20 * np.log10(np.sqrt(np.mean(x[i:i + hop] ** 2) + 1e-12)) for i in range(0, len(x) - hop, hop)])
sp = db > -45
cuts = [0.0]; i = 0; n = len(sp)
while i < n:
    if not sp[i]:
        j = i
        while j < n and not sp[j]: j += 1
        if (j - i) * 0.01 >= 0.8 and j < n and i > 0: cuts.append(max(0.0, j * 0.01 - 0.05))
        i = j
    else: i += 1
dur = len(x) / sr; cuts.append(dur)
tokens = []
for a, b in zip(cuts[:-1], cuts[1:]):
    s = rec.create_stream(); s.accept_waveform(sr, x[int(a * sr):int(b * sr)]); rec.decode_stream(s)
    print(f"[{a:.2f}-{b:.2f}]", s.result.text[:100])
    tokens += [(t, a + ts) for t, ts in zip(s.result.tokens, s.result.timestamps)]
with open(TOKENS_PATH, "w", encoding="utf-8") as f:
    json.dump(tokens, f, ensure_ascii=False)
print("ASR tokens:", len(tokens))
