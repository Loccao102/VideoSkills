---
name: bo-hoc-tam-ly-longform
description: Produces 100% local, free bilingual (English + Vietnamese) 16:9 long-form (8-10 min sleep/calm-friendly deep-dive) animated psychology video essays plus Zero-Re-TTS direct-sliced 9:16 vertical Shorts (5 ideas -> 5 Shorts per language) for MindBull (EN) and Bò Học Tâm Lý (VI) in e:/Video/longform/. Uses local Kokoro-82M v1.0 ONNX (EN), local VieNeu-TTS v3 Turbo with native English IPA G2P (VI), Sherpa-ONNX Zipformer ASR (EN + VI), BullHost Paper Zine Remotion studio with 5 JSON-driven documentary scenes, chapter-based rendering, YouTube .srt + chapters export, and automated direct-sliced 9:16 Shorts.
---

# Bilingual Long-Form (`8–10m` Sleep/Calm) & Direct 5-Shorts Pipeline

End-to-end **100% local, zero-API-cost** weekly production engine in `e:/Video/longform/` designed for **1 long-form episode per week → 12 total deliverables** covering BOTH Global (`MindBull` EN) and Vietnam (`Bò Học Tâm Lý` VI):
- **Weekend Upload**: **1 EN Long-Form (`1920x1080`, 8–10 min)** + **1 VI Long-Form (`1920x1080`, 8–10 min)** (unlocks YouTube mid-roll ads at 8:00+ and captures bedtime / background-listening watch time).
- **Mon–Fri Daily Uploads**: **5 EN Shorts (`1080x1920`, 55–75s)** + **5 VI Shorts (`1080x1920`, 55–75s)** — **sliced directly from the 5 original chapters with ZERO re-TTS and ZERO re-ASR** (`sliceFromChapter` / `autoSliceChapters: true`)!

---

## 1. Weekly Episode Blueprint (`8–10 min` → `5 Direct Shorts`)

Structure every weekly episode around **1 umbrella theme** split into **5 self-contained ideas**:
- **`ch00` (Intro / Cold Open, ~30–40s, `"skipShort": true`)**: Hook the umbrella question & promise all 5 psychological mechanisms.
- **`ch01`..`ch05` (5 Self-Contained Ideas, ~1.5–1.8 min each)**:
  - Each chapter starts with a short `ChapterCover`, followed by a **complete, self-contained 55–75s mini-story** (`Hook beat → Study/Experiment/Archival Proof → Data/Diagram → Punchline/Takeaway`).
  - Because beats `1..N` inside each chapter stand completely on their own, `sliceFromChapter` cuts the exact chapter audio & timestamps into a crisp `9:16` Short with **zero re-synthesis**!
- **`ch06` (Calm Synthesis & Outro, ~35–45s, `"skipShort": true`)**: Ties the 5 ideas together into one memorable mental model leading smoothly into `YoutubeOutro`.

### 4 Rotating Weekly Pillars (200+ Episode Runway)
1. **Week 1 — Digital Brain & Late-Night Habits**: Dopamine traps, Brain Rot, 2 AM overthinking, sleep sabotage, focus decay.
2. **Week 2 — Social Defense & Interpersonal Traps**: Conformity, gaslighting, people-pleasing, narcissism defense, pluralistic ignorance.
3. **Week 3 — Classic Psychology Experiments**: Asch, Milgram, Smoke-Filled Room, Rat Park, Marshmallow, Hawthorne, Halo Effect.
4. **Week 4 — Money, Status & Behavioral Economics**: Diderot Effect, Impostor Syndrome, Hedonic Treadmill, Sunk Cost, Anchoring.

---

## 2. Audio Standards (Bedtime/Calm Mode + Clean English Inside Vietnamese)

### Sleep / Calm Listening Mode (`"audioStyle": "sleep"`)
Set `"audioStyle": "sleep"` (or `"calm"`) at the root of `episode.<lang>.json` for bedtime-friendly long-form episodes:
- **Kokoro EN**: Smooth slower storytelling cadence (`speed <= 0.95`) + generous `+0.24s` rhetorical breathing pauses.
- **VieNeu VI**: Lower temperature (`<= 0.66`) + calm `+0.24s` breathing pauses.
- **Music & SFX (`mix_audio.py`)**: Mutes sharp percussion (no kick/rimshot/shaker), switches to warm low-passed Felt Rhodes (`74–78 BPM`, `-18.8 dB` under voice), and softens SFX (`0.22×`) so late-night listeners never get startled.
- **Extracted Shorts**: Automatically keep crisp, higher-energy `"audioStyle": "standard"` + `"captionMode": "kinetic"` pop captions for TikTok/Reels/Shorts scroll-stopping!

### Clean English Pronunciation Inside Vietnamese Scripts (CRITICAL)
- **VieNeu-TTS v3 Turbo (`sea-g2p`) natively speaks genuine English IPA** inside Vietnamese sentences (`Solomon Asch` → `sˈɑːlɑːmən ˈæʃ`, `Stanley Milgram` → `stˈænli mˈɪlɡɹæm`, `Yale` → `jˈeɪl`, `Columbia` → `kəlˈʌmbiə`, `blouse` → `blˈaʊz`, `Dopamine`, `Gaslighting`, `Overthinking`, `Burnout`, `MindBull`).
- **DO NOT write clunky MiniMax-style Viet-phonetic hacks** (`"Xô-lô-môn Át"`, `"Xten-li Miu-gờ-ram"`, `"đại học Dên"`, `"áo bờ-lu"`). Keep real English spellings in `say`!
- `tts_vieneu.py` automatically normalizes genuine `sea-g2p` edge cases (`Latané` → `Latane`, `450V` → `450 vôn`, `$4` → `4 đô la`, `Tversky` → `Tơ-vơ-xki`) and prints `[vieneu:en-audit]` IPA logs before synthesis so every English term can be verified immediately.
- Only add `"sayTts"` on a Vietnamese beat if `[vieneu:en-audit]` shows a rare non-English name misparsed by `sea-g2p`.

