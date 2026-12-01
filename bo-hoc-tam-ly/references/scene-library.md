# Remotion Scene Library & Visual Specs

Studio root: `e:/Video/studio/src/`

## 1. Compositions (`Root.tsx`)

| Composition ID | Resolution | Outro (`+5.5s`) | Audio Track |
|---|---|---|---|
| `Episode-16x9` | `1920x1080` | Yes (`YoutubeOutro`) | `audio16x9File` (music + fade-out) |
| `Episode-9x16` | `1080x1920` | No (compact) | `audioFile` (V2 acoustic music + Paper Zine SFX) |
| `Episode-Cover-9x16` | `1080x1920` | 1 frame PNG | Auto-generated TikTok/Shorts cover (`*-cover-9x16.png`) |
| `Episode-16x9-NoMusic` | `1920x1080` | Yes | `audioNoMusicFile` (voice + SFX) |
| `Episode-9x16-NoMusic` | `1080x1920` | No | `audioNoMusicFile` (voice + SFX) |

*(Note: `bo-hoc-tam-ly` renders **vertical `9:16` only** by default via `pipeline/render_episode.py`, producing `<prefix>-9x16.mp4` and `<prefix>-9x16-khong-nhac.mp4`. `Episode-16x9` stays dormant for a future international long-form channel via `--format 16x9`.)*

---

## 2. Scene Catalog (`src/scenes/`)

### `HostStage`
- Opening hook or closing CTA stage featuring a large `PaperNote` + `BullHost`.
- Uses `beat.headline` and optional `beat.kicker`.

### `StoryWorld`
- Hand-scribbled animated SVG scene card (`PaperNote`) alongside `BullHost`.
- `sceneProps.world` values currently implemented:
  - `"desk_chaos"`: Spinning clock, crooked laptop, buzzing phone (`clockLabel`).
  - `"brain_interior"`: Scribbled brain alarm & stress sparks (`alarmLabel`).
  - `"bed_overthink"`: Late-night digital clock `02:14 AM` + racing thought bubble (`clockLabel`, `thoughtLabel`).
  - `"white_bear"`: Giant white polar bear + red `"CẤM NGHĨ!"` stamp + ringing bell (`stampLabel`, `subNote`).
  - `"comment_sting"`: 10 quiet golden praise cards vs 1 giant vibrating red negative comment with electric sparks (`praiseLabel`, `badLabel`, `badSub`, `subNote`).
  - `"spotlight_stage"`: Overhead yellow spotlight beam on nervous character with imagined staring eyes (`subNote`).
  - `"open_tabs"`: Brain RAM browser window with stuck `99%` unfinished tabs (`subNote`).
  - `"revenge_bedtime"`: Dark `01:42 AM` bedroom with blinking `PIN: 5%` body battery & glowing smartphone screen illuminating tired face under blanket (`clockLabel`, `batteryLabel`, `scrollNote`, `subNote`).
  - `"gambler_stock_crash"`: Split dark stock chart plunging `-42.6%` ("Chưa bán là chưa lỗ!") vs green casino table with stacked ALL-IN chips & dice ("Gấp thếp ván này về bờ!") (`subNote`).
- **Adding new visuals**: When a new episode introduces a distinct visual metaphor, add a new `world === "<name>"` branch inside `e:/Video/studio/src/scenes/StoryWorld.tsx` using the same `filter="url(#scribble-boil)"` + off-register Paper Zine palette (`INK`, `PAPER`, `CORAL`, `MUSTARD`, `TEAL`, `SAGE`, `SKETCH_RED`), then verify with `npm run typecheck` and `npx remotion still`.

### `TimelineJourney`
- Animated vertical coral timeline rail with 3 stacked `PaperNote` milestones + `BullHost`.
- `sceneProps.milestones`: array of:
  ```json
  {
    "year": "1987",
    "title": "Daniel Wegner & cs.",
    "desc": "Công bố thí nghiệm White Bear (JPSP, 53(1))",
    "active": true,
    "portrait": "art/scientists/daniel_wegner.jpg",
    "portraitPos": "center 20%"
  }
  ```
- Adding `"portrait"` pins a vintage sepia `<ArchivalPortrait />` thumbnail with masking tape inside the milestone card — works for **scientist/character portraits, real experiment photos, lab apparatus, or historical artifacts** (`art/scientists/...` or `art/experiments/...`).

### `QuoteCard`
- Documentary study citation card with highlighted key phrase + optional pinned Polaroid archival photo (scientist, historical figure, famous experiment photo, or original publication/artifact).
- `sceneProps`:
  ```json
  {
    "author": "Wegner, Schneider, Carter & White (1987)",
    "journal": "Journal of Personality and Social Psychology, 53(1), 5–13",
    "quote": "Cố gắng đè nén một suy nghĩ tạo ra hiệu ứng dội ngược nghịch lý khiến nó quay lại mạnh mẽ hơn.",
    "highlight": "hiệu ứng dội ngược nghịch lý",
    "portrait": "art/scientists/daniel_wegner.jpg",
    "portraitCaption": "GS. Daniel Wegner\n(1948–2013)",
    "portraitPos": "center 20%"
  }
  ```
