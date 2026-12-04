"""Duyệt mù nhãn găng, kính, ủng của tập test 1.630 ảnh (người duyệt, 30/11/2026).

Trang hiện lần lượt MỌI hộp găng (3), kính (4), ủng (5) của tập test (nhãn máy 03z trong data/ppe6/c5/eval/test/labels
và nhãn của người ở data/ppe6/review/test_goggles_boots_human.json), xáo trộn theo seed cố định. Trang KHÔNG đọc dự đoán
của mô hình, nên quyết định không phụ thuộc mô hình đúng hay sai. Mỗi hộp người duyệt chọn:
  ro        – nhìn rõ đúng là vật đó: giữ nhãn;
  qua_kho   – quá nhỏ, quá mờ, mắt người không chắc: thành vùng bỏ qua khi chấm (như eval_ignore);
  khong_phai – không phải vật đó (nhãn sai): xóa nhãn khi chấm.
Không sửa file nhãn nào; quyết định ghi vào data/ppe6/review/test_blind_review.json, bộ chấm đọc file này.

Chạy (từ thư mục gốc project, .venv):
    python scripts/10_review_test_labels_blind.py
rồi mở http://127.0.0.1:8766 . Tắt và chạy lại thì làm tiếp từ chỗ cũ.
"""
import io
import json
import os
import random
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "data" / "ppe6" / "c5" / "eval" / "test"
HUMAN = ROOT / "data" / "ppe6" / "review" / "test_goggles_boots_human.json"
OUT = ROOT / "data" / "ppe6" / "review" / "test_blind_review.json"
NAMES = {3: "Găng tay", 4: "Kính bảo hộ", 5: "Ủng bảo hộ"}
LOCK = threading.Lock()
CACHE = {}


def build_items():
    files = json.loads((ROOT / "data" / "ppe6" / "c5" / "eval" / "files.json").read_text(encoding="utf-8"))["test"]
    ppe4 = {p.name for p in (ROOT / "data" / "ppe4" / "dataset" / "images" / "test").iterdir()}
    new = set(files["new_class_files"])
    union = (set(files["all"]) & ppe4) | new
    human = json.loads(HUMAN.read_text(encoding="utf-8"))["images"]
    items = []
    for f in sorted(union):
        p = EVAL / "labels" / (Path(f).stem + ".txt")
        lines = [l.split() for l in p.read_text(encoding="utf-8").split("\n") if l.strip()] if p.exists() else []
        for k, v in enumerate(lines):
            c = int(v[0])
            if c in NAMES:
                items.append(dict(id=f"m|{f}|{k}", file=f, cls=c, box=[float(x) for x in v[1:5]], src="may"))
        for k, b in enumerate((human.get(f) or {}).get("boxes", [])):
            if not b["unclear"]:
                items.append(dict(id=f"h|{f}|{k}", file=f, cls=b["cls"], box=[b["cx"], b["cy"], b["w"], b["h"]], src="nguoi"))
    random.Random(20261130).shuffle(items)
    return items


ITEMS = build_items()
BY_ID = {it["id"]: it for it in ITEMS}


