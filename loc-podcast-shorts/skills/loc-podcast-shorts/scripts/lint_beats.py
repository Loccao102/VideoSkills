#!/usr/bin/env python3
"""Pre-flight script, TTS pronunciation, visual diversity, and series-memory linter for loc-podcast-shorts (9:16 only).

Usage:
    python lint_beats.py                 # lint WORKDIR/beats.py + episode.json against rules & series_ledger.json
    python lint_beats.py --warn-only     # print report without failing exit code
    python lint_beats.py --record        # save/update current episode summary into ~/.cache/loc-podcast-shorts/series_ledger.json
"""
import argparse
import json
import os
import re
import sys

from common import ASSETS_DIR, WORKDIR, work_path

LEDGER_PATH = os.path.join(ASSETS_DIR, "series_ledger.json")
FORBIDDEN_GLYPHS = set("→←↓↑✓✔✕✦✎▶")
BANNED_CLICHES = (
    "xin chào mọi người",
    "hôm nay mình sẽ",
    "trong thời đại",
    "trong bối cảnh",
    "không ngừng học hỏi",
    "nâng cao bản thân",
    "điều này cho thấy rằng",
    "không chỉ",
    "một cách hiệu quả",
    "bạn có biết",
)
PROGRESSION_KEYS = ("stage", "replied", "stamped", "rejected", "focus", "active", "i")


def extract_registered_vis():
    """Parse VIS dictionary keys from WORKDIR/render_v3.py (or plugin fallback)."""
    for cand in (
        work_path("render_v3.py"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "render_v3.py"),
    ):
        if os.path.isfile(cand):
            src = open(cand, encoding="utf-8").read()
            m = re.search(r"VIS\s*=\s*\{(.*?)\n\}", src, flags=re.S)
            if m:
                return set(re.findall(r'"([a-zA-Z0-9_]+)"\s*:', m.group(1)))
    return set()


def load_ledger():
    if os.path.isfile(LEDGER_PATH):
        try:
            return json.load(open(LEDGER_PATH, encoding="utf-8"))
        except Exception:
            pass
    return {"series": "VÔ DỤNG 2030", "brand": "Loc Cao", "drive_root_id": None, "episodes": []}


def extract_sources_and_stats(B):
    sources, stats = [], []
    for b in B:
        va = b.get("vis_args") or {}
        src = va.get("source")
        if isinstance(src, str) and src.strip() and src.strip() not in sources:
            sources.append(src.strip())
        big = va.get("big")
        if isinstance(big, str) and big.strip() and big.strip() not in stats:
            stats.append(big.strip())
        for ln in (b.get("lines") or []):
            for m in re.findall(r"[−\-+]?\d+(?:[.,]\d+)?(?:\s*(?:%|TR|TRIỆU|GIÂY|NGÀY|NĂM|×|X))", str(ln), flags=re.I):
                tok = m.strip()
                if tok not in stats:
                    stats.append(tok)
    return sources, stats


