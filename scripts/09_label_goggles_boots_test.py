"""Trang gán nhãn của người: vẽ hộp kính (goggles) và ủng (boots) cho ảnh test chưa có nhãn hai lớp này.

Tập test C5 (data/ppe6/c5/eval/test) có 1.630 ảnh; 981 ảnh `new_class_files` đã có đủ 6 lớp, 649 ảnh còn lại (ảnh ppe4
test) chỉ có nhãn người, mũ, áo, găng. Gán thêm kính, ủng cho 649 ảnh này thì cả tập test chấm được đủ 6 lớp.

Đây là nhãn của người (không phải nhãn máy): trang không đề xuất hộp nào, chỉ hiện hộp người có sẵn để dễ nhìn.
Quy tắc: docs/annotation_rules.md (kính định nghĩa 2, ủng định nghĩa 3). Hộp "không rõ" thành vùng bỏ qua khi chấm
(như eval_ignore), không tính đúng, không tính sai.

Chạy (từ thư mục gốc project, .venv):
    python scripts/09_label_goggles_boots_test.py
rồi mở http://127.0.0.1:8765 . Mỗi lần bấm Lưu ghi ngay vào
data/ppe6/review/test_goggles_boots_human.json (không sửa nhãn test hiện có). Tắt và chạy lại thì làm tiếp từ chỗ cũ.
"""
import io
import json
import os
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "data" / "ppe6" / "c5" / "eval" / "test"
OUT = ROOT / "data" / "ppe6" / "review" / "test_goggles_boots_human.json"
MAX_SIDE = 2000
LOCK = threading.Lock()


def todo_files():
    files = json.loads((ROOT / "data" / "ppe6" / "c5" / "eval" / "files.json").read_text(encoding="utf-8"))["test"]
    ppe4 = {p.name for p in (ROOT / "data" / "ppe4" / "dataset" / "images" / "test").iterdir()}
    return sorted((set(files["all"]) & ppe4) - set(files["new_class_files"]))


def context_boxes(f):
    p = EVAL / "labels" / (Path(f).stem + ".txt")
    out = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").split("\n"):
            v = line.split()
            if len(v) == 5:
                out.append([int(v[0])] + [float(x) for x in v[1:]])
    return out


def load_out():
    if OUT.exists():
        return json.loads(OUT.read_text(encoding="utf-8"))
    return {"note": "nhãn của người, vẽ trên trang 09_label_goggles_boots_test.py; cls 4 kính, 5 ủng; unclear = vùng bỏ qua",
            "images": {}}


def save_out(d):
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, OUT)


