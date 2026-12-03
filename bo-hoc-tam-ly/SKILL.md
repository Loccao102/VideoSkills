---
name: bo-hoc-tam-ly
description: Produces vertical 9:16 short-form (1080x1920 for TikTok, YouTube Shorts, and Reels) animated science and psychology video podcasts for the "Bò Học Tâm Lý" channel in e:/Video using local VieNeu-TTS v3 Turbo voice cloning (or optional MiniMax voice), the Line-Boil Bull mascot, Paper Zine Remotion studio, proactively searched authentic archival images (scientists, characters, real experiments, lab apparatus, historical photos), Sherpa-ONNX Vietnamese ASR lip-sync, loudness-normalized audio mixing, and Google Drive publishing. Use when the user asks to create a new episode ("làm tập mới", "tập 4", "bắt đầu làm tập"), revise or render an episode of Bò Học Tâm Lý, add archival images, clone/generate voiceover, or finalize and upload an episode ("chốt tập").
---

# Bò Học Tâm Lý — Animated Video Podcast Pipeline

End-to-end production workflow for the standalone Vietnamese animated explainer channel **Bò Học Tâm Lý**, built around the workspace `e:/Video`.

## Workspace Map

| Path | Role |
|---|---|
| `e:/Video/episodes/<slug>/` | Per-episode folder (`episode.json`, `script.md`, `audio/`, `generated/`, `outputs/`) |
| `e:/Video/tools/VieNeu-TTS/` | Local VieNeu-TTS v3 Turbo (48 kHz ONNX, Python 3.10 `.venv`) for instant zero-shot voice cloning |
| `e:/Video/assets/voice_ref/bo_hoc_tam_ly_ref.wav` | Clean 7.1s studio channel voice reference clip (cloned as `"BoHocTamLy"`) |
| `e:/Video/pipeline/tts_vieneu.py` | Generates 48 kHz voiceover with Smart Rhetorical Pacing (`pauseAfter`, inline `||` emphasis breaths, continuation stitching, and exact `1.38s` twist silence) using cloned `"BoHocTamLy"` voice |
| `e:/Video/pipeline/fetch_portrait.py` | Downloads & credits authentic archival photos (scientists, characters, experiments, lab setups, artifacts) into `studio/public/art/<subdir>/` |
| `e:/Video/pipeline/sync_episode.py` | Runs Sherpa-ONNX Vietnamese ASR, silence-snapped beat alignment, 30fps lip-sync, music+SFX mixing, and writes `studio/src/episodes/activeBundle.json` |
| `e:/Video/pipeline/render_episode.py` | Renders vertical `9:16` (`1080x1920`, compact without outro) MP4 + `-khong-nhac.mp4` + auto `*-cover-9x16.png`, and runs `ffprobe` + `ebur128` QA |
| `e:/Video/assets/music/` | Optional drop-in folder for royalty-free `.mp3`/`.wav` loops (`mind-lab.mp3`, `default.mp3`); falls back to built-in V2 Acoustic Pizzicato/Rhodes bed |
| `e:/Video/pipeline/publish_drive.py` | Uploads final MP4s + `script.md` + `episode.json` to Google Drive via `gdrive` CLI (root folder `Bò Học Tâm Lý`: `1om9KqEZx3oDT8n5fHDmf20kJm59ehjVS`) |
| `e:/Video/studio/` | Remotion 4 project (`Episode-9x16` primary vertical target; `Episode-16x9` kept dormant for a future international long-form channel) |

---

## Channel Bible (Non-Negotiable Rules)