def lint_workspace():
    errors = []
    warnings = []

    # 1. Check episode.json
    ep_path = work_path("episode.json")
    cfg = {}
    if not os.path.isfile(ep_path):
        errors.append("Missing episode.json in WORKDIR.")
    else:
        cfg = json.load(open(ep_path, encoding="utf-8"))
        ep = str(cfg.get("episode", ""))
        if not re.match(r"^EP\.\d{2,}$", ep):
            errors.append(f"episode.json 'episode' should follow 'EP.0n' format (found: {ep!r}).")
        if cfg.get("aspect") in ("16:9", "16x9", "landscape") or cfg.get("width", 1080) > cfg.get("height", 1920):
            errors.append("Landscape/16:9 configuration detected — this skill is strictly 9:16 vertical only.")
        th = cfg.get("thumb") or {}
        if not th.get("part_label") or not th.get("lines"):
            errors.append("episode.json 'thumb' must define 'part_label' (e.g. 'PART 05') and 'lines'.")
        mp = cfg.get("music_preset", "cinematic_piano")
        if mp not in ("cinematic_piano", "tech_pulse", "warm_indie"):
            errors.append(f"Unknown music_preset={mp!r}; choose cinematic_piano, tech_pulse, or warm_indie.")

    # 2. Load beats.py
    sys.path.insert(0, WORKDIR)
    from beats import B

    valid_vis = extract_registered_vis()
    twist_cnt = 0
    bloom_cnt = 0
    total_syls = 0
    has_climax = False
    has_outro = False
    has_stage = False
    prev_vis = None
    prev_va = None

    for idx, b in enumerate(B):
        say = (b.get("say") or "").strip()
        lines = b.get("lines") or []
        vis = b.get("vis")
        va = b.get("vis_args") or {}

        if b.get("twist_silence"):
            twist_cnt += 1
        if b.get("bloom"):
            bloom_cnt += 1
        if b.get("music_cue") == "climax":
            has_climax = True
        if b.get("music_cue") == "outro":
            has_outro = True
        if b.get("stage"):
            has_stage = True

        # Check vis existence & consecutive repetition
        if vis:
            if valid_vis and vis not in valid_vis:
                errors.append(f"Beat {idx}: vis='{vis}' is not registered in render_v3.py VIS.")
            if vis == prev_vis:
                progressed = any(va.get(k) != (prev_va or {}).get(k) for k in PROGRESSION_KEYS)
                if not progressed:
                    warnings.append(f"Beat {idx}: repeats vis='{vis}' consecutively with identical args (vary visuals!).")
        prev_vis, prev_va = vis, va

        # Check forbidden Be Vietnam Pro glyphs in display strings
        all_disp = list(lines)
        for v in va.values():
            if isinstance(v, str):
                all_disp.append(v)
            elif isinstance(v, list):
                for item in v:
                    if isinstance(item, str):
                        all_disp.append(item)
                    elif isinstance(item, (list, tuple)):
                        all_disp.extend(str(x) for x in item if isinstance(x, str))
        for txt in all_disp:
            bad = sorted(ch for ch in set(str(txt)) if ch in FORBIDDEN_GLYPHS)
            if bad:
                warnings.append(f"Beat {idx}: unsupported Be Vietnam Pro glyph(s) {bad} in {txt!r} (will be stripped/replaced).")

        # Check narration quality & TTS pronunciation pitfalls
        if say:
            syls = len(re.findall(r"[^\s.,!?;:…\"'()]+", say))
            total_syls += syls
            if syls > 19:
                warnings.append(f"Beat {idx}: {syls} words (>19) — consider splitting for tighter pacing: {say[:60]!r}")
            if re.search(r"\d", say):
                warnings.append(f"Beat {idx}: raw digit(s) in say= ({say!r}) — spell numbers in Vietnamese for clean TTS.")
            if "%" in say or "/" in say:
                warnings.append(f"Beat {idx}: symbol '%/' in say= ({say!r}) — write 'phần trăm' / spoken Vietnamese.")
            # Detect joined CamelCase foreign brand words (e.g. TestGorilla -> Test Gorilla)
            for cm in re.findall(r"\b[A-Z][a-z]+[A-Z][a-zA-Z]+\b", say):
                if cm not in ("TopCV", "YouTube", "LinkedIn", "TikTok", "ChatGPT", "DeepSeek", "BigTech"):
                    warnings.append(f"Beat {idx}: joined CamelCase word '{cm}' in say= may slur in Vietnamese TTS; try adding a space.")
            low = say.lower()
            for cl in BANNED_CLICHES:
                if cl in low:
                    warnings.append(f"Beat {idx}: banned AI-slop / weak cliché '{cl}' in say= ({say!r}).")

    if twist_cnt != 1:
        errors.append(f"Expected exactly 1 twist_silence=True beat, found {twist_cnt}.")
    if bloom_cnt != 1:
        errors.append(f"Expected exactly 1 bloom=True beat, found {bloom_cnt}.")
    if not has_climax:
        warnings.append("No beat sets music_cue='climax' — mix_audio will use automatic fallback timestamp.")
    if not has_outro:
        warnings.append("No beat sets music_cue='outro' — mix_audio will use automatic fallback timestamp.")
    if not has_stage:
        warnings.append("No beat sets stage='THỰC TRẠNG'|'GIẢI PHÁP'|'HÀNH ĐỘNG' — top narrative stage micro-pill will stay hidden.")
    if total_syls < 200 or total_syls > 340:
        warnings.append(f"Total script length is {total_syls} syllables (sweet spot: 240–315 for 65–80s vertical short).")

    # 3. Cross-check series_ledger.json for accidental duplicate stats/sources across episodes
    ledger = load_ledger()
    cur_ep = str(cfg.get("episode", ""))
    sources, stats = extract_sources_and_stats(B)
    if len(sources) < 2:
        warnings.append(f"Only {len(sources)} visual source attribution(s) found (aim for >= 3 verified sources).")
    for prev in ledger.get("episodes", []):
        if prev.get("episode") == cur_ep:
            continue
        prev_stats = set(s.lower() for s in prev.get("key_stats", []))
        overlap = [s for s in stats if s.lower() in prev_stats and len(s) >= 3]
        if overlap:
            warnings.append(f"Series memory: stat(s) {overlap} already used in {prev.get('episode')} ({prev.get('title')}).")

    return {
        "episode": cur_ep,
        "beats": len(B),
        "syllables": total_syls,
        "est_seconds": round(total_syls / 4.0 + 3.0, 1),
        "sources": sources,
        "stats": stats,
        "errors": errors,
        "warnings": warnings,
        "cfg": cfg,
        "B": B,
    }


