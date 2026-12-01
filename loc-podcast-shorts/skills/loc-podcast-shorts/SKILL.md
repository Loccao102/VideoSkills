---
name: loc-podcast-shorts
description: Làm một tập video ngắn dạng podcast-motion CHỈ DỌC 9:16 (1080×1920, 60–80 giây, tiếng Việt) cho kênh Loc Cao (series Vô Dụng 2030). Dùng khi người dùng muốn tra số liệu thật, viết kịch bản giữ chân cao (35% thực trạng / 50% giải pháp thực chiến), tạo giọng cục bộ bằng VieNeu-TTS v3 Turbo (hoặc dán MiniMax), canh hình theo giọng bằng ASR, dựng đồ họa motion chuẩn studio, hòa âm nhạc nền piano+strings v3 chuẩn -14 LUFS, tạo ảnh bìa tối giản PART 0n và xuất 2 bản (có nhạc / không nhạc) đăng TikTok, Reels, YouTube Shorts. Không tạo bản 16:9.
---

# Loc Cao Podcast Shorts — Quy trình sản xuất tự động hóa chuẩn Studio (v2.2 · Chỉ 9:16)

Mục tiêu: mỗi tập đạt **độ giữ chân cao (watch-time + save + comment)**, **nhận diện đồng bộ cả series**, và **đồ họa editorial sắc nét chuẩn studio**.

> **Phạm vi định dạng cố định:** **CHỈ xuất dọc `9:16` (`1080×1920`, `30 fps`)** tối ưu cho TikTok, Facebook Reels, Instagram Reels, YouTube Shorts. **KHÔNG tạo bản ngang `16:9`**, không crop hai định dạng để giữ toàn bộ bố cục chữ, đồ họa và vùng an toàn tập trung tuyệt đối cho màn hình dọc điện thoại.

---

## 0. Siêu prompt — dán vào cuộc trò chuyện mới

```
Dùng skill loc-podcast-shorts để làm tập mới (chỉ 9:16, không cần 16:9).
Chủ đề: "<chủ đề tập>"   Tập số: <n>   Tên series: VÔ DỤNG 2030
Góc nhìn sắc bén: "<một câu quan điểm đi ngược đám đông>"
Teaser tập sau: "<câu hỏi / chủ đề tập sau>"
Làm theo đúng SKILL.md v2.0:
(1) tra ≥ 3 số liệu kiểm chứng bằng search_web (ưu tiên 1 số VN + 2 quốc tế),
(2) viết kịch bản đạt cổng 5 tiêu chí (Hook ≤ 3s, 35% thực trạng / 50% giải pháp cầm tay chỉ việc, chống văn AI),
(3) tự render giọng bằng VieNeu-TTS v3 Turbo cục bộ nếu máy đủ khỏe (không thì xuất văn bản dán MiniMax),
(4) dựng đồ họa studio v2.0 + nhạc piano/strings v3 (-14 LUFS) + ảnh bìa tối giản PART 0n,
(5) kiểm tra khung hình QA rồi giao 2 bản (có nhạc / không nhạc) + ảnh bìa + caption.
```

---

## 1. Thông số cố định (đừng đổi giữa các tập)

