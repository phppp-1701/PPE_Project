"""Xem và phân loại các báo thừa kính, ủng của C6-ft (có dò lại vùng người) trên tập test 1.630 ảnh (sau duyệt mù),
ở ngưỡng conf vận hành (kính 0,15, ủng 0,15). Chỉ để PHÂN TÍCH LỖI: kết quả không dùng để sửa nhãn hay chấm lại (thêm nhãn
chỉ ở chỗ mô hình đoán sẽ làm điểm tăng giả).

Danh sách báo thừa: outputs/results/ssrc_revision/fp_goggles_boots.json (sinh bởi phân tích sau duyệt mù 30/11/2026).
Hộp đỏ = dự đoán; hộp xanh = nhãn cùng lớp chồng một phần (IoU 0,1-0,5, tức lỗi lệch hộp), nếu có.
Người xem chọn: that (đúng là đồ bảo hộ, nhãn thiếu), thuong (kính/giày thường), khac (vật khác), lech (trùng vật đã có
nhãn, hộp lệch), khong_ro. Ghi data/ppe6/review/test_fp_review.json.

Chạy: python scripts/11_view_false_positives.py  rồi mở http://127.0.0.1:8767
"""
import io
import json
import os
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "data" / "ppe6" / "c5" / "eval" / "test"
SRC = ROOT / "outputs" / "results" / "ssrc_revision" / "fp_goggles_boots.json"
OUT = ROOT / "data" / "ppe6" / "review" / "test_fp_review.json"
NAMES = {4: "Kính bảo hộ", 5: "Ủng bảo hộ"}
CATS = ("that", "thuong", "khac", "lech", "khong_ro")
LOCK = threading.Lock()
CACHE = {}
ITEMS = sorted(json.loads(SRC.read_text(encoding="utf-8")), key=lambda x: (x["cls"], -x["conf"]))
BY_ID = {it["id"]: it for it in ITEMS}


def load_out():
    if OUT.exists():
        return json.loads(OUT.read_text(encoding="utf-8"))
    return {"note": "phân loại báo thừa kính/ủng, chỉ để phân tích lỗi, không dùng sửa nhãn", "items": {}}


def save_out(d):
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, OUT)


def image(f):
    if f not in CACHE:
        if len(CACHE) > 8:
            CACHE.pop(next(iter(CACHE)))
        CACHE[f] = ImageOps.exif_transpose(Image.open(EVAL / "images" / f)).convert("RGB")
    return CACHE[f]


