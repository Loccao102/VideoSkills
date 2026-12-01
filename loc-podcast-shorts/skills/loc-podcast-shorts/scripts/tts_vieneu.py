#!/usr/bin/env python3
"""Local Vietnamese narration synthesis using VieNeu-TTS v3 Turbo (48 kHz, voice cloning & presets).

Usage:
    python tts_vieneu.py --check
    python tts_vieneu.py                             # reads beats.py, clones saved Loc Cao ref voice -> uploads/voice_vieneu.wav
    python tts_vieneu.py --script narration.txt      # supports inline <#0.5#> / <#1.5#> pause tags
    python tts_vieneu.py --voice "Hải Đăng"          # use a built-in VieNeu v3 Turbo preset voice
    python tts_vieneu.py --ref-audio my_voice.wav    # clone a custom 3-8s reference clip
"""
import argparse
import glob
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import wave

import numpy as np

from common import ASSETS_DIR, WORKDIR, assets_path, work_path

DEFAULT_REF_VOICE = os.path.join(ASSETS_DIR, "voices", "loc_cao_ref.wav")
MIN_CORES = 4
MIN_RAM_GB = 8.0


def check_hardware():
    """Inspect local CPU/RAM/GPU and VieNeu availability to verify machine readiness."""
    cores = os.cpu_count() or 1
    ram_gb = 0.0
    gpu_name = None

    if platform.system() == "Windows":
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"],
                text=True, timeout=5,
            ).strip()
            ram_gb = int(out) / (1024 ** 3)
        except Exception:
            pass
    else:
        try:
            with open("/proc/meminfo", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        ram_gb = int(line.split()[1]) / (1024 ** 2)
                        break
        except Exception:
            pass

    if shutil.which("nvidia-smi"):
        try:
            gpu_name = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                text=True, timeout=5,
            ).strip().splitlines()[0]
        except Exception:
            pass

    has_vieneu = False
    vieneu_ver = None
    try:
        import importlib.metadata
        import vieneu  # noqa: F401
        has_vieneu = True
        vieneu_ver = importlib.metadata.version("vieneu")
    except Exception:
        pass

    capable = cores >= MIN_CORES and (ram_gb == 0.0 or ram_gb >= MIN_RAM_GB)
    return {
        "cpu_threads": cores,
        "ram_gb": round(ram_gb, 1),
        "gpu": gpu_name,
        "vieneu_installed": has_vieneu,
        "vieneu_version": vieneu_ver,
        "capable": capable,
        "ready": capable and has_vieneu,
    }


def parse_script_file(path):
    """Parse a narration text file with optional <#seconds#> pause markers into [(text, pause_after), ...]."""
    raw = open(path, encoding="utf-8").read().strip()
    parts = re.split(r"(<#\s*[0-9.]+\s*#>)", raw)
    segments = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^<#\s*([0-9.]+)\s*#>$", part)
        if m:
            pause = float(m.group(1))
            if segments:
                txt, prev_p = segments[-1]
                segments[-1] = (txt, max(prev_p, pause))
            else:
                segments.append(("", pause))
        else:
            # Split multi-line paragraphs cleanly so each chunk stays <= 220 chars and natural
            for line in re.split(r"\r?\n+", part):
                line = line.strip()
                if not line:
                    continue
                segments.append((line, 0.24))
    if segments:
        txt, _ = segments[-1]
        segments[-1] = (txt, 0.35)
    return segments


def parse_beats_module():
    """Build natural narration segments from WORKDIR/beats.py, honoring twist_silence and pause_before/pause_after."""
    sys.path.insert(0, WORKDIR)
    from beats import B

    segments = []
    buf = []
    pending_pause_before = 0.0

    def flush(pause_after=0.26):
        nonlocal buf
        if buf:
            text = " ".join(buf).strip()
            segments.append((text, pause_after))
            buf = []

    for idx, b in enumerate(B):
        say = (b.get("say") or "").strip()
        if not say:
            if b.get("twist_silence"):
                p = float(b.get("pause", 1.5))
                flush(pause_after=p)
                if not segments:
                    segments.append(("", p))
                else:
                    txt, prev_p = segments[-1]
                    segments[-1] = (txt, max(prev_p, p))
            continue

        pb = float(b.get("pause_before", 0.0))
        if pb > 0:
            flush(pause_after=pb)
            if segments:
                txt, prev_p = segments[-1]
                segments[-1] = (txt, max(prev_p, pb))

        buf.append(say)
        pa = float(b.get("pause_after", 0.0))
        joined = " ".join(buf)

        # Flush at sentence-ending punctuation, explicit pause_after, bloom/hit boundary, or length threshold
        ends_sentence = bool(re.search(r"[.?!…]$", say))
        next_has_special = (
            idx + 1 < len(B)
            and (
                B[idx + 1].get("twist_silence")
                or float(B[idx + 1].get("pause_before", 0.0)) > 0
                or B[idx + 1].get("bloom")
            )
        )
        if pa > 0 or ends_sentence or next_has_special or len(joined) >= 130:
            flush(pause_after=pa if pa > 0 else (0.30 if ends_sentence else 0.18))

    flush(pause_after=0.35)
    return segments


