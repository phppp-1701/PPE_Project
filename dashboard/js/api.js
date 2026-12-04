/* ==========================================================================
   PPE MONITOR — LỚP GIAO TIẾP API, HẰNG SỐ NGHIỆP VỤ & TIỆN ÍCH GIAO DIỆN
   ========================================================================== */

export const API_BASE = window.location.protocol.startsWith('http')
  ? window.location.origin
  : 'http://127.0.0.1:8000';

export const PPE_KEYS = ['helmet', 'vest', 'gloves', 'goggles', 'boots'];

export const PPE_META = {
  helmet: {
    code: 'M',
    name: 'Mũ bảo hộ',
    region: 'Vùng đầu',
    rule: 'Chỉ tính mũ bảo hộ công nghiệp; bộ phân loại bác bỏ mũ thường khi nhìn thẳng.',
  },
  vest: {
    code: 'A',
    name: 'Áo phản quang',
    region: 'Vùng thân trên',
    rule: 'Áo bảo hộ / áo phản quang che phủ phần thân trên của người lao động.',
  },
  gloves: {
    code: 'G',
    name: 'Găng tay bảo hộ',
    region: 'Hai cổ tay (xét riêng từng tay)',
    rule: 'Xét độc lập tay trái và tay phải khi cổ tay nhìn rõ; một tay thiếu vẫn tính là thiếu găng.',
  },
  goggles: {
    code: 'K',
    name: 'Kính bảo hộ',
    region: 'Vùng mắt / mặt',
    rule: 'Chỉ tính kính bảo hộ đang đeo trên mắt; kính cận và kính râm thông thường không được tính.',
  },
  boots: {
    code: 'U',
    name: 'Ủng / Giày bảo hộ',
    region: 'Hai cổ chân (xét riêng từng chân)',
    rule: 'Chỉ tính ủng hoặc giày bảo hộ nhìn rõ; dép và giày vải thường bị bộ phân loại bác bỏ.',
  },
};

export const STATE_LABELS = {
  active: 'Đang vi phạm',
  pending_observation: 'Chờ quan sát',
  pending_verification: 'Chờ xác minh',
  in_progress: 'Đang xử lý',
  closed: 'Đã đóng',
};

export const CLOSE_REASON_LABELS = {
  recovered: 'Đã khắc phục đầy đủ',
  recovered_pending_admin: 'Đã đeo lại PPE (Chờ Admin đóng)',
  session_ended_unverified: 'Chờ xác minh (hết phiên)',
  policy_changed: 'Đổi quy định PPE',
  app_crash_recovered: 'Đóng tự động khi khởi động lại',
  manual_verified_fixed: 'Xác minh đã khắc phục',
  manual_false_alarm: 'Báo động sai (đã kiểm tra)',
  manual_reminded: 'Đã nhắc nhở & xử lý tại chỗ',
};

