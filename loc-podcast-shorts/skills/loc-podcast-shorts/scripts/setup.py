#!/usr/bin/env python3
"""Cross-platform one-time & per-episode setup for loc-podcast-shorts.

Usage:
    python setup.py [TARGET_WORKDIR] [--force]

1. Installs Python dependencies (sherpa-onnx, numpy, scipy, pillow).
2. Checks that ffmpeg is available in PATH.
3. Downloads the Vietnamese ASR model and Be Vietnam Pro fonts into ASSETS_DIR
   (~/.cache/loc-podcast-shorts by default, or $LOC_PODCAST_ASSETS).
4. Copies runner scripts into TARGET_WORKDIR (defaults to current directory),
   preserving existing beats.py / episode.json unless --force is passed.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request

MODEL_NAME = "sherpa-onnx-zipformer-vi-int8-2025-04-20"
MODEL_URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{MODEL_NAME}.tar.bz2"
FONT_BASE_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/bevietnampro"
FONT_WEIGHTS = ("ExtraBold", "Bold", "SemiBold", "Regular")

RUNNER_SCRIPTS = (
    "common.py",
    "fetch_broll.py",
    "lint_beats.py",
    "tts_vieneu.py",
    "asr_tokens.py",
    "align.py",
    "mix_audio.py",
    "chars.py",
    "render_v3.py",
    "thumb.py",
    "build_episode.py",
)
TEMPLATE_FILES = ("beats.py", "episode.json")


def install_python_deps(with_vieneu=False):
    pkgs = ["sherpa-onnx", "numpy", "scipy", "pillow"]
    if with_vieneu:
        pkgs.append("vieneu")
    cmd = [sys.executable, "-m", "pip", "install", "-q", *pkgs]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        if "externally-managed-environment" in (res.stderr or ""):
            subprocess.run([*cmd, "--break-system-packages"], check=True)
        else:
            sys.stderr.write(res.stderr or "")
            raise SystemExit(res.returncode)


def download_file(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    urllib.request.urlretrieve(url, tmp)
    os.replace(tmp, dest)


def ensure_assets(assets_dir):
    tts_dir = os.path.join(assets_dir, "tts")
    model_dir = os.path.join(tts_dir, MODEL_NAME)
    if not os.path.isdir(model_dir):
        os.makedirs(tts_dir, exist_ok=True)
        archive = os.path.join(tts_dir, f"{MODEL_NAME}.tar.bz2")
        print(f"Downloading ASR model -> {model_dir} ...")
        download_file(MODEL_URL, archive)
        with tarfile.open(archive, "r:bz2") as tf:
            tf.extractall(tts_dir)
        os.remove(archive)

    fonts_dir = os.path.join(assets_dir, "fonts")
    os.makedirs(fonts_dir, exist_ok=True)
    for weight in FONT_WEIGHTS:
        fpath = os.path.join(fonts_dir, f"BeVietnamPro-{weight}.ttf")
        if not os.path.isfile(fpath):
            print(f"Downloading BeVietnamPro-{weight}.ttf ...")
            download_file(f"{FONT_BASE_URL}/BeVietnamPro-{weight}.ttf", fpath)


def copy_scripts(src_dir, workdir, force=False):
    os.makedirs(workdir, exist_ok=True)
    os.makedirs(os.path.join(workdir, "chunks"), exist_ok=True)
    os.makedirs(os.path.join(workdir, "uploads"), exist_ok=True)
    os.makedirs(os.path.join(workdir, "outputs"), exist_ok=True)

    for name in RUNNER_SCRIPTS:
        shutil.copy2(os.path.join(src_dir, name), os.path.join(workdir, name))

    for name in TEMPLATE_FILES:
        dst = os.path.join(workdir, name)
        if force or not os.path.exists(dst):
            shutil.copy2(os.path.join(src_dir, name), dst)


def main():
    parser = argparse.ArgumentParser(description="Setup loc-podcast-shorts assets and episode workspace.")
    parser.add_argument("workdir", nargs="?", default=os.getcwd(), help="Target episode working directory")
    parser.add_argument("--force", action="store_true", help="Overwrite existing beats.py and episode.json")
    parser.add_argument("--with-vieneu", action="store_true", help="Also install local VieNeu-TTS v3 Turbo (vieneu)")
    args = parser.parse_args()

    workdir = os.path.abspath(args.workdir)
    assets_dir = os.path.abspath(
        os.environ.get("LOC_PODCAST_ASSETS", os.path.join(os.path.expanduser("~"), ".cache", "loc-podcast-shorts"))
    )
    src_dir = os.path.dirname(os.path.abspath(__file__))

    print("Installing Python dependencies ...")
    install_python_deps(with_vieneu=args.with_vieneu)
    ensure_assets(assets_dir)
    copy_scripts(src_dir, workdir, force=args.force)

    if not shutil.which("ffmpeg"):
        print(
            "WARNING: 'ffmpeg' was not found in PATH. Install it before running the pipeline "
            "(Windows: 'winget install Gyan.FFmpeg', macOS: 'brew install ffmpeg')."
        )

    print(f"setup done -> workdir={workdir}, assets={assets_dir}")


if __name__ == "__main__":
    main()
