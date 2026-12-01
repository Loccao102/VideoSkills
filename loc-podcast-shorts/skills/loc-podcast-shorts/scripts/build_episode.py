#!/usr/bin/env python3
"""One-command 9:16 episode production orchestrator for loc-podcast-shorts (v2.1).

Runs: lint -> VieNeu-TTS (if needed) -> ASR -> align -> mix_audio -> parallel render -> concat/mux -> thumb -> QA -> series ledger -> optional Google Drive sync.

Usage:
    python build_episode.py
    python build_episode.py --skip-tts                     # use existing uploads/*.wav (e.g. MiniMax)
    python build_episode.py --preset tech_pulse            # override music preset
    python build_episode.py --voice "Hải Đăng"             # use preset VieNeu voice instead of cloned Loc Cao voice
    python build_episode.py --upload-drive                 # sync outputs to Series Google Drive folder
"""
import argparse
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

import numpy as np
from scipy.io import wavfile

from common import ASSETS_DIR, WORKDIR, work_path

LEDGER_PATH = os.path.join(ASSETS_DIR, "series_ledger.json")


def run_step(title, cmd):
    print(f"\n=== {title} ===", flush=True)
    t0 = time.time()
    subprocess.run(cmd, cwd=WORKDIR, check=True)
    print(f"--- {title} done in {time.time() - t0:.1f}s ---", flush=True)


def has_uploaded_voice():
    up = work_path("uploads")
    if not os.path.isdir(up):
        return False
    for ext in ("wav", "mp3", "m4a", "flac"):
        if glob.glob(os.path.join(up, f"*.{ext}")):
            return True
    return False