1. **Voice vs Visual Split, Sharp Reasoning & Rhetorical Pacing**:
   - **Spoken script (`say` & `sayTts`)**: Follow the **Principles-First Storytelling Playbook** in [references/episode-schema.md](references/episode-schema.md) — **ONE clear logical spine** (1 phenomenon, 1 crisp study/evidence, 1 cohesive chain of reasoning with zero clutter), **flexible episode structure** (do NOT force every episode into a fixed Tập 03 catchphrase template like repeating `"Lạy bố / Khoan vội tự chửi mình / Nhưng đèo mẹ / Nên lạy các bố"`), **well-placed organic wit** that hits both young adults and 30–45yo working adults, and **deliberate rhetorical pauses (`pauseAfter` & `||`)** so theorems, arguments (`Thứ nhất → Thứ hai → Vì thế`), and punchlines land with crystal clarity. Keep slang playful and platform-safe, never heavy profanity.
   - **On-screen visuals (`headline`, cards, diagrams, citations)**: Strictly **chuẩn chỉ, khoa học** — clean academic terminology, verified studies/years/journals, zero slang on cards.
2. **Visual Style Lock & V2 Dynamic Pacing**:
   - Keep the **Artful Childlike Scribble & Paper Zine** aesthetic (`#F6F0E4` warm archival dot-grid paper, kraft notes, masking tape, pushpins, `feTurbulence` boiling ink lines, naive chubby nerd dairy bull `BullHost` with voice-driven ears/tail & comic emotion stickers).
   - **Never let one visual sit static for >5 seconds**: use `"shot": "closeup"` on Beat 0 (zero-fade frame-0 scroll-stop Hook), `"shot": "cutaway"` on archival/data/quote beats (enlarges evidence + puts Bull in a taped PiP corner badge), and `"stamp": "..."` mid-beat rubber stamps (`"ĐÃ KIỂM CHỨNG"`, `"BÁO ĐỘNG GIẢ"`) on longer beats!
   - Captions render as **3–5 word comic pop phrases** (no heavy black box); CTA beat stays ultra-tight (**2.5–3.5s** punchy or loopable ending).
   - Do **not** revert to dark neon vectors, generic AI boxes, or raster watercolor sprites.
3. **Verified Science & Proactive Real-World Archival Visuals (Scientists, Experiments, Characters, Artifacts)**:
   - Always verify every study, author, year, and journal via `search_web` before writing `episode.json`. Never invent stats or citations.
   - **Proactively search for authentic archival images whenever relevant** — not only portraits of scientists/psychologists/historical figures, but also **real photos of famous experiments, lab apparatus, historical scenes, original book/paper covers, iconic objects, or real characters** mentioned in the script (preferring Public Domain / Wikimedia Commons / university & museum archives).
   - Download them with `fetch_portrait.py` (using `--subdir scientists` for people or `--subdir experiments` / `--subdir archival` for experiments & artifacts), **visually inspect every downloaded image with `read_file`**, pin them as vintage Polaroid/newspaper clippings (`<ArchivalPortrait />`) inside matching scenes (`TimelineJourney`, `QuoteCard`, and `StoryWorld`/`DataStory` where appropriate), and log full image credits in `script.md`.
   - Only include images that genuinely exist and are verified authentic; if no clean public/archival photo exists for an abstract concept, rely on custom hand-scribbled Line-Boil SVG art instead of forcing low-quality or fake visuals.
4. **Vertical `9:16` Only (Short-Form Lock — Skip `16:9`)**:
   - **Bò Học Tâm Lý** produces **only vertical `9:16` (`1080x1920`)** short-form videos for TikTok, YouTube Shorts, and Reels. **Do NOT render `16:9` landscape videos** in this skill (landscape `16:9` is reserved for a separate future long-form international channel).
   - End cleanly right after the CTA with **no outro** to maximize completion and rewatch rate.
   - Keep all key headlines, archival photos, and captions inside the `9:16` safe zone (`y = 200..1500`).
5. **Google Drive `"chốt tập"` Gate**:
   - **Never** upload to Google Drive automatically after rendering. Always present local `file://` MP4 links for user review first, and run `publish_drive.py` **only** when the user confirms `"chốt tập"`.

---

## Production Workflow

Track progress through all 7 phases:

