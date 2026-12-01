# Episode Schema & Script Guidelines

## 1. `episode.json` Structure

Save at `e:/Video/episodes/<slug>/episode.json`.

```json
{
  "meta": {
    "title": "Vì sao càng cố quên một chuyện, não lại càng nhớ?",
    "subtitle": "Thí nghiệm Gấu Trắng & Nghịch lý kiểm soát tâm trí",
    "brand": "Bò Học Tâm Lý",
    "series": "BÒ HỌC TÂM LÝ",
    "episodeLabel": "TẬP 02",
    "nextTeaser": "Tập sau: Vì sao 1 lời chê của người lạ đau hơn 10 lời khen?"
  },
  "theme": "mind-lab",
  "outfit": "mind",
  "beats": [
    {
      "id": "b01-hook-intro",
      "scene": "HostStage",
      "say": "Lạy bố! Có bao giờ hai giờ sáng nằm nhắm mắt định ngủ cho ngoan…",
      "headline": "CÀNG CỐ QUÊN, NÃO LẠI CÀNG NHỚ?",
      "kicker": "TÂM LÝ HỌC NHẬN THỨC",
      "mood": "curious",
      "pose": "present",
      "prop": "coffee",
      "lookAt": "audience",
      "camera": "push_in",
      "trans": "fade",
      "sfx": ["pop"]
    }
  ]
}
```

### Required Top-Level Fields
- `meta.title`: Main Vietnamese episode title (also used to name the Google Drive episode subfolder).
- `meta.brand`: Always `"Bò Học Tâm Lý"` (maps to root Drive folder in `pipeline/drive_config.json`).
- `meta.series`: Uppercase badge text (`"BÒ HỌC TÂM LÝ"`).
- `meta.episodeLabel`: `"TẬP 01"`, `"TẬP 02"`, `"TẬP 03"`, ... (used to auto-derive output MP4 prefix `bo-hoc-tam-ly-tap03`).
- `meta.coverTitle`: Optional shorter ultra-punchy headline for `Episode-Cover-9x16` (`*-cover-9x16.png`).
- `meta.coverPhoto`: Optional archival photo path for the Cover (auto-detects the first beat portrait/photo if omitted).
- `meta.coverMood`: Optional `BullMood` for the Cover (defaults to `"shocked"`).
- `meta.nextTeaser`: Optional teaser (dormant while skill is `9:16`-only).
- `theme`: `"mind-lab"` (psychology/neuroscience), `"future-tech"` (AI/tech/economics), or `"cosmos-history"` (history/astronomy/society).
- `outfit`: `"mind"`, `"tech"`, or `"explorer"`.

### Beat Fields
- `id`: Unique slug (`b01-...`, `b02-...`).
- `scene`: One of the 8 scenes in `scene-library.md`.
- `say`: Exact spoken Vietnamese sentence for ASR alignment and 3–5 word comic pop captions. Use `""` for a silent beat.
- `sayTts`: Optional Vietnamese phonetic spelling override (space-separated syllables, NO hyphens like `"Giôn Ca Xi Ô Pô"`) used by `tts_vieneu.py`; may include inline `||` to insert a crisp **`0.34s` rhetorical emphasis breath** right before a theorem name or punchline (only split where both sides have >= 4 words).
- `pauseAfter`: Optional float in seconds (e.g. `0.36`, `0.50`, `0.60`) controlling the exact breathing pause after this beat before the next argument/scene. If omitted, `tts_vieneu.py` applies smart rhetorical defaults (`0.36s` after Beat 0, `0.44s–0.58s` between major scenes/arguments/theorems, `0.0s` right before `twistSilence`).
- `joinNext`: Optional boolean (`true`) to force two adjacent beats to synthesize as ONE seamless unbroken sentence (also automatic when the next beat starts with `"…"` / `"..."`).
- `headline`: Concise uppercase scientific title (<= 38 chars recommended so it stays on 1 clean line above mid-beat rubber stamps in `9:16`).
- `kicker`: Optional small uppercase tag (used in `HostStage`).
- `shot`: `"standard"` (default), `"closeup"` (recommended on Beat 0 for zero-fade close-up Bull Hook), or `"cutaway"` (enlarges archival photo/chart in `DataStory` & `QuoteCard` while pinning Bull as a circular corner PiP reaction badge).
- `stamp`: Optional mid-beat rubber stamp label (e.g. `"ĐÃ KIỂM CHỨNG"`, `"BÁO ĐỘNG GIẢ"`) that slams down halfway through a beat with wooden rubber-stamp SFX; pair with `stampTone`: `"red" | "teal" | "gold"`.
- `mood`, `pose`, `prop`, `lookAt`, `camera`, `trans`: Character & motion controls.
- `sfx`: Array of `"pop" | "whoosh" | "paper" | "marker" | "stamp" | "ding" | "tick" | "impact"`. *(Note: `paper_flip`, `marker`, `rubber_stamp`, and pre-twist `tape_stop` also auto-trigger based on `trans`, `QuoteCard`, `stamp`, and `twistSilence`!)*
- `twistSilence`: Set `true` with `"say": ""` and `"minDur": 1.25` to capture the dramatic pause before the central explanation.
- `bloom` / `hit` / `slow`: Visual impact flags (use `bloom: true, hit: true` on the beat right after `twistSilence`).
- `sceneProps`: Scene-specific payload (see `scene-library.md`).

