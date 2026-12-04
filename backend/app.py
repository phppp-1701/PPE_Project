"""FastAPI Backend cho Hệ thống giám sát vi phạm PPE 6 lớp (docs/spec.md mục 6, Bảng 3.8, docs/desktop_app_plan.md mục 4)."""

import asyncio
import csv
import hashlib
import io
import json
import os
import secrets
import shutil
import subprocess
import threading
import time
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, List, Optional

from fastapi import Body, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .db import (
    ROOT,
    ensure_default_sources,
    ensure_source,
    get_db,
    init_db,
    recover_crashed_sessions,
    rename_source,
)
from .discovery import get_discovered, start_discovery
from .live import LiveCamera, load_camera_catalog, load_live_config, probe_cameras, standard_camera_name
from .video_file import sanitize_video_source_id
from desktop import APP_NAME, APP_VERSION
from desktop.paths import (
    get_data_dir,
    get_db_path,
    get_evidence_dir,
    get_logs_dir,
    is_desktop_mode,
    load_desktop_config,
    resolve_resource,
    save_user_settings,
)

import yaml

# PPE hệ thống biết (thứ tự cố định theo configs/pipeline.yaml); chính sách chỉ nhận các tên này.
KNOWN_PPE = list(yaml.safe_load(resolve_resource("configs/pipeline.yaml").read_text(encoding="utf-8"))["ppe"])
_FOCUS_CALLBACK = None
_WEIGHT_HASH_CACHE: dict[str, str] = {}

# Hai tài khoản phân quyền demo theo yêu cầu vận hành: Quản trị viên (Admin) & Nhân viên (NV001)
_AUTH_ACCOUNTS = {
    "admin": {
        "username": "admin",
        "passwords": {"1234", "admin123"},
        "role": "admin",
        "display_name": "Quản trị viên (Admin)",
    },
    "nv001": {
        "username": "NV001",
        "passwords": {"1234"},
        "role": "operator",
        "display_name": "Nhân viên NV001",
    },
}
_AUTH_SESSIONS: dict[str, dict[str, str]] = {}
_auth_lock = threading.Lock()


def _extract_token(request: Request) -> Optional[str]:
    tok = request.headers.get("X-Auth-Token")
    if tok and tok.strip():
        return tok.strip()
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    return None


def _current_user(request: Request) -> Optional[dict[str, str]]:
    tok = _extract_token(request)
    if not tok:
        return None
    with _auth_lock:
        user = _AUTH_SESSIONS.get(tok)
        return dict(user) if user else None


def _require_admin(request: Request) -> Optional[dict[str, str]]:
    """Chặn tài khoản NV001 (operator) gọi các API chỉ dành cho Admin (trả 403)."""
    tok = _extract_token(request)
    if not tok:
        if os.environ.get("PPE_REQUIRE_AUTH", "").strip().lower() in ("1", "true", "yes"):
            raise HTTPException(status_code=401, detail="Vui lòng đăng nhập tài khoản Admin")
        return None
    user = _current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Phiên đăng nhập hết hạn, vui lòng đăng nhập lại")
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail=f"Tài khoản {user.get('username')} không có quyền Quản trị (Admin) để thực hiện thao tác này",
        )
    return user


def register_focus_handler(callback):
    """Đăng ký hàm đưa cửa sổ ứng dụng desktop lên trước khi người dùng mở lần hai."""
    global _FOCUS_CALLBACK
    _FOCUS_CALLBACK = callback


