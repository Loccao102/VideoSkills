# VideoSkills

Bộ sưu tập Agent Skills / Plugins sản xuất video hoạt hình & podcast-motion (cả **short-form `9:16`** lẫn **long-form `16:9` song ngữ EN + VI**) cho YouTube, TikTok và Reels.

## Danh sách Skills

### 1. [`loc-podcast-shorts`](./loc-podcast-shorts/)
Plugin/Skill sản xuất video ngắn dạng **podcast-motion 9:16** (tiếng Việt, series *Vô Dụng 2030*):
- Tự tra số liệu kiểm chứng không trùng `series_ledger.json`, tự tìm & gắn ảnh editorial (`fetch_broll.py`).
- Khung kịch bản nhân-quả & hook tâm lý sắc bén, linter tự động (`lint_beats.py`).
- Giọng đọc cục bộ 48 kHz với **VieNeu-TTS v3 Turbo** (`tts_vieneu.py`), canh nhịp từng từ theo **Sherpa-ONNX ASR** (`asr_tokens.py`, `align.py`).
- Đồ họa Studio Editorial v2.1 (`render_v3.py`, `chars.py`), 3 preset nhạc nền gốc + SFX (`mix_audio.py`, chuẩn `-14 LUFS`), ảnh bìa `PART 0n` (`thumb.py`) và build trọn gói 1 lệnh (`build_episode.py`).

Chi tiết: [`loc-podcast-shorts/README.md`](./loc-podcast-shorts/README.md) · [`loc-podcast-shorts/skills/loc-podcast-shorts/SKILL.md`](./loc-podcast-shorts/skills/loc-podcast-shorts/SKILL.md)

### 2. [`bo-hoc-tam-ly`](./bo-hoc-tam-ly/)
Skill sản xuất video hoạt hình khoa học & tâm lý học dọc **9:16** cho kênh **Bò Học Tâm Lý**:
- Pipeline end-to-end với giọng clone **VieNeu-TTS v3 Turbo**, mascot **BullHost** phong cách *Line-Boil & Paper Zine* (Remotion), ảnh tư liệu kiểm chứng, **Sherpa-ONNX** lip-sync 30fps, mix âm thanh chuẩn loudness và xuất 2 bản MP4 (có nhạc / không nhạc) + ảnh bìa.

Chi tiết: [`bo-hoc-tam-ly/SKILL.md`](./bo-hoc-tam-ly/SKILL.md) · [`bo-hoc-tam-ly/references/`](./bo-hoc-tam-ly/references/)

### 3. [`bo-hoc-tam-ly-longform`](./bo-hoc-tam-ly-longform/)
Skill sản xuất **video dài `16:9` (8–10 phút, chế độ `sleep` êm tai) song ngữ Anh + Việt** kèm **tự cắt thẳng 5 Shorts `9:16` không đọc lại TTS** cho 2 kênh **MindBull (EN)** và **Bò Học Tâm Lý (VI)**:
- **100% local & miễn phí:** **Kokoro-82M v1.0 ONNX** + **Zipformer EN ASR** cho tiếng Anh; **VieNeu-TTS v3 Turbo** (hỗ trợ phát âm IPA tiếng Anh bản xứ chuẩn ngay trong câu tiếng Việt) + **Zipformer VI ASR** cho tiếng Việt.
- **80/20 Data-Driven Remotion Scenes:** 5 scene JSON-driven mới (`ChapterCover`, `MetricChart`, `PaperHighlight`, `ArchivalMontage`, `SummaryBoard`) + `EpisodeThumb16x9` + `YoutubeOutro` song ngữ.
- **1 lần sản xuất → 12 đầu ra:** 2 video dài `16:9` (EN + VI) kèm `.srt`, `chapters.txt`, Thumbnail `16:9` + 10 Shorts `9:16` (5 EN + 5 VI) cắt thẳng từ audio & timeline gốc (`sliceFromChapter`), và đẩy Google Drive tự chia 2 folder theo 2 kênh (`publish_longform_drive.py`).

Chi tiết: [`bo-hoc-tam-ly-longform/SKILL.md`](./bo-hoc-tam-ly-longform/SKILL.md) · [`bo-hoc-tam-ly-longform/references/longform-schema.md`](./bo-hoc-tam-ly-longform/references/longform-schema.md)

## Cài đặt nhanh

# Shared coordination contract (install alongside both Skills)
Copy-Item -Recurse -Force ".\\shared" "$env:USERPROFILE\\.agents\\skills\\shared"


```powershell
# Cài skill bo-hoc-tam-ly (Shorts 9:16) vào thư mục .agents/skills
Copy-Item -Recurse -Force ".\bo-hoc-tam-ly" "$env:USERPROFILE\.agents\skills\bo-hoc-tam-ly"

# Cài skill bo-hoc-tam-ly-longform (Long-form 16:9 song ngữ + cắt thẳng 5 Shorts)
Copy-Item -Recurse -Force ".\bo-hoc-tam-ly-longform" "$env:USERPROFILE\.agents\skills\bo-hoc-tam-ly-longform"

# Cài plugin loc-podcast-shorts vào Antigravity plugins
Copy-Item -Recurse -Force ".\loc-podcast-shorts" "$env:USERPROFILE\.gemini\config\plugins\loc-podcast-shorts"
```


## Shared Content Coordination

The two channel Skills coordinate through a shared content contract and JSONL ledger:
- [Shared Content Contract](./shared/CONTENT-CONTRACT.md)
- [Content Ledger JSON Schema](./shared/content-ledger.schema.json)

Runtime ledger location: `e:/Video/content-ledger/content-ledger.jsonl`. Both Skills consult it before planning and update it as content is scripted, produced, and published. Shorts have two valid sources: independent standalone ideas and intentional chapter/beat slices from Long-form. The Long-form-derived slicing pipeline remains enabled.
