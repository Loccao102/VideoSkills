# Loc Cao Podcast Shorts (`loc-podcast-shorts` v2.1)

Plugin Antigravity sản xuất video ngắn dạng **podcast-motion CHỈ DỌC 9:16** (`1080×1920`, `30 fps`, không xuất 16:9) tiếng Việt cho kênh **Loc Cao** (series *Vô Dụng 2030*).

## Tính năng cốt lõi (v2.1)

- **Chỉ dọc `9:16` (không cần `16:9`):** Bố cục chữ, vùng an toàn, ảnh bìa `PART 0n` tối ưu tuyệt đối cho TikTok, Facebook Reels, Instagram Reels, YouTube Shorts.
- **Chữ chạy nổi theo từng từ (`word_highlight`):** Đồng bộ trực tiếp từ `asr_tokens.json` để làm từ đang nói sáng bật & nảy nhẹ đúng nhịp giọng, kéo watch-time mà không rung dòng chữ.
- **Đồ họa Studio Editorial v2.1 (`render_v3.py` & `chars.py`):**
  - Nền obsidian lưới kiến trúc siêu mảnh + 2 tầng ánh sáng anamorphic + hạt sáng chiều sâu + thẻ kính tối viền specular + chỉ dẫn chương (`stage=`) + sóng âm 36 cột.
  - **8 bộ Data-Viz dùng lại cho mọi tập:** `big_stat_v2`, `line_chart`, `bar_chart`, `flow_diagram`, `split_compare`, `timeline_steps`, `checklist_card`, `quote_card`.
- **3 Preset nhạc nền gốc + Kho SFX mở rộng (`mix_audio.py`):**
  - `cinematic_piano` (tâm sự/cảnh báo) · `tech_pulse` (công nghệ/AI) · `warm_indie` (tư duy/hướng nghiệp) — đều có ngắt im lặng twist `0.0000`, cao trào dồn dập ở giải pháp, sidechain ducking và chuẩn `-14 LUFS`, kèm `chime_bright`, `stamp_snap`, `sub_riser`, `tape_drop`.
- **Bộ nhớ Series + Linter tự động + Build 1 lệnh:**
  - `lint_beats.py` + `~/.cache/loc-podcast-shorts/series_ledger.json`: bắt lỗi đọc số/tiếng Anh TTS, văn AI sáo rỗng, lặp `vis`, và trùng số liệu với các tập trước.
  - `tts_vieneu.py`: tự kiểm tra phần cứng và render giọng 48 kHz cục bộ bằng **VieNeu-TTS v3 Turbo** (clone giọng series hoặc 25 giọng mẫu có sẵn).
  - `build_episode.py`: chạy trọn gói 1 lệnh từ `lint` → `VieNeu-TTS` → `ASR` → `align` → `mix` → dựng hình đa luồng → `thumb` → báo cáo QA (`ebur128`, 5-phase flux, 6 ảnh QA) → tùy chọn `--upload-drive`.

## Chạy nhanh cho một tập mới

```powershell
# 1. Tạo thư mục tập mới (chép toàn bộ bộ script v2.1 + cache ASR/font)
python "C:\Users\This PC\.gemini\config\plugins\loc-podcast-shorts\skills\loc-podcast-shorts\scripts\setup.py" episode-05 --with-vieneu

# 2. Viết episode.json và beats.py, rồi chạy 1 lệnh trọn gói:
cd episode-05
python build_episode.py --preset tech_pulse --upload-drive
```