def trim_edges(x, sr, thresh=0.008, keep_ms=35):
    """Trim excessive leading/trailing silence while keeping a natural breath margin."""
    x = np.asarray(x, dtype=np.float64).reshape(-1)
    if len(x) == 0:
        return x
    win = max(1, int(0.010 * sr))
    env = np.sqrt(np.convolve(x ** 2, np.ones(win) / win, mode="same"))
    nz = np.where(env > thresh)[0]
    if len(nz) == 0:
        return x
    pad = int(keep_ms * 0.001 * sr)
    s = max(0, int(nz[0]) - pad)
    e = min(len(x), int(nz[-1]) + pad)
    return x[s:e]


def join_with_crossfade(chunks_and_pauses, sr):
    """Concatenate speech arrays with exact pause durations and click-free 10ms cosine fades."""
    rng = np.random.default_rng(2030)
    fade_n = int(0.010 * sr)
    cf_in = 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, fade_n)))
    cf_out = 1.0 - cf_in

    out_parts = [rng.normal(0.0, 0.00025, int(0.08 * sr))]
    for arr, pause_s in chunks_and_pauses:
        if len(arr) > 0:
            seg = arr.copy()
            if len(seg) > 2 * fade_n:
                seg[:fade_n] *= cf_in
                seg[-fade_n:] *= cf_out
            out_parts.append(seg)
        if pause_s > 0:
            n_sil = int(round(pause_s * sr))
            # Ultra-quiet natural room floor (~-72 dBFS) so silence is never harsh digital zero
            # (mix_audio.py enforces exact 0.0000 during twist_silence automatically)
            out_parts.append(rng.normal(0.0, 0.0002, n_sil))
    full = np.concatenate(out_parts)
    peak = np.max(np.abs(full))
    if peak > 1e-6:
        full = full * (0.85 / peak)
    return full


def write_wav_mono(path, x, sr):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    pcm = np.clip(np.round(x * 32767.0), -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def asr_roundtrip_check(wav_path):
    """Run local sherpa-onnx Vietnamese Zipformer ASR on synthesized audio for objective QA."""
    try:
        import sherpa_onnx
        import soundfile as sf
    except ImportError:
        return None
    model_dir = assets_path("tts", "sherpa-onnx-zipformer-vi-int8-2025-04-20")
    if not os.path.isdir(model_dir):
        return None
    enc = glob.glob(os.path.join(model_dir, "encoder*.onnx"))
    dec = glob.glob(os.path.join(model_dir, "decoder*.onnx"))
    joi = glob.glob(os.path.join(model_dir, "joiner*.onnx"))
    if not (enc and dec and joi):
        return None

    tmp16 = wav_path + ".qa16k.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path, "-ar", "16000", "-ac", "1", tmp16],
        check=True,
    )
    data, sr = sf.read(tmp16, dtype="float32")
    os.remove(tmp16)

    rec = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=enc[0], decoder=dec[0], joiner=joi[0],
        tokens=os.path.join(model_dir, "tokens.txt"),
        num_threads=4, sample_rate=16000, feature_dim=80, decoding_method="greedy_search",
    )
    # Chunk into 25s slices to avoid memory/context drop on long files
    texts = []
    step = 25 * sr
    for pos in range(0, len(data), step):
        st = rec.create_stream()
        st.accept_waveform(sr, data[pos:pos + step])
        rec.decode_stream(st)
        if st.result.text.strip():
            texts.append(st.result.text.strip())
    return " ".join(texts)


