import glob
import os

WORKDIR = os.path.abspath(os.environ.get("WORKDIR", os.getcwd()))
ASSETS_DIR = os.path.abspath(
    os.environ.get("LOC_PODCAST_ASSETS", os.path.join(os.path.expanduser("~"), ".cache", "loc-podcast-shorts"))
)
_GENERATED_AUDIO = {
    "v16.wav",
    "voice.wav",
    "mix_pre.wav",
    "final_audio.wav",
    "final_audio_nomusic.wav",
    "music_only.wav",
}


def work_path(*parts):
    """Return an absolute path inside the active episode working directory."""
    return os.path.join(WORKDIR, *parts)


def assets_path(*parts):
    """Resolve shared assets (ASR model, fonts), preferring WORKDIR override if present."""
    local = work_path(*parts)
    if os.path.exists(local):
        return local
    return os.path.join(ASSETS_DIR, *parts)


def find_voice():
    """Voice file = $VOICE, else the newest audio file in WORKDIR, WORKDIR/uploads, or /mnt/user-data/uploads."""
    v = os.environ.get("VOICE")
    if v:
        return v
    search_dirs = [work_path("uploads"), WORKDIR, "/mnt/user-data/uploads"]
    candidates = []
    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for ext in ("wav", "mp3", "m4a", "flac"):
            for p in glob.glob(os.path.join(d, f"*.{ext}")):
                if os.path.basename(p).lower() not in _GENERATED_AUDIO:
                    candidates.append(p)
    candidates.sort(key=os.path.getmtime)
    if not candidates:
        raise SystemExit(
            f"No voice file found in {work_path('uploads')} or {WORKDIR}: "
            "place the MiniMax audio file there or set VOICE=/path/to/file.wav"
        )
    return candidates[-1]