def record_to_ledger(report, drive_folder_id=None):
    ledger = load_ledger()
    cfg = report["cfg"]
    B = report["B"]
    ep = report["episode"] or "EP.00"
    hook = " ".join((b.get("say") or "") for b in B[:2] if b.get("say")).strip()
    teaser = ""
    for b in reversed(B):
        if b.get("vis") == "next" or (b.get("say") or "").lower().startswith("tập"):
            teaser = (b.get("say") or "").strip()
            break
    th = cfg.get("thumb") or {}
    title = " ".join(th.get("lines") or [ep]).strip()
    entry = {
        "episode": ep,
        "title": title,
        "hook": hook,
        "sources": report["sources"],
        "key_stats": report["stats"],
        "music_preset": cfg.get("music_preset", "cinematic_piano"),
        "teaser_next": teaser,
        "drive_folder_id": drive_folder_id,
    }
    eps = [e for e in ledger.get("episodes", []) if e.get("episode") != ep]
    # Keep existing drive_folder_id if not explicitly updated
    for old in ledger.get("episodes", []):
        if old.get("episode") == ep and not drive_folder_id and old.get("drive_folder_id"):
            entry["drive_folder_id"] = old["drive_folder_id"]
    eps.append(entry)
    eps.sort(key=lambda e: int(re.search(r"(\d+)", e.get("episode", "0")).group(1)) if re.search(r"(\d+)", e.get("episode", "0")) else 0)
    ledger["episodes"] = eps
    os.makedirs(os.path.dirname(LEDGER_PATH), exist_ok=True)
    with open(LEDGER_PATH, "w", encoding="utf-8") as f:
        json.dump(ledger, f, ensure_ascii=False, indent=2)
    print(f"Recorded {ep} into series ledger -> {LEDGER_PATH}")


def main():
    parser = argparse.ArgumentParser(description="Lint loc-podcast-shorts episode script, visuals, and series memory.")
    parser.add_argument("--warn-only", action="store_true", help="Exit 0 even if errors exist")
    parser.add_argument("--record", action="store_true", help="Record current episode metadata into series_ledger.json")
    parser.add_argument("--drive-folder-id", default=None, help="Optional Google Drive folder ID when recording")
    args = parser.parse_args()

    rep = lint_workspace()
    print(
        f"[LINT] {rep['episode']} | beats={rep['beats']} | syllables={rep['syllables']} "
        f"(~{rep['est_seconds']}s) | sources={len(rep['sources'])} | "
        f"errors={len(rep['errors'])} | warnings={len(rep['warnings'])}"
    )
    for e in rep["errors"]:
        print(f"  [ERROR] {e}")
    for w in rep["warnings"]:
        print(f"  [WARN]  {w}")

    if args.record:
        record_to_ledger(rep, drive_folder_id=args.drive_folder_id)

    if rep["errors"] and not args.warn_only:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