---

## 2. Principles-First Storytelling & Pacing Playbook

Quality comes from **clear reasoning, psychological precision, well-placed wit, and clean rhetorical pauses** — NOT from copy-pasting one rigid script template!

### Core Storytelling Principles (Always Keep)
1. **ONE Razor-Sharp Spine (1 sợi chỉ đỏ xuyên suốt)**:
   - Every episode serves **1 clear psychological question**, anchored by **1 crisp study or concrete experiment** (never mash 2–3 different studies or unrelated metaphors into one cluttered 70-second video).
   - Every beat must logically unlock the next beat like interlocking gears — if removing a beat doesn't break the argument, cut it.
2. **Flexible Narrative Structures (Do NOT Clone One Mold)**:
   - Pick the structure that fits the topic best rather than forcing every video into Tập 03's exact phrasing:
     - **Lab Experiment → Mechanism**: Best when a vivid physical experiment hooks the viewer immediately (e.g., EEG cap, Barry Manilow shirt, Berlin Café waiter).
     - **Relatable Contrast → Myth Bust → Structured Reasoning (`Thứ nhất → Thứ hai → Vì thế`)**: Best for everyday adult psychology traps (e.g., Revenge Bedtime Procrastination, Impostor Syndrome, Decision Fatigue).
     - **Live Viewer Test → Cognitive Reveal**: Challenge the viewer directly in the first 5 seconds, catch their brain in the act, then dissect why.
3. **Sharp, Well-Placed Wit ("Đùa cợt đúng nơi đúng chỗ")**:
   - **Never recycle the same catchphrases** (`"Lạy bố!"`, `"Khoan vội tự chửi mình..."`, `"Nhưng đèo mẹ..."`, `"Nên lạy các bố..."`, `"Hỏi thật..."`) across consecutive episodes — repetition kills comedic timing.
   - Use fresh, deadpan contrasts, playful self-roasts, or absurd everyday analogies tailored to the specific episode so both 20s and 30–45yo working adults immediately think *"trời ơi đúng mình quá!"*.
4. **Rhetorical Pacing & Breathing Room (Ngắt nghỉ mạch lạc)**:
   - Never deliver a breathless 40-second wall of narration! Use `tts_vieneu.py`'s rhetorical pacing engine:
     - **`0.35s`** crisp contrast beat inside a 2-part Hook (`"9 giờ tối: ..."` `[0.35s]` `"1 giờ sáng: ..."`).
     - **`0.45s–0.60s`** breathing pause after Hook, after Study/Data, after Naming a Theorem, and between numbered arguments (`Thứ nhất` → `Thứ hai` → `Vì thế`).
     - **`||` (`0.34s` inline emphasis breath)** right before unveiling a psychological term or mic-drop punchline.
     - **`1.35s–1.40s` `twistSilence`** before the central "Why?" question.
   - Keep spoken scripts crisp (~230–300 words) so the video breathes naturally in `65–82s`.
5. **Crystal-Clear Mechanism & Practical Takeaway**:
   - Explicitly signpost reasoning (`Thứ nhất...`, `Thứ hai...`, `Vì thế...`) and explain *why* using 1–2 concrete everyday analogies (never vague buzzwords).
   - Close with 1 concrete action/reframe rooted directly in the mechanism just explained + 1 authentic question that echoes the viewer's real life.