export const HELP_TOPICS = {
  inspector: {
    title: 'Bảng Đối tượng trong khung hình',
    body: [
      'Hiển thị danh sách từng người đang được ByteTrack theo dõi trong khung hình hiện tại (mã ID chỉ có ý nghĩa tạm thời trong phiên, không lưu danh tính cá nhân).',
      'Mỗi người có 5 ô chỉ báo tương ứng M (Mũ), A (Áo), G (Găng), K (Kính), U (Ủng):',
      '• Đạt (Xanh lá): Hệ thống xác nhận người đó đang mang trang bị hợp lệ.',
      '• Thiếu (Đỏ): Vùng cơ thể nhìn rõ nhưng không có trang bị bảo hộ.',
      '• Khuất / Chưa rõ (Xám): Bộ phận bị che khuất, quay lưng hoặc ở quá xa — hệ thống không kết luận phạt oan.',
      '• Tắt (Mờ): Trang bị không nằm trong quy định bắt buộc của nguồn hiện tại.',
    ],
  },
  policy: {
    title: 'Quy định PPE bắt buộc theo nguồn',
    body: [
      'Mỗi nguồn (Webcam hoặc từng tệp Video) có quy định PPE bắt buộc riêng và được đánh số phiên bản tự động.',
      'Khi gạt công tắc hoặc chọn Mẫu thiết lập nhanh (Công trường, Hàn / mài, Kho bãi), thay đổi được áp dụng ngay lập tức ở khung hình kế tiếp.',
      'Nếu nguồn đang chạy, mọi sự kiện đang mở sẽ được đóng với lý do "Đổi quy định PPE" và bộ đếm cửa sổ thời gian sẽ tính lại từ đầu theo quy định mới.',
    ],
  },
  legend: {
    title: 'Quy ước màu sắc & ký hiệu trên khung hình',
    body: [
      'Khung chữ nhật quanh người và các nhãn chữ M / A / G / K / U trên luồng video tuân thủ quy tắc thống nhất toàn hệ thống:',
      '• Xanh lá: Đã trang bị đầy đủ (Có).',
      '• Đỏ: Phát hiện thiếu trang bị bắt buộc (Thiếu).',
      '• Trắng / Xám: Chưa đủ điều kiện quan sát để kết luận (bị che khuất, quá nhỏ, ngoài khung).',
      '• Khung người xanh dương: Người mới bước vào vùng quan sát, đang tích lũy cửa sổ thời gian.',
      '• Khung nét đứt xám: Đối tượng tạm thời mất dấu, đang giữ mã theo dõi.',
    ],
  },
  export: {
    title: 'Xuất dữ liệu CSV và gói ảnh minh chứng (ZIP)',
    body: [
      'Dữ liệu xuất ra tuân theo đúng các bộ lọc đang chọn trên màn hình Nhật ký vi phạm (Phiên, Nguồn, Trạng thái, Loại PPE, Khoảng thời gian).',
      '• Xuất CSV: Bảng dữ liệu mã hóa UTF-8 có BOM, mở trực tiếp bằng Microsoft Excel hiển thị đúng tiếng Việt.',
      '• Xuất ZIP: Bao gồm tệp events.csv kèm toàn bộ thư mục ảnh chụp minh chứng của các sự kiện tương ứng.',
    ],
  },
  device: {
    title: 'Thiết bị suy luận (GPU NVIDIA CUDA / CPU)',
    body: [
      'Hệ thống ưu tiên chạy mô hình YOLO11 và bộ phân loại trên GPU NVIDIA (CUDA) để đạt tốc độ thời gian thực (>= 20 FPS).',
      'Nếu máy tính không có GPU NVIDIA hoặc chọn chế độ CPU, hệ thống vẫn hoạt động đầy đủ chức năng nhưng tốc độ xử lý khung hình sẽ chậm hơn.',
    ],
  },
};

const AUTH_TOKEN_KEY = 'ppe_auth_token';
const AUTH_USER_KEY = 'ppe_auth_user';

export function getAuthToken() {
  try {
    return localStorage.getItem(AUTH_TOKEN_KEY) || '';
  } catch (_) {
    return '';
  }
}

export function getCurrentUser() {
  try {
    const raw = localStorage.getItem(AUTH_USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (_) {
    return null;
  }
}

export function setAuthSession(token, user) {
  try {
    if (token) localStorage.setItem(AUTH_TOKEN_KEY, token);
    if (user) localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
  } catch (_) {}
}

export function clearAuthSession() {
  try {
    localStorage.removeItem(AUTH_TOKEN_KEY);
    localStorage.removeItem(AUTH_USER_KEY);
  } catch (_) {}
}

export function isAdminUser() {
  const u = getCurrentUser();
  return !u || u.role === 'admin';
}

function authHeaders(extra = {}) {
  const tok = getAuthToken();
  return tok ? { ...extra, 'X-Auth-Token': tok } : { ...extra };
}

export async function apiGet(path) {
  const res = await fetch(`${API_BASE}${path}`, {
    cache: 'no-store',
    headers: authHeaders(),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Lỗi HTTP ${res.status}`);
  }
  return data;
}

export async function apiSend(path, method = 'POST', body = undefined) {
  const opts = {
    method,
    headers: authHeaders(),
  };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(`${API_BASE}${path}`, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Lỗi HTTP ${res.status}`);
  }
  return data;
}

export function fmtClock(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  const p = (n) => String(n).padStart(2, '0');
  return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())} ${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()}`;
}

export function fmtTimeShort(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  const p = (n) => String(n).padStart(2, '0');
  return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

export function fmtSeconds(sec) {
  const s = Math.max(0, Number(sec) || 0);
  const mins = Math.floor(s / 60);
  const rem = (s % 60).toFixed(1).padStart(4, '0');
  return `${String(mins).padStart(2, '0')}:${rem}`;
}

export function fmtDurationVi(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  const remS = s % 60;
  if (m < 60) return remS ? `${m}m ${remS}s` : `${m}m`;
  const h = Math.floor(m / 60);
  const remM = m % 60;
  return remM ? `${h}h ${remM}m` : `${h}h`;
}

export function fmtVideoTime(sec) {
  const total = Math.max(0, Math.round(Number(sec) || 0));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const p = (n) => String(n).padStart(2, '0');
  return h > 0 ? `${h}:${p(m)}:${p(s)}` : `${p(m)}:${p(s)}`;
}

export function isVideoFileSource(ev) {
  if (!ev) return false;
  if (ev.source_type === 'file' || ev.source_type === 'video') return true;
  if (ev.source_type === 'camera') return false;
  return String(ev.source_id || '').startsWith('video');
}

export function formatEventMoment(ev, tSec, { withDate = false } = {}) {
  const t = Number(tSec);
  if (!Number.isFinite(t)) return '—';
  if (isVideoFileSource(ev)) {
    return fmtVideoTime(t);
  }
  const baseMs = ev?.system_time ? Date.parse(ev.system_time) : NaN;
  const confS = Number(ev?.confirmed_at);
  if (Number.isFinite(baseMs) && Number.isFinite(confS)) {
    const d = new Date(baseMs + (t - confS) * 1000);
    if (!Number.isNaN(d.getTime())) {
      const p = (n) => String(n).padStart(2, '0');
      const hms = `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
      return withDate ? `${hms} ${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()}` : hms;
    }
  }
  return fmtVideoTime(t);
}