FILES = todo_files()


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
        if self.path == "/":
            return self.send(PAGE.encode("utf-8"), "text/html; charset=utf-8")
        if self.path == "/api/list":
            with LOCK:
                d = load_out()
            items = [dict(file=f, ctx=context_boxes(f), saved=d["images"].get(f)) for f in FILES]
            return self.send(json.dumps(items, ensure_ascii=False).encode("utf-8"), "application/json")
        if self.path.startswith("/img/"):
            f = unquote(self.path[5:])
            if f not in FILES:
                return self.send(b"not found", "text/plain", 404)
            im = ImageOps.exif_transpose(Image.open(EVAL / "images" / f)).convert("RGB")
            s = min(1.0, MAX_SIDE / max(im.size))
            if s < 1:
                im = im.resize((round(im.width * s), round(im.height * s)))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=90)
            return self.send(buf.getvalue(), "image/jpeg")
        self.send(b"not found", "text/plain", 404)

    def do_POST(self):
        if self.path != "/api/save":
            return self.send(b"not found", "text/plain", 404)
        n = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(n).decode("utf-8"))
        f = req.get("file")
        if f not in FILES or not str(req.get("reviewer", "")).strip():
            return self.send(b'{"ok":false}', "application/json", 400)
        boxes = []
        for b in req.get("boxes", []):
            if int(b["cls"]) in (4, 5):
                boxes.append(dict(cls=int(b["cls"]), unclear=bool(b.get("unclear")),
                                  cx=round(float(b["cx"]), 6), cy=round(float(b["cy"]), 6),
                                  w=round(float(b["w"]), 6), h=round(float(b["h"]), 6)))
        with LOCK:
            d = load_out()
            d["images"][f] = dict(reviewer=str(req["reviewer"]).strip(), time=datetime.now().isoformat(timespec="seconds"),
                                  boxes=boxes, skip=bool(req.get("skip")))
            save_out(d)
            done = len(d["images"])
        return self.send(json.dumps(dict(ok=True, done=done)).encode("utf-8"), "application/json")


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Gán nhãn kính, ủng</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#f4f4f2;--panel:#fff;--ink:#1d1d1b;--mute:#6b6b66;--line:#d8d8d2;--g:#1f77b4;--b:#d62728;--u:#8c8c8c;--ok:#2ca02c}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--ink);display:flex;height:100vh}
#side{width:330px;padding:14px;overflow:auto;background:var(--panel);border-right:1px solid var(--line)}
#main{flex:1;position:relative;overflow:hidden;background:#222}
canvas{position:absolute;left:0;top:0}
h1{font-size:16px;margin:0 0 8px}h2{font-size:13px;margin:14px 0 6px;color:var(--mute);text-transform:uppercase;letter-spacing:.04em}
button{font:inherit;padding:6px 10px;border:1px solid var(--line);background:#fafaf8;border-radius:6px;cursor:pointer}
button.on{outline:2px solid var(--ink)}button.primary{background:var(--ink);color:#fff;border-color:var(--ink)}
.row{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}.k{font:12px monospace;background:#eee;border-radius:4px;padding:0 4px}
input{font:inherit;padding:5px;border:1px solid var(--line);border-radius:6px;width:100%}
#bar{height:6px;background:#eee;border-radius:3px;overflow:hidden}#bar div{height:100%;background:var(--ok)}
.sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:middle}
small{color:var(--mute)}ul{padding-left:18px;margin:4px 0}#msg{min-height:20px;color:var(--b)}
</style></head><body>
<div id="side">
<h1>Gán nhãn kính, ủng (tập test)</h1>
<div id="bar"><div id="barf" style="width:0"></div></div><div><span id="prog"></span></div>
<h2>Người gán</h2><input id="who" placeholder="Tên của bạn (bắt buộc)">
<h2>Ảnh</h2><div id="fname" style="word-break:break-all"></div><div id="state"></div>
<div class="row"><button id="prev">← Trước</button><button id="next">Sau →</button><button id="todo">Ảnh chưa làm</button></div>
<h2>Loại hộp đang vẽ</h2>
<div class="row" id="modes"></div>
<div class="row"><button class="primary" id="save">Lưu và sang ảnh sau (Enter)</button></div>
<div class="row"><button id="skip">Ảnh hỏng / không dùng được</button><button id="ctx">Ẩn/hiện hộp người (H)</button></div>
<div id="msg"></div>
<h2>Thao tác</h2>
<ul><li>Kéo chuột trái để vẽ hộp. Bấm vào hộp rồi <span class="k">Delete</span> để xóa, <span class="k">Z</span> xóa hộp vừa vẽ.</li>
<li>Lăn chuột để phóng to; giữ <span class="k">Space</span> hoặc chuột phải rồi kéo để di chuyển; <span class="k">F</span> vừa khung.</li>
<li><span class="k">1</span>–<span class="k">4</span> chọn loại hộp. Ảnh không có kính, ủng: không vẽ gì, bấm Lưu.</li></ul>
<h2>Quy tắc (docs/annotation_rules.md)</h2>
<ul><li><b>Kính</b>: kính bảo hộ <b>đang đeo trên mắt</b>, có ít nhất một dấu hiệu: tròng ôm mặt hoặc tấm chắn bên, gọng dày kiểu kính an toàn, tròng vàng/đỏ phòng thí nghiệm, kính kín kiểu goggle. Không tính kính cận, kính râm thời trang, kính cầm tay, treo áo, đẩy lên đầu. Kính tối không phân biệt được với kính râm: <i>không rõ</i>.</li>
<li><b>Ủng</b>: chỉ nhìn chính chiếc giày, không xét trang phục hay nơi làm việc. Có: ủng cao su/nhựa cổ cao; giày công trình cổ tới mắt cá, đế dày gai rõ, thân dày cứng; mũi to cứng có bọc. Không: giày thể thao, giày tây, giày da đế mỏng, dép, sandal, giày vải, bốt thời trang. <i>Không rõ</i>: giày da thấp cổ đế hơi dày, bị ống quần che cổ hoặc đế, tối, mờ, quá nhỏ.</li>
<li>Mỗi chiếc giày một hộp, bao sát phần nhìn thấy. Mỗi chiếc kính một hộp.</li></ul>
<small>Lưu vào data/ppe6/review/test_goggles_boots_human.json. Không sửa nhãn test hiện có.</small>
</div>
<div id="main"><canvas id="cv"></canvas></div>
<script>
const MODES=[{cls:4,unclear:false,name:"Kính",col:"#1f77b4",key:"1"},{cls:5,unclear:false,name:"Ủng",col:"#d62728",key:"2"},
{cls:4,unclear:true,name:"Kính không rõ",col:"#7fb3d9",key:"3"},{cls:5,unclear:true,name:"Ủng không rõ",col:"#eb9394",key:"4"}];
let items=[],idx=0,img=new Image(),boxes=[],mode=0,sel=-1,showCtx=true,view={s:1,x:0,y:0},drag=null,space=false;
const cv=document.getElementById('cv'),cx=cv.getContext('2d'),main=document.getElementById('main');
try{document.getElementById('who').value=localStorage.getItem('who')||''}catch(e){}
document.getElementById('who').oninput=e=>{try{localStorage.setItem('who',e.target.value)}catch(_){}};
const mdiv=document.getElementById('modes');
MODES.forEach((m,i)=>{const b=document.createElement('button');b.innerHTML=`<span class="sw" style="background:${m.col}"></span>${m.name} <span class="k">${m.key}</span>`;b.onclick=()=>setMode(i);b.id='m'+i;mdiv.appendChild(b)});
function setMode(i){mode=i;MODES.forEach((_,j)=>document.getElementById('m'+j).classList.toggle('on',j===i))}
setMode(0);
function colOf(b){return MODES.find(m=>m.cls===b.cls&&m.unclear===!!b.unclear).col}
function resize(){cv.width=main.clientWidth;cv.height=main.clientHeight;draw()}
window.onresize=resize;
function fit(){if(!img.width)return;const s=Math.min(cv.width/img.width,cv.height/img.height);view={s,x:(cv.width-img.width*s)/2,y:(cv.height-img.height*s)/2};draw()}
function toImg(px,py){return[(px-view.x)/view.s/img.width,(py-view.y)/view.s/img.height]}
function toScr(nx,ny){return[nx*img.width*view.s+view.x,ny*img.height*view.s+view.y]}
function rectOf(b){const[x1,y1]=toScr(b.cx-b.w/2,b.cy-b.h/2),[x2,y2]=toScr(b.cx+b.w/2,b.cy+b.h/2);return[x1,y1,x2-x1,y2-y1]}
function draw(){cx.clearRect(0,0,cv.width,cv.height);if(!img.width)return;
cx.drawImage(img,view.x,view.y,img.width*view.s,img.height*view.s);
if(showCtx)for(const c of items[idx].ctx){if(c[0]!==0)continue;const r=rectOf({cx:c[1],cy:c[2],w:c[3],h:c[4]});cx.setLineDash([]);cx.strokeStyle='rgba(0,0,0,.55)';cx.lineWidth=3;cx.strokeRect(...r);cx.strokeStyle='#fff';cx.setLineDash([7,5]);cx.lineWidth=1.5;cx.strokeRect(...r)}
cx.setLineDash([]);boxes.forEach((b,i)=>{const r=rectOf(b);cx.lineWidth=i===sel?4:2.5;cx.strokeStyle=colOf(b);cx.strokeRect(...r);
cx.fillStyle=colOf(b);const t=MODES.find(m=>m.cls===b.cls&&m.unclear===!!b.unclear).name;cx.font='13px system-ui';const w=cx.measureText(t).width+8;cx.fillRect(r[0],r[1]-18,w,18);cx.fillStyle='#fff';cx.fillText(t,r[0]+4,r[1]-5)});
if(drag&&drag.kind==='box'){cx.strokeStyle=MODES[mode].col;cx.lineWidth=2;cx.setLineDash([4,3]);cx.strokeRect(drag.x0,drag.y0,drag.x1-drag.x0,drag.y1-drag.y0);cx.setLineDash([])}}
function status(){const done=items.filter(i=>i.saved).length;document.getElementById('prog').textContent=`${done}/${items.length} ảnh đã lưu · đang xem ảnh ${idx+1}`;
document.getElementById('barf').style.width=(100*done/items.length)+'%';const it=items[idx];document.getElementById('fname').textContent=it.file;
document.getElementById('state').innerHTML=it.saved?`<span style="color:var(--ok)">Đã lưu</span> (${it.saved.reviewer}, ${it.saved.time}${it.saved.skip?', ảnh hỏng':''})`:'<span style="color:var(--mute)">Chưa lưu</span>'}
function load(i){idx=Math.max(0,Math.min(items.length-1,i));const it=items[idx];boxes=it.saved?JSON.parse(JSON.stringify(it.saved.boxes)):[];sel=-1;
document.getElementById('msg').textContent='';status();img=new Image();img.onload=()=>{fit()};img.src='/img/'+encodeURIComponent(it.file)}
async function save(skip){const who=document.getElementById('who').value.trim();if(!who){document.getElementById('msg').textContent='Nhập tên người gán trước khi lưu.';return}
const it=items[idx];const r=await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({file:it.file,reviewer:who,boxes,skip:!!skip})});
if(!r.ok){document.getElementById('msg').textContent='Lưu lỗi, thử lại.';return}
it.saved={reviewer:who,time:new Date().toISOString().slice(0,19),boxes:JSON.parse(JSON.stringify(boxes)),skip:!!skip};nextTodo()}
function nextTodo(){for(let k=1;k<=items.length;k++){const j=(idx+k)%items.length;if(!items[j].saved){load(j);return}}status();document.getElementById('msg').textContent='Đã lưu hết ảnh.'}
function hit(px,py){for(let i=boxes.length-1;i>=0;i--){const[x,y,w,h]=rectOf(boxes[i]);if(px>=x&&px<=x+w&&py>=y&&py<=y+h)return i}return-1}
cv.oncontextmenu=e=>e.preventDefault();
cv.onmousedown=e=>{const p=[e.offsetX,e.offsetY];if(e.button===2||space){drag={kind:'pan',sx:p[0],sy:p[1],vx:view.x,vy:view.y};return}
const h=hit(...p);if(h>=0&&!e.shiftKey){sel=h;draw();return}sel=-1;drag={kind:'box',x0:p[0],y0:p[1],x1:p[0],y1:p[1]}};
cv.onmousemove=e=>{if(!drag)return;if(drag.kind==='pan'){view.x=drag.vx+e.offsetX-drag.sx;view.y=drag.vy+e.offsetY-drag.sy}else{drag.x1=e.offsetX;drag.y1=e.offsetY}draw()};
window.onmouseup=e=>{if(drag&&drag.kind==='box'){const[a,b]=toImg(Math.min(drag.x0,drag.x1),Math.min(drag.y0,drag.y1)),[c,d]=toImg(Math.max(drag.x0,drag.x1),Math.max(drag.y0,drag.y1));
const A=Math.max(0,a),B=Math.max(0,b),C=Math.min(1,c),D=Math.min(1,d);if((C-A)*img.width>3&&(D-B)*img.height>3){const m=MODES[mode];boxes.push({cls:m.cls,unclear:m.unclear,cx:(A+C)/2,cy:(B+D)/2,w:C-A,h:D-B});sel=boxes.length-1}}drag=null;draw()};
cv.onwheel=e=>{e.preventDefault();const f=e.deltaY<0?1.2:1/1.2;const ns=Math.max(0.05,Math.min(40,view.s*f));view.x=e.offsetX-(e.offsetX-view.x)*ns/view.s;view.y=e.offsetY-(e.offsetY-view.y)*ns/view.s;view.s=ns;draw()};
window.onkeydown=e=>{if(e.target.tagName==='INPUT')return;if(e.key===' '){space=true;e.preventDefault()}
else if(e.key>='1'&&e.key<='4')setMode(+e.key-1);else if(e.key==='Delete'||e.key==='Backspace'){if(sel>=0){boxes.splice(sel,1);sel=-1;draw()}}
else if(e.key==='z'||e.key==='Z'){boxes.pop();sel=-1;draw()}else if(e.key==='Enter')save(false);else if(e.key==='ArrowRight')load(idx+1);else if(e.key==='ArrowLeft')load(idx-1);
else if(e.key==='f'||e.key==='F')fit();else if(e.key==='h'||e.key==='H'){showCtx=!showCtx;draw()}};
window.onkeyup=e=>{if(e.key===' ')space=false};
document.getElementById('save').onclick=()=>save(false);document.getElementById('skip').onclick=()=>save(true);
document.getElementById('prev').onclick=()=>load(idx-1);document.getElementById('next').onclick=()=>load(idx+1);
document.getElementById('todo').onclick=()=>{idx=idx-1;nextTodo()};document.getElementById('ctx').onclick=()=>{showCtx=!showCtx;draw()};
fetch('/api/list').then(r=>r.json()).then(d=>{items=d;resize();const j=items.findIndex(i=>!i.saved);load(j<0?0:j)});
</script></body></html>"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"{len(FILES)} ảnh cần gán. Mở http://127.0.0.1:{port}  (Ctrl+C để tắt). Lưu vào {OUT}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    main()