```text
- [ ] Phase 1: Research topic & verify citations via search_web
- [ ] Phase 2: Create episode folder & proactively search/fetch/inspect archival images (scientists, characters, experiments, artifacts)
- [ ] Phase 3: Write episode.json (with sayTts phonetic overrides for foreign names) + script.md (and custom scene art if needed)
- [ ] Phase 4: Generate 48 kHz cloned voice via VieNeu-TTS (tts_vieneu.py) — or pause for MiniMax WAV if user requested manual voice
- [ ] Phase 5: Real voice sync via Sherpa-ONNX ASR & verify beat alignment + ASR transcript clarity
- [ ] Phase 6: 9:16 archival photo still QA + render 2 vertical MP4s + ebur128 QA
- [ ] Phase 7: On user "chốt tập", publish to Google Drive
```

### Phase 1 — Research & Fact Verification
- **Anti-Duplicate Check (Mandatory)**: Scan existing episode folders and `episode.json` files under `e:/Video/episodes/` first so we know what was covered and never repeat the exact same angle accidentally.
- Run `search_web` to lock in **1 crisp primary peer-reviewed study or classic experiment** (exact authors, year, journal/volume/pages, core mechanism) — avoid mashing multiple unrelated studies into one cluttered short.
- Choose the narrative structure that best serves the topic (~60–80s runtime, ~230–300 spoken words + clean `0.42–0.60s` rhetorical pauses between arguments and `1.38s` twist silence) so every theorem and point lands clearly.

### Phase 2 — Scaffold Episode & Search/Fetch Authentic Archival Images
1. Create `e:/Video/episodes/<slug>/` with subfolders `audio/`, `generated/`, `outputs/preview_frames/` (naming pattern: `tap-03-<short-topic-slug>`).
2. Proactively use `search_web` / Wikipedia / Wikimedia Commons to find authentic photos matching **the scientists/historical characters AND the experiment, apparatus, setting, or artifacts** featured in the episode (if real archival photos exist).
3. Download verified images:
   ```powershell
   # Scientists / historical characters -> studio/public/art/scientists/
   python e:/Video/pipeline/fetch_portrait.py <person_slug> --wiki "<Wikipedia Title>" --credit "<Attribution>"
   # Experiments / lab apparatus / historical photos -> studio/public/art/experiments/
   python e:/Video/pipeline/fetch_portrait.py <exp_slug> --subdir experiments --wiki "<Experiment Wikipedia Title>" --credit "<Attribution>"
   # Or direct verified academic/archival URL:
   python e:/Video/pipeline/fetch_portrait.py <slug> --subdir experiments --url "<https://...>" --credit "<Attribution>"
   ```
4. **Mandatory visual check**: Call `read_file` on every downloaded JPG in `e:/Video/studio/public/art/` to verify authentic subject, crisp resolution, zero watermarks, and proper framing (`objectPosition`).

### Phase 3 — Author `episode.json` & `script.md`
- Consult [references/episode-schema.md](references/episode-schema.md) for JSON schema, MiniMax TTS rules, and emotion markup.
- Consult [references/scene-library.md](references/scene-library.md) for available scenes, props, and how to add a new custom `StoryWorld` or `DataStory` SVG illustration when the topic needs bespoke visuals.
- Write:
  - `e:/Video/episodes/<slug>/episode.json` (include `meta.nextTeaser` for the 16:9 Outro, `portrait` paths on `TimelineJourney`/`QuoteCard`, and a silent beat `"say": "", "twistSilence": true, "minDur": 1.25`).
  - `e:/Video/episodes/<slug>/script.md` containing:
    1. Copy-paste MiniMax `speech-2.8-hd` text block (`Speed: 0.95`, `Pitch: 0`, phonetic Vietnamese spelling for foreign names like `Đa-ni-en Oét-nơ`, and `<#0.4#>` / `<#1.3#>` pause markers).
    2. Sentence-by-sentence `+ Emotion` table (`Surprised`, `Fluent`, `Angry`, `Neutral`, `Happy`, `Fearful`).
    3. Verified scientific citations & portrait credits.

