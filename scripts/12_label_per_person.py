"""Gán lại nhãn kính, ủng của tập test 1.630 ảnh theo TỪNG NGƯỜI (người vẽ hộp, 30/11/2026).

Vì sao: ảnh đông người dễ sót khi nhìn cả ảnh; báo thừa kính/ủng cho thấy nhãn test thiếu nhưng chỉ sửa ở chỗ mô hình báo
thì điểm tăng giả. Cách làm (người dùng duyệt 30/11/2026):
1. Cắt từng người theo HỘP NGƯỜI CỦA NHÃN GỐC (không dùng bộ phát hiện đang chấm), 3.178 người.
2. Máy lọc trước (Claude xem ảnh, nhãn máy): người có kính / ủng rõ hoặc khó -> data/ppe6/review/per_person_items.json.
   Thêm 200 người máy cho là "không có" chọn ngẫu nhiên (mẫu kiểm định độ sót của máy). Trang không cho biết người nào
   thuộc nhóm nào, không hiện gợi ý của máy, không hiện dự đoán của mô hình, không hiện nhãn cũ.
3. Người vẽ hộp kính, ủng trên ảnh phóng to của từng người; hộp "khó" = vùng bỏ qua khi chấm.

Hộp máy đề xuất (01/12/2026, người dùng yêu cầu): nếu có data/ppe6/review/per_person_proposals.json (script 12b,
pose + MobileSAM, không dùng mô hình đang chấm) thì người chưa lưu được vẽ sẵn hộp ghi "máy"; người duyệt giữ, sửa
hoặc xóa. Khi lưu mỗi hộp ghi source: nguoi_ve / may_de_xuat_giu / may_de_xuat_da_sua để báo cáo trung thực.

Chạy (từ thư mục gốc project, .venv):
    python scripts/12_label_per_person.py --reviewer="Tên người gán"
mở http://127.0.0.1:8768 . Mỗi lần lưu ghi ngay vào data/ppe6/review/test_per_person_human.json. Tắt mở lại thì làm
tiếp. Nếu có file mobile_sam.pt ở thư mục gốc thì bật thêm chế độ "bấm vào vật, máy khít hộp" (SAM, chỉ gợi ý hộp,
người vẫn xem và sửa).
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

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "data" / "ppe6" / "c5" / "eval" / "test"
ITEMS = ROOT / "data" / "ppe6" / "review" / "per_person_items.json"
PROPS_F = ROOT / "data" / "ppe6" / "review" / "per_person_proposals.json"   # hộp máy đề xuất (12b), có thể không có
OUT = ROOT / "data" / "ppe6" / "review" / "test_per_person_human.json"
SAM_W = ROOT / "mobile_sam.pt"
SHOW = 1100
REVIEWER = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--reviewer=")), "người dùng")
LOCK = threading.Lock()
CACHE = {}
SAM = {"m": None}

D = json.loads(ITEMS.read_text(encoding="utf-8"))
PERSONS = {int(k): v for k, v in D["persons"].items()}
ORDER = D["order"]
PROPS = json.loads(PROPS_F.read_text(encoding="utf-8"))["proposals"] if PROPS_F.exists() else {}          # thứ tự đã trộn (nhóm máy lọc + mẫu kiểm định), không lộ nhóm


def load_out():
    if OUT.exists():
        return json.loads(OUT.read_text(encoding="utf-8"))
    return {"note": "nhãn của người, vẽ theo từng người trên 12_label_per_person.py; cls 4 kính, 5 ủng; "
                    "box xyxy chuẩn hóa theo ảnh gốc; unclear = vùng bỏ qua", "items": {}}


def save_out(d):
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, OUT)


def image(f):
    if f not in CACHE:
        if len(CACHE) > 6:
            CACHE.pop(next(iter(CACHE)))
        CACHE[f] = ImageOps.exif_transpose(Image.open(EVAL / "images" / f)).convert("RGB")
    return CACHE[f]


def region(p):
    """Vùng cắt quanh người (ảnh gốc, px): hộp người + lề 12%."""
    im = image(p["file"])
    W, H = im.size
    x0, y0, x1, y1 = p["box"]
    m = 0.12 * max(x1 - x0, y1 - y0)
    return max(0, x0 - m), max(0, y0 - m), min(W, x1 + m), min(H, y1 + m), W, H


def crop_jpeg(pid):
    p = PERSONS[pid]
    a, b, c, d, W, H = region(p)
    cr = image(p["file"]).crop((int(a), int(b), int(c), int(d)))
    s = SHOW / max(cr.size)
    cr = cr.resize((max(1, round(cr.width * s)), max(1, round(cr.height * s))), Image.LANCZOS if s < 1 else Image.BICUBIC)
    buf = io.BytesIO()
    cr.save(buf, "JPEG", quality=92)
    return buf.getvalue()


def sam_box(pid, x, y):
    """Bấm một điểm (tọa độ chuẩn hóa trong vùng cắt) -> hộp khít của vật (chuẩn hóa trong vùng cắt)."""
    if SAM["m"] is None:
        from ultralytics import SAM as _S
        SAM["m"] = _S(str(SAM_W))
    p = PERSONS[pid]
    a, b, c, d, W, H = region(p)
    cr = image(p["file"]).crop((int(a), int(b), int(c), int(d)))
    r = SAM["m"].predict(cr, points=[[x * cr.width, y * cr.height]], labels=[1], verbose=False)[0]
    if r.masks is None or not len(r.masks.data):
        return None
    import numpy as np
    m = r.masks.data[0].cpu().numpy() > 0.5
    ys, xs = np.nonzero(m)
    if not len(xs):
        return None
    mh, mw = m.shape
    return [float(xs.min() / mw), float(ys.min() / mh), float((xs.max() + 1) / mw), float((ys.max() + 1) / mh)]


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Gán kính, ủng theo từng người</title>
<style>
body{margin:0;font:14px system-ui,sans-serif;background:#1e1e1e;color:#eee;display:flex;height:100vh}
#left{flex:1;display:flex;align-items:center;justify-content:center;overflow:hidden;position:relative}
#cv{cursor:none;max-height:calc(100vh - 10px);max-width:100%}
#side{width:330px;padding:12px;background:#2a2a2a;overflow:auto}
#loupe{width:300px;height:300px;border:1px solid #666;background:#000;display:block;margin:8px 0}
button{font:inherit;padding:6px 10px;margin:3px 2px;border:0;border-radius:4px;background:#444;color:#eee;cursor:pointer}
button.on{background:#2b7de9}.g{color:#ffd400}.b{color:#3ee07a}.k{color:#bbb}
kbd{background:#444;border-radius:3px;padding:0 4px}
#list div{margin:2px 0}
</style></head><body>
<div id="left"><canvas id="cv"></canvas></div>
<div id="side">
 <div><a href="/?todo=1" style="color:#8cf">Chỉ người chưa làm</a> · <a href="/" style="color:#8cf">Tất cả</a></div>
 <div><b id="pos"></b> <span id="done"></span></div>
 <div style="margin:6px 0">Lớp: <button id="c4" class="on" onclick="setc(4)"><span class="g">1 Kính</span></button>
 <button id="c5" onclick="setc(5)"><span class="b">2 Ủng</span></button>
 <button id="uk" onclick="tog()">U Khó: tắt</button></div>
 <div>Cách vẽ: <button id="mdrag" class="on" onclick="setm('drag')">Kéo hộp</button>
 <button id="msam" onclick="setm('sam')">Bấm vào vật (SAM)</button></div>
 <canvas id="loupe" width="300" height="300"></canvas>
 <div style="font-size:12px;color:#aaa">Kính lúp 5x quanh con trỏ, có đường chữ thập để canh mép. Kéo góc hộp đã vẽ để
 chỉnh. Hộp ôm sát vật nhìn thấy (một chiếc ủng một hộp; kính một hộp cho cả cặp).</div>
 <div style="font-size:12px;color:#ffb;margin-top:6px">Hộp ghi <b>máy</b> là máy vẽ sẵn (không phải mô hình đang chấm), có thể sai: <kbd>Tab</kbd> hoặc Shift+bấm để chọn hộp, <kbd>X</kbd> xóa hộp đang chọn, <kbd>U</kbd> đổi khó/rõ, <kbd>1</kbd>/<kbd>2</kbd> đổi kính/ủng, kéo góc để sửa, <kbd>Esc</kbd> bỏ chọn. Đúng hết thì <kbd>Enter</kbd>; giày thường thì xóa.</div>
 <div id="list"></div>
 <div style="margin-top:8px"><button onclick="save(false)">Lưu &amp; tiếp <kbd>Enter</kbd></button>
 <button onclick="save(true)">Không có kính, ủng <kbd>N</kbd></button></div>
 <div><button onclick="undo()">Xóa hộp cuối <kbd>Z</kbd></button> <button onclick="go(-1)">← Trước</button>
 <button onclick="go(1)">Sau →</button> <button onclick="nextTodo()">Tới người chưa làm</button></div>
 <div style="margin-top:10px;font-size:12px;color:#aaa">Quy tắc: chỉ vẽ kính bảo hộ đang đeo và ủng/giày bảo hộ đang mang
 nhìn rõ. Kính cận, kính râm, giày thường: không vẽ. Thấy có nhưng không chắc là đồ bảo hộ, hoặc quá mờ, quá nhỏ: vẽ
 với chế độ <b>Khó</b> (thành vùng bỏ qua khi chấm). Người này không thuộc người được cắt (người phía sau) cũng vẽ
 nếu rõ.</div>
</div>
<script>
const S=JSON.parse(document.getElementById?'__STATE__':'{}');
let sel=null,idx=S.start,cls=4,unc=false,mode='drag',boxes=[],img=new Image(),drag=null,mouse=null,edit=null;
const cv=document.getElementById('cv'),cx=cv.getContext('2d'),lp=document.getElementById('loupe').getContext('2d');
const COL={4:'#ffd400',5:'#3ee07a'};
if(!S.sam){document.getElementById('msam').disabled=true;document.getElementById('msam').title='chưa có mobile_sam.pt';}
function setc(c){cls=c;document.getElementById('c4').classList.toggle('on',c==4);document.getElementById('c5').classList.toggle('on',c==5);}
function tog(){unc=!unc;const u=document.getElementById('uk');u.textContent='U Khó: '+(unc?'BẬT':'tắt');u.classList.toggle('on',unc);}
function setm(m){if(m=='sam'&&!S.sam)return;mode=m;document.getElementById('mdrag').classList.toggle('on',m=='drag');document.getElementById('msam').classList.toggle('on',m=='sam');}
async function load(){
 const r=await (await fetch('/item?i='+idx)).json();
 boxes=r.boxes||[];document.getElementById('pos').textContent=(idx+1)+' / '+S.n+(TODO?' · chưa làm: '+(TODO.indexOf(idx)+1)+' / '+TODO.length:'');
 document.getElementById('done').textContent='đã làm '+r.ndone+(r.saved?' · người này đã lưu':'')+(r.proposed?' · có hộp máy đề xuất, kiểm tra kỹ':'');sel=null;
 img=new Image();img.onload=()=>{cv.width=img.width;cv.height=img.height;draw();};img.src='/crop?i='+idx+'&t='+Date.now();
}
function ev(e){const r=cv.getBoundingClientRect();return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height];}
function draw(){
 cx.drawImage(img,0,0);const W=cv.width,H=cv.height;
 boxes.forEach((b,i)=>{cx.strokeStyle=COL[b.cls];cx.lineWidth=i===sel?4:2;if(b.origin=='may'){cx.fillStyle=COL[b.cls];cx.font='bold 13px sans-serif';cx.fillText(b.edited?'máy*':'máy',b.b[0]*W,b.b[1]*H-3);}cx.setLineDash(b.unclear?[6,4]:[]);
  cx.strokeRect(b.b[0]*W,b.b[1]*H,(b.b[2]-b.b[0])*W,(b.b[3]-b.b[1])*H);cx.setLineDash([]);
  cx.fillStyle=COL[b.cls];[[0,1],[2,1],[0,3],[2,3]].forEach(([i,j])=>cx.fillRect(b.b[i]*W-4,b.b[j]*H-4,8,8));});
 if(drag){cx.strokeStyle=COL[cls];cx.setLineDash(unc?[6,4]:[]);cx.strokeRect(drag[0]*W,drag[1]*H,(drag[2]-drag[0])*W,(drag[3]-drag[1])*H);cx.setLineDash([]);}
 if(mouse){cx.strokeStyle='rgba(255,255,255,.6)';cx.lineWidth=1;cx.beginPath();cx.moveTo(mouse[0]*W,0);cx.lineTo(mouse[0]*W,H);cx.moveTo(0,mouse[1]*H);cx.lineTo(W,mouse[1]*H);cx.stroke();
  const z=5,s=300/z,sx=mouse[0]*W-s/2,sy=mouse[1]*H-s/2;lp.imageSmoothingEnabled=false;lp.fillStyle='#000';lp.fillRect(0,0,300,300);
  lp.drawImage(cv,sx,sy,s,s,0,0,300,300);lp.strokeStyle='#f0f';lp.beginPath();lp.moveTo(150,0);lp.lineTo(150,300);lp.moveTo(0,150);lp.lineTo(300,150);lp.stroke();}
 document.getElementById('list').innerHTML=boxes.map((b,i)=>'<div>'+(i+1)+'. <span class='+(b.cls==4?'g':'b')+'>'+(b.cls==4?'Kính':'Ủng')+'</span>'+(b.unclear?' <span class=k>(khó)</span>':'')+(b.origin=='may'?' <span class=k>[máy'+(b.edited?', đã sửa':'')+']</span>':'')+(i===sel?' ◀':'')+'</div>').join('');
}
function near(p){const W=cv.width,H=cv.height;for(let i=boxes.length-1;i>=0;i--){const b=boxes[i].b;for(const [a,c] of [[0,1],[2,1],[0,3],[2,3]]){if(Math.abs(b[a]*W-p[0]*W)<10&&Math.abs(b[c]*H-p[1]*H)<10)return [i,a,c];}}return null;}
function inside(p){for(let i=boxes.length-1;i>=0;i--){const b=boxes[i].b;if(p[0]>=b[0]&&p[0]<=b[2]&&p[1]>=b[1]&&p[1]<=b[3])return i;}return null;}
cv.onmousedown=async e=>{const p=ev(e);const h=near(p);if(h){edit=h;sel=h[0];boxes[h[0]].edited=true;return;}
 if(e.shiftKey||e.altKey){const k=inside(p);sel=k;draw();return;}
 if(mode=='sam'){const r=await (await fetch('/sam?i='+idx+'&x='+p[0]+'&y='+p[1])).json();if(r.box){boxes.push({cls,unclear:unc,b:r.box});draw();}return;}
 drag=[p[0],p[1],p[0],p[1]];};
cv.onmousemove=e=>{mouse=ev(e);if(edit){const b=boxes[edit[0]].b;b[edit[1]]=mouse[0];b[edit[2]]=mouse[1];}else if(drag){drag[2]=mouse[0];drag[3]=mouse[1];}draw();};
cv.onmouseleave=()=>{mouse=null;draw();};
window.onmouseup=()=>{if(edit){const b=boxes[edit[0]].b;boxes[edit[0]].b=[Math.min(b[0],b[2]),Math.min(b[1],b[3]),Math.max(b[0],b[2]),Math.max(b[1],b[3])];edit=null;draw();return;}
 if(drag){const b=[Math.min(drag[0],drag[2]),Math.min(drag[1],drag[3]),Math.max(drag[0],drag[2]),Math.max(drag[1],drag[3])];
  if((b[2]-b[0])*cv.width>3&&(b[3]-b[1])*cv.height>3)boxes.push({cls,unclear:unc,b});drag=null;draw();}};
function undo(){if(sel!==null){boxes.splice(sel,1);sel=null;}else boxes.pop();draw();}
function togSel(){if(sel===null){tog();return;}boxes[sel].unclear=!boxes[sel].unclear;boxes[sel].edited=true;draw();}
function clsSel(c){if(sel===null){setc(c);return;}boxes[sel].cls=c;boxes[sel].edited=true;draw();}
async function save(none){if(none&&boxes.length&&!confirm('Đang có hộp, vẫn lưu là không có?'))return;
 const r=await fetch('/save',{method:'POST',body:JSON.stringify({i:idx,boxes:none?[]:boxes})});
 if(!r.ok){alert('Lỗi lưu');return;}go(1);}
// Chế độ "chỉ người chưa làm" (?todo=1): danh sách lấy lúc mở trang; lưu xong vẫn đi tiếp trong danh sách
let TODO=null;
function go(d){if(TODO){let k=TODO.indexOf(idx);if(k<0)k=0;else k=Math.max(0,Math.min(TODO.length-1,k+d));idx=TODO[k];load();return;}
 idx=Math.max(0,Math.min(S.n-1,idx+d));load();}
async function nextTodo(){const r=await (await fetch('/next')).json();idx=r.i;load();}
document.onkeydown=e=>{if(e.key=='Escape'){sel=null;draw();}else if(e.key=='Tab'){e.preventDefault();sel=boxes.length?(sel===null?0:(sel+1)%boxes.length):null;draw();}else if(e.key=='x'||e.key=='X'||e.key=='Delete'||e.key=='Backspace'){undo();}else if(e.key=='1')clsSel(4);else if(e.key=='2')clsSel(5);else if(e.key=='u'||e.key=='U')togSel();
 else if(e.key=='Enter')save(false);else if(e.key=='n'||e.key=='N')save(true);else if(e.key=='z'||e.key=='Z')undo();
 else if(e.key=='ArrowLeft')go(-1);else if(e.key=='ArrowRight')go(1);else if(e.key=='s'||e.key=='S')setm(mode=='sam'?'drag':'sam');};
(async()=>{if(new URLSearchParams(location.search).get('todo')){TODO=(await (await fetch('/todo')).json()).todo;
 if(TODO.length){idx=TODO[0];}else{alert('Đã làm hết, không còn người chưa lưu.');}}load();})();
</script></body></html>"""


