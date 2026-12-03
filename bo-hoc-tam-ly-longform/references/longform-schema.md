# Long-Form Bilingual Schema & Data-Driven Scene Reference

Root workspace: `e:/Video/longform/<slug>/` (`episode.en.json` + `episode.vi.json`)

## 1. Top-Level `episode.<lang>.json` Fields

```json
{
  "slug": "ep02-autopilot-mind-traps",
  "lang": "en",
  "theme": "mind-lab",
  "outfit": "mind",
  "audioStyle": "sleep",
  "captionMode16x9": "none",
  "outroSec": 5.5,
  "voice": { "voice": "am_michael", "speed": 0.95 },
  "meta": {
    "title": "5 Hidden Psychological Traps Running Your Brain on Autopilot",
    "thumbTitle": "5 TRAPS RUNNING YOUR BRAIN",
    "thumbSub": "PSYCHOLOGY ON AUTOPILOT",
    "thumbPhoto": "art/experiments/casino_roulette.jpg",
    "thumbStamp": "DEEP DIVE · 5 STUDIES",
    "subtitle": "Zajonc · Nisbett & Wilson · Kahneman · Arkes · Brickman",
    "brand": "MindBull",
    "series": "MINDBULL LAB",
    "episodeLabel": "EP 02",
    "coverMood": "thinking",
    "nextTeaser": "Next episode title..."
  },
  "chapters": [ ... ],
  "shortClips": [ ... ]
}
```

- **`audioStyle`**: `"sleep"` | `"calm"` (bedtime-friendly: no drums/shaker, warm low-passed Rhodes `-18.8 dB`, gentle SFX `0.22×`, calm TTS pacing) or `"standard"`.
- **`captionMode16x9`**: `"none"` (recommended for YouTube `16:9` since `.srt` CC is auto-exported), `"callout"`, or `"kinetic"`.
- **`voice`**:
  - EN (Kokoro-82M v1.0 ONNX): `am_michael`, `am_fenrir`, `am_adam`, `bm_george`, `af_heart`, etc. (`speed`: `0.95` for sleep, `1.02` for standard).
  - VI (VieNeu-TTS v3 Turbo): uses cloned `"BoHocTamLy"` voice (`temperature`: `0.66` for sleep, `0.72` for standard). Keep genuine English names/terms in `say` — `sea-g2p` speaks real English IPA natively.

## 2. Chapter & Direct Zero-Re-TTS Short Slicing

Each chapter in `chapters[]`:
```json
{
  "id": "ch01",
  "title": "Trap 1: Mere Exposure (Why Familiarity Feels Like Truth)",
  "mood": "calm",
  "skipShort": false,
  "beats": [ ... ]
}
```
- Moods supported in `mix_audio.py`: `"sleep"`, `"calm"`, `"hook"`, `"story"`, `"tense"`, `"revelation"`, `"resolve"`.
- Set `"skipShort": true` on intro (`ch00`) and closing (`ch06`) chapters.

Direct Zero-Re-TTS Short definition in `shortClips[]`:
```json
{
  "id": "short-01-mere-exposure",
  "sliceFromChapter": "ch01",
  "beatIds": ["c1-02-hook", "c1-03-study", "c1-04-data", "c1-05-takeaway"],
  "title": "Why Familiarity Tricks Your Brain Into Trusting Anything",
  "coverTitle": "SEEN 25 TIMES = INSTANT TRUST?",
  "subtitle": "Robert Zajonc (1968)",
  "coverPhoto": "art/experiments/chinese_calligraphy.jpg",
  "coverMood": "curious",
  "episodeLabel": "SHORT 01",
  "mood": "hook"
}
```
When `sliceFromChapter` is set (without `hookOverride` / `ctaOverride`), `longform_pipeline.py` slices the exact WAV window directly from `audio/<lang>/<ch_id>.wav` via FFmpeg and shifts `timeline.json` word timestamps to `t = 0` — zero re-TTS, zero re-ASR.

## 3. Data-Driven Scene Props (`studio/src/scenes/`)

- **`ChapterCover`**: `{ chapterNumber, chapterLabel, chapterTitle, chapterSubtitle, accent: "coral"|"teal"|"mustard"|"sage", photo?, photoCaption?, photoPos? }`
- **`MetricChart`**: `{ chartType: "bars"|"big_stat", title, source, bars: [{ label, value, valueText, sub?, color?, highlight? }], bigStat?, bigLabel?, footnote?, photo?, photoCaption?, photoPos? }`
- **`PaperHighlight`**: `{ sourceTitle, author?, year?, excerpt, highlights: string[], photo?, photoCaption?, photoPos? }`
- **`ArchivalMontage`**: `{ items: [{ src, caption?, year?, objectPosition? }], note? }`
- **`SummaryBoard`**: `{ title, subtitle?, items: [{ num, heading, detail?, tone?: "coral"|"teal"|"gold"|"sage" }] }`
- Plus existing generic scenes: `HostStage`, `TimelineJourney`, `QuoteCard`, `ConceptDiagram`, `SplitCompare`, `TwistMoment`, `StoryWorld`.

## 4. Pipeline Scripts (`e:/Video/pipeline/`)

- `setup_en_models.py` — Downloads & verifies local `kokoro-multi-lang-v1_0` + `sherpa-onnx-zipformer-en-2023-06-26`.
- `tts_kokoro.py` — Local 24 kHz EN TTS with number/year/currency normalization & zero-OOV lexicon expansion.
- `tts_vieneu.py` — Local 48 kHz VI TTS (`--beats-json`, `--out-wav`, `--calm`, `[vieneu:en-audit]` IPA log).
- `longform_pipeline.py` — Full orchestrator (`--lang en|vi`, `--chapters`, `--skip-tts`, `--shorts-only`, `--skip-shorts`, `--stills-only`).
- `publish_longform_drive.py` — Publishes deliverables to Google Drive split by channel root folder (`MindBull` vs `Bò Học Tâm Lý`).