### Anti-Patterns (Strictly Eliminate)
- ❌ **Multi-Study / Multi-Metaphor Clutter ("Lộn xộn")**: Never cram 2 different studies + 2 unrelated metaphors into one short; pick the strongest single spine and go deep cleanly.
- ❌ **Cookie-Cutter Catchphrase Recycling**: Never paste the same opening/transition slang (`Lạy bố`, `Khoan vội tự chửi mình`, `Nhưng đèo mẹ`, `Nên lạy các bố`) into every script.
- ❌ **Breathless Wall-of-Text Narration**: Never run 4–5 distinct arguments together with `<0.2s` gaps; every theorem and argument needs `0.45s–0.60s` of space to sink in.
- ❌ **Premature Spoilers**: Never reveal the conclusion or concept label before setting up the tension/study.
- ❌ **Flat Survey Without Psychological Tension**: Never drop an obvious statistic (`"53% thức khuya"`) without framing *why it defies common sense* or directly naming the psychological mechanism behind it.
- ❌ **Vague Clichés Post-Twist**: Never substitute motivational fluff (`"hãy yêu bản thân"`, `"bạn là nhân vật chính"`) for real psychological reasoning.
- ❌ **Hyphens / Em-Dashes in `sayTts`**: Always spell foreign names as plain space-separated Vietnamese syllables (`"Giôn Ca Xi Ô Pô"`, `"Phờ Lo Cờ Ru Dơ"`) and use commas instead of `—` so VieNeu-TTS never swallows adjacent words.

---

## 3. Voice vs Visual Tone Rules

| Channel Layer | Tone Rule | Good Example | Anti-Pattern (DO NOT DO) |
|---|---|---|---|
| **Spoken `say` / MiniMax** | Witty, relatable, light Vietnamese slang — platform-safe | `"Lạy bố! Càng gào lên: đèo mẹ quên đi, nó càng hiện rõ mồn một!"` | Heavy profanity/slurs (`đ*t`, `vkl`, `c*c`) that throttle reach, OR dry robotic textbook narration |
| **On-screen `headline` & cards** | Strict, clean academic science | `"HIỆU ỨNG DỘI NGƯỢC (REBOUND EFFECT)"` | Putting slang like `"NÃO TỰ VẢ VKL"` inside scientific diagrams or citations |
| **Foreign names in MiniMax vs Screen** | Phonetic Vietnamese in MiniMax `script.md`; exact Latin spelling in `episode.json` visuals | MiniMax: `"giáo sư Đa-ni-en Oét-nơ năm một chín tám bảy"` / Screen: `"Daniel Wegner (1987)"` | Writing raw `"Wegner 1987"` into MiniMax (causes mispronunciation) or writing `"Oét-nơ"` on screen |

---

## 3. MiniMax `Speech Synthesis` Formatting

- **Model**: `speech-2.8-hd`
- **Voice**: Consistent channel narrator voice across all episodes
- **Speed**: `0.95` · **Pitch**: `0`
- **Pause tags**:
  - `<#0.4#>` before a direct viewer challenge or rhythmic pivot
  - `<#1.3#>` immediately before the Twist Question (gives `align_episode.py` a crisp silence valley for `twistSilence: true`)
- **Numbers & Years**: Spell years/numbers in Vietnamese words inside MiniMax text (`năm một chín tám bảy`, `hai giờ sáng`, `năm phút`) so pronunciation and ASR alignment stay >95% accurate.

---

## 4. Happy-Path Twist Pair Example

```json
{
  "id": "b08-twist-silence",
  "scene": "TwistMoment",
  "say": "",
  "headline": "...",
  "mood": "thinking",
  "pose": "think_chin",
  "prop": "none",
  "lookAt": "audience",
  "camera": "focus_close",
  "trans": "fade",
  "twistSilence": true,
  "minDur": 1.25,
  "sfx": []
},
{
  "id": "b09-twist-bloom",
  "scene": "TwistMoment",
  "say": "Nhưng đèo mẹ, tại sao cái não mình nó lại phản chủ thế?!",
  "headline": "TẠI SAO NÃO LẠI PHẢN CHỦ?",
  "mood": "confident",
  "pose": "present",
  "prop": "lightbulb",
  "lookAt": "audience",
  "camera": "push_in",
  "trans": "bloom",
  "bloom": true,
  "slow": true,
  "hit": true,
  "sfx": ["ding"]
}
```