---

## 3. Zero-Re-TTS Direct Short Slicing (`sliceFromChapter`)

Two ways to declare the 5 auto-sliced Shorts in `episode.<lang>.json`:
1. **Zero-config (`"autoSliceChapters": true`)**: Automatically slices every chapter (except chapters marked `"skipShort": true`) into a standalone `9:16` Short + `9:16` Cover (skipping `ChapterCover` automatically).
2. **Explicit per-Short metadata (recommended for high-CTR covers)**:
   ```json
   "shortClips": [
     {
       "id": "short-01-asch",
       "sliceFromChapter": "ch01",
       "beatIds": ["c1-02-hook", "c1-03-setup", "c1-04-results", "c1-05-takeaway"],
       "title": "The 1951 Line Test",
       "coverTitle": "75% FAILED THIS LINE TEST",
       "subtitle": "Solomon Asch (1951)",
       "coverPhoto": "art/experiments/asch_lines.jpg",
       "episodeLabel": "SHORT 01"
     }
   ]
   ```
   When `sliceFromChapter` is set (without `hookOverride`/`ctaOverride`), `longform_pipeline.py` cuts the exact audio window directly from `audio/<lang>/<ch_id>.wav` via FFmpeg and shifts the chapter's already-aligned `timeline.json` timestamps to `t = 0` — **0 seconds of re-TTS, 0 seconds of re-ASR**.

---

## 4. 80/20 Data-Driven Remotion Scenes (Zero React Code Per Episode)

Use these JSON-driven scenes for 80%+ of runtime:
- `ChapterCover`: `{ chapterNumber, chapterLabel, chapterTitle, chapterSubtitle, accent, photo?, photoCaption? }`
- `MetricChart`: `{ chartType: "bars" | "big_stat", title, source, bars: [{ label, value, valueText, sub?, color?, highlight? }], footnote?, photo?, photoCaption? }`
- `PaperHighlight`: `{ sourceTitle, author?, year?, excerpt, highlights: [...], photo?, photoCaption? }`
- `ArchivalMontage`: `{ items: [{ src, caption?, year?, objectPosition? }], note? }`
- `SummaryBoard`: `{ title, subtitle?, items: [{ num, heading, detail, tone? }] }`
- Plus `HostStage`, `TimelineJourney`, `QuoteCard`, `ConceptDiagram`, `SplitCompare`, `TwistMoment`, `StoryWorld`.

---

## 5. CLI Commands

```powershell
# 1. Verify EN models (one-time)
python e:/Video/pipeline/setup_en_models.py --audition

# 2. QA Stills + Thumbnails + Short Covers first
python e:/Video/pipeline/longform_pipeline.py <slug> --lang en --stills-only
python e:/Video/pipeline/longform_pipeline.py <slug> --lang vi --stills-only

# 3. Full render (Long-Form 16:9 + .srt + Chapters + Thumb + All 5 Direct-Sliced Shorts 9:16)
python e:/Video/pipeline/longform_pipeline.py <slug> --lang en
python e:/Video/pipeline/longform_pipeline.py <slug> --lang vi

# 4. Re-render a single edited chapter or re-slice Shorts only (fast iteration)
python e:/Video/pipeline/longform_pipeline.py <slug> --lang en --chapters ch03 --skip-shorts
python e:/Video/pipeline/longform_pipeline.py <slug> --lang en --shorts-only

# 5. Publish to Google Drive split by channel folder (MindBull & Bò Học Tâm Lý) — ONLY when user confirms
python e:/Video/pipeline/publish_longform_drive.py <slug>
```


---

## Shared Content Coordination (Mandatory)

Before choosing a Long-form topic or creating Shorts, read `../shared/CONTENT-CONTRACT.md` and `../shared/content-ledger.schema.json`. Read the shared JSONL ledger at `e:/Video/content-ledger/content-ledger.jsonl` when available, alongside the existing Long-form episode folders.

This Skill owns:
1. Original bilingual Long-form episodes for MindBull and Bò Học Tâm Lý.
2. **Shorts intentionally derived from those Long-form episodes. Keep the current `shortClips[]`, `sliceFromChapter`, `skipShort`, FFmpeg timeline slicing, and zero-re-TTS/zero-re-ASR pipeline. Do not remove or disable it.**
3. Independent MindBull Shorts when explicitly planned as standalone content; these must be researched and scripted independently, not copied or condensed from Long-form.

Register each Long-form with `format: "longform"`, `source_type: "original"`, and a stable `content_id`. Register each extracted Short as a separate `format: "short"`, `source_type: "longform_derived"`, with `parent_episode_id` set to its parent Long-form `content_id`. Register any independent MindBull Short with `source_type: "independent"` and a null parent.

Before choosing Long-form topics, check independent Shorts already in the ledger. A related broad topic may be expanded into Long-form only when the long episode adds meaningful research, narrative, and depth; record the relationship in `overlap_note`. Check independent Shorts against existing Long-form and all Shorts. Derived Shorts are intentional reuse of their own parent and must not be treated as accidental duplicates.

If the shared ledger is missing, disclose that cross-Skill deduplication could not be verified and use the existing local Long-form history as a partial check. Follow `../shared/CONTENT-CONTRACT.md` for all overlap decisions.