| Mục | Giá trị cố định |
|---|---|
| Khung hình | **Chỉ dọc `9:16` (`1080×1920`, `30 fps`)** — không làm 16:9. Thời lượng `65–80 giây` (`~260–310` âm tiết) |
| Thương hiệu | Chữ **"Loc Cao"** trắng gọn, đổ bóng sắc, **góc phải trên** `x = W − 54`, `y = 104` (khai báo trong `episode.json`) |
| Nhãn series & Chương | Góc trái trên: capsule kính tối + chấm đỏ nhấp nháy + `VÔ DỤNG 2030 · EP.0n`. Giữa trên (`y = 170`): micro-pill chương `THỰC TRẠNG` / `SỰ THẬT` / `GIẢI PHÁP` / `HÀNH ĐỘNG` (khi beat khai báo `stage=`) |
| Chrome podcast v2 | Thanh sóng âm 36 cột phản ứng theo phổ giọng thật (`y ≈ 1440`) + thanh tiến độ mảnh + đồng hồ monospace `00:14 ━●━ 01:18` (`y ≈ 1590`) |
| Font | `Be Vietnam Pro` (`ExtraBold` chữ chính, `Bold/SemiBold` chữ phụ, `Regular` nguồn số liệu) + font monospace cho thời gian/code |
| Vùng an toàn 9:16 | Không đặt chữ quan trọng ở `0–200 px` trên và dưới `1500 px`; chữ chính ở `y ≈ 800` (không minh họa) hoặc `y ≈ 1160` (có minh họa). Khung đồ họa trung tâm ở `y = 405–850` |
| Bảng màu ngữ nghĩa | `cyan` (mở vấn đề / dữ liệu), `purple` (AI / phân tích), `red` (cảnh báo / nút thắt), `green` (giải pháp / đột phá), `gold` (số liệu trọng tâm / lời kêu gọi), `blue` (im lặng twist) |
| Ảnh bìa (Thumbnail) | **Chỉ dọc `9:16` (`1080×1920`)**, tạo bằng `thumb.py` phong cách **bìa tạp chí tối giản** (nền mực tối lì, không hiệu ứng neon/ảnh AI lòe loẹt): masthead `VÔ DỤNG 2030`, tem phẳng `PART 0n` + thanh tiến độ `P1..P5`, kicker số liệu, tiêu đề căn trái 2–3 dòng, dòng phụ ngắn và chân trang `LOC CAO` — trọn trong khung lưới 3:4 (`y = 285–1635`) |

---

## 2. Quy trình sản xuất (5 bước gọn · 1 lệnh build trọn gói)

1. **Đọc bộ nhớ series & tra số liệu mới:** Đọc `~/.cache/loc-podcast-shorts/series_ledger.json` để tránh lặp số liệu/dẫn chứng từ các tập trước, rồi dùng `search_web` tìm **≥ 3 số liệu mới có nguồn gốc rõ ràng** (ưu tiên 1 số Việt Nam + 2 quốc tế).
2. **Đề xuất 3 biến thể Hook A/B/C (khi viết tập mới) & viết kịch bản đạt Cổng 5 tiêu chí (mục 3):** Đưa nhanh 3 góc Hook 0–3 giây (Nghịch lý / Số liệu sốc / Lời hứa đo được) nếu chưa chốt góc mở, sau đó hoàn thiện kịch bản theo tỷ lệ **~35% thực trạng / ~50% giải pháp cầm tay chỉ việc / ~15% Hook + Save/Comment CTA**.
3. **Khởi tạo thư mục tập (`WORKDIR`) & viết `episode.json` + `beats.py`:**
   ```bash
   python "<plugin_dir>/skills/loc-podcast-shorts/scripts/setup.py" "<episode_dir>" --with-vieneu
   ```
   Cấu hình `episode.json` (`episode: "EP.0n"`, `music_preset: "cinematic_piano" | "tech_pulse" | "warm_indie"`, `word_highlight: true`, `thumb: { ... }`) và viết `beats.py`.
4. **Kiểm lỗi & chạy trọn gói 1 lệnh `build_episode.py`:**
   ```bash
   cd "<episode_dir>"
   python lint_beats.py                           # kiểm lỗi TTS, văn AI, lặp vis & trùng số liệu trong series_ledger.json
   python build_episode.py                        # tự chạy VieNeu-TTS -> ASR -> align -> mix -> 6 luồng render 9:16 -> mux -> thumb -> QA -> lưu series_ledger
   # Tùy chọn mở rộng:
   # python build_episode.py --skip-tts           # dùng file giọng MiniMax có sẵn trong uploads/
   # python build_episode.py --preset tech_pulse  # đổi preset nhạc nền
   # python build_episode.py --upload-drive       # tự tạo/cập nhật thư mục Tập 0n trên Google Drive của series
   ```
   *(Nếu máy yếu chưa cài VieNeu-TTS: `python tts_vieneu.py --check` sẽ báo ngay để chuyển sang xuất văn bản dán MiniMax ở mục 4 rồi chạy `python build_episode.py --skip-tts`.)*