def load_out():
    if OUT.exists():
        return json.loads(OUT.read_text(encoding="utf-8"))
    return {"note": "duyệt mù nhãn găng/kính/ủng tập test; ro = giữ, qua_kho = vùng bỏ qua, khong_phai = xóa nhãn",
            "items": {}}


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
    cx, cy, w, h = it["box"]
    bw, bh = w * W, h * H
    side = max(bw, bh) * (8 if wide else 3.2)
    side = max(side, 160 if not wide else 600)
    x0, y0 = max(0, cx * W - side / 2), max(0, cy * H - side / 2)
    x1, y1 = min(W, cx * W + side / 2), min(H, cy * H + side / 2)
    c = im.crop((int(x0), int(y0), int(x1), int(y1)))
    s = (720 if not wide else 900) / max(c.size)
    c = c.resize((max(1, round(c.width * s)), max(1, round(c.height * s))), Image.LANCZOS)
    d = ImageDraw.Draw(c)
    bx0, by0 = (cx * W - bw / 2 - x0) * s, (cy * H - bh / 2 - y0) * s
    bx1, by1 = (cx * W + bw / 2 - x0) * s, (cy * H + bh / 2 - y0) * s
    d.rectangle([bx0 - 3, by0 - 3, bx1 + 3, by1 + 3], outline=(255, 230, 0), width=3)
    buf = io.BytesIO()
    c.save(buf, "JPEG", quality=90)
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
            out = [dict(id=it["id"], cls=it["cls"], name=NAMES[it["cls"]], file=it["file"],
                        saved=d["items"].get(it["id"], {}).get("decision")) for it in ITEMS]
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
        dec = req.get("decision")
        who = str(req.get("reviewer", "")).strip()
        if not it or dec not in ("ro", "qua_kho", "khong_phai") or not who:
            return self.send(b'{"ok":false}', "application/json", 400)
        with LOCK:
            d = load_out()
            d["items"][it["id"]] = dict(file=it["file"], cls=it["cls"], box=it["box"], src=it["src"], decision=dec,
                                        reviewer=who, time=datetime.now().isoformat(timespec="seconds"))
            save_out(d)
        return self.send(b'{"ok":true}', "application/json")


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Duyệt mù nhãn</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#f4f4f2;--panel:#fff;--ink:#1d1d1b;--mute:#6b6b66;--line:#d8d8d2;--ok:#2ca02c;--warn:#c98a00;--bad:#d62728}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--ink);display:flex;height:100vh}
#side{width:340px;padding:14px;overflow:auto;background:var(--panel);border-right:1px solid var(--line)}
#main{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;padding:12px;overflow:auto}
h1{font-size:16px;margin:0 0 8px}h2{font-size:13px;margin:14px 0 6px;color:var(--mute);text-transform:uppercase;letter-spacing:.04em}
button{font:inherit;padding:8px 12px;border:1px solid var(--line);background:#fafaf8;border-radius:6px;cursor:pointer}
.big{font-size:16px;padding:12px 16px;min-width:180px}.ok{border-color:var(--ok)}.warn{border-color:var(--warn)}.bad{border-color:var(--bad)}
input{font:inherit;padding:5px;border:1px solid var(--line);border-radius:6px;width:100%}
#bar{height:6px;background:#eee;border-radius:3px;overflow:hidden}#bar div{height:100%;background:var(--ok)}
.k{font:12px monospace;background:#eee;border-radius:4px;padding:0 4px}#cls{font-size:22px;font-weight:600}
img{max-width:100%;max-height:68vh;background:#222;border-radius:4px}small{color:var(--mute)}ul{padding-left:18px;margin:4px 0}#msg{color:var(--bad);min-height:20px}
</style></head><body>
<div id="side">
<h1>Duyệt mù nhãn găng, kính, ủng</h1>
<div id="bar"><div id="barf" style="width:0"></div></div><div id="prog"></div>
<h2>Người duyệt</h2><input id="who" placeholder="Tên của bạn (bắt buộc)">
<h2>Cách chọn</h2>
<ul><li><span class="k">1</span> <b>Rõ</b>: nhìn ra đúng là vật ghi ở trên (hộp vàng). Giữ nhãn.</li>
<li><span class="k">2</span> <b>Quá khó</b>: quá nhỏ, quá mờ, bị che, mắt người không chắc. Thành vùng bỏ qua khi chấm.</li>
<li><span class="k">3</span> <b>Không phải vật này</b>: nhìn rõ là không phải (vd tay trần, giày thể thao, kính cận). Xóa nhãn.</li>
<li><span class="k">W</span> xem rộng hơn; <span class="k">←</span> <span class="k">→</span> lùi, tiến; <span class="k">U</span> nhảy tới hộp chưa duyệt.</li></ul>
<h2>Quy tắc</h2>
<ul><li><b>Găng</b>: bàn tay đeo găng (màu khác hẳn da). Tay trần, ống tay áo, dụng cụ: không phải.</li>
<li><b>Kính bảo hộ</b>: đang đeo trên mắt, tròng ôm mặt/tấm chắn bên, gọng dày kiểu an toàn, kính kín. Kính cận, kính râm thời trang, kính đẩy lên đầu: không phải.</li>
<li><b>Ủng</b>: chỉ nhìn chính chiếc giày. Ủng cao su, giày công trình cổ cao đế dày, mũi to cứng. Giày thể thao, giày tây, dép: không phải.</li></ul>
<small>Trang không biết mô hình đoán đúng hay sai. Lưu vào data/ppe6/review/test_blind_review.json; không sửa file nhãn.</small>
</div>
<div id="main">
<div id="cls"></div><img id="im" alt="">
<div><button class="big ok" id="b1">1 · Rõ</button> <button class="big warn" id="b2">2 · Quá khó</button> <button class="big bad" id="b3">3 · Không phải vật này</button></div>
<div><button id="prev">← Trước</button> <button id="wide">W · Xem rộng</button> <button id="next">Sau →</button> <button id="todo">U · Chưa duyệt</button></div>
<div id="msg"></div><small id="st"></small>
</div>
<script>
let items=[],idx=0,wide=false;
const $=id=>document.getElementById(id);
try{$('who').value=localStorage.getItem('who2')||''}catch(e){}
$('who').oninput=e=>{try{localStorage.setItem('who2',e.target.value)}catch(_){}};
const LAB={ro:'Rõ',qua_kho:'Quá khó',khong_phai:'Không phải vật này'};
function show(i){idx=Math.max(0,Math.min(items.length-1,i));const it=items[idx];$('cls').textContent=it.name;
$('im').src='/crop?id='+encodeURIComponent(it.id)+'&wide='+(wide?1:0);$('msg').textContent='';
$('st').textContent=it.saved?('Đã chọn: '+LAB[it.saved]):'Chưa duyệt';const done=items.filter(x=>x.saved).length;
$('prog').textContent=done+'/'+items.length+' hộp đã duyệt · đang xem hộp '+(idx+1);$('barf').style.width=(100*done/items.length)+'%';
for(let k=1;k<=3;k++){const n=idx+k;if(n<items.length){const p=new Image();p.src='/crop?id='+encodeURIComponent(items[n].id)+'&wide=0'}}}
function nextTodo(){for(let k=1;k<=items.length;k++){const j=(idx+k)%items.length;if(!items[j].saved){wide=false;show(j);return}}show(idx);$('msg').textContent='Đã duyệt hết.'}
async function decide(dec){const who=$('who').value.trim();if(!who){$('msg').textContent='Nhập tên người duyệt trước.';return}
const it=items[idx];const r=await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:it.id,decision:dec,reviewer:who})});
if(!r.ok){$('msg').textContent='Lưu lỗi, thử lại.';return}it.saved=dec;nextTodo()}
$('b1').onclick=()=>decide('ro');$('b2').onclick=()=>decide('qua_kho');$('b3').onclick=()=>decide('khong_phai');
$('prev').onclick=()=>{wide=false;show(idx-1)};$('next').onclick=()=>{wide=false;show(idx+1)};$('todo').onclick=nextTodo;$('wide').onclick=()=>{wide=!wide;show(idx)};
window.onkeydown=e=>{if(e.target.tagName==='INPUT')return;if(e.key==='1')decide('ro');else if(e.key==='2')decide('qua_kho');else if(e.key==='3')decide('khong_phai');
else if(e.key==='ArrowLeft'){wide=false;show(idx-1)}else if(e.key==='ArrowRight'){wide=false;show(idx+1)}else if(e.key==='w'||e.key==='W'){wide=!wide;show(idx)}else if(e.key==='u'||e.key==='U')nextTodo()};
fetch('/api/list').then(r=>r.json()).then(d=>{items=d;const j=items.findIndex(x=>!x.saved);show(j<0?0:j)});
</script></body></html>"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
    c = {}
    for it in ITEMS:
        c[NAMES[it["cls"]]] = c.get(NAMES[it["cls"]], 0) + 1
    print(f"{len(ITEMS)} hộp cần duyệt {c}. Mở http://127.0.0.1:{port}  (Ctrl+C để tắt). Lưu vào {OUT}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    main()
