"""EPISODE SCRIPT — the only file you edit for a new episode.

Each add(...) is one 'beat' = one spoken phrase + one on-screen scene, in the order they are spoken.
  say         spoken text exactly as it is typed into MiniMax (None = silent beat)
  lines       on-screen caption, 1-3 short lines, ALL CAPS;  colors = per-line colour (WHITE/YELLOW/RED/GREEN/GREY)
  start       max caption font size (auto-shrinks to fit)
  hit=True    impact moment: shockwave + SFX hit        shake=3 text shake on entry
  vis         named visual (see render_v3.VIS):  gauge price skyline orb ui compare stat ecg crowd swap unmask seat sleep
              choices versus comments next   -> a beat with no `vis` is a big-text beat
  vis_args    dict of arguments for that visual
  color       scene accent: cyan purple red green gold blue
  trans       transition INTO this beat: (kind, seconds, direction) kinds: cut flash fade blur zoom whip glitch wipe iris
  twist_silence=True   silent dramatic beat (music cuts out)      bloom=True   the line where the music blooms + big impact
  broll       {"path": "uploads/clip.mp4", "zoom": 1.12}  real footage/photo background for this beat (optional)
Pre/post/dur fields are only used by the TTS fallback; with a MiniMax voice file the timing comes from align.py.
"""
WHITE, RED, YELLOW, GREY, GREEN = (255, 255, 255), (255, 70, 70), (255, 214, 10), (150, 155, 170), (60, 220, 130)

B = []
def add(say, kind="text", lines=None, colors=None, start=130, pre=0.12, post=0.22, hit=False, shake=0, **kw):
    B.append(dict(say=say, kind=kind, lines=lines, colors=colors, start=start, pre=pre, post=post, hit=hit, shake=shake, **kw))

# --- A. Hook ---
add("Nếu ngày mai AI làm được tám mươi phần trăm việc của bạn,", lines=["NẾU AI LÀM ĐƯỢC", "80%", "VIỆC CỦA BẠN"], colors=[WHITE, RED, WHITE], hit=True, shake=3, vis="gauge", color="cyan")
add("với giá gần như không đồng…", lines=["VỚI GIÁ GẦN NHƯ", "0 ĐỒNG…"], colors=[WHITE, YELLOW], vis="price", color="gold", trans=("whip", .25, 1))
add("công ty còn cần bạn không?", lines=["CÔNG TY", "CÒN CẦN BẠN", "KHÔNG?"], colors=[WHITE, WHITE, RED], start=140, hit=True, shake=2, vis="skyline", color="blue", trans=("zoom", .28, 1))

# --- B. Reality ---
add("Đây không phải chuyện tương lai.", lines=["ĐÂY KHÔNG PHẢI", "CHUYỆN TƯƠNG LAI"], colors=[WHITE, RED], color="purple", trans=("glitch", .24, 1))
add("Hôm nay, AI đã", kind="items", item=None, vis="orb", color="purple", trans=("blur", .40, 1))
_ITEM_TRANS = [("flash", .20, 1), ("whip", .22, -1), ("whip", .22, 1), ("whip", .22, -1), ("whip", .22, 1)]
for i, s in enumerate(["viết code,", "vẽ ảnh,", "dựng video,", "viết content,", "và phân tích dữ liệu."]):
    add(s, kind="items", item=i, vis="ui", vis_args=dict(i=i), color="purple", trans=_ITEM_TRANS[i])

# --- C. Never tired ---
add("Nó không biết mệt,", lines=["KHÔNG MỆT"], colors=[YELLOW], start=150, vis="stat", vis_args=dict(big="24/7", small="không nghỉ, không mệt", color=GREEN), color="green", trans=("zoom", .26, 1))
add("không đòi tăng lương,", lines=["KHÔNG ĐÒI", "TĂNG LƯƠNG"], colors=[WHITE, YELLOW], vis="stat", vis_args=dict(big="0 đ", small="đòi tăng lương", color=YELLOW), color="gold", trans=("whip", .24, 1))
add("không xin nghỉ phép.", lines=["KHÔNG XIN", "NGHỈ PHÉP"], colors=[WHITE, YELLOW], vis="stat", vis_args=dict(big="0 ngày", small="nghỉ phép", color=(110, 200, 255)), color="cyan", trans=("whip", .24, -1))

# --- D. Comparison ---
add("Cùng một công việc, người không dùng AI mất cả buổi.", kind="compare", vis="compare", vis_args=dict(stage=0), color="blue", trans=("wipe", .40, 1))
add("Người biết dùng AI, xong trong vài chục phút.", kind="compare", vis="compare", vis_args=dict(stage=1), color="green", trans=("whip", .25, 1))
add("Nếu bạn là sếp, bạn sẽ giữ ai?", kind="compare", vis="compare", vis_args=dict(stage=2), color="gold", trans=("flash", .20, 1))