def crop_jpeg(it, wide):
    im = image(it["file"])
    W, H = im.size
    x0, y0, x1, y1 = it["box"]
    bw, bh = (x1 - x0) * W, (y1 - y0) * H
    cx, cy = (x0 + x1) / 2 * W, (y0 + y1) / 2 * H
    side = max(max(bw, bh) * (8 if wide else 3.2), 600 if wide else 160)
    a, b = max(0, cx - side / 2), max(0, cy - side / 2)
    c, d = min(W, cx + side / 2), min(H, cy + side / 2)
    cr = im.crop((int(a), int(b), int(c), int(d)))
    s = (900 if wide else 720) / max(cr.size)
    cr = cr.resize((max(1, round(cr.width * s)), max(1, round(cr.height * s))), Image.LANCZOS)
    dr = ImageDraw.Draw(cr)

    def rect(bx, col):
        dr.rectangle([(bx[0] * W - a) * s - 3, (bx[1] * H - b) * s - 3, (bx[2] * W - a) * s + 3, (bx[3] * H - b) * s + 3],
                     outline=col, width=3)
    if it.get("gt_box"):
        rect(it["gt_box"], (40, 200, 60))
    rect(it["box"], (230, 30, 30))
    buf = io.BytesIO()
    cr.save(buf, "JPEG", quality=90)
    return buf.getvalue()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype, code=200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=3600" if ctype == "image/jpeg" else "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            return self.send(PAGE.encode("utf-8"), "text/html; charset=utf-8")
        if u.path == "/api/list":
            with LOCK:
                d = load_out()
            out = [dict(id=it["id"], cls=it["cls"], name=NAMES[it["cls"]], conf=it["conf"], lech=it["iou_gt"] >= 0.1,
                        saved=d["items"].get(it["id"], {}).get("cat")) for it in ITEMS]
            return self.send(json.dumps(out, ensure_ascii=False).encode("utf-8"), "application/json")
        if u.path == "/crop":
            q = parse_qs(u.query)
            it = BY_ID.get(q.get("id", [""])[0])
            if not it:
                return self.send(b"not found", "text/plain", 404)
            return self.send(crop_jpeg(it, q.get("wide", ["0"])[0] == "1"), "image/jpeg")
        self.send(b"not found", "text/plain", 404)

    def do_POST(self):
        if self.path != "/api/save":
            return self.send(b"not found", "text/plain", 404)
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8"))
        it = BY_ID.get(req.get("id"))
        cat = req.get("cat")
        who = str(req.get("reviewer", "")).strip()
        if not it or cat not in CATS or not who:
            return self.send(b'{"ok":false}', "application/json", 400)
        with LOCK:
            d = load_out()
            d["items"][it["id"]] = dict(file=it["file"], cls=it["cls"], conf=it["conf"], iou_gt=it["iou_gt"], cat=cat,
                                        reviewer=who, time=datetime.now().isoformat(timespec="seconds"))
            save_out(d)
        return self.send(b'{"ok":true}', "application/json")


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Báo thừa kính, ủng</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#f4f4f2;--panel:#fff;--ink:#1d1d1b;--mute:#6b6b66;--line:#d8d8d2;--ok:#2ca02c;--bad:#d62728}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--ink);display:flex;height:100vh}
#side{width:340px;padding:14px;overflow:auto;background:var(--panel);border-right:1px solid var(--line)}
#main{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;padding:12px;overflow:auto}
h1{font-size:16px;margin:0 0 8px}h2{font-size:13px;margin:14px 0 6px;color:var(--mute);text-transform:uppercase;letter-spacing:.04em}
button{font:inherit;padding:8px 12px;border:1px solid var(--line);background:#fafaf8;border-radius:6px;cursor:pointer}
.big{padding:10px 12px}input{font:inherit;padding:5px;border:1px solid var(--line);border-radius:6px;width:100%}
#bar{height:6px;background:#eee;border-radius:3px;overflow:hidden}#bar div{height:100%;background:var(--ok)}
.k{font:12px monospace;background:#eee;border-radius:4px;padding:0 4px}#cls{font-size:20px;font-weight:600}
img{max-width:100%;max-height:64vh;background:#222;border-radius:4px}small{color:var(--mute)}ul{padding-left:18px;margin:4px 0}#msg{color:var(--bad);min-height:20px}
.row{display:flex;gap:6px;flex-wrap:wrap;justify-content:center}
</style></head><body>
<div id="side">
<h1>Báo thừa kính, ủng</h1>
<div id="bar"><div id="barf" style="width:0"></div></div><div id="prog"></div>
<h2>Người xem</h2><input id="who" placeholder="Tên của bạn (bắt buộc)">
<h2>Hộp màu</h2><ul><li><b style="color:#e61e1e">Đỏ</b>: mô hình đoán có vật ở đây nhưng không khớp nhãn nào.</li>
<li><b style="color:#28c83c">Xanh</b> (nếu có): nhãn cùng loại nằm chồng một phần, tức có thể chỉ là hộp lệch.</li></ul>
<h2>Chọn</h2>
<ul><li><span class="k">1</span> Đúng là đồ bảo hộ, nhãn bị thiếu</li>
<li><span class="k">2</span> Kính thường / giày thường (không phải đồ bảo hộ)</li>
<li><span class="k">3</span> Vật khác (tay, dụng cụ, nền, quần áo…)</li>
<li><span class="k">4</span> Cùng vật đã có nhãn, chỉ lệch hộp hoặc trùng hộp</li>
<li><span class="k">5</span> Không rõ</li>
<li><span class="k">W</span> xem rộng; <span class="k">←</span> <span class="k">→</span>; <span class="k">U</span> hộp chưa xem</li></ul>
<small>Chỉ để phân tích lỗi, không dùng sửa nhãn hay chấm lại. Lưu vào data/ppe6/review/test_fp_review.json.</small>
</div>
<div id="main">
<div id="cls"></div><img id="im" alt="">
<div class="row"><button class="big" id="c1">1 · Đồ bảo hộ thật, nhãn thiếu</button><button class="big" id="c2">2 · Kính/giày thường</button>
<button class="big" id="c3">3 · Vật khác</button><button class="big" id="c4">4 · Lệch / trùng hộp</button><button class="big" id="c5">5 · Không rõ</button></div>
<div class="row"><button id="prev">← Trước</button><button id="wide">W · Xem rộng</button><button id="next">Sau →</button><button id="todo">U · Chưa xem</button></div>
<div id="msg"></div><small id="st"></small>
</div>
<script>
let items=[],idx=0,wide=false;const $=id=>document.getElementById(id);
const CATS=['that','thuong','khac','lech','khong_ro'],LAB={that:'Đồ bảo hộ thật, nhãn thiếu',thuong:'Kính/giày thường',khac:'Vật khác',lech:'Lệch / trùng hộp',khong_ro:'Không rõ'};
try{$('who').value=localStorage.getItem('who3')||''}catch(e){}
$('who').oninput=e=>{try{localStorage.setItem('who3',e.target.value)}catch(_){}};
function show(i){idx=Math.max(0,Math.min(items.length-1,i));const it=items[idx];
$('cls').textContent=it.name+' · độ tin cậy '+it.conf.toFixed(2)+(it.lech?' · có nhãn chồng một phần':'');
$('im').src='/crop?id='+encodeURIComponent(it.id)+'&wide='+(wide?1:0);$('msg').textContent='';
$('st').textContent=it.saved?('Đã chọn: '+LAB[it.saved]):'Chưa xem';const done=items.filter(x=>x.saved).length;
$('prog').textContent=done+'/'+items.length+' hộp đã xem · đang xem hộp '+(idx+1);$('barf').style.width=(100*done/items.length)+'%';
for(let k=1;k<=3;k++){const n=idx+k;if(n<items.length){const p=new Image();p.src='/crop?id='+encodeURIComponent(items[n].id)+'&wide=0'}}}
function nextTodo(){for(let k=1;k<=items.length;k++){const j=(idx+k)%items.length;if(!items[j].saved){wide=false;show(j);return}}show(idx);$('msg').textContent='Đã xem hết.'}
async function pick(n){const who=$('who').value.trim();if(!who){$('msg').textContent='Nhập tên trước.';return}const it=items[idx];
const r=await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:it.id,cat:CATS[n],reviewer:who})});
if(!r.ok){$('msg').textContent='Lưu lỗi, thử lại.';return}it.saved=CATS[n];nextTodo()}
[1,2,3,4,5].forEach(n=>$('c'+n).onclick=()=>pick(n-1));
$('prev').onclick=()=>{wide=false;show(idx-1)};$('next').onclick=()=>{wide=false;show(idx+1)};$('todo').onclick=nextTodo;$('wide').onclick=()=>{wide=!wide;show(idx)};
window.onkeydown=e=>{if(e.target.tagName==='INPUT')return;if(e.key>='1'&&e.key<='5')pick(+e.key-1);
else if(e.key==='ArrowLeft'){wide=false;show(idx-1)}else if(e.key==='ArrowRight'){wide=false;show(idx+1)}else if(e.key==='w'||e.key==='W'){wide=!wide;show(idx)}else if(e.key==='u'||e.key==='U')nextTodo()};
fetch('/api/list').then(r=>r.json()).then(d=>{items=d;const j=items.findIndex(x=>!x.saved);show(j<0?0:j)});
</script></body></html>"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8767
    print(f"{len(ITEMS)} báo thừa. Mở http://127.0.0.1:{port}  (Ctrl+C để tắt). Lưu vào {OUT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    main()