def first_todo(out):
    for i, pid in enumerate(ORDER):
        if str(pid) not in out["items"]:
            return i
    return len(ORDER) - 1


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype, code=200):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        with LOCK:
            out = load_out()
        if u.path == "/":
            st = dict(n=len(ORDER), start=first_todo(out), sam=SAM_W.exists())
            return self.send(PAGE.replace("JSON.parse(document.getElementById?'__STATE__':'{}')", json.dumps(st)),
                             "text/html; charset=utf-8")
        if u.path == "/item":
            pid = ORDER[int(q["i"])]
            v = out["items"].get(str(pid))
            bx = (v or {}).get("crop_boxes")
            proposed = v is None and str(pid) in PROPS
            if bx is None:
                bx = PROPS.get(str(pid), [])
            return self.send(json.dumps(dict(boxes=bx, saved=v is not None, proposed=proposed,
                                             ndone=len(out["items"]))), "application/json")
        if u.path == "/crop":
            return self.send(crop_jpeg(ORDER[int(q["i"])]), "image/jpeg")
        if u.path == "/todo":
            return self.send(json.dumps(dict(todo=[i for i, pid in enumerate(ORDER) if str(pid) not in out["items"]])),
                             "application/json")
        if u.path == "/next":
            return self.send(json.dumps(dict(i=first_todo(out))), "application/json")
        if u.path == "/sam":
            if not SAM_W.exists():
                return self.send(json.dumps(dict(box=None)), "application/json")
            return self.send(json.dumps(dict(box=sam_box(ORDER[int(q["i"])], float(q["x"]), float(q["y"])))),
                             "application/json")
        self.send("not found", "text/plain", 404)

    def do_POST(self):
        if self.path != "/save":
            return self.send("not found", "text/plain", 404)
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
        pid = ORDER[int(d["i"])]
        p = PERSONS[pid]
        a, b, c, e, W, H_ = region(p)
        img_boxes = []
        for bx in d["boxes"]:
            x0, y0, x1, y1 = bx["b"]
            org = bx.get("origin", "nguoi")
            src = "nguoi_ve" if org != "may" else ("may_de_xuat_da_sua" if bx.get("edited") else "may_de_xuat_giu")
            img_boxes.append(dict(cls=int(bx["cls"]), unclear=bool(bx["unclear"]), source=src,
                                  xyxy=[(a + x0 * (c - a)) / W, (b + y0 * (e - b)) / H_,
                                        (a + x1 * (c - a)) / W, (b + y1 * (e - b)) / H_]))
        with LOCK:
            out = load_out()
            out["items"][str(pid)] = dict(file=p["file"], person_line=p["line"], crop_boxes=d["boxes"], boxes=img_boxes,
                                          reviewer=REVIEWER, time=datetime.now().isoformat(timespec="seconds"))
            save_out(out)
        self.send("ok", "text/plain")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    port = 8768
    print(f"{len(ORDER)} người cần xem; SAM: {'có' if SAM_W.exists() else 'không (thiếu mobile_sam.pt)'}")
    print(f"mở http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    main()