5. **Kiểm tra trực quan ảnh QA (mục 8) rồi giao:** Mở xem bằng mắt 6 khung hình trong `qa/` + ảnh bìa `outputs/AI-vo-dung-tap<n>-thumb.png`, xóa thư mục tạm `qa/`, rồi giao đủ 2 bản MP4 9:16 + ảnh bìa + `bai-dang-tap<n>.md` + link Drive (nếu có).

---

## 3. Bộ khung viết kịch bản chuẩn giữ chân (Scriptwriting Engine v2.0)

### 3.1. Ma trận Hook tâm lý 0–3 giây (Đánh vỡ ảo tưởng an toàn)
Câu đầu tiên quyết định 70% người xem có dừng lướt hay không. **Tối đa 16 âm tiết**, phải đụng thẳng **nỗi đau âm thầm** hoặc **ảo tưởng an toàn** mà người xem đang tự ru ngủ mình — **cấm tuyệt đối** mở bài kiểu *"Xin chào mọi người"*, *"Hôm nay mình sẽ chia sẻ..."*, *"Trong thời đại AI..."*, *"Bạn có biết..."*.

| Khuôn Hook | Đòn tâm lý cốt lõi | Ví dụ đạt chuẩn |
|---|---|---|
| **1. Đập vỡ ảo tưởng an toàn** | Bóc trần điều người xem đang tưởng là đủ | *"Bạn nghĩ học vài câu lệnh AI là an toàn? Đó mới là cái bẫy khiến bạn bị thay nhanh nhất!"* |
| **2. Nghịch lý gây ức chế** | Chạm thẳng nỗi bực có thật | *"Tuyển thực tập sinh, nhưng đòi hai năm kinh nghiệm?"* |
| **3. Con số tát thẳng mặt** | Phá vỡ niềm tin cũ bằng bằng chứng | *"Rải năm chục bản CV không ai gọi? Vì HR chỉ nhìn đúng bảy phẩy bốn giây!"* |
| **4. Lật ngược niềm tin số đông** | Tạo đứt gãy nhận thức mạnh | *"Càng chăm làm việc vặt, bạn càng dễ bị AI thay đầu tiên."* |
| **5. Lời hứa cụ thể đo được** | Kéo giữ chân bằng mốc thời gian rõ | *"Đúng bảy ngày để công ty tự nhắn tin tìm bạn, thôi rải thêm một bản CV nào."* |

### 3.1b. Khung lập luận nhân–quả sắc bén (Causal Steelman Logic — bắt buộc)
Không viết kiểu liệt kê gạch đầu dòng rời rạc! Mọi kịch bản phải đi đúng chuỗi lập luận chặt chẽ 4 mắt xích:
1. **Dữ liệu kiểm chứng (What):** ≥ 3 số liệu thật từ nguồn lớn, không trùng với `series_ledger.json` (ưu tiên 1 số Việt Nam + 2 quốc tế).
2. **Cơ chế ẩn (Why):** Giải thích *tại sao* quy luật đó xảy ra (ví dụ: *vì mọi việc có công thức cố định AI sẽ học nhanh gấp trăm lần, nhưng AI không bao giờ gánh trách nhiệm khi quyết định sai*).
3. **Kiểm định phản biện (Steelman Counter):** Tự đón đầu câu hỏi nghi ngờ lớn nhất của khán giả (*"Nhưng lỡ AI sau này cũng làm được kỹ năng đó thì sao?"*) và đập tan ngay trong 1 câu ngắn sắc lạnh.
4. **Hệ thống hành động đo được (How — ≥ 50% thời lượng):** Đổi lý thuyết thành bài tập có phút/ngày/công cụ cụ thể để người xem làm được ngay tối nay.

