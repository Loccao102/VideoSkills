# VideoSkills

Bộ sưu tập Agent Skills / Plugins sản xuất video ngắn dọc `9:16` (1080×1920) cho TikTok, YouTube Shorts và Reels.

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

## Cài đặt nhanh

```powershell
# Cài skill bo-hoc-tam-ly vào thư mục .agents/skills
Copy-Item -Recurse -Force ".\bo-hoc-tam-ly" "$env:USERPROFILE\.agents\skills\bo-hoc-tam-ly"

# Cài plugin loc-podcast-shorts vào Antigravity plugins
Copy-Item -Recurse -Force ".\loc-podcast-shorts" "$env:USERPROFILE\.gemini\config\plugins\loc-podcast-shorts"
```