### Phase 4 — Voiceover Generation (Autonomous Default: VieNeu-TTS v3 Turbo)
- **Default autonomous mode (zero waiting)**:
  1. Ensure any foreign scientist/book names in `episode.json` have a Vietnamese phonetic `"sayTts"` field (while keeping `"say"` cleanly spelled for on-screen subtitles).
  2. Synthesize 48 kHz studio voiceover locally using the cloned channel voice `"BoHocTamLy"` (`e:/Video/assets/voice_ref/bo_hoc_tam_ly_ref.wav`):
     ```powershell
     cd e:/Video; python pipeline/tts_vieneu.py <slug> --out voice_<ep>.wav
     ```
     *(Can also pass `--voice "Hải Đăng"` / `"Adam bựa"` to use a built-in VieNeu preset, or `--ref <wav>` to clone another speaker.)*
- **Optional manual MiniMax mode** (only if the user explicitly asks to record/generate MiniMax audio themselves):
  - Run `python pipeline/sync_episode.py <slug> --mock`, render preview stills, deliver `script.md`, and wait for their WAV upload.

### Phase 5 — Real Voice ASR Alignment & Clarity Check
1. If user uploaded a manual WAV, copy it into `e:/Video/episodes/<slug>/audio/voice_<ep>.wav`.
2. Run real sync:
   ```powershell
   cd e:/Video; python pipeline/sync_episode.py <slug>
   ```
3. Inspect stdout and `generated/asr_tokens.json` carefully:
   - Check matched syllable ratio (target `>= 88%`).
   - Confirm `twistSilence` beat snapped to the real silence gap (`~1.2s–1.8s`) right before the twist question.
   - Check the ASR transcript for any slurred foreign names; if found, add/refine `"sayTts"` phonetic spelling in `episode.json` and re-run `tts_vieneu.py` + `sync_episode.py`.

### Phase 6 — Final `9:16` QA Stills, Render Vertical MP4s & Loudness Check
1. Render QA stills on `Episode-9x16` for key frames (archival photos, new custom visuals, twist beat) and **inspect every still via `read_file`** for zero text overlap, clean framing, and `9:16` safe-zone compliance (`y = 200..1500`).
2. Render both `9:16` deliverables + automatic `ffprobe` / `ebur128` QA:
   ```powershell
   cd e:/Video; python pipeline/render_episode.py <slug>
   ```
   Outputs written to `e:/Video/episodes/<slug>/outputs/`:
   - `<prefix>-9x16.mp4` (`1080x1920`, compact without outro, with V2 acoustic music + Paper Zine SFX)
   - `<prefix>-9x16-khong-nhac.mp4` (`1080x1920`, compact without outro, voice + Paper Zine SFX only)
   - `<prefix>-cover-9x16.png` (`1080x1920`, auto-generated high-contrast TikTok/Shorts cover image)
3. Verify QA thresholds:
   - Integrated loudness ~`-14 LUFS` (`-16` to `-12 LUFS`), Peak `< -1 dBFS`, file size `< 60 MB`.
4. Deliver clickable `file://` links to both `9:16` MP4 files, QA numbers, suggested TikTok/Shorts/Reels captions & hashtags, verified sources + archival image credits, and **state transparently** that audio was verified via ASR logs, `ebur128` measurements, and still frames rather than direct listening. Ask the user to review and reply `"chốt tập <N>"` to upload to Google Drive.

### Phase 7 — `"chốt tập"` Google Drive Publish
When (and only when) the user confirms `"chốt tập"`:
1. Check `list_plugin_accounts` if auth error occurs (`gdrive` CLI signed in as `loccao102@gmail.com`).
2. Run:
   ```powershell
   cd e:/Video; python pipeline/publish_drive.py <slug>
   ```
   *(Script auto-creates `<EpisodeLabel> - <Title>` under Drive folder `Bò Học Tâm Lý`, skips unchanged files by byte size, and handles `RATE_LIMIT_EXCEEDED` retries automatically.)*