### 3.2. Kiến trúc giữ chân 4 chặng (35% Thực trạng · 50% Giải pháp · 15% Hook & CTA)
Mỗi **5–7 giây** phải có một **micro-payoff** (một con số mới, một góc nhìn lật lại, hoặc một bước làm cụ thể) để nhịp không bao giờ chùng:

1. **Chặng 1 — Hook & Open Loop (`0–7s`, `stage="THỰC TRẠNG"`):**
   Ném thẳng mâu thuẫn + mở vòng lặp câu hỏi (*"...bị chặn ở đâu, và thoát ra bằng cách nào?"*) để giữ người xem chờ phần giải pháp.
2. **Chặng 2 — Thực trạng có nguồn & Nguyên nhân gốc (`7–28s`, ~35%, `music_cue="cello"` → `music_cue="build"`):**
   - Dùng **≥ 3 số liệu thật** (ưu tiên **1 số liệu Việt Nam + 1–2 số liệu quốc tế**), nêu rõ phạm vi địa lý & năm trên màn hình.
   - Kết chặng bằng **1 câu vạch trần nguyên nhân gốc rễ**, chèn **`pause_before=0.50`** ngay trước vế chốt để tạo độ nặng cảm xúc (*"AI đã làm thay,"* → nghỉ `0,5s` → *"bậc thang đầu tiên bị chặt mất."*).
3. **Chặng 3 — Twist Im Lặng & Cú Đảo Chiều (`28–33s`, `stage="SỰ THẬT"`):**
   - `twist_silence=True, pause=1.50` (màn hình tối, nhạc tắt tuyệt đối `0.000`).
   - *"Nhưng sự thật là"* (`pause_after=0.55`) → 1 câu đảo chiều trao quyền chủ động cho người xem (`bloom=True`, nhạc v3 bùng sáng hợp âm E Major).
4. **Chặng 4 — Giải pháp Thực chiến "Cầm tay chỉ việc" (`33–65s`, ~50%, `stage="GIẢI PHÁP"`, `music_cue="climax"` + `music_cue="fill"`):**
   - Chia rõ thành **3 bước** hoặc **lộ trình từng ngày** (Ví dụ: *Ngày 1–2 → Ngày 3–4 → Ngày 5–6 → Ngày 7*).
   - Mỗi bước BẮT BUỘC có **động từ hành động + đối tượng/công cụ cụ thể + kết quả đo được** (*"4 tiếng còn 30 phút"*, *"1 trang Notion + video 60 giây"*, *"không xin việc, chỉ gửi giải pháp"*).
5. **Chặng 5 — Payoff + Save + Comment + Teaser (`65–78s`, ~15%, `stage="HÀNH ĐỘNG"`, `music_cue="outro"`):**
   - 1 câu kết hình ảnh hóa kết quả cuối cùng.
   - **Save Trigger cụ thể:** *"Lưu lại trước buổi phỏng vấn tuần này"* / *"Lưu lộ trình 7 ngày để làm cuối tuần"*.
   - **Low-Friction Comment Bait:** Mời người xem gõ đúng 1 từ (tên ngành/nghề) để đổi lấy 1 gợi ý hoặc mẫu cụ thể.
   - **Teaser tập sau:** Gắn chặt với nút thắt tiếp theo của chuỗi `VÔ DỤNG 2030`.

### 3.3. Luật "Chống văn AI" & Cấm lời khuyên sáo rỗng
Tuyệt đối **KHÔNG** để các câu sáo rỗng xuất hiện trong kịch bản — gặp phải đổi ngay sang hành động cụ thể:

| ❌ Cấm (Văn AI / Sáo rỗng) | ✅ Thay bằng (Ngôn ngữ nói sắc · Hành động cụ thể) |
|---|---|
| *"Hãy không ngừng học hỏi và nâng cao bản thân"* | *"Chọn đúng 1 việc đang tốn 4 tiếng, dùng AI rút xuống 30 phút rồi quay lại quy trình."* |
| *"Điều này cho thấy rằng AI đang thay đổi thị trường"* | *"Lý do rất phũ: việc nhập môn AI đã làm thay, bậc thang đầu tiên bị chặt mất."* |
| *"Không chỉ giúp bạn tiết kiệm thời gian mà còn tăng hiệu quả"* | *"Làm nhanh gấp 8 lần, sếp nhìn kết quả là gật đầu."* |
| *"Trong bối cảnh kỷ nguyên số hiện nay..."* | *(Xóa thẳng — vào ngay số liệu hoặc câu chuyện thật.)* |
| *"Hãy xây dựng thương hiệu cá nhân và trau dồi tư duy phản biện"* | *"Gói 1 bản mẫu chạy thật vào 1 trang Notion + video quay màn hình 60 giây rồi gửi thẳng cho trưởng bộ phận."* |

**Quy tắc nhịp nói:**
- Mỗi beat dài **4–15 âm tiết**, đọc to lên miệng không hụt hơi, kết thúc bằng dấu câu rõ ràng.
- Khi đọc số: viết thành chữ (*"bảy phẩy bốn giây"*, *"bốn mươi phần trăm"*) trong `say=`, viết số gọn sắc (`7,4 GIÂY`, `40,7%`) trong `lines=`.
- Mỗi tập có đúng **1** `bloom=True`, **1** `twist_silence=True`, **3–6** beat `hit=True`, và **1–2** nhịp nhấn `pause_before=0.50`.

### 3.4. Cổng tự kiểm duyệt kịch bản (BẮT BUỘC đạt 5/5 trước khi tạo giọng)
1. **Hook ≤ 3 giây?** Đọc câu 1–2 lên có lập tức gây tò mò hoặc ức chế không?
2. **Đủ ≥ 3 số liệu kiểm chứng?** Có rõ nguồn, địa lý, kỳ số liệu không?
3. **≥ 50% là giải pháp cụ thể?** Người xem tắt video xong có biết *chính xác* sáng mai làm bước 1 là gì không?
4. **Sạch văn AI?** Không còn câu dịch từ tiếng Anh, không còn cụm sáo rỗng?
5. **Đủ nhịp âm thanh & hình ảnh?** Đã gắn `music_cue` (`cello`, `build`, `climax`, `fill`, `outro`), `pause_before`/`twist_silence`, `stage=`, và không lặp `vis=` ở 2 beat liền nhau?

---

## 4. Giọng MiniMax (dự phòng khi máy yếu hoặc người dùng muốn tự thu)

Chỉ dùng khi `python tts_vieneu.py --check` báo máy không đủ cấu hình hoặc người dùng yêu cầu dùng MiniMax:
- Model `speech-2.8-hd`, giọng nam nhóm Corporate & Narration / Audiobooks (Warm Narrator, Serene Man). **Speed 0,9–0,95**, Pitch 0.
- Chèn tối đa 4 mốc `<#giây#>`: trước twist (`1,5`), sau *"Nhưng sự thật là"* (`0,55`), trước câu chốt nguyên nhân (`0,5`).
- Cảm xúc: Hook/số liệu = Neutral · Nỗi sợ = Fearful nhẹ/Sad · Twist = Neutral chậm · Giải pháp/CTA = Neutral tươi / Happy nhẹ.

---

## 5. Đạo diễn đồ họa Studio v2.0 (`beats.py` & `render_v3.py`)

Mỗi `add(...)` trong `beats.py` nhận các trường:
`say, lines, colors, start, hit, shake, underline, stage, vis, vis_args, color, trans, twist_silence, pause, pause_before, pause_after, bloom, music_cue, broll`.