# --- E. Fear ---
add("Nên nhiều người bắt đầu sợ.", lines=["NHIỀU NGƯỜI", "BẮT ĐẦU SỢ"], colors=[WHITE, YELLOW], vis="crowd", color="red", trans=("glitch", .30, 1))
add("Sợ bị thay thế.", lines=["SỢ BỊ", "THAY THẾ"], colors=[WHITE, RED], vis="swap", color="red", trans=("glitch", .26, 1))
add("Sợ mình trở nên vô dụng.", lines=["SỢ TRỞ NÊN", "VÔ DỤNG"], colors=[WHITE, RED], vis="ecg", vis_args=dict(bpm0=118, bpm1=132, flat=0.62), color="red", trans=("blur", .35, 1))

# --- F. Twist ---
add(None, kind="blank", twist_silence=True, color="blue", trans=("fade", .30, 1))
add("Nhưng sự thật là…", lines=["NHƯNG", "SỰ THẬT LÀ…"], colors=[GREY, WHITE], start=120, color="gold", trans=("fade", .45, 1))
add("AI không phải kẻ cướp việc của bạn.", lines=["AI KHÔNG PHẢI", "KẺ CƯỚP VIỆC", "CỦA BẠN"], hit=True, shake=3, bloom=True, vis="unmask", color="red", trans=("flash", .28, 1))
add("Người lấy chỗ của bạn, là người biết dùng AI.", lines=["NGƯỜI LẤY CHỖ BẠN", "LÀ NGƯỜI", "BIẾT DÙNG AI"], colors=[WHITE, GREY, RED], hit=True, vis="seat", color="green", trans=("wipe", .35, 1))

# --- G. Punchline ---
add("Người bình thường, không vô dụng vì AI quá giỏi.", lines=["NGƯỜI BÌNH THƯỜNG", "KHÔNG VÔ DỤNG", "VÌ AI QUÁ GIỎI"], colors=[WHITE, YELLOW, WHITE], color="green", trans=("blur", .40, 1))
add("Họ vô dụng, khi họ ngừng học.", lines=["HỌ VÔ DỤNG", "KHI NGỪNG HỌC"], colors=[RED, WHITE], hit=True, shake=2, vis="sleep", color="blue", trans=("glitch", .25, 1))
add("Bây giờ, chỉ còn hai lựa chọn.", lines=["CHỈ CÒN", "2 LỰA CHỌN"], colors=[WHITE, YELLOW], vis="choices", vis_args=dict(focus=None), color="gold", trans=("zoom", .30, 1))
add("Một: học cách dùng AI.", lines=["1.", "HỌC CÁCH", "DÙNG AI"], colors=[GREEN, WHITE, GREEN], vis="choices", vis_args=dict(focus=1), color="green", trans=("whip", .25, 1))
add("Hai: đứng yên, và bị người khác vượt qua.", lines=["2.", "ĐỨNG YÊN", "VÀ BỊ VƯỢT QUA"], colors=[RED, WHITE, RED], vis="choices", vis_args=dict(focus=2), color="red", trans=("whip", .25, -1))

# --- H. Call to action ---
add("Vậy, bạn nghĩ sao?", lines=["VẬY BẠN", "NGHĨ SAO?"], colors=[WHITE, YELLOW], color="cyan", trans=("iris", .50, 1))
add("Bạn sẽ cạnh tranh với AI…", lines=["BẠN CẠNH TRANH", "VỚI AI…"], colors=[WHITE, YELLOW], vis="versus", vis_args=dict(kind="person_robot"), color="red", trans=("whip", .25, 1))
add("hay với những người biết dùng AI?", lines=["HAY VỚI NGƯỜI", "BIẾT DÙNG AI?"], colors=[WHITE, RED], vis="versus", vis_args=dict(kind="person_group"), color="green", trans=("whip", .25, -1))
add("Comment nghề của bạn bên dưới.", lines=["COMMENT NGHỀ", "CỦA BẠN ↓"], colors=[WHITE, YELLOW], vis="comments", color="cyan", trans=("zoom", .28, 1))
add("Theo dõi để xem tập tiếp theo: bằng đại học, còn đáng tiền không?", lines=["TẬP 2:", "BẰNG ĐẠI HỌC", "CÒN ĐÁNG TIỀN?"], colors=[GREY, WHITE, YELLOW], start=120, vis="next", color="gold", trans=("blur", .45, 1))