- Tip: Use `\n` inside `portraitCaption` so `(YYYY–YYYY)` stays on its own crisp second line in `9:16`. Use `<ArchivalPortrait />` from `src/components/PaperElements.tsx` whenever you also want to pin a real experiment/artifact clipping inside a custom `StoryWorld` or `DataStory` card!

### `DataStory`
- Animated data/experiment visualization card + `BullHost`.
- `sceneProps.variant`:
  - `"timer_2min"`: Animated 2-minute stopwatch (`timerText`, `subLabel`, `metricValue`, `metricLabel`).
  - `"bell_rebound"`: Two-stage bar comparison (`metricLabel`).
  - `"eeg_spike"`: Pinned real archival EEG lab photo (`photo`, `photoCaption`) + animated dual LPP brainwave curve (`metricLabel`).
  - `"spotlight_bars"`: Pinned real Barry Manilow photo (`photo`, `photoCaption`) + animated 50% vs 23% comparison bars (`metricLabel`), supports `shot: "cutaway"`.
  - `"zeigarnik_bars"`: Pinned real 1920s Berlin Café photo (`photo`, `photoCaption`) + animated `+90% (~1.9×)` vs `1.0×` recall bars (`metricLabel`), supports `shot: "cutaway"`.
  - `"bedtime_stats"`: Pinned real Utrecht University photo (`photo`, `photoCaption`) + animated `53,1%` bedtime procrastination vs `~45%` daytime fatigue bars (`metricLabel`), supports `shot: "cutaway"`.
  - `"prospect_bars"`: Pinned real casino roulette photo (`photo`, `photoCaption`) + animated Kahneman & Tversky (1979, $N=95$) `80%` risk-averse in gains vs `92%` risk-seeking gamble in losses (`metricLabel`), supports `shot: "cutaway"`.
- Add new `variant` branches in `e:/Video/studio/src/scenes/DataStory.tsx` for future charts/bars/curves.

### `ConceptDiagram`
- 3-step vertical causal flow diagram with arrows (`variant`: `"negative"` or `"positive"`).
- `sceneProps.nodes`: array of `{ "label": "...", "sub": "...", "tone": "gold" | "coral" | "muted" | "mint" }`.

### `SplitCompare`
- Side-by-side misconception vs truth/solution comparison with animated red slash on left card.
- `sceneProps`: `leftTitle`, `leftSub`, `leftBad` (boolean), `rightTitle`, `rightSub`, `rightBadge`.

### `TwistMoment`
- Full-focus dramatic beat:
  - When `beat.twistSilence: true`: switches to dark chalkboard mode (`chalkMode` on `BullHost`) with hushed suspense.
  - When `beat.bloom: true`: bright starburst ray explosion behind `BullHost` holding a lightbulb/prop.

### `YoutubeOutro` (Automatic on `Episode-16x9` only)
- Displays `BullHost` relaxing with coffee, `meta.nextTeaser` note, 16:9 YouTube End Screen video placeholder box, and circular Subscribe placeholder.

---

## 3. Character (`BullHost`), Motion & Audio Enums

- **Moods (`BullMood`)**: `neutral`, `curious`, `excited`, `shocked`, `thinking`, `skeptical`, `sad`, `confident`, `exhausted`, `worried`, `angry`
- **Poses (`BullPose`)**: `talk`, `point_up`, `point_side`, `shrug`, `think_chin`, `present`, `hold_prop`, `exhausted`
- **Props (`BullProp`)**: `none`, `mic`, `coffee`, `brain`, `stopwatch`, `clipboard`, `lightbulb`, `magnifying_glass`, `rocket`
- **LookAt**: `audience`, `up`, `down`, `left`, `right`
- **Transitions**: `fade`, `whip`, `zoom`, `wipe`, `iris`, `bloom`
- **Cameras**: `static`, `push_in`, `pan_slow`, `focus_close`, `shake`
- **SFX**: `pop`, `whoosh`, `ding`, `tick`, `impact`
- **Themes / Outfits**: `mind-lab` (`mind`), `future-tech` (`tech`), `cosmos-history` (`explorer`)

## 4. Safe Zones
- **`16:9` (`1920x1080`)**: Active scene content `top: 96`, `bottom: 150`, `left/right: 74`; kinetic captions docked centered at bottom.
- **`9:16` (`1080x1920`)**: Active scene content `top: 195`, `bottom: 520`, `left/right: 44`; captions & waveform sit cleanly between `y=1380` and `y=1560` — clear of TikTok/Reels/Shorts bottom overlays and top chrome.