### Nâng cấp đồ họa Studio v2.1 có sẵn trong `render_v3.py` & `chars.py`
- **Chữ chạy nổi theo từng từ (`word_highlight: true`, mặc định bật):** Dùng mốc thời gian thật trong `asr_tokens.json` để làm từng từ sáng bật & nảy nhẹ đúng nhịp đang đọc (từ chưa đọc dịu nhẹ, giữ nguyên vị trí không rung dòng; tắt riêng từng beat bằng `kinetic=False`).
- **Nền kiến trúc Editorial (không còn bokeh bóng tròn đại trà):** Nền obsidian sâu (`#06080F → #0D1220`) + lưới kiến trúc siêu mảnh `64px` có điểm giao mờ dần ra rìa + 2 tầng ánh sáng anamorphic mượt theo tông beat + hạt sáng siêu mịn chuyển động theo chiều sâu.
- **Thẻ kính tối Studio v2:** Bề mặt kính tối tương phản cao + viền ánh sáng đỉnh (specular rim light) đổi theo màu chủ đạo + bóng đổ sâu mềm.
- **Chữ động Editorial v2:** Bóng đổ 2 lớp sắc nét không nhòe neon; hỗ trợ `underline=True` vẽ vệt nhấn chuyển động dưới dòng chốt.
- **Chỉ dẫn chương (`stage=`):** Gắn `stage="THỰC TRẠNG"`, `stage="SỰ THẬT"`, `stage="GIẢI PHÁP"`, `stage="HÀNH ĐỘNG"` (hoặc `stage=""` để ẩn) — tự kế thừa mượt qua các beat tiếp theo.
- **Nhân vật vector đổ bóng studio (`chars.py` v2):** Có ánh sáng viền vai/tóc, cổ áo, điểm bắt sáng mắt (catchlight), độ sâu thân người và visor robot phát sáng.

### Thư viện đồ họa sẵn dùng (`vis=`)
- **Bộ 8 Data-Viz chuẩn Studio v2.1 (khuyên ưu tiên dùng cho mọi tập mới):**
  - `big_stat_v2(big, small, source, delta, pct, count_to, fmt, color)` — thẻ số liệu kiểu Apple Keynote có thanh tiến độ + huy hiệu biến động (`−19%`, `+8×`) + dòng nguồn.
  - `line_chart(title, points=[(lbl, val), ...], y_min, y_max, unit, highlight_idx, delta, source, col)` — biểu đồ đường tăng/giảm có vùng tô mờ và điểm nhấn phát sáng.
  - `bar_chart(title, items=[(label, val, color), ...], unit, max_val, source, col)` — biểu đồ thanh ngang nhiều mục chạy mượt.
  - `flow_diagram(title, nodes=[(num, hd, sub), ...], col)` — sơ đồ 3 bước ngang có mũi tên vector và xung sáng chạy nối liền.
  - `split_compare(left_title, left_items, right_title, right_items)` — so sánh 2 cột Cách Cũ (dấu X vector) vs Cách Mới (dấu tích vector).
  - `timeline_steps(title, steps=[(num, heading, sub), ...], active, col)` — lộ trình dọc nối dây sáng nổi bật bước đang nói.
  - `checklist_card(title, items=[...], col)` — danh sách hành động 3–4 dòng nảy dấu tích lần lượt.
  - `quote_card(tag, quote, author, col)` — thẻ trích dẫn / câu đúc kết editorial có thanh dọc nhấn màu.
- **Bộ đồ họa chuyên đề & chuyển cảnh sẵn có:**
  `day_card`, `step_card`, `seven_day_roadmap`, `three_proofs`, `one_page_portfolio`, `video_60s`, `inbound_dm`, `cv_stack`, `timer_7s`, `clone_cvs`, `ring_85pct`, `ring_7pct`, `intern_wall`, `three_nos`, `broken_ladder`, `proof_of_work`, `speed_4h_30m`, `seven_day_trial`, `wall_break`, `save_badge`, `cv_filter`, `interview_door`, `fast_bolt`, `pillars`, `start_not_finish`, `tickets`, `orb`, `ui` (i=0..4), `stat`, `compare`, `ecg`, `crowd`, `swap`, `unmask`, `seat`, `sleep`, `choices`, `vs`, `comments`, `next`.