app = FastAPI(
    title="Hệ thống Giám sát Trang bị Bảo hộ Lao động (PPE-6)",
    description="API quản lý sự kiện vi phạm, ảnh minh chứng và chính sách 6 lớp PPE theo thời gian thực",
    version=APP_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# === THÔNG BÁO THAY ĐỔI QUA WEBSOCKET (A3, 25/11/2026; spec: Python, FastAPI, SQLite, WebSocket) ===
# Mỗi thay đổi dữ liệu (tạo/sửa sự kiện, phản hồi, chính sách, sự kiện từ camera) tăng số phiên bản; /ws đẩy ngay
# {"type": "changed", "version", "kind"} để dashboard tải lại, và trạng thái camera mỗi giây {"type": "live", "status"}.
_CHANGE = {"version": 0, "kind": None}
_change_lock = threading.Lock()
WS_TICK_S = 0.2          # chu kỳ kiểm tra thay đổi trong vòng /ws (giây)
WS_LIVE_S = 1.0          # chu kỳ gửi trạng thái camera (giây), như cách hỏi định kỳ cũ


def notify_change(kind):
    with _change_lock:
        _CHANGE["version"] += 1
        _CHANGE["kind"] = kind


@app.middleware("http")
async def _notify_on_write(request: Request, call_next):
    """Yêu cầu ghi (POST/PUT/PATCH/DELETE vào /api) thành công -> báo thay đổi cho các kết nối /ws."""
    resp = await call_next(request)
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path.startswith("/api") and resp.status_code < 400:
        notify_change(request.url.path)
    return resp


@app.websocket("/ws")
async def ws_updates(websocket: WebSocket):
    await websocket.accept()
    last, last_live = -1, 0.0
    try:
        while True:
            v = _CHANGE["version"]
            if v != last:
                await websocket.send_json({"type": "changed", "version": v, "kind": _CHANGE["kind"]})
                last = v
            now = time.monotonic()
            if now - last_live >= WS_LIVE_S:
                await websocket.send_json({"type": "live", "status": live_status(None)})
                last_live = now
            await asyncio.sleep(WS_TICK_S)
    except (WebSocketDisconnect, RuntimeError):
        pass


@app.on_event("startup")
def startup():
    init_db()
    recover_crashed_sessions()
    ensure_default_sources()
    # đăng ký mọi camera trong danh mục (camera IP + webcam) để chọn theo dõi từ dashboard
    for cam in load_camera_catalog():
        ensure_source(cam["source_id"], standard_camera_name(cam["source_id"], cam["name"]), "camera", KNOWN_PPE)
    # nghe UDP quảng cáo của các laptop_cam_server trong mạng LAN ("Quét camera trong mạng")
    start_discovery(DISCOVERY_PORT)
    # nền: tự thêm camera LAN mới phát hiện vào danh mục (auto_add_discovered)
    threading.Thread(target=_auto_add_discovered_worker, daemon=True, name="ppe-auto-add").start()


@app.on_event("shutdown")
def shutdown():
    stop_all_lives()   # đóng sự kiện đang mở, tắt mọi camera


# === SCHEMAS ===
class EventCreateSchema(BaseModel):
    event_id: str
    source_id: str = "video"
    session_id: str = "default"
    track_id: int
    start_time: float
    confirmed_at: float
    last_seen_time: float
    missing_items: List[str]
    event_state: str = "active"
    policy_version: int = 1
    system_time: Optional[str] = None
    evidence_refs: Optional[List[dict]] = []
    history: Optional[List[dict]] = []


class EventPatchSchema(BaseModel):
    last_seen_time: Optional[float] = None
    missing_items: Optional[List[str]] = None
    event_state: Optional[str] = None
    end_time: Optional[float] = None
    close_reason: Optional[str] = None
    last_change_time: Optional[float] = None
    evidence_refs: Optional[List[dict]] = None
    change_type: Optional[str] = None


class PolicyUpdateSchema(BaseModel):
    required_ppe: List[str]


class FeedbackSchema(BaseModel):
    feedback_type: str = "correct"  # 'correct', 'false_alarm', 'missed', 'custom'
    false_alarm_items: Optional[List[str]] = []
    notes: Optional[str] = ""
    new_state: Optional[str] = None      # 'pending_verification', 'in_progress', 'closed'
    close_reason: Optional[str] = None   # 'manual_verified_fixed', 'manual_false_alarm', 'manual_reminded'
    closed_by: Optional[str] = "Giám sát viên"


class LiveStartSchema(BaseModel):
    source: str = "camera"          # "camera" | "file"
    camera_index: Optional[Any] = None   # int = webcam; str http/rtsp = camera IP (bridge Fofu)
    path: Optional[str] = None
    mode: str = "realtime"          # "realtime" | "fast"
    source_id: Optional[str] = None # nguồn muốn theo dõi (cam0 / webcam{n}); bỏ trống = mặc định


class CleanupRequestSchema(BaseModel):
    keep_days: Optional[int] = None


class LoginSchema(BaseModel):
    username: str
    password: str


# === HELPERS ===

def _build_events_query(
    source_id: Optional[str] = None,
    session_id: Optional[str] = None,
    state: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    q: Optional[str] = None,
):
    conditions = []
    params: list[Any] = []
    if source_id:
        conditions.append("source_id = ?")
        params.append(source_id)
    if state:
        conditions.append("event_state = ?")
        params.append(state)
    if session_id:
        conditions.append("session_id = ?")
        params.append(session_id)
    if date_from:
        conditions.append("system_time >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("system_time <= ?")
        params.append(date_to + "T23:59:59" if len(date_to) == 10 else date_to)
    if q and q.strip():
        q_clean = q.strip()
        if q_clean.isdigit():
            conditions.append("(event_id LIKE ? OR track_id = ? OR session_id LIKE ?)")
            params.extend([f"%{q_clean}%", int(q_clean), f"%{q_clean}%"])
        else:
            conditions.append("(event_id LIKE ? OR session_id LIKE ? OR source_id LIKE ?)")
            params.extend([f"%{q_clean}%", f"%{q_clean}%", f"%{q_clean}%"])
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    return where_clause, params


def _short_sha256(file_path: Path) -> Optional[str]:
    key = str(file_path)
    if key in _WEIGHT_HASH_CACHE:
        return _WEIGHT_HASH_CACHE[key]
    if not file_path.exists() or not file_path.is_file():
        return None
    try:
        h = hashlib.sha256()
        with file_path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        short = h.hexdigest()[:12]
        _WEIGHT_HASH_CACHE[key] = short
        return short
    except Exception:
        return None


def _get_git_commit() -> str:
    try:
        # CREATE_NO_WINDOW: không bật cửa sổ terminal lên mỗi lần dashboard hỏi thông tin hệ thống
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=1.5,
            creationflags=flags,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return "release"


# === API ENDPOINTS ===

@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/dashboard/index.html")


@app.post("/api/auth/login")
def auth_login(payload: LoginSchema):
    """Đăng nhập bằng tài khoản Admin (`admin`/`1234`) hoặc Nhân viên (`NV001`/`1234`)."""
    uname_key = (payload.username or "").strip().lower()
    acc = _AUTH_ACCOUNTS.get(uname_key)
    if not acc or (payload.password or "") not in acc["passwords"]:
        raise HTTPException(status_code=401, detail="Sai tên đăng nhập hoặc mật khẩu")
    token = secrets.token_urlsafe(24)
    user_info = {
        "username": acc["username"],
        "role": acc["role"],
        "display_name": acc["display_name"],
    }
    with _auth_lock:
        _AUTH_SESSIONS[token] = user_info
    return {"token": token, "user": user_info}


@app.get("/api/auth/me")
def auth_me(request: Request):
    user = _current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập hoặc phiên đã hết hạn")
    return {"user": user}


@app.post("/api/auth/logout")
def auth_logout(request: Request):
    tok = _extract_token(request)
    if tok:
        with _auth_lock:
            _AUTH_SESSIONS.pop(tok, None)
    return {"status": "ok"}


@app.post("/api/events")
def create_event(ev: EventCreateSchema):
    """POST /events: Tạo sự kiện mới từ chuỗi xử lý (Bảng 3.8). Gửi lại cùng event_id không tạo trùng."""
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT event_id FROM violation_events WHERE event_id = ?", (ev.event_id,))
    if cur.fetchone():
        conn.close()
        return {"status": "ok", "message": "Event already exists", "event_id": ev.event_id}

    now = ev.system_time or datetime.now().isoformat()

    cur.execute("INSERT OR IGNORE INTO sources (source_id, name, created_at) VALUES (?, ?, ?)",
                (ev.source_id, f"Nguồn {ev.source_id}", now))
    cur.execute("INSERT OR IGNORE INTO monitoring_sessions (session_id, source_id, policy_version, start_time, status) VALUES (?, ?, ?, ?, 'active')",
                (ev.session_id, ev.source_id, ev.policy_version, now))

    cur.execute("""
    INSERT INTO violation_events (
        event_id, source_id, session_id, track_id, start_time, confirmed_at,
        last_seen_time, missing_items, event_state, policy_version, last_change_time, system_time
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        ev.event_id, ev.source_id, ev.session_id, ev.track_id, ev.start_time,
        ev.confirmed_at, ev.last_seen_time, json.dumps(sorted(ev.missing_items)),
        ev.event_state, ev.policy_version, ev.confirmed_at, now
    ))

    cur.execute("""
    INSERT INTO event_history (event_id, t, change_type, missing_items, system_time)
    VALUES (?, ?, 'created', ?, ?)
    """, (ev.event_id, ev.confirmed_at, json.dumps(sorted(ev.missing_items)), now))

    if ev.evidence_refs:
        for ref in ev.evidence_refs:
            cur.execute("""
            INSERT INTO event_evidence (event_id, t, file_path, system_time)
            VALUES (?, ?, ?, ?)
            """, (ev.event_id, ref.get("t", ev.confirmed_at), ref.get("path", ""), now))

    conn.commit()
    conn.close()
    return {"status": "created", "event_id": ev.event_id}


@app.patch("/api/events/{event_id}")
def update_event(event_id: str, patch: EventPatchSchema):
    """PATCH /events/{event_id}: Cập nhật missing_items, trạng thái, last_seen_time, hoặc đóng sự kiện."""
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM violation_events WHERE event_id = ?", (event_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Event not found")

    updates = []
    params = []
    now = datetime.now().isoformat()

    if patch.last_seen_time is not None:
        updates.append("last_seen_time = ?")
        params.append(patch.last_seen_time)
    if patch.event_state is not None:
        updates.append("event_state = ?")
        params.append(patch.event_state)
    if patch.missing_items is not None:
        updates.append("missing_items = ?")
        params.append(json.dumps(sorted(patch.missing_items)))
    if patch.end_time is not None:
        updates.append("end_time = ?")
        params.append(patch.end_time)
    if patch.close_reason is not None:
        updates.append("close_reason = ?")
        params.append(patch.close_reason)
    if patch.last_change_time is not None:
        updates.append("last_change_time = ?")
        params.append(patch.last_change_time)

    if updates:
        sql = f"UPDATE violation_events SET {', '.join(updates)} WHERE event_id = ?"
        params.append(event_id)
        cur.execute(sql, params)

    t = patch.last_change_time or patch.last_seen_time or row["last_seen_time"]
    change_type = patch.change_type or patch.event_state or "updated"
    cur_items = json.dumps(sorted(patch.missing_items)) if patch.missing_items is not None else row["missing_items"]
    cur.execute("""
    INSERT INTO event_history (event_id, t, change_type, missing_items, system_time)
    VALUES (?, ?, ?, ?, ?)
    """, (event_id, t, change_type, cur_items, now))

    if patch.evidence_refs:
        for ref in patch.evidence_refs:
            cur.execute("""
            INSERT INTO event_evidence (event_id, t, file_path, system_time)
            VALUES (?, ?, ?, ?)
            """, (event_id, ref.get("t", t), ref.get("path", ""), now))

    conn.commit()
    conn.close()
    return {"status": "updated", "event_id": event_id}


@app.get("/api/events")
def list_events(
    source_id: Optional[str] = None,
    session_id: Optional[str] = None,
    state: Optional[str] = None,
    ppe: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
):
    """GET /events: Lọc theo nguồn, phiên, trạng thái, loại PPE thiếu, khoảng thời gian và từ khóa."""
    conn = get_db()
    cur = conn.cursor()

    where_clause, params = _build_events_query(source_id, session_id, state, date_from, date_to, q)
    cur.execute(f"SELECT * FROM violation_events {where_clause} ORDER BY system_time DESC, confirmed_at DESC", params)
    rows = cur.fetchall()

    matched_rows = []
    for r in rows:
        items = json.loads(r["missing_items"])
        if ppe and ppe not in items:
            continue
        matched_rows.append((r, items))

    total_matched = len(matched_rows)
    sliced = matched_rows[offset: offset + limit] if limit > 0 else matched_rows

    ev_root = get_evidence_dir()
    cur.execute("SELECT source_id, source_type FROM sources")
    src_types = {sr["source_id"]: sr["source_type"] for sr in cur.fetchall()}
    events = []
    for r, items in sliced:
        cur.execute("SELECT file_path FROM event_evidence WHERE event_id = ?", (r["event_id"],))
        ev_rows = cur.fetchall()
        ev_count = len(ev_rows)
        thumb_url = None
        for er in ev_rows:
            p_raw = Path(er["file_path"])
            thumb_name = p_raw.name
            candidate = ev_root / r["session_id"] / thumb_name
            if p_raw.exists() or candidate.exists() or (ev_root.exists() and any(ev_root.glob(f"**/{thumb_name}"))):
                thumb_url = f"/api/evidence/{r['session_id']}/{thumb_name}"
                break

        cur.execute("SELECT feedback_type FROM event_feedback WHERE event_id = ? ORDER BY id DESC LIMIT 1", (r["event_id"],))
        fb_row = cur.fetchone()
        latest_feedback = fb_row["feedback_type"] if fb_row else None
        stype = src_types.get(r["source_id"]) or ("file" if str(r["source_id"]).startswith("video") else "camera")

        events.append({
            "event_id": r["event_id"],
            "source_id": r["source_id"],
            "source_type": stype,
            "session_id": r["session_id"],
            "track_id": r["track_id"],
            "start_time": r["start_time"],
            "confirmed_at": r["confirmed_at"],
            "last_seen_time": r["last_seen_time"],
            "missing_items": items,
            "event_state": r["event_state"],
            "end_time": r["end_time"],
            "close_reason": r["close_reason"],
            "policy_version": r["policy_version"],
            "last_change_time": r["last_change_time"],
            "system_time": r["system_time"],
            "thumbnail_url": thumb_url,
            "evidence_count": ev_count,
            "feedback": latest_feedback,
        })

    conn.close()
    return {"count": len(events), "total": total_matched, "events": events}


def extract_event_frames(row, cur):
    """Trích xuất và trả về danh sách ảnh theo từng mốc thời gian vi phạm của sự kiện."""
    event_id = row["event_id"]
    session_id = row["session_id"]
    track_id = row["track_id"]
    out_dir = get_evidence_dir() / session_id
    out_dir.mkdir(parents=True, exist_ok=True)

    cur.execute("SELECT * FROM event_evidence WHERE event_id = ? ORDER BY t ASC", (event_id,))
    ev_records = cur.fetchall()

    cur.execute("SELECT * FROM event_history WHERE event_id = ? ORDER BY t ASC", (event_id,))
    hist_records = cur.fetchall()

    milestones = []
    seen_items = None
    for h in hist_records:
        items = json.loads(h["missing_items"])
        if items != seen_items or not milestones:
            milestones.append((float(h["t"]), h["change_type"], items))
            seen_items = items
    if hist_records and float(hist_records[-1]["t"]) not in [m[0] for m in milestones]:
        milestones.append((float(hist_records[-1]["t"]), hist_records[-1]["change_type"], json.loads(hist_records[-1]["missing_items"])))

    if not milestones:
        milestones.append((float(row["confirmed_at"]), "confirmed", json.loads(row["missing_items"])))

    video_prefix = session_id.split("_")[0]
    video_file = ROOT / "data" / "videos" / f"{video_prefix}.mp4"
    cap = None
    if video_file.exists():
        import cv2
        cap = cv2.VideoCapture(str(video_file))

    def _resolve_evidence_name(raw_path: str) -> Optional[str]:
        p = Path(raw_path)
        if p.exists() and p.is_file():
            return p.name
        cand = out_dir / p.name
        if cand.exists() and cand.is_file():
            return p.name
        ev_root = get_evidence_dir()
        if ev_root.exists():
            for m in ev_root.glob(f"**/{p.name}"):
                if m.is_file():
                    return m.name
        return None

    def _history_items_at(t_sec: float) -> tuple[str, list[str]]:
        chosen_type = "confirmed"
        chosen_items = json.loads(row["missing_items"])
        for h in hist_records:
            if float(h["t"]) <= t_sec + 0.05:
                chosen_type = h["change_type"]
                chosen_items = json.loads(h["missing_items"])
            else:
                break
        return chosen_type, chosen_items

    label_map = {
        "created": "Bắt đầu & xác nhận vi phạm",
        "confirmed": "Xác nhận vi phạm",
        "missing_items": "Thay đổi danh sách vi phạm",
        "pending_observation": "Tạm che khuất (chờ quan sát)",
        "active": "Tái quan sát (đang vi phạm)",
        "closed": "Kết thúc vi phạm",
    }

    frames = []
    used_ev_files: set[str] = set()
    for t_sec, ctype, items in milestones:
        matched_file = None
        for er in ev_records:
            if abs(float(er["t"]) - t_sec) < 0.05:
                matched_file = _resolve_evidence_name(er["file_path"])
                if matched_file:
                    break

        if not matched_file and cap is not None:
            fname = f"{event_id}_t{int(t_sec*1000)}ms.jpg"
            target = out_dir / fname
            if not target.exists():
                cap.set(cv2.CAP_PROP_POS_MSEC, int(t_sec * 1000))
                ret, frame = cap.read()
                if not ret:
                    total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                    if total_f > 0:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, total_f - 1))
                        ret, frame = cap.read()
                if ret:
                    w = frame.shape[1]
                    cv2.rectangle(frame, (0, 0), (w, 42), (15, 23, 42), -1)
                    items_str = ", ".join(items) if items else "Không thiếu trang bị"
                    banner = f"Moc t={t_sec:.2f}s | Nguoi ID {track_id} | {ctype} | Thieu: {items_str}"
                    cv2.putText(frame, banner, (15, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
                    cv2.imwrite(str(target), frame)
            if target.exists():
                matched_file = fname

        # Không tạo tab trống "Không có ảnh" cho các mốc chưa chụp riêng (đã hiển thị ở Timeline);
        # chỉ giữ tab không ảnh nếu sự kiện chưa có bất kỳ tệp ảnh nào.
        if not matched_file and ev_records:
            continue

        if matched_file:
            used_ev_files.add(matched_file)
        rel_url = f"/api/evidence/{session_id}/{matched_file}" if matched_file else None
        friendly_label = label_map.get(ctype, ctype)
        frames.append({
            "index": len(frames),
            "t": round(t_sec, 2),
            "label": f"Mốc {t_sec:.2f}s: {friendly_label}",
            "action_label": friendly_label,
            "change_type": ctype,
            "missing_items": items,
            "url": rel_url,
        })

    # Bổ sung các ảnh minh chứng định kỳ (mỗi evidence_interval_s) chưa có trong milestones
    for er in ev_records:
        fname = _resolve_evidence_name(er["file_path"])
        if not fname or fname in used_ev_files:
            continue
        t_ev = float(er["t"])
        ctype, items = _history_items_at(t_ev)
        friendly_label = label_map.get(ctype, "Ảnh minh chứng định kỳ")
        used_ev_files.add(fname)
        frames.append({
            "index": len(frames),
            "t": round(t_ev, 2),
            "label": f"Mốc {t_ev:.2f}s: {friendly_label}",
            "action_label": friendly_label,
            "change_type": ctype,
            "missing_items": items,
            "url": f"/api/evidence/{session_id}/{fname}",
        })

    frames.sort(key=lambda x: x["t"])
    for idx, frm in enumerate(frames):
        frm["index"] = idx

    if cap is not None:
        cap.release()

    return frames


@app.get("/api/events/{event_id}")
def get_event_detail(event_id: str):
    """GET /events/{event_id}: Chi tiết sự kiện, danh sách minh chứng và toàn bộ lịch sử thay đổi."""
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM violation_events WHERE event_id = ?", (event_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Event not found")

    cur.execute("SELECT * FROM event_history WHERE event_id = ? ORDER BY t ASC", (event_id,))
    history = [
        {"t": h["t"], "change_type": h["change_type"], "missing_items": json.loads(h["missing_items"]), "system_time": h["system_time"]}
        for h in cur.fetchall()
    ]

    cur.execute("SELECT * FROM event_evidence WHERE event_id = ? ORDER BY t ASC", (event_id,))
    evidence = []
    for e in cur.fetchall():
        path = Path(e["file_path"])
        rel_url = f"/api/evidence/{row['session_id']}/{path.name}"
        evidence.append({"t": e["t"], "path": str(path), "url": rel_url, "system_time": e["system_time"]})

    frames = extract_event_frames(row, cur)
    clip_file = get_evidence_dir() / row["session_id"] / f"{event_id}_clip.mp4"
    clip_url = f"/api/evidence/{row['session_id']}/{event_id}_clip.mp4" if clip_file.exists() else None

    cur.execute("SELECT * FROM event_feedback WHERE event_id = ? ORDER BY id DESC", (event_id,))
    feedbacks = [
        {
            "id": f["id"],
            "feedback_type": f["feedback_type"],
            "false_alarm_items": json.loads(f["false_alarm_items"]) if f["false_alarm_items"] else [],
            "notes": f["notes"],
            "system_time": f["system_time"]
        }
        for f in cur.fetchall()
    ]

    cur.execute("SELECT source_type FROM sources WHERE source_id = ?", (row["source_id"],))
    s_row = cur.fetchone()
    stype = (s_row["source_type"] if s_row and s_row["source_type"] else None) or (
        "file" if str(row["source_id"]).startswith("video") else "camera"
    )

    conn.close()
    return {
        "event_id": row["event_id"],
        "source_id": row["source_id"],
        "source_type": stype,
        "session_id": row["session_id"],
        "track_id": row["track_id"],
        "start_time": row["start_time"],
        "confirmed_at": row["confirmed_at"],
        "last_seen_time": row["last_seen_time"],
        "missing_items": json.loads(row["missing_items"]),
        "event_state": row["event_state"],
        "end_time": row["end_time"],
        "close_reason": row["close_reason"],
        "policy_version": row["policy_version"],
        "last_change_time": row["last_change_time"],
        "system_time": row["system_time"],
        "history": history,
        "evidence": evidence,
        "frames": frames,
        "clip_url": clip_url,
        "feedbacks": feedbacks,
    }


@app.post("/api/events/{event_id}/feedback")
def submit_feedback(event_id: str, fb: FeedbackSchema, request: Request):
    """POST /events/{event_id}/feedback: Tiếp nhận góp ý / đánh giá chỉnh sửa và cập nhật trạng thái xử lý từ giám sát viên."""
    user = _current_user(request)
    if user and user.get("role") != "admin":
        if fb.feedback_type == "false_alarm" or fb.new_state == "closed":
            raise HTTPException(
                status_code=403,
                detail=f"Tài khoản {user['username']} chỉ được nhắc nhở / ghi chú; chỉ Admin mới được đóng sự kiện hoặc đánh dấu AI báo nhầm",
            )
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM violation_events WHERE event_id = ?", (event_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Event not found")

    if fb.new_state == "closed":
        if not fb.close_reason or not str(fb.close_reason).strip():
            conn.close()
            raise HTTPException(status_code=400, detail="Vui lòng chọn lý do đóng sự kiện")
        if not fb.notes or not str(fb.notes).strip():
            conn.close()
            raise HTTPException(status_code=400, detail="Bắt buộc nhập ghi chú xác minh khi đóng sự kiện")

    now = datetime.now().isoformat()
    actor = (user["display_name"] if user else (fb.closed_by or "Admin (Quản trị viên)")).strip()
    notes_full = fb.notes or ""
    if fb.new_state == "closed":
        notes_full = f"[{actor} đóng: {fb.close_reason}] {notes_full}"
    elif user and notes_full:
        notes_full = f"[{actor}] {notes_full}"

    cur.execute("""
    INSERT INTO event_feedback (event_id, feedback_type, false_alarm_items, notes, system_time)
    VALUES (?, ?, ?, ?, ?)
    """, (event_id, fb.feedback_type, json.dumps(fb.false_alarm_items or []), notes_full, now))

    if fb.new_state:
        t_val = float(row["end_time"] or row["last_seen_time"] or row["confirmed_at"] or 0.0)
        reason_val = fb.close_reason if fb.new_state == "closed" else row["close_reason"]
        cur.execute("""
        UPDATE violation_events
        SET event_state = ?, close_reason = ?, end_time = COALESCE(end_time, ?)
        WHERE event_id = ?
        """, (fb.new_state, reason_val, t_val, event_id))
        cur.execute("""
        INSERT INTO event_history (event_id, t, change_type, missing_items, system_time)
        VALUES (?, ?, ?, ?, ?)
        """, (event_id, t_val, fb.new_state, row["missing_items"], now))

    conn.commit()
    conn.close()
    if fb.new_state == "closed":
        for lv in _LIVES.values():
            if lv.is_active():
                lv.mark_event_closed(event_id)
    return {"status": "ok", "message": "Đã lưu đánh giá và cập nhật trạng thái sự kiện", "system_time": now}


@app.delete("/api/events/{event_id}")
def delete_event(event_id: str, request: Request):
    """DELETE /api/events/{event_id}: Xóa vĩnh viễn sự kiện và các tệp minh chứng đi kèm (chỉ Admin)."""
    _require_admin(request)
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT event_id, session_id FROM violation_events WHERE event_id = ?", (event_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Event not found")

    ev_root = get_evidence_dir()
    cur.execute("SELECT file_path FROM event_evidence WHERE event_id = ?", (event_id,))
    for er in cur.fetchall():
        p = Path(er["file_path"])
        for cand in (p, ev_root / row["session_id"] / p.name):
            if cand.exists() and cand.is_file():
                try:
                    cand.unlink()
                except Exception:
                    pass
    clip_cand = ev_root / row["session_id"] / f"{event_id}_clip.mp4"
    if clip_cand.exists() and clip_cand.is_file():
        try:
            clip_cand.unlink()
        except Exception:
            pass

    cur.execute("DELETE FROM violation_events WHERE event_id = ?", (event_id,))
    conn.commit()
    conn.close()
    return {"status": "deleted", "event_id": event_id}


@app.post("/api/events/prune-missing")
def prune_missing_evidence_events(request: Request):
    """POST /api/events/prune-missing: Xóa các sự kiện mà toàn bộ ảnh minh chứng đã bị xóa khỏi ổ đĩa (chỉ Admin)."""
    _require_admin(request)
    conn = get_db()
    cur = conn.cursor()
    ev_root = get_evidence_dir()
    cur.execute("SELECT event_id, session_id FROM violation_events")
    all_rows = cur.fetchall()
    deleted_ids = []
    for r in all_rows:
        cur.execute("SELECT file_path FROM event_evidence WHERE event_id = ?", (r["event_id"],))
        ev_rows = cur.fetchall()
        has_any = False
        for er in ev_rows:
            p = Path(er["file_path"])
            if p.exists() or (ev_root / r["session_id"] / p.name).exists() or (ev_root.exists() and any(ev_root.glob(f"**/{p.name}"))):
                has_any = True
                break
        if not has_any:
            deleted_ids.append(r["event_id"])
    for eid in deleted_ids:
        cur.execute("DELETE FROM violation_events WHERE event_id = ?", (eid,))
    conn.commit()
    conn.close()
    return {"status": "ok", "deleted_count": len(deleted_ids)}


@app.get("/api/evidence/{session_id}/{filename}")
def serve_evidence(session_id: str, filename: str):
    """GET /events/{event_id}/evidence: Trả về tệp ảnh minh chứng cắt từ video."""
    ev_root = get_evidence_dir()
    target = ev_root / session_id / filename
    if not target.exists():
        matches = list(ev_root.glob(f"**/{filename}")) if ev_root.exists() else []
        if matches:
            target = matches[0]
        else:
            raise HTTPException(status_code=404, detail="Evidence image file not found")
    media_type = "video/mp4" if target.suffix.lower() == ".mp4" else "image/jpeg"
    return FileResponse(str(target), media_type=media_type)


@app.get("/api/stats")
def get_stats(source_id: Optional[str] = None, session_id: Optional[str] = None, days: Optional[int] = None):
    """GET /api/stats: Thống kê sự kiện, trạng thái chính xác, ma trận Khu vực x PPE, phân bố theo ca và phản hồi."""
    conn = get_db()
    cur = conn.cursor()

    date_from = None
    if days is not None and days > 0:
        if days == 1:
            date_from = datetime.now().strftime("%Y-%m-%d")
        else:
            date_from = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")

    where_clause, params = _build_events_query(source_id=source_id, session_id=session_id, date_from=date_from)

    cur.execute(f"SELECT COUNT(*) FROM violation_events {where_clause}", params)
    total_events = cur.fetchone()[0]

    cur.execute(
        f"SELECT session_id, event_state, close_reason, missing_items, system_time, source_id, start_time, confirmed_at, last_seen_time, end_time FROM violation_events {where_clause}",
        params,
    )
    ppe_counts = {"helmet": 0, "vest": 0, "gloves": 0, "goggles": 0, "boots": 0}
    false_alarm_by_ppe = {"helmet": 0, "vest": 0, "gloves": 0, "goggles": 0, "boots": 0}
    hourly_counts = {f"{h:02d}": 0 for h in range(24)}
    daily_counts: dict[str, int] = {}
    daily_by_ppe: dict[str, dict[str, int]] = {}
    by_source: dict[str, int] = {}
    source_ppe_matrix: dict[str, dict[str, int]] = {}
    shift_counts = {"morning": 0, "afternoon": 0, "night": 0}
    close_reason_counts: dict[str, int] = {}
    duration_buckets = {"0_15s": 0, "15_30s": 0, "30_60s": 0, "60s_plus": 0}
    durations: list[float] = []
    session_ids: set[str] = set()
    active_events = 0
    pending_obs_events = 0
    pending_ver_events = 0
    in_progress_events = 0
    closed_events = 0

    for r in cur.fetchall():
        if r["session_id"]:
            session_ids.add(r["session_id"])
        st_name = r["event_state"]
        c_reason = r["close_reason"]
        if st_name == "active":
            active_events += 1
        elif st_name == "pending_observation":
            pending_obs_events += 1
        elif st_name == "in_progress":
            in_progress_events += 1
        elif st_name == "pending_verification" or (st_name == "closed" and c_reason == "session_ended_unverified"):
            pending_ver_events += 1
        elif st_name == "closed":
            closed_events += 1

        reason_key = (
            c_reason
            if (st_name == "closed" and c_reason)
            else (
                c_reason
                if (st_name == "pending_verification" and c_reason in ("session_ended_unverified", "recovered_pending_admin"))
                else "still_open"
            )
        )
        close_reason_counts[reason_key] = close_reason_counts.get(reason_key, 0) + 1

        t_end = r["end_time"] if r["end_time"] is not None else (r["last_seen_time"] if r["last_seen_time"] is not None else r["confirmed_at"])
        t_start = r["start_time"] if r["start_time"] is not None else r["confirmed_at"]
        dur_s = max(0.0, float(t_end or 0.0) - float(t_start or 0.0))
        durations.append(dur_s)
        if dur_s < 15.0:
            duration_buckets["0_15s"] += 1
        elif dur_s < 30.0:
            duration_buckets["15_30s"] += 1
        elif dur_s < 60.0:
            duration_buckets["30_60s"] += 1
        else:
            duration_buckets["60s_plus"] += 1

        src = r["source_id"]
        by_source[src] = by_source.get(src, 0) + 1
        if src not in source_ppe_matrix:
            source_ppe_matrix[src] = {"helmet": 0, "vest": 0, "gloves": 0, "goggles": 0, "boots": 0}

        items = json.loads(r["missing_items"])
        for it in items:
            if it in ppe_counts:
                ppe_counts[it] += 1
                source_ppe_matrix[src][it] += 1

        st = r["system_time"] or ""
        if "T" in st:
            date_part, time_part = st.split("T", 1)
            if len(date_part) == 10:
                daily_counts[date_part] = daily_counts.get(date_part, 0) + 1
                if date_part not in daily_by_ppe:
                    daily_by_ppe[date_part] = {"helmet": 0, "vest": 0, "gloves": 0, "goggles": 0, "boots": 0}
                for it in items:
                    if it in daily_by_ppe[date_part]:
                        daily_by_ppe[date_part][it] += 1
            if len(time_part) >= 2:
                hr = time_part[:2]
                if hr in hourly_counts:
                    hourly_counts[hr] += 1
                if hr.isdigit():
                    h_int = int(hr)
                    if 6 <= h_int < 14:
                        shift_counts["morning"] += 1
                    elif 14 <= h_int < 22:
                        shift_counts["afternoon"] += 1
                    else:
                        shift_counts["night"] += 1

    # Thống kê phản hồi giám sát viên đúng theo bộ lọc hiện tại (lấy phản hồi mới nhất của mỗi sự kiện)
    fb_filter = f"WHERE f.event_id IN (SELECT event_id FROM violation_events {where_clause})" if where_clause else ""
    cur.execute(
        f"""
        SELECT f.feedback_type, f.false_alarm_items,
               (SELECT ve.missing_items FROM violation_events ve WHERE ve.event_id = f.event_id) AS ev_missing_items
        FROM event_feedback f
        INNER JOIN (
            SELECT event_id, MAX(id) AS max_id FROM event_feedback GROUP BY event_id
        ) latest ON f.id = latest.max_id
        {fb_filter}
        """,
        params,
    )
    fb_map: dict[str, int] = {}
    for frow in cur.fetchall():
        ftype = frow["feedback_type"]
        fb_map[ftype] = fb_map.get(ftype, 0) + 1
        if ftype == "false_alarm":
            try:
                fa_items = json.loads(frow["false_alarm_items"]) if frow["false_alarm_items"] else []
                if not fa_items and frow["ev_missing_items"]:
                    fa_items = json.loads(frow["ev_missing_items"])
                for it in fa_items:
                    if it in false_alarm_by_ppe:
                        false_alarm_by_ppe[it] += 1
            except Exception:
                pass
    reviewed_total = sum(fb_map.values())
    false_alarm_count = fb_map.get("false_alarm", 0)

    def _linear_percentile(sorted_vals: list[float], q: float) -> float:
        if not sorted_vals:
            return 0.0
        if len(sorted_vals) == 1:
            return float(sorted_vals[0])
        pos = q * (len(sorted_vals) - 1)
        lo = int(pos)
        hi = min(lo + 1, len(sorted_vals) - 1)
        return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo))

    avg_duration_s = round(sum(durations) / len(durations), 1) if durations else 0.0
    median_duration_s = 0.0
    p95_duration_s = 0.0
    if durations:
        s_dur = sorted(durations)
        median_duration_s = round(_linear_percentile(s_dur, 0.50), 1)
        p95_duration_s = round(_linear_percentile(s_dur, 0.95), 1)

    sorted_days = sorted(daily_counts.keys())[-14:]

    conn.close()
    return {
        "total_events": total_events,
        "session_count": len(session_ids),
        "active_events": active_events,
        "pending_events": pending_obs_events,
        "pending_verification_events": pending_ver_events,
        "in_progress_events": in_progress_events,
        "closed_events": closed_events,
        "ppe_violations": ppe_counts,
        "false_alarm_by_ppe": false_alarm_by_ppe,
        "by_source": by_source,
        "source_ppe_matrix": source_ppe_matrix,
        "shift_counts": shift_counts,
        "close_reason_counts": close_reason_counts,
        "duration_buckets": duration_buckets,
        "avg_duration_s": avg_duration_s,
        "median_duration_s": median_duration_s,
        "p95_duration_s": p95_duration_s,
        "hourly_violations": hourly_counts,
        "daily_violations": {d: daily_counts[d] for d in sorted_days},
        "daily_by_ppe": {d: daily_by_ppe.get(d, {}) for d in sorted_days},
        "feedback_summary": {
            "reviewed_events": reviewed_total,
            "correct_count": fb_map.get("correct", 0),
            "false_alarm_count": false_alarm_count,
            "false_alarm_rate": round(false_alarm_count / reviewed_total, 4) if reviewed_total > 0 else 0.0,
        },
    }


@app.get("/api/sources")
def list_sources():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM sources WHERE is_active = 1 ORDER BY source_id")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


@app.delete("/api/sources/{source_id}")
def delete_source(source_id: str, request: Request):
    """Xóa hoặc ẩn nguồn camera/video khỏi danh sách lựa chọn (chỉ Admin)."""
    _require_admin(request)
    lv = _LIVES.get(source_id)
    if lv and lv.is_active():
        lv.stop()
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT source_id FROM sources WHERE source_id = ?", (source_id,))
    if not cur.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail=f"Không tìm thấy nguồn {source_id}")
    cur.execute("SELECT COUNT(*) FROM violation_events WHERE source_id = ?", (source_id,))
    ev_cnt = cur.fetchone()[0]
    if ev_cnt > 0 or source_id in ("cam0", "webcam0", "webcam1"):
        cur.execute("UPDATE sources SET is_active = 0 WHERE source_id = ?", (source_id,))
    else:
        cur.execute("DELETE FROM sources WHERE source_id = ?", (source_id,))
    conn.commit()
    conn.close()
    return {"status": "deleted", "source_id": source_id}


@app.get("/api/sessions")
def list_sessions(limit: int = 50):
    """Danh sách các phiên giám sát gần nhất kèm số lượng sự kiện của từng phiên."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT s.*, COUNT(e.event_id) AS event_count
        FROM monitoring_sessions s
        LEFT JOIN violation_events e ON s.session_id = e.session_id
        GROUP BY s.session_id
        ORDER BY s.start_time DESC
        LIMIT ?
    """, (limit,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


@app.get("/api/sources/{source_id}/policy")
def get_policy(source_id: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM ppe_policies WHERE source_id = ? ORDER BY version DESC LIMIT 1", (source_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return {"source_id": source_id, "version": 1, "required_ppe": ["helmet", "vest", "gloves", "goggles", "boots"]}
    return {"source_id": source_id, "version": row["version"], "required_ppe": json.loads(row["required_ppe"]), "created_at": row["created_at"]}


@app.put("/api/sources/{source_id}/policy")
def update_policy(source_id: str, payload: PolicyUpdateSchema, request: Request):
    """Lưu phiên bản chính sách mới (chỉ Admin). Nguồn đang chạy camera/video trực tiếp thì áp dụng ngay."""
    _require_admin(request)
    bad = [p for p in payload.required_ppe if p not in KNOWN_PPE]
    if bad:
        raise HTTPException(status_code=400, detail=f"PPE không hợp lệ: {bad}; chỉ nhận {KNOWN_PPE}")
    payload.required_ppe = [p for p in KNOWN_PPE if p in set(payload.required_ppe)]
    conn = get_db()
    cur = conn.cursor()
    now = datetime.now().isoformat()
    cur.execute("INSERT OR IGNORE INTO sources (source_id, name, source_type, created_at) VALUES (?, ?, 'camera', ?)",
                (source_id, f"Nguồn {source_id}", now))
    cur.execute("SELECT version FROM ppe_policies WHERE source_id = ? ORDER BY version DESC LIMIT 1", (source_id,))
    row = cur.fetchone()
    next_ver = (row["version"] + 1) if row else 1

    cur.execute("""
    INSERT INTO ppe_policies (source_id, version, required_ppe, created_at)
    VALUES (?, ?, ?, ?)
    """, (source_id, next_ver, json.dumps(payload.required_ppe), now))

    conn.commit()
    conn.close()
    # hot-apply cho mọi camera đang chạy cùng nguồn này (nhiều camera cùng lúc)
    applied = False
    for lv in _LIVES.values():
        if lv.source_id == source_id and lv.is_active():
            applied = lv.set_policy(payload.required_ppe, next_ver) or applied
    return {"source_id": source_id, "version": next_ver, "required_ppe": payload.required_ppe, "applied_live": applied}


# === CAMERA TRỰC TIẾP & TỆP VIDEO (backend/live.py, backend/video_file.py) ===
_sent_refs = {}   # event_id -> số ảnh minh chứng đã ghi vào database (PATCH chỉ gửi ảnh mới)


def _live_event(kind, ev):
    """Sự kiện từ chuỗi xử lý của camera/video: ghi thẳng vào SQLite bằng cùng hàm của POST/PATCH /api/events."""
    eid = ev["event_id"]
    refs = ev.get("evidence_refs") or []
    if kind == "created":
        create_event(EventCreateSchema(**ev))
    else:
        ev_state = ev.get("event_state")
        close_reason = ev.get("close_reason")
        end_time = ev.get("end_time")
        change_type = kind
        # P0-3: Khi kết thúc phiên (session_ended_unverified) hoặc khi Admin tắt tự đóng lúc đeo lại PPE
        # (recovered_pending_admin), giữ trạng thái 'pending_verification' (Chờ xác minh) để Admin kiểm tra và tự đóng.
        if kind == "closed" and close_reason in ("session_ended_unverified", "recovered_pending_admin"):
            ev_state = "pending_verification"
            change_type = "pending_verification"
        update_event(eid, EventPatchSchema(
            last_seen_time=ev.get("last_seen_time"), missing_items=ev.get("missing_items"),
            event_state=ev_state, end_time=end_time, close_reason=close_reason,
            last_change_time=ev.get("last_change_time"), evidence_refs=refs[_sent_refs.get(eid, 0):] or None,
            change_type=change_type))
    _sent_refs[eid] = len(refs)
    if kind == "closed":
        _sent_refs.pop(eid, None)
    notify_change(f"live:{kind}")        # sự kiện camera ghi thẳng vào database, không qua HTTP


def _live_session(kind, info):
    conn = get_db()
    now = datetime.now().isoformat()
    if kind == "start":
        stype = info.get("source_type") or "camera"
        conn.execute("INSERT OR IGNORE INTO sources (source_id, name, source_type, created_at) "
                     "VALUES (?, ?, ?, ?)", (info["source_id"], f"Nguồn {info['source_id']}", stype, now))
        conn.execute("INSERT OR IGNORE INTO monitoring_sessions (session_id, source_id, policy_version, start_time, status) "
                     "VALUES (?, ?, ?, ?, 'active')", (info["session_id"], info["source_id"], info["policy_version"] or 1, now))
    else:
        conn.execute("UPDATE monitoring_sessions SET end_time = ?, status = ? WHERE session_id = ?",
                     (now, "error" if info.get("error") else "ended", info["session_id"]))
    conn.commit()
    conn.close()


LIVE_DEFAULT_SOURCE_ID = str(load_live_config().get("source_id", "cam0"))
MAX_PARALLEL = int(load_live_config().get("max_parallel", 4))
DISCOVERY_PORT = int(load_live_config().get("discovery_port", 50010))
_LIVES: dict[str, LiveCamera] = {}   # source_id -> LiveCamera: nhiều camera chạy đồng thời


def _full_camera_catalog() -> list[dict]:
    """Danh mục camera đầy đủ: 3 camera mặc định + các nguồn URL người dùng thêm (chỉ lấy nguồn is_active = 1)."""
    items = load_camera_catalog()
    have = {i["source_id"] for i in items}
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT source_id, name, rtsp_url FROM sources "
            "WHERE source_type = 'camera' AND is_active = 1 AND rtsp_url IS NOT NULL AND rtsp_url != ''"
        ).fetchall()
        all_db = conn.execute("SELECT source_id, name, is_active FROM sources").fetchall()
        names = {r["source_id"]: r["name"] for r in all_db}
        inactive = {r["source_id"] for r in all_db if r["is_active"] == 0}
    finally:
        conn.close()
    for r in rows:
        if r["source_id"] in have:
            continue
        items.append({
            "source_id": r["source_id"],
            "name": r["name"],
            "camera_index": r["rtsp_url"],
            "source_type": "camera",
            "in_use": False,
        })
    result = []
    for item in items:
        if item["source_id"] in inactive:
            continue
        db_name = names.get(item["source_id"])
        if db_name:
            item["name"] = db_name
        result.append(item)
    return result


def get_live(source_id: str) -> LiveCamera:
    """Lấy (hoặc tạo) LiveCamera cho một nguồn camera; mỗi nguồn một phiên độc lập."""
    live = _LIVES.get(source_id)
    if live is None:
        live = LiveCamera(on_event=_live_event, on_session=_live_session)
        _LIVES[source_id] = live
    return live


def active_lives() -> list[LiveCamera]:
    """Các LiveCamera đang chạy phiên (mọi nguồn)."""
    return [lv for lv in _LIVES.values() if lv.is_active()]


def stop_all_lives():
    for lv in list(_LIVES.values()):
        try:
            lv.stop()
        except Exception:
            pass


def any_live_running() -> bool:
    return any(lv.is_active() for lv in _LIVES.values())


@app.post("/api/live/start")
def live_start(payload: Optional[LiveStartSchema] = Body(default=None)):
    """Mở webcam hoặc tệp video và chạy chuỗi xử lý với chính sách mới nhất của nguồn tương ứng."""
    req = payload or LiveStartSchema()
    source_type = "file" if str(req.source).lower() == "file" else "camera"

    if source_type == "file":
        if not req.path or not str(req.path).strip():
            raise HTTPException(status_code=400, detail="Chưa chọn đường dẫn tệp video")
        p = Path(str(req.path)).expanduser()
        src_id = sanitize_video_source_id(p)
        ensure_source(src_id, standard_camera_name(src_id, p.name), "video", KNOWN_PPE)
        pol = get_policy(src_id)
        try:
            return get_live(src_id).start(
                pol["required_ppe"],
                pol["version"],
                source_type="file",
                file_path=str(p),
                playback_mode=req.mode,
                source_id=src_id,
            )
        except RuntimeError as e:
            raise HTTPException(status_code=409, detail=str(e))
    else:
        # chọn nguồn từ danh mục camera đầy đủ (cam0 + webcam + urlcam người dùng thêm)
        catalog = {c["source_id"]: c for c in _full_camera_catalog()}
        src_id = req.source_id or LIVE_DEFAULT_SOURCE_ID
        cam_entry = catalog.get(src_id)
        if cam_entry is None and isinstance(req.camera_index, int):
            src_id = f"webcam{req.camera_index}"
            cam_entry = catalog.get(src_id)
        if cam_entry is None:
            raise HTTPException(status_code=400,
                                detail=f"Không tìm thấy camera {src_id!r} trong danh mục. Hãy chọn lại trong dashboard.")
        # giới hạn số camera chạy pipeline đồng thời (configs/live.yaml: max_parallel)
        running = sum(1 for lv in _LIVES.values() if lv.is_active())
        already = src_id in _LIVES and _LIVES[src_id].is_active()
        if not already and running >= MAX_PARALLEL:
            raise HTTPException(status_code=409,
                                detail=f"Đã đạt tối đa {MAX_PARALLEL} camera chạy đồng thời "
                                       f"(configs/live.yaml: max_parallel). Hãy dừng bớt camera trước khi thêm.")
        ensure_source(src_id, standard_camera_name(src_id, cam_entry["name"]), "camera", KNOWN_PPE)
        pol = get_policy(src_id)
        cam_idx = req.camera_index if req.camera_index is not None else cam_entry["camera_index"]
        try:
            return get_live(src_id).start(
                pol["required_ppe"],
                pol["version"],
                source_type="camera",
                camera_index=cam_idx,
                source_id=src_id,
            )
        except RuntimeError as e:
            raise HTTPException(status_code=409, detail=str(e))


def _find_file_live() -> Optional[LiveCamera]:
    for lv in _LIVES.values():
        if lv.is_active() and lv.source_type == "file":
            return lv
    return None


@app.post("/api/live/pause")
def live_pause(source_id: Optional[str] = Query(default=None)):
    live = _LIVES.get(source_id) if source_id else _find_file_live()
    if live is None:
        raise HTTPException(status_code=409, detail="Không có phiên tệp video nào đang phát")
    try:
        return live.pause()
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/live/resume")
def live_resume(source_id: Optional[str] = Query(default=None)):
    live = _LIVES.get(source_id) if source_id else _find_file_live()
    if live is None:
        raise HTTPException(status_code=409, detail="Không có phiên tệp video nào đang tạm dừng")
    try:
        return live.resume()
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/live/stop")
def live_stop(source_id: Optional[str] = Query(default=None)):
    """Dừng một nguồn (source_id) hoặc toàn bộ camera đang chạy."""
    if source_id:
        live = _LIVES.get(source_id)
        if live is None:
            raise HTTPException(status_code=404, detail=f"Không có phiên nào cho nguồn {source_id}")
        return live.stop()
    stop_all_lives()
    return {"stopped": "all"}


@app.get("/api/live/status")
def live_status(source_id: Optional[str] = Query(default=None)):
    """Trạng thái một nguồn, hoặc nguồn mặc định/đang chạy nếu không truyền (tương thích ngược)."""
    if source_id:
        live = _LIVES.get(source_id)
        if live is None:
            raise HTTPException(status_code=404, detail=f"Không có phiên nào cho nguồn {source_id}")
        return live.status()
    lives = active_lives()
    if lives:
        return lives[0].status()
    return get_live(LIVE_DEFAULT_SOURCE_ID).status()


@app.get("/api/live/statuses")
def live_statuses():
    """Trạng thái của tất cả nguồn camera đang được theo dõi (một request cho cả dashboard).
    Bỏ qua các nguồn idle để dashboard hiện empty-state thay vì tile đen."""
    def _interesting(lv: LiveCamera) -> bool:
        return lv.is_active() or lv.state in ("starting", "stopping", "error")
    return {"cameras": [lv.status() for lv in _LIVES.values() if _interesting(lv)], "max_parallel": MAX_PARALLEL}


@app.get("/api/live/stream")
def live_stream(source_id: Optional[str] = Query(default=None)):
    """Khung đã vẽ dạng MJPEG (dùng trực tiếp trong <img src>). Kết thúc khi camera dừng."""
    live = _LIVES.get(source_id) if source_id else (active_lives() or [None])[0]
    if live is None or not live.is_active():
        raise HTTPException(status_code=409, detail="Camera chưa chạy")
    return StreamingResponse(live.mjpeg(), media_type="multipart/x-mixed-replace; boundary=frame",
                             headers={"Cache-Control": "no-store"})


@app.get("/api/live/snapshot")
def live_snapshot(source_id: Optional[str] = Query(default=None)):
    """Một ảnh JPEG mới nhất (để kiểm tra nhanh, không cần trình duyệt)."""
    live = _LIVES.get(source_id) if source_id else (active_lives() or [None])[0]
    if live is None:
        raise HTTPException(status_code=409, detail="Camera chưa chạy")
    jpg = live.latest_jpeg()
    if jpg is None:
        raise HTTPException(status_code=404, detail="Chưa có khung hình")
    return Response(content=jpg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


# === CÁC API QUẢN TRỊ ỨNG DỤNG DESKTOP (docs/desktop_app_plan.md mục 4.2) ===

@app.get("/api/cameras")
def list_cameras():
    """Danh mục camera người dùng có thể chọn theo dõi: webcam quét được + camera IP (Fofu)
    + các nguồn URL đã thêm + các camera tự quét được trong mạng LAN (UDP discovery)."""
    cfg = load_desktop_config()
    cam_cfg = cfg.get("camera") or {}
    max_idx = int(cam_cfg.get("max_probe_index", 3))
    active_int_indices = [lv.camera_index for lv in active_lives()
                          if lv.source_type == "camera" and isinstance(lv.camera_index, int)]
    webcams = probe_cameras(max_index=max_idx, active_indices=active_int_indices,
                            active_resolution=active_lives()[0].resolution if active_lives() else None)
    if not webcams:
        default_idx = int(cam_cfg.get("default_index", 0))
        webcams = [{
            "index": default_idx,
            "name": f"Webcam {default_idx} (Mặc định)",
            "width": int(cam_cfg.get("width", 1280)),
            "height": int(cam_cfg.get("height", 720)),
            "active": False,
        }]
    catalog = _full_camera_catalog()
    running = {lv.source_id for lv in active_lives()}
    for item in catalog:
        item["in_use"] = item["source_id"] in running
        if item["source_id"].startswith("webcam"):
            idx = int(item["source_id"].replace("webcam", ""))
            probe = next((w for w in webcams if w["index"] == idx), None)
            if probe:
                item["width"], item["height"] = probe["width"], probe["height"]
    return {
        "cameras": webcams,                       # giữ shape cũ cho nơi đang dùng
        "default_index": int(cam_cfg.get("default_index", 0)),
        "catalog": catalog,                        # danh sách chọn theo dõi (source_id + in_use)
        "discovered": get_discovered(),            # camera tự quét được trong mạng LAN
        "max_parallel": MAX_PARALLEL,
        "running": sorted(running),
    }


class CameraUrlSchema(BaseModel):
    name: str
    url: str


class SourceNameSchema(BaseModel):
    name: str


def _next_urlcam_id() -> str:
    conn = get_db()
    try:
        rows = conn.execute("SELECT source_id FROM sources WHERE source_id LIKE 'urlcam%'").fetchall()
    finally:
        conn.close()
    nums = [int(r["source_id"].replace("urlcam", "")) for r in rows
            if r["source_id"].replace("urlcam", "").isdigit()]
    return f"urlcam{max(nums, default=0) + 1}"


def _auto_add_discovered_worker():
    """Nền: mỗi 5 giây kiểm tra camera vừa được phát hiện trong LAN (UDP) và
    tự thêm vào danh mục (bảng sources, rtsp_url) nếu chưa có — người dùng chỉ
    cần chạy laptop_cam_server trên laptop khác, app tự thấy, tick chọn là chạy.
    Tắt bằng auto_add_discovered: false trong configs/live.yaml."""
    while True:
        time.sleep(5.0)
        try:
            if not bool(load_live_config().get("auto_add_discovered", True)):
                continue
            for cam in get_discovered():
                conn = get_db()
                try:
                    row = conn.execute("SELECT source_id, name FROM sources WHERE rtsp_url = ? LIMIT 1",
                                       (cam["url"],)).fetchone()
                finally:
                    conn.close()
                if row:
                    continue
                src_id = _next_urlcam_id()
                ensure_source(src_id, standard_camera_name(src_id, cam["name"]), "camera", KNOWN_PPE, rtsp_url=cam["url"])
                print(f"[discovery] tự thêm camera LAN: {src_id} = '{cam['name']}' -> {cam['url']}", flush=True)
        except Exception as e:
            print(f"[discovery] auto-add lỗi: {e!r}", flush=True)


@app.post("/api/cameras/url")
def add_camera_url(payload: CameraUrlSchema, request: Request):
    """Thêm camera ngoài bằng URL stream (MJPEG/RTSP) (chỉ Admin)."""
    _require_admin(request)
    url = str(payload.url).strip()
    name = str(payload.name).strip() or "Camera ngoài"
    if not url.lower().startswith(("http://", "https://", "rtsp://", "rtmp://")):
        raise HTTPException(status_code=400, detail="URL phải bắt đầu bằng http://, rtsp:// hoặc rtmp://")
    # trùng URL đã có thì trả lại nguồn cũ thay vì tạo trùng
    conn = get_db()
    try:
        row = conn.execute("SELECT source_id, name FROM sources WHERE rtsp_url = ? LIMIT 1", (url,)).fetchone()
    finally:
        conn.close()
    if row:
        return {"source_id": row["source_id"], "name": row["name"], "url": url, "existed": True}
    src_id = _next_urlcam_id()
    ensure_source(src_id, standard_camera_name(src_id, name), "camera", KNOWN_PPE, rtsp_url=url)
    return {"source_id": src_id, "name": name, "url": url, "existed": False}


@app.get("/api/cameras/discovered")
def list_discovered():
    """Camera trong mạng LAN tự quảng cáo qua UDP (laptop_cam_server) — còn 'thở' trong 12s gần nhất."""
    return {"discovered": get_discovered(), "discovery_port": DISCOVERY_PORT}


@app.put("/api/sources/{source_id}/name")
def rename_source_route(source_id: str, payload: SourceNameSchema, request: Request):
    """Đặt tên khu vực cho camera (chỉ Admin)."""
    _require_admin(request)
    name = str(payload.name).strip()
    if not name:
        raise HTTPException(status_code=400, detail="Tên nguồn không được để trống")
    conn = get_db()
    try:
        row = conn.execute("SELECT source_id FROM sources WHERE source_id = ?", (source_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Không có nguồn {source_id}")
    finally:
        conn.close()
    rename_source(source_id, standard_camera_name(source_id, name))
    return {"source_id": source_id, "name": name}


@app.get("/api/evidence/path")
def evidence_path():
    """Đường dẫn thư mục gốc chứa ảnh minh chứng (để nút 'Mở thư mục minh chứng' dùng)."""
    return {"path": str(get_evidence_dir())}


@app.get("/api/settings")
def get_settings():
    """Đọc cấu hình hiệu lực của ứng dụng desktop (kèm danh sách mẫu quy định PPE `presets` và thông số `detection`)."""
    cfg = load_desktop_config()
    pipe_path = resolve_resource("configs/pipeline.yaml")
    pipe_cfg = yaml.safe_load(pipe_path.read_text(encoding="utf-8")) if pipe_path.exists() else {}
    det_cfg = pipe_cfg.get("detector") or {}
    conf_map = det_cfg.get("conf") or {}
    comp_cfg = pipe_cfg.get("compliance") or {}
    temp_cfg = pipe_cfg.get("temporal") or {}
    ev_cfg = pipe_cfg.get("events") or {}

    def _scalar_val(v, default_val):
        if isinstance(v, dict):
            vals = [float(x) for x in v.values() if isinstance(x, (int, float))]
            return round(vals[0], 2) if vals else default_val
        if isinstance(v, (int, float)):
            return v
        return default_val

    default_detection = {
        "imgsz": int(det_cfg.get("imgsz") or 960),
        "conf_person": float(conf_map.get("person", 0.40)),
        "conf_ppe": float(conf_map.get("helmet", 0.30)),
        "tau_in": float(_scalar_val(comp_cfg.get("tau_in"), 0.70)),
        "tau_occ": float(_scalar_val(comp_cfg.get("tau_occ"), 0.40)),
        "area_min_px": int(_scalar_val(comp_cfg.get("area_min_px"), 900)),
        "T_on": float(temp_cfg.get("T_on", 5.0)),
        "T_off": float(temp_cfg.get("T_off", 2.0)),
        "n_on": int(temp_cfg.get("n_on", 15)),
        "theta_on": float(temp_cfg.get("theta_on", 0.70)),
        "evidence_interval_s": float(ev_cfg.get("evidence_interval_s", 3.0)),
        "relink_max_gap_s": float((ev_cfg.get("relink") or {}).get("max_gap_s", 10.0)),
    }
    user_det = cfg.get("detection") or {}
    merged_det = {**default_detection, **{k: v for k, v in user_det.items() if v is not None}}

    return {
        "camera": cfg.get("camera") or {},
        "processing": cfg.get("processing") or {},
        "paths": {"data_dir": str(get_data_dir(cfg)), "configured_data_dir": (cfg.get("paths") or {}).get("data_dir", "")},
        "retention": cfg.get("retention") or {},
        "alerts": cfg.get("alerts") or {},
        "presets": cfg.get("presets") or [],
        "detection": merged_det,
    }


@app.put("/api/settings")
def update_settings(request: Request, patch: dict[str, Any] = Body(...)):
    """Lưu cài đặt người dùng vào `%LOCALAPPDATA%\\PPEMonitor\\settings.yaml` (chỉ Admin)."""
    _require_admin(request)
    merged = save_user_settings(patch)
    alerts_cfg = merged.get("alerts") or {}
    if "auto_close_on_recover" in alerts_cfg:
        ac_flag = bool(alerts_cfg["auto_close_on_recover"])
        for lv in _LIVES.values():
            if lv.is_active():
                lv.set_auto_close_on_recover(ac_flag)
    return {
        "status": "ok",
        "message": "Đã lưu cài đặt hệ thống",
        "settings": {
            "camera": merged.get("camera") or {},
            "processing": merged.get("processing") or {},
            "paths": {"data_dir": str(get_data_dir(merged)), "configured_data_dir": (merged.get("paths") or {}).get("data_dir", "")},
            "retention": merged.get("retention") or {},
            "alerts": merged.get("alerts") or {},
            "presets": merged.get("presets") or [],
            "detection": merged.get("detection") or {},
        },
    }


@app.post("/api/settings/cleanup")
def cleanup_old_data(request: Request, req: Optional[CleanupRequestSchema] = Body(default=None)):
    """Xóa các sự kiện và ảnh minh chứng cũ hơn N ngày theo xác nhận của Admin."""
    _require_admin(request)
    cfg = load_desktop_config()
    days = int((req.keep_days if req and req.keep_days is not None else (cfg.get("retention") or {}).get("keep_days", 30)))
    if days < 1:
        raise HTTPException(status_code=400, detail="Số ngày giữ dữ liệu phải >= 1")
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT event_id, session_id FROM violation_events WHERE system_time < ? AND event_state = 'closed'",
        (cutoff,),
    )
    old_events = cur.fetchall()
    removed_files = 0
    ev_root = get_evidence_dir(cfg)

    for ev in old_events:
        cur.execute("SELECT file_path FROM event_evidence WHERE event_id = ?", (ev["event_id"],))
        for er in cur.fetchall():
            fname = Path(er["file_path"]).name
            candidate = ev_root / ev["session_id"] / fname
            if candidate.exists():
                try:
                    candidate.unlink()
                    removed_files += 1
                except Exception:
                    pass
        clip_cand = ev_root / ev["session_id"] / f"{ev['event_id']}_clip.mp4"
        if clip_cand.exists():
            try:
                clip_cand.unlink()
                removed_files += 1
            except Exception:
                pass
        cur.execute("DELETE FROM violation_events WHERE event_id = ?", (ev["event_id"],))

    conn.commit()
    conn.close()
    return {
        "status": "ok",
        "deleted_events": len(old_events),
        "deleted_files": removed_files,
        "keep_days": days,
    }


@app.get("/api/system")
def get_system_info():
    """Thông tin hệ thống, phần cứng GPU/CPU, dung lượng đĩa, đường dẫn dữ liệu và thông số mô hình (chỉ đọc)."""
    cfg = load_desktop_config()
    pipe_path = resolve_resource("configs/pipeline.yaml")
    pipe_cfg = yaml.safe_load(pipe_path.read_text(encoding="utf-8")) if pipe_path.exists() else {}

    det_cfg = pipe_cfg.get("detector") or {}
    det_rel = str(det_cfg.get("weights") or "")
    det_file = resolve_resource(det_rel) if det_rel else Path()
    det_exists = det_file.exists() and det_file.is_file()

    pose_cfg = pipe_cfg.get("pose") or {}
    part_cfg = pipe_cfg.get("part_cls") or {}

    gpu_available = False
    gpu_name = None
    torch_version = None
    try:
        import torch

        torch_version = torch.__version__
        gpu_available = bool(torch.cuda.is_available())
        if gpu_available:
            gpu_name = torch.cuda.get_device_name(0)
    except Exception:
        pass

    pref_dev = str((cfg.get("processing") or {}).get("device") or "auto").lower()
    active_device = "CPU"
    if pref_dev != "cpu" and gpu_available:
        active_device = f"CUDA ({gpu_name})"

    data_dir = get_data_dir(cfg)
    disk_free_gb = None
    disk_total_gb = None
    try:
        target_check = data_dir if data_dir.exists() else data_dir.parent
        usage = shutil.disk_usage(str(target_check))
        disk_free_gb = round(usage.free / (1024 ** 3), 2)
        disk_total_gb = round(usage.total / (1024 ** 3), 2)
    except Exception:
        pass

    low_disk_warn_gb = float((cfg.get("retention") or {}).get("low_disk_warn_gb", 2.0))

    return {
        "app_name": APP_NAME,
        "app_version": str((cfg.get("app") or {}).get("version") or APP_VERSION),
        "git_commit": _get_git_commit(),
        "desktop_mode": is_desktop_mode(),
        "compute": {
            "configured": pref_dev,
            "active_device": active_device,
            "gpu_available": gpu_available,
            "gpu_name": gpu_name,
            "torch_version": torch_version,
        },
        "storage": {
            "data_dir": str(data_dir),
            "db_path": str(get_db_path(cfg)),
            "evidence_dir": str(get_evidence_dir(cfg)),
            "logs_dir": str(get_logs_dir(cfg)),
            "disk_free_gb": disk_free_gb,
            "disk_total_gb": disk_total_gb,
            "low_disk_warning": bool(disk_free_gb is not None and disk_free_gb < low_disk_warn_gb),
        },
        "model": {
            "detector_weights": det_rel,
            "detector_model_name": det_file.parent.parent.name if len(det_file.parents) >= 2 else det_file.name,
            "detector_exists": det_exists,
            "detector_sha256": _short_sha256(det_file) if det_exists else None,
            "imgsz": det_cfg.get("imgsz") or 960,
            "conf_person": (det_cfg.get("conf") or {}).get("person", det_cfg.get("conf_person", 0.40)),
            "conf_ppe": (det_cfg.get("conf") or {}).get("helmet", det_cfg.get("conf_ppe", 0.30)),
            "conf_by_class": det_cfg.get("conf") or {},
            "pose_enabled": bool(pose_cfg.get("enabled")),
            "pose_weights": pose_cfg.get("weights"),
            "part_cls_enabled": bool(part_cfg.get("enabled")),
            "temporal": pipe_cfg.get("temporal") or {},
            "compliance": {
                "tau_in": 0.70 if isinstance((pipe_cfg.get("compliance") or {}).get("tau_in"), dict) else ((pipe_cfg.get("compliance") or {}).get("tau_in") or 0.70),
                "tau_occ": 0.40 if isinstance((pipe_cfg.get("compliance") or {}).get("tau_occ"), dict) else ((pipe_cfg.get("compliance") or {}).get("tau_occ") or 0.40),
                "area_min_px": 900 if isinstance((pipe_cfg.get("compliance") or {}).get("area_min_px"), dict) else ((pipe_cfg.get("compliance") or {}).get("area_min_px") or 900),
            },
        },
    }


def _collect_export_rows(
    source_id: Optional[str] = None,
    session_id: Optional[str] = None,
    state: Optional[str] = None,
    ppe: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    q: Optional[str] = None,
):
    conn = get_db()
    cur = conn.cursor()
    where_clause, params = _build_events_query(source_id, session_id, state, date_from, date_to, q)
    cur.execute(f"SELECT * FROM violation_events {where_clause} ORDER BY system_time DESC, confirmed_at DESC", params)
    rows = cur.fetchall()

    exported = []
    evidence_files: list[tuple[Path, str]] = []
    ev_root = get_evidence_dir()

    for r in rows:
        items = json.loads(r["missing_items"])
        if ppe and ppe not in items:
            continue

        cur.execute("SELECT file_path FROM event_evidence WHERE event_id = ? ORDER BY t ASC", (r["event_id"],))
        ev_rows = cur.fetchall()

        cur.execute(
            "SELECT feedback_type, false_alarm_items, notes FROM event_feedback WHERE event_id = ? ORDER BY id DESC LIMIT 1",
            (r["event_id"],),
        )
        fb = cur.fetchone()
        fb_str = ""
        if fb:
            fa_items = json.loads(fb["false_alarm_items"]) if fb["false_alarm_items"] else []
            fb_str = fb["feedback_type"]
            if fa_items:
                fb_str += f" ({','.join(fa_items)})"
            if fb["notes"]:
                fb_str += f": {fb['notes']}"

        for er in ev_rows:
            fname = Path(er["file_path"]).name
            candidate = ev_root / r["session_id"] / fname
            if not candidate.exists() and ev_root.exists():
                matches = list(ev_root.glob(f"**/{fname}"))
                if matches:
                    candidate = matches[0]
            if candidate.exists() and candidate.is_file():
                evidence_files.append((candidate, f"evidence/{r['session_id']}/{fname}"))
        clip_cand = ev_root / r["session_id"] / f"{r['event_id']}_clip.mp4"
        if clip_cand.exists() and clip_cand.is_file():
            evidence_files.append((clip_cand, f"evidence/{r['session_id']}/{clip_cand.name}"))

        exported.append({
            "event_id": r["event_id"],
            "source_id": r["source_id"],
            "session_id": r["session_id"],
            "track_id": r["track_id"],
            "status": r["event_state"],
            "missing_items": ", ".join(items),
            "started_at": r["system_time"],
            "confirmed_at": round(float(r["confirmed_at"] or 0.0), 2),
            "closed_at": round(float(r["end_time"]), 2) if r["end_time"] is not None else "",
            "close_reason": r["close_reason"] or "",
            "policy_version": r["policy_version"],
            "evidence_count": len(ev_rows),
            "feedback": fb_str,
        })

    conn.close()
    return exported, evidence_files


def _build_csv_bytes(rows: list[dict[str, Any]]) -> bytes:
    """Tạo nội dung CSV mã hóa UTF-8 có BOM (\ufeff) để Microsoft Excel mở hiển thị đúng tiếng Việt."""
    fieldnames = [
        "event_id",
        "source_id",
        "session_id",
        "track_id",
        "status",
        "missing_items",
        "started_at",
        "confirmed_at",
        "closed_at",
        "close_reason",
        "policy_version",
        "evidence_count",
        "feedback",
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return "\ufeff".encode("utf-8") + buf.getvalue().encode("utf-8")


@app.get("/api/export/events.csv")
def export_events_csv(
    source_id: Optional[str] = None,
    session_id: Optional[str] = None,
    state: Optional[str] = None,
    ppe: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    q: Optional[str] = None,
):
    """Xuất danh sách sự kiện theo bộ lọc ra tệp CSV (UTF-8 có BOM cho Excel)."""
    rows, _ = _collect_export_rows(source_id, session_id, state, ppe, date_from, date_to, q)
    csv_bytes = _build_csv_bytes(rows)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    headers = {"Content-Disposition": f'attachment; filename="ppe_events_{stamp}.csv"'}
    return Response(content=csv_bytes, media_type="text/csv; charset=utf-8", headers=headers)


@app.get("/api/export/events.zip")
def export_events_zip(
    source_id: Optional[str] = None,
    session_id: Optional[str] = None,
    state: Optional[str] = None,
    ppe: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    q: Optional[str] = None,
):
    """Xuất gói ZIP gồm bảng `events.csv` và toàn bộ tệp ảnh minh chứng của các sự kiện theo bộ lọc."""
    rows, ev_files = _collect_export_rows(source_id, session_id, state, ppe, date_from, date_to, q)
    csv_bytes = _build_csv_bytes(rows)
    zip_buf = io.BytesIO()
    added_arcs = set()
    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("events.csv", csv_bytes)
        for src_path, arcname in ev_files:
            if arcname not in added_arcs:
                zf.write(src_path, arcname=arcname)
                added_arcs.add(arcname)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    headers = {"Content-Disposition": f'attachment; filename="ppe_events_evidence_{stamp}.zip"'}
    return Response(content=zip_buf.getvalue(), media_type="application/zip", headers=headers)


@app.get("/api/health")
def health_check():
    """Kiểm tra trạng thái sẵn sàng của máy chủ nội bộ (dùng bởi cửa sổ desktop lúc khởi động)."""
    running = [lv.source_id for lv in active_lives()]
    return {
        "status": "ok",
        "desktop": is_desktop_mode(),
        "live_state": "running" if running else (get_live(LIVE_DEFAULT_SOURCE_ID).state or "idle"),
        "running_cameras": running,
    }


@app.post("/api/desktop/focus")
def desktop_focus():
    """Đưa cửa sổ đang mở lên trước khi người dùng bấm mở ứng dụng lần thứ hai."""
    if callable(_FOCUS_CALLBACK):
        try:
            _FOCUS_CALLBACK()
        except Exception:
            pass
    return {"status": "ok"}


# Mount Static Files Dashboard
DASHBOARD_DIR = resolve_resource("dashboard")
if not DASHBOARD_DIR.exists():
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/dashboard", StaticFiles(directory=str(DASHBOARD_DIR), html=True), name="dashboard")