def main():
    parser = argparse.ArgumentParser(description="Synthesize Vietnamese narration via VieNeu-TTS v3 Turbo.")
    parser.add_argument("--check", action="store_true", help="Only print hardware & VieNeu readiness report")
    parser.add_argument("--script", help="Optional text script file (supports <#0.5#> pause tags); defaults to beats.py")
    parser.add_argument("--ref-audio", help=f"Reference voice WAV (3-8s) for cloning (default: {DEFAULT_REF_VOICE})")
    parser.add_argument("--voice", help="Built-in VieNeu preset voice name (overrides --ref-audio)")
    parser.add_argument("--denoise", action="store_true", help="Denoise reference audio before cloning")
    parser.add_argument("--precision", default="fp32", choices=("fp32", "int8"), help="ONNX CPU precision (default: fp32)")
    parser.add_argument("--temperature", type=float, default=0.65, help="Sampling temperature (default: 0.65)")
    parser.add_argument("--out", default=work_path("uploads", "voice_vieneu.wav"), help="Output WAV path")
    parser.add_argument("--no-qa", action="store_true", help="Skip ASR roundtrip transcript QA")
    args = parser.parse_args()

    hw = check_hardware()
    print(
        f"[VieNeu-TTS] CPU threads={hw['cpu_threads']} | RAM={hw['ram_gb']} GB | "
        f"GPU={hw['gpu'] or 'None'} | vieneu={hw['vieneu_version'] or 'NOT INSTALLED'} | "
        f"status={'READY' if hw['ready'] else 'NOT_READY'}"
    )
    if args.check:
        raise SystemExit(0 if hw["ready"] else 2)
    if not hw["ready"]:
        raise SystemExit(
            "Machine or environment is not ready for local VieNeu-TTS. "
            "Install via 'pip install vieneu' or fall back to MiniMax narration."
        )

    segments = parse_script_file(args.script) if args.script else parse_beats_module()
    if not segments:
        raise SystemExit("No spoken text found in script or beats.py.")

    from vieneu import Vieneu

    t_load0 = time.time()
    tts = Vieneu(precision=args.precision)
    print(f"Loaded VieNeu-TTS v3 Turbo ({args.precision}) in {time.time() - t_load0:.2f}s")

    voice_name = args.voice
    if not voice_name:
        ref_path = args.ref_audio or (DEFAULT_REF_VOICE if os.path.isfile(DEFAULT_REF_VOICE) else None)
        if ref_path and os.path.isfile(ref_path):
            voice_name = "_loc_cloned_ref"
            tts.add_voice(voice_name, ref_path, denoise=args.denoise)
            print(f"Voice cloning active -> ref={ref_path} (denoise={args.denoise})")
        else:
            voice_name = "Hải Đăng"
            print(f"No reference clip found; using built-in preset voice: {voice_name}")
    else:
        print(f"Using built-in preset voice: {voice_name}")

    sr = 48000
    rendered = []
    t_gen_total = 0.0
    speech_dur_total = 0.0

    for idx, (text, pause_s) in enumerate(segments, 1):
        if not text:
            rendered.append((np.zeros(0, dtype=np.float64), pause_s))
            continue
        t0 = time.time()
        audio = tts.infer(text=text, voice=voice_name, temperature=args.temperature)
        dt = time.time() - t0
        t_gen_total += dt
        arr = trim_edges(audio, sr)
        dur = len(arr) / sr
        speech_dur_total += dur
        print(f"  [{idx:02d}/{len(segments):02d}] {dur:5.2f}s (gen {dt:5.2f}s, pause {pause_s:.2f}s) | {text}")
        rendered.append((arr, pause_s))

    full = join_with_crossfade(rendered, sr)
    write_wav_mono(args.out, full, sr)
    total_dur = len(full) / sr
    rtf = t_gen_total / max(0.01, speech_dur_total)
    rms = float(np.sqrt(np.mean(full ** 2)))
    peak = float(np.max(np.abs(full)))
    print(
        f"Saved {args.out} | total={total_dur:.2f}s ({sr} Hz) | "
        f"gen={t_gen_total:.2f}s | RTF={rtf:.3f} | RMS={rms:.4f} | Peak={peak:.4f}"
    )

    if not args.no_qa:
        tr = asr_roundtrip_check(args.out)
        if tr:
            print(f"ASR roundtrip QA:\n  {tr}")


if __name__ == "__main__":
    main()