3. Return the clickable Google Drive folder link and uploaded file links.

---

## Starter Prompt Template (For New Sessions)

Users can kick off a new episode with:
> *"Dùng skill `bo-hoc-tam-ly`, làm trọn bộ Tập 04 dạng dọc 9:16 về chủ đề: [chủ đề tâm lý / khoa học]. Tự tạo folder, tìm nguồn nghiên cứu chuẩn + ảnh tư liệu thật phù hợp (nhà khoa học, nhân vật, thí nghiệm), tự clone giọng bằng VieNeu-TTS rồi xuất 2 bản MP4 9:16 (có nhạc & không nhạc) để mình duyệt nhé."*

---

## Output Contract

- **After render (Phase 6)**: Clickable `file://` links to both `9:16` MP4 files (`-9x16.mp4` and `-9x16-khong-nhac.mp4`), `ffprobe` + `ebur128` summary table, caption/hashtag block, citations & archival image credits, transparent audio-QA disclosure, and prompt to reply `"chốt tập"` when ready for Drive.
- **After `"chốt tập"` (Phase 7)**: Google Drive folder URL + per-file Drive URLs.

## Additional Resources

- [references/episode-schema.md](references/episode-schema.md) — `episode.json` schema, MiniMax TTS rules, slang vs academic guidelines, and anti-patterns.
- [references/scene-library.md](references/scene-library.md) — Full catalog of scenes, `ArchivalPortrait`, `StoryWorld`, `DataStory`, bull moods/poses/props, themes, and safe zones.

## When to Use

Use this skill whenever the user wants to plan, write, illustrate, lip-sync, QA, render, revise, or Google Drive–publish an episode of **Bò Học Tâm Lý** in `e:/Video`.

## Limitations

- Requires Windows environment with Python (`sherpa_onnx`, `numpy`, `scipy`, `PIL`), Node.js/Remotion 4, FFmpeg, and the cached Sherpa-ONNX Vietnamese model under `C:/Users/This PC/.cache/loc-podcast-shorts/`.
- Audio tracks are verified instrumentally (`ebur128`, ASR token timestamps, frame stills); the agent cannot listen to rendered MP4s by ear, so the user must perform final human listening before `"chốt tập"`.
- Google Drive publishing requires the official `gdrive` plugin CLI to remain authenticated; shared project API bursts may trigger temporary rate-limit backoff retries.


---

## Shared Content Coordination (Mandatory)

Before choosing or writing any new independent Short, read `../shared/CONTENT-CONTRACT.md` and `../shared/content-ledger.schema.json`. Read the shared JSONL ledger at `e:/Video/content-ledger/content-ledger.jsonl` when available, in addition to this Skill's existing `e:/Video/episodes/` history and `series_ledger.json`.

This Skill owns **independent Vietnamese Shorts** for Bò Học Tâm Lý. Register each scripted/produced episode with `channel: "bo-hoc-tam-ly"`, `format: "short"`, `source_type: "independent"`, and `parent_episode_id: null`. Include its topic, angle, thesis, evidence, narrative fingerprint, language, and status. Update the shared ledger after production and publication.

Check candidates against Long-form and Shorts across both channels. Reusing a broad topic is allowed only when the central thesis, narrative/example, evidence emphasis, and viewer takeaway are materially different. Do not create a condensed rewrite or translation of an existing Long-form. Long-form-derived Shorts remain owned and registered by the Long-form Skill; do not disable or replace that workflow.

If the shared ledger is missing, disclose that cross-Skill deduplication could not be verified and use the existing local episode/series history as a partial check. Follow `../shared/CONTENT-CONTRACT.md` as the source of truth for all overlap decisions.