export function showToast(message, variant = 'info', actionLabel = null, onAction = null) {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const item = document.createElement('div');
  item.className = `toast-item ${variant === 'danger' ? 'toast-danger' : variant === 'ok' ? 'toast-ok' : ''}`;

  const textSpan = document.createElement('span');
  textSpan.textContent = message;
  item.appendChild(textSpan);

  if (actionLabel && typeof onAction === 'function') {
    const btn = document.createElement('button');
    btn.className = 'btn btn-sm';
    btn.textContent = actionLabel;
    btn.onclick = () => {
      onAction();
      item.remove();
    };
    item.appendChild(btn);
  }

  container.appendChild(item);
  setTimeout(() => {
    if (item.parentNode) item.remove();
  }, 4500);
}

let audioCtx = null;
function playTone(ctx, freq, startOffsetS, durationS, peakGain = 0.14, type = 'triangle') {
  const t0 = ctx.currentTime + startOffsetS;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, t0);
  gain.gain.setValueAtTime(0.0001, t0);
  gain.gain.linearRampToValueAtTime(peakGain, t0 + 0.015);
  gain.gain.exponentialRampToValueAtTime(0.0008, t0 + durationS);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(t0);
  osc.stop(t0 + durationS + 0.01);
}

export function playAlertBeep(kind = 'new') {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    if (!audioCtx) audioCtx = new Ctx();
    if (audioCtx.state === 'suspended') audioCtx.resume();

    if (kind === 'reminder') {
      playTone(audioCtx, 680, 0.0, 0.18, 0.11, 'sine');
    } else if (kind === 'anomaly') {
      playTone(audioCtx, 520, 0.0, 0.16, 0.13, 'sawtooth');
      playTone(audioCtx, 390, 0.18, 0.22, 0.13, 'sawtooth');
    } else {
      // Còi 2 tông rõ ràng khi phát hiện vi phạm mới
      playTone(audioCtx, 920, 0.0, 0.13, 0.16, 'triangle');
      playTone(audioCtx, 690, 0.14, 0.14, 0.15, 'triangle');
      playTone(audioCtx, 920, 0.30, 0.20, 0.17, 'triangle');
    }
  } catch (_) {
    // Bỏ qua nếu thiết bị âm thanh không sẵn sàng
  }
}

export function hasDesktopBridge() {
  return Boolean(window.pywebview && window.pywebview.api);
}

export async function toggleAppFullscreen() {
  if (hasDesktopBridge() && typeof window.pywebview.api.toggle_fullscreen === 'function') {
    await window.pywebview.api.toggle_fullscreen();
    return;
  }
  if (!document.fullscreenElement) {
    document.documentElement.requestFullscreen?.().catch(() => {});
  } else {
    document.exitFullscreen?.().catch(() => {});
  }
}

export function openHelpModal(topicKey) {
  const topic = HELP_TOPICS[topicKey];
  if (!topic) return;
  const modal = document.getElementById('help-popover-modal');
  const titleEl = document.getElementById('help-popover-title');
  const bodyEl = document.getElementById('help-popover-body');
  if (!modal || !titleEl || !bodyEl) return;

  titleEl.textContent = topic.title;
  bodyEl.innerHTML = topic.body.map((line) => `<p style="margin-bottom: 8px; color: var(--text-secondary);">${line}</p>`).join('');
  modal.classList.add('open');
}

export function closeHelpModal() {
  const modal = document.getElementById('help-popover-modal');
  if (modal) modal.classList.remove('open');
}