def ebur128_stats(mp4_path):
    res = subprocess.run(
        ["ffmpeg", "-i", mp4_path, "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    txt = res.stderr or ""
    i_vals = re.findall(r"^\s*I:\s*([-\d.]+\s*LUFS)", txt, flags=re.M)
    p_vals = re.findall(r"^\s*Peak:\s*([-\d.]+\s*dBFS)", txt, flags=re.M)
    return (i_vals[-1] if i_vals else "N/A"), (p_vals[-1] if p_vals else "N/A")


def music_phase_qa(timeline_path, music_wav_path):
    if not (os.path.isfile(timeline_path) and os.path.isfile(music_wav_path)):
        return
    tl = json.load(open(timeline_path, encoding="utf-8"))
    sys.path.insert(0, WORKDIR)
    from beats import B
    beats = tl["beats"]
    tot = tl["total"]
    twist_b = next((bt for bt in beats if B[bt["i"]].get("twist_silence")), None)
    climax_b = next((bt for bt in beats if B[bt["i"]].get("music_cue") == "climax"), None)
    outro_b = next((bt for bt in beats if B[bt["i"]].get("music_cue") == "outro"), None)

    sr, mus = wavfile.read(music_wav_path)
    x = mus.astype(np.float64) / 32768.0
    if x.ndim > 1:
        x = x.mean(axis=1)

    def stats(a, b):
        s = x[int(max(0, a) * sr):int(min(len(x) / sr, b) * sr)]
        if len(s) < 512:
            return 0.0, 0.0
        rms = float(np.sqrt(np.mean(s ** 2)))
        hop = int(0.05 * sr)
        win = np.hanning(hop * 2)
        mags = [np.abs(np.fft.rfft(s[i:i + hop * 2] * win)) for i in range(0, len(s) - hop * 2, hop)]
        flux = float(np.mean([np.sqrt(np.mean(np.maximum(0, mags[k] - mags[k - 1]) ** 2)) for k in range(1, len(mags))])) if len(mags) > 1 else 0.0
        return rms, flux

    tw_s = twist_b["start"] if twist_b else tot * 0.38
    tw_e = (twist_b["start"] + twist_b["dur"]) if twist_b else tw_s + 1.4
    cl_s = climax_b["start"] if climax_b else tw_e + 4.0
    ou_s = outro_b["start"] if outro_b else tot - 10.0

    print("\n=== 5-PHASE MUSIC QA ===")
    for name, a, b in [
        ("Phase 1A intro", 0.5, min(6.5, tw_s - 2.0)),
        ("Phase 2 build", max(0.5, tw_s - 8.5), tw_s - 0.1),
        ("Phase 3 twist", tw_s + 0.08, tw_e - 0.08),
        ("Phase 4B climax", cl_s, ou_s - 0.2),
        ("Phase 5 outro", ou_s + 0.2, tot - 0.5),
    ]:
        r, f = stats(a, b)
        print(f"  {name:16s} ({a:4.1f}-{b:4.1f}s): RMS={r:.5f} | flux={f:.3f}")


def upload_to_drive(ep_num, folder_title, out_files):
    if not shutil.which("gdrive"):
        print("WARNING: 'gdrive' CLI not found on PATH; skipping Drive upload.")
        return None
    root_id = None
    if os.path.isfile(LEDGER_PATH):
        root_id = json.load(open(LEDGER_PATH, encoding="utf-8")).get("drive_root_id")
    if not root_id:
        print("WARNING: No drive_root_id in series_ledger.json; skipping Drive upload.")
        return None

    # Check if episode folder already exists under root
    folder_name = f"Tập {ep_num:02d} - {folder_title}"
    ls_res = subprocess.run(["gdrive", "readonly", "ls", root_id], capture_output=True, text=True)
    ep_folder_id = None
    for line in (ls_res.stdout or "").splitlines():
        if f"Tập {ep_num:02d}" in line:
            ep_folder_id = line.split()[0]
            break
    if not ep_folder_id:
        mk = subprocess.run(["gdrive", "mutate", "mkdir", folder_name, "--parent", root_id], capture_output=True, text=True, check=True)
        m = re.search(r"\(ID:\s*([^)]+)\)", mk.stdout or "")
        if not m:
            raise RuntimeError(f"Could not parse Drive folder ID from: {mk.stdout}")
        ep_folder_id = m.group(1)
        print(f"Created Drive folder: {folder_name} ({ep_folder_id})")
    else:
        print(f"Using existing Drive folder: {ep_folder_id}")

    for path in out_files:
        if path and os.path.isfile(path):
            subprocess.run(["gdrive", "mutate", "upload", path, "--parent", ep_folder_id], check=True)
    url_res = subprocess.run(["gdrive", "readonly", "url", ep_folder_id], capture_output=True, text=True)
    print("Drive folder URL:", (url_res.stdout or "").strip())
    return ep_folder_id


def main():
    parser = argparse.ArgumentParser(description="Build complete 9:16 episode from beats.py + episode.json.")
    parser.add_argument("--skip-tts", action="store_true", help="Reuse existing voice in uploads/")
    parser.add_argument("--force-tts", action="store_true", help="Re-generate voice via VieNeu-TTS even if uploads/ has audio")
    parser.add_argument("--voice", default=None, help="VieNeu preset voice name")
    parser.add_argument("--ref-audio", default=None, help="Custom reference WAV for VieNeu cloning")
    parser.add_argument("--precision", default="fp32", choices=("fp32", "int8"))
    parser.add_argument("--temperature", type=float, default=0.60)
    parser.add_argument("--preset", choices=("cinematic_piano", "tech_pulse", "warm_indie"), default=None)
    parser.add_argument("--workers", type=int, default=min(6, max(2, (os.cpu_count() or 4) // 2)))
    parser.add_argument("--skip-lint", action="store_true", help="Continue even if lint_beats reports errors")
    parser.add_argument("--upload-drive", action="store_true", help="Upload final deliverables into Series Google Drive folder")
    args = parser.parse_args()

    t_all = time.time()
    cfg = json.load(open(work_path("episode.json"), encoding="utf-8"))
    m_ep = re.search(r"(\d+)", str(cfg.get("episode", "EP.01")))
    ep_num = int(m_ep.group(1)) if m_ep else 1
    out_music = work_path("outputs", f"AI-vo-dung-tap{ep_num}-podcast-motion.mp4")
    out_nomusic = work_path("outputs", f"AI-vo-dung-tap{ep_num}-podcast-motion-khong-nhac.mp4")
    out_thumb = work_path("outputs", f"AI-vo-dung-tap{ep_num}-thumb.png")
    out_post = work_path("outputs", f"bai-dang-tap{ep_num}.md")

    # 1. Lint beats & episode.json
    lint_cmd = [sys.executable, "lint_beats.py"] + (["--warn-only"] if args.skip_lint else [])
    run_step("1/8 Lint script, visuals & series memory", lint_cmd)

    # 2. Voice generation (VieNeu-TTS if no voice uploaded or --force-tts)
    voice_out = work_path("uploads", f"voice_tap{ep_num:02d}_vieneu.wav")
    if not args.skip_tts and (args.force_tts or not has_uploaded_voice()):
        tts_cmd = [
            sys.executable, "tts_vieneu.py",
            "--precision", args.precision,
            "--temperature", str(args.temperature),
            "--out", voice_out,
        ]
        if args.voice:
            tts_cmd += ["--voice", args.voice]
        if args.ref_audio:
            tts_cmd += ["--ref-audio", args.ref_audio]
        run_step("2/8 Synthesize narration (VieNeu-TTS v3 Turbo)", tts_cmd)
    else:
        print("\n=== 2/8 Using existing voice in uploads/ ===")

    # 3. ASR + Alignment + Audio Mix
    run_step("3/8 Extract Vietnamese ASR tokens", [sys.executable, "asr_tokens.py"])
    run_step("4/8 Align beats to speech pauses", [sys.executable, "align.py"])
    mix_cmd = [sys.executable, "mix_audio.py"] + (["--preset", args.preset] if args.preset else [])
    run_step("5/8 Synthesize music + SFX + -14 LUFS master", mix_cmd)

    # 4. Parallel 9:16 Video Render
    print(f"\n=== 6/8 Render 9:16 frames ({args.workers} parallel workers) ===", flush=True)
    t_r0 = time.time()
    chunks_dir = work_path("chunks")
    os.makedirs(chunks_dir, exist_ok=True)
    for old_c in glob.glob(os.path.join(chunks_dir, "c_*.mp4")):
        os.remove(old_c)

    tl = json.load(open(work_path("timeline.json"), encoding="utf-8"))
    nframes = int(round(tl["total"] * 30))
    step = int(math.ceil(nframes / float(args.workers)))
    procs = []
    for s in range(0, nframes, step):
        e = min(nframes, s + step)
        procs.append(subprocess.Popen([sys.executable, "render_v3.py", str(s), str(e)], cwd=WORKDIR))
    codes = [p.wait() for p in procs]
    if any(c != 0 for c in codes):
        raise SystemExit(f"One or more render_v3.py workers failed: {codes}")

    chunk_files = sorted(glob.glob(os.path.join(chunks_dir, "c_*.mp4")))
    list_txt = os.path.join(chunks_dir, "list.txt")
    with open(list_txt, "w", encoding="utf-8") as lf:
        for cf in chunk_files:
            lf.write(f"file '{os.path.abspath(cf).replace(chr(92), '/')}'\n")

    os.makedirs(work_path("outputs"), exist_ok=True)
    run_step("6b/8 Concat & H.264 encode (9:16)", [
        "ffmpeg", "-y", "-loglevel", "warning", "-f", "concat", "-safe", "0", "-i", list_txt,
        "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-maxrate", "10M", "-bufsize", "20M",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", work_path("video_final.mp4"),
    ])
    run_step("6c/8 Mux with-music & no-music MP4s", [
        "ffmpeg", "-y", "-loglevel", "error", "-i", work_path("video_final.mp4"), "-i", work_path("final_audio.wav"),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out_music,
    ])
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", work_path("video_final.mp4"), "-i", work_path("final_audio_nomusic.wav"),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out_nomusic,
    ], check=True)
    print(f"--- Video render + mux done in {time.time() - t_r0:.1f}s ---", flush=True)

    # 5. Thumbnail + QA summary + 6 QA PNGs
    run_step("7/8 Generate minimalist 9:16 PART thumbnail", [sys.executable, "thumb.py", "--out", out_thumb])

    qa_dir = work_path("qa")
    os.makedirs(qa_dir, exist_ok=True)
    tot = tl["total"]
    for idx, frac in enumerate((0.07, 0.22, 0.44, 0.58, 0.76, 0.90), 1):
        ts = max(0.5, min(tot - 0.5, tot * frac))
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ts:.2f}",
            "-i", out_music, "-frames:v", "1", os.path.join(qa_dir, f"qa_{idx:02d}_{int(ts)}s.png"),
        ], check=True)

    print("\n=== 8/8 AUTOMATED QA REPORT ===")
    for lbl, p in (("With music", out_music), ("No music", out_nomusic)):
        mb = os.path.getsize(p) / (1024 ** 2)
        lufs, pk = ebur128_stats(p)
        print(f"  {lbl:11s}: {os.path.basename(p)} | {mb:.2f} MB | {tot:.2f}s | {lufs} | Peak {pk}")
    music_phase_qa(work_path("timeline.json"), work_path("music_only.wav"))
    print(f"  QA frames  : {qa_dir} (inspect visually before publishing!)")

    # 6. Optional Google Drive upload + Series Ledger record
    drive_id = None
    if args.upload_drive:
        th = cfg.get("thumb") or {}
        ftitle = " ".join(th.get("lines") or [f"Tap {ep_num:02d}"]).title()
        from common import find_voice
        voice_src = find_voice()
        drive_id = upload_to_drive(ep_num, ftitle, [out_music, out_nomusic, out_thumb, out_post, voice_src])

    rec_cmd = [sys.executable, "lint_beats.py", "--warn-only", "--record"]
    if drive_id:
        rec_cmd += ["--drive-folder-id", drive_id]
    subprocess.run(rec_cmd, cwd=WORKDIR, check=True)
    print(f"\nALL DONE in {time.time() - t_all:.1f}s -> {work_path('outputs')}")


if __name__ == "__main__":
    main()