- **Luật đạo diễn hình ảnh:**
  - **Không dùng lặp 1 kiểu `vis=` ở 2 beat liền kề** (trừ khi chuyển `stage=0 → 1` hoặc `replied=False → True`).
  - Beat `twist_silence` luôn `kind="blank"` (tối hẳn) để tăng lực bùng sáng khi sang `bloom`.
  - Khi cần đồ họa đặc thù mới cho chủ đề tập: viết thêm hàm `_v_<tên>` vào `render_v3.py`, vẽ icon bằng hình học vector (`ellipse`, `line`, `polygon`) thay vì ký tự Unicode, rồi đăng ký vào `VIS`.

### Chuyển cảnh (`trans=(kind, giây, hướng)`)
| Kind | Dùng khi |
|---|---|
| `whip` (±1) | liệt kê nhanh, đổi ý liên tục |
| `zoom` | nhấn mạnh, vào ý/chương mới |
| `glitch` | nỗi sợ, AI, cú sốc, nghịch lý |
| `blur` | chuyển đoạn, sang vùng dữ liệu khác |
| `flash` | điểm nhấn, câu `hit` / mở bước giải pháp |
| `wipe` | đối chiếu, so sánh trước – sau |
| `iris` | mở đầu phần CTA / lưu video |
| `fade` | vào và ra khỏi khoảng im lặng `twist_silence` |

---

## 6. Âm thanh, 3 Preset nhạc gốc & Kho SFX mở rộng (`mix_audio.py`)

- Nhạc nền **tự tổng hợp 100% (không bản quyền)**, chọn theo không khí từng tập qua `episode.json["music_preset"]` hoặc `python mix_audio.py --preset <tên>`:
  1. **`cinematic_piano`** *(mặc định)*: Grand Piano solo trầm chậm + Cello + Strings (`74 BPM`) → ngắt im lặng twist → bùng sáng E Major Piano 16th + Spiccato Strings (`116 BPM`). Hợp chủ đề cảnh báo, thị trường lao động, góc nhìn sâu.
  2. **`tech_pulse`**: Pulsing sub-bass + analog synth pluck tối giản (`84 BPM`) → ngắt im lặng twist → arpeggio synth sáng + nhịp trống điện tử (`122 BPM`). Hợp chủ đề công cụ AI, tự động hóa, năng suất.
  3. **`warm_indie`**: Acoustic guitar mộc + Rhodes electric piano (`80 BPM`) → ngắt im lặng twist → guitar rải/quạt tươi sáng + rimshot/kick (`112 BPM`). Hợp chủ đề tư duy, thói quen, hướng nghiệp tích cực.
- **Kho SFX điện ảnh tự động theo `vis=` (hoặc ép bằng `sfx="chime" | "snap" | "riser"`):**
  - `whoosh`, `impact`, `ui_tick` (chuyển cảnh, nhấn mạnh, giao diện)
  - `chime_bright` (tự bật ở `checklist_card`, `proof_of_work`, `flow_diagram`, `save_badge`, `inbound_dm` có phản hồi)
  - `stamp_snap` (tự bật ở `split_compare`, `cv_stack` bị loại, `intern_wall` đóng dấu)
  - `sub_riser` (dồn hơi trước `big_stat_v2`, `line_chart`, `bar_chart` có `hit=True`)
  - `tape_drop` (ngắt âm kiểu trailer ngay trước khoảng im lặng `twist_silence`)
- Sidechain ducking tự hạ nhạc khi giọng nói cất lên (~`-14 dB` dưới giọng), chuẩn đầu ra **`-14.0 LUFS`**, Peak `< -1.0 dBFS`.

---

## 7. Ảnh thật Editorial tự động (`fetch_broll.py` — đính kèm 2–3 cảnh thật mỗi tập)

Mỗi tập nên đính kèm **2–3 ảnh thật chất lượng cao** (ở beat Hook, beat nút thắt/cơ chế ẩn, hoặc beat Payoff) để video mang hơi thở phim tài liệu ngắn kiểu Vox thay vì 100% hộp đồ họa:
- **Tự động tải ảnh nguồn mở sạch bản quyền (CC0 / Unsplash-mirror qua Wikimedia Commons, không cần API key):**
  ```bash
  python fetch_broll.py --query "dark laptop workspace night" --name hook
  python fetch_broll.py --query "business strategy discussion" --name trust
  ```
  Script tự lưu ảnh vào `uploads/broll_<name>.jpg` và ghi nguồn/giấy phép đầy đủ vào `uploads/broll_credits.json`.
- **Bắt buộc mở kiểm tra trực quan từng ảnh đã tải (`read_file`)** trước khi gắn vào beat — chỉ giữ ảnh sắc nét, không watermark, hợp sắc thái. Nếu không hợp thì đổi `--pick 1` hoặc đổi từ khóa.
- **Gắn vào beat trong `beats.py`:**
  `add(..., broll={"path": "uploads/broll_hook.jpg", "zoom": 1.12, "dim": 0.44})`
  `render_v3.py` v2.2 tự crop dọc `9:16`, đẩy zoom chậm, chỉnh màu tối điện ảnh hòa tông màu beat và giữ nguyên lưới kiến trúc + chữ nổi từng từ rõ nét phía trên.

---

## 8. Kiểm tra QA bắt buộc trước khi giao

- [ ] Đúng định dạng **chỉ dọc `9:16` (`1080×1920`, `30 fps`)**, dài `65–80 giây`, dung lượng mỗi bản `< 35 MB` (tối đa `< 60 MB`).
- [ ] "Loc Cao" góc phải trên mọi khung; capsule `VÔ DỤNG 2030 · EP.0n` góc trái trên đúng số tập; `stage=` hiển thị gọn nếu có dùng.
- [ ] Mở xem trực quan 6–8 khung hình đã xuất từ file MP4 cuối: khớp chữ với giọng, không tràn biên, không mất dấu, không ký tự ô trống.
- [ ] Khoảng im lặng twist có thật (`RMS = 0.0000` trên `music_only.wav`); nhạc v3 tăng flux mạnh rõ ở chặng giải pháp.
- [ ] Mọi con số khớp nguồn thật, có dòng nguồn trên hình và trong `bai-dang-tap<n>.md`.
- [ ] `ebur128`: khoảng `-14.0 LUFS`, Peak `< -1.0 dBFS`.
- [ ] Ảnh bìa `outputs/AI-vo-dung-tap<n>-thumb.png`: mở kiểm tra bằng mắt, đúng `PART 0n`, chữ nằm gọn trong khung lưới 3:4 (`y = 285–1635`).
- [ ] Giao đủ **2 bản video 9:16** (bản có nhạc đầu tiên, bản không nhạc ngay sau) + **ảnh bìa** + **`bai-dang-tap<n>.md`**, và nêu rõ mình không nghe trực tiếp audio mà kiểm tra bằng ASR nhận dạng ngược, `ebur128`, RMS/flux và xem khung hình.

---

## 9. Giao sản phẩm & giới hạn đã biết

- Tên file chuẩn: `AI-vo-dung-tap<n>-podcast-motion.mp4`, `AI-vo-dung-tap<n>-podcast-motion-khong-nhac.mp4`, `AI-vo-dung-tap<n>-thumb.png`, `bai-dang-tap<n>.md`.
- Kèm caption riêng cho TikTok / Instagram Reels / Facebook Reels / YouTube Shorts, 3–5 hashtag, comment ghim, nguồn số liệu kiểm chứng và 1 câu hỏi gọn để tinh chỉnh tiếp.
- **Cảnh báo ký tự thiếu trong font `Be Vietnam Pro`:** `render_v3.py` v2.0 đã tích hợp `clean_text()` tự lọc, tuy nhiên vẫn **KHÔNG nên dùng** các ký tự `→`, `↓`, `↑`, `✓`, `✔`, `✕`, `✦`, `✎`, `▶` trong chuỗi chữ — hãy dùng chữ thuần hoặc vẽ icon vector.
