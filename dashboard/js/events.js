/* ==========================================================================
   PPE MONITOR — MODULE 2: NHẬT KÝ VI PHẠM, CHI TIẾT MINH CHỨNG & XUẤT DỮ LIỆU
   ========================================================================== */

import {
  API_BASE,
  CLOSE_REASON_LABELS,
  PPE_KEYS,
  PPE_META,
  apiGet,
  apiSend,
  fmtClock,
  fmtDurationVi,
  fmtVideoTime,
  formatEventMoment,
  getCurrentUser,
  hasDesktopBridge,
  isAdminUser,
  isVideoFileSource,
  showToast,
} from './api.js';
import { monitorState, renderLiveAlertFeed } from './monitor.js';

export const eventsState = {
  allEvents: [],
  sessions: [],
  currentPage: 1,
  pageSize: 50,
  sessionFilterTouched: false,
  hasSearched: false,
  currentEventData: null,
  currentFrameIdx: 0,
  currentModalReadOnly: false,
  showRawTimeline: false,
};

export function isSessionFilterUntouched() {
  return !eventsState.sessionFilterTouched;
}

export function onSessionFilterAutoChanged(resetTouch = false) {
  if (resetTouch) {
    eventsState.sessionFilterTouched = false;
  }
}

export async function loadEventsAndSessions() {
  try {
    const [eventsRes, sessionsRes] = await Promise.all([
      apiGet('/api/events?limit=2000'),
      apiGet('/api/sessions?limit=60').catch(() => []),
    ]);
    eventsState.allEvents = eventsRes.events || [];
    eventsState.sessions = Array.isArray(sessionsRes) ? sessionsRes : [];

    populateSessionSelect();
    renderEventsTable();
    renderLiveAlertFeed(eventsState.allEvents);
  } catch (err) {
    console.error('Lỗi tải danh sách sự kiện:', err);
  }
}

function populateSessionSelect() {
  const sel = document.getElementById('filter-session');
  if (!sel) return;
  const currentVal = sel.value;

  const baseOptions = [
    `<option value="">Tất cả các phiên</option>`,
    `<option value="live">Phiên trực tiếp gần nhất</option>`,
  ];
  const sessionOptions = eventsState.sessions.map(
    (s) => `<option value="${s.session_id}">${s.session_id} (${s.event_count || 0} sự kiện)</option>`
  );
  sel.innerHTML = baseOptions.concat(sessionOptions).join('');

  if ([...sel.options].some((o) => o.value === currentVal)) {
    sel.value = currentVal;
  }
}

export function getFilteredEvents() {
  const srcFilter = document.getElementById('filter-source')?.value || '';
  const stateFilter = document.getElementById('filter-state')?.value || '';
  const ppeFilter = document.getElementById('filter-ppe')?.value || '';
  const sessionFilter = document.getElementById('filter-session')?.value || '';
  const dateFrom = document.getElementById('filter-date-from')?.value || '';
  const dateTo = document.getElementById('filter-date-to')?.value || '';
  const q = (document.getElementById('filter-q')?.value || '').trim().toLowerCase();

  return eventsState.allEvents.filter((ev) => {
    if (sessionFilter === 'live') {
      // nhiều camera cùng lúc: lấy sự kiện của mọi phiên đang chạy
      if (!monitorState.activeSessionIds.has(ev.session_id)) return false;
    } else if (sessionFilter && ev.session_id !== sessionFilter) {
      return false;
    }
    if (srcFilter && ev.source_id !== srcFilter) return false;
    if (stateFilter) {
      const effectiveState =
        ev.event_state === 'closed' && ev.close_reason === 'session_ended_unverified'
          ? 'pending_verification'
          : ev.event_state;
      if (effectiveState !== stateFilter) return false;
    }
    if (ppeFilter && !(ev.missing_items || []).includes(ppeFilter)) return false;
    if (dateFrom && (ev.system_time || '') < dateFrom) return false;
    if (dateTo && (ev.system_time || '') > `${dateTo}T23:59:59`) return false;
    if (q) {
      const hay = `${ev.event_id} ${ev.session_id} ${ev.source_id} ${ev.track_id}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

export function toggleEventFilterPopover(ev) {
  if (ev) ev.stopPropagation();
  const pop = document.getElementById('events-filter-popover');
  if (pop) pop.classList.toggle('open');
}

export function runEventSearch(presetState = null) {
  if (presetState !== null) {
    const stEl = document.getElementById('filter-state');
    if (stEl) stEl.value = presetState;
  }
  eventsState.hasSearched = true;
  eventsState.currentPage = 1;
  renderEventsTable();
}

export function resetEventFilters() {
  ['filter-source', 'filter-state', 'filter-ppe', 'filter-date-from', 'filter-date-to', 'filter-q'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
  const ses = document.getElementById('filter-session');
  if (ses) ses.value = '';
  eventsState.sessionFilterTouched = true;
  eventsState.hasSearched = false;
  eventsState.currentPage = 1;
  renderEventsTable();
}

export function changeEventsPage(delta) {
  const filtered = getFilteredEvents();
  const totalPages = Math.max(1, Math.ceil(filtered.length / eventsState.pageSize));
  const next = Math.min(totalPages, Math.max(1, eventsState.currentPage + delta));
  eventsState.currentPage = next;
  renderEventsTable();
}

function middleTruncate(str, maxLen = 22) {
  if (!str || str.length <= maxLen) return str || '';
  const half = Math.floor((maxLen - 1) / 2);
  return `${str.slice(0, half)}…${str.slice(str.length - half)}`;
}

export async function deleteEventItem(eventId, e) {
  if (e) e.stopPropagation();
  if (!isAdminUser()) {
    showToast('Chỉ tài khoản Admin mới có quyền xóa sự kiện.', 'danger');
    return;
  }
  const ok = window.confirm('Xác nhận xóa vĩnh viễn sự kiện vi phạm và ảnh/clip minh chứng kèm theo?');
  if (!ok) return;
  try {
    await apiSend(`/api/events/${encodeURIComponent(eventId)}`, 'DELETE');
    eventsState.allEvents = eventsState.allEvents.filter((ev) => ev.event_id !== eventId);
    renderEventsTable();
    renderLiveAlertFeed(eventsState.allEvents);
    if (window.loadStatsView) window.loadStatsView();
    showToast('Đã xóa sự kiện vi phạm.', 'ok');
  } catch (err) {
    showToast(`Không xóa được sự kiện: ${err.message}`, 'danger');
  }
}

export async function pruneMissingEvents() {
  const ok = window.confirm('Xóa vĩnh viễn toàn bộ các sự kiện đã mất tệp ảnh minh chứng trên ổ đĩa?');
  if (!ok) return;
  try {
    const res = await apiSend('/api/events/prune-missing', 'POST');
    showToast(`Đã dọn ${res.deleted_count || 0} sự kiện mất ảnh.`, 'ok');
    await loadEventsAndSessions();
    if (window.loadStatsView) window.loadStatsView();
  } catch (err) {
    showToast(`Lỗi dọn sự kiện: ${err.message}`, 'danger');
  }
}

export function renderEventsTable() {
  const tbody = document.getElementById('events-tbody');
  if (!tbody) return;

  const pageInfo = document.getElementById('events-page-info');
  const prevBtn = document.getElementById('events-prev-btn');
  const nextBtn = document.getElementById('events-next-btn');

  if (!eventsState.hasSearched) {
    if (pageInfo) pageInfo.textContent = `Tổng ${eventsState.allEvents.length} bản ghi — chưa lọc`;
    if (prevBtn) prevBtn.disabled = true;
    if (nextBtn) nextBtn.disabled = true;
    tbody.innerHTML = `
      <tr>
        <td colspan="8" style="text-align: center; padding: 48px 20px; color: var(--text-muted);">
          <div style="font-size: 14px; color: var(--text-secondary); margin-bottom: 12px;">
            Chọn nguồn hoặc điều kiện tìm kiếm rồi bấm <strong>Tìm kiếm</strong> để hiển thị nhật ký vi phạm.
          </div>
          <div style="display: inline-flex; gap: 8px;">
            <button class="btn btn-primary" onclick="window.runEventSearch('')">Xem tất cả (${eventsState.allEvents.length})</button>
            <button class="btn" onclick="window.runEventSearch('pending_verification')">Lọc chờ xác minh</button>
          </div>
        </td>
      </tr>`;
    return;
  }

  const sessionFilter = document.getElementById('filter-session')?.value || '';
  const filtered = getFilteredEvents();
  const total = filtered.length;
  const totalPages = Math.max(1, Math.ceil(total / eventsState.pageSize));
  if (eventsState.currentPage > totalPages) {
    eventsState.currentPage = totalPages;
  }

  if (pageInfo) {
    pageInfo.textContent = `Hiển thị ${total ? (eventsState.currentPage - 1) * eventsState.pageSize + 1 : 0}–${Math.min(
      total,
      eventsState.currentPage * eventsState.pageSize
    )} / ${total} sự kiện (Trang ${eventsState.currentPage}/${totalPages})`;
  }
  if (prevBtn) prevBtn.disabled = eventsState.currentPage <= 1;
  if (nextBtn) nextBtn.disabled = eventsState.currentPage >= totalPages;

  if (!filtered.length) {
    const emptyText =
      sessionFilter === 'live'
        ? monitorState.liveSessionId
          ? `Chưa có sự kiện vi phạm nào trong phiên ${monitorState.liveSessionId}.`
          : 'Chưa có phiên trực tiếp đang mở. Chọn "Tất cả phiên" để tra cứu lịch sử.'
        : 'Không có sự kiện vi phạm nào khớp với bộ lọc hiện tại.';
    tbody.innerHTML = `<tr><td colspan="8" style="text-align: center; color: var(--text-muted); padding: 32px;">${emptyText}</td></tr>`;
    return;
  }

  const startIdx = (eventsState.currentPage - 1) * eventsState.pageSize;
  const pageRows = filtered.slice(startIdx, startIdx + eventsState.pageSize);

  tbody.innerHTML = pageRows
    .map((ev) => {
      let stateHtml = '';
      if (ev.event_state === 'active') {
        stateHtml = `<span class="status-cell"><span class="status-dot alarm"></span>Đang vi phạm</span>`;
      } else if (ev.event_state === 'pending_verification' || (ev.event_state === 'closed' && ev.close_reason === 'session_ended_unverified')) {
        stateHtml = `<span class="status-cell"><span class="status-dot warn"></span>Chờ xác minh</span>`;
      } else if (ev.event_state === 'in_progress') {
        stateHtml = `<span class="status-cell"><span class="status-dot" style="background:var(--accent);"></span>Đã nhắc nhở</span>`;
      } else if (ev.event_state === 'pending_observation') {
        stateHtml = `<span class="status-cell"><span class="status-dot warn"></span>Chờ quan sát</span>`;
      } else {
        stateHtml = `<span class="status-cell"><span class="status-dot ok"></span>Đã đóng</span>`;
      }

      const fullPpeNames = (ev.missing_items || []).map((it) => PPE_META[it]?.name || it).join(', ');
      const ppeHtml =
        ev.missing_items && ev.missing_items.length
          ? `<span class="ppe-inline-codes" title="${fullPpeNames}">${fullPpeNames}</span>`
          : ev.close_reason === 'recovered' || ev.close_reason === 'recovered_pending_admin'
          ? `<span style="color: var(--text-muted); font-size: 12px;">Đã khắc phục</span>`
          : `<span style="color: var(--text-muted); font-size: 12px;">Chờ xác minh</span>`;

      const closeText = CLOSE_REASON_LABELS[ev.close_reason] || ev.close_reason || '';
      const fbText = ev.feedback === 'correct' ? 'Báo đúng' : ev.feedback === 'false_alarm' ? 'Báo sai' : '';
      const metaSub = [closeText, fbText].filter(Boolean).join(' · ') || '—';
      const durSec = Math.max(0, (ev.end_time || ev.last_seen_time || ev.confirmed_at) - ev.start_time);
      const timeMetaSub = isVideoFileSource(ev)
        ? `Video ${fmtVideoTime(ev.confirmed_at)} · Kéo dài ${fmtDurationVi(durSec)}`
        : `Kéo dài ${fmtDurationVi(durSec)}`;

      const thumbUrl = ev.thumbnail_url
        ? ev.thumbnail_url.startsWith('http')
          ? ev.thumbnail_url
          : `${API_BASE}${ev.thumbnail_url}`
        : '';
      const thumbHtml = thumbUrl
        ? `<div class="ev-thumb-box"><img src="${thumbUrl}" alt="Minh chứng" onerror="this.parentElement.innerHTML='<span style=&quot;color:var(--text-dim);font-size:11px;&quot;>—</span>'"></div>`
        : `<span style="color: var(--text-dim); font-size: 11px;">—</span>`;

      return `
        <tr data-event-id="${ev.event_id}" onclick="window.viewEvent('${ev.event_id}', { readOnly: false })">
          <td style="width: 64px;">${thumbHtml}</td>
          <td class="mono" style="white-space: nowrap;">
            <div style="font-weight: 500; color: var(--text-primary);">${fmtClock(ev.system_time)}</div>
            <div style="font-size: 11px; color: var(--text-muted);">${timeMetaSub}</div>
          </td>
          <td style="max-width: 150px;" title="${ev.source_id} (${ev.session_id})">
            <div style="color: var(--text-secondary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">${middleTruncate(ev.source_id, 22)}</div>
          </td>
          <td class="mono" style="white-space: nowrap; color: var(--text-primary);">ID ${String(ev.track_id).padStart(2, '0')}</td>
          <td style="max-width: 240px;">${ppeHtml}</td>
          <td style="white-space: nowrap;">${stateHtml}</td>
          <td style="font-size: 11.5px; color: var(--text-muted); max-width: 180px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" title="${metaSub}">${metaSub}</td>
          <td style="white-space: nowrap; text-align: right;">
            <button class="btn btn-sm" onclick="event.stopPropagation(); window.viewEvent('${ev.event_id}', { readOnly: false })">Chi tiết</button>
            ${
              isAdminUser()
                ? `<button class="btn btn-sm btn-danger" onclick="window.deleteEventItem('${ev.event_id}', event)" title="Xóa sự kiện này (Quyền Admin)">Xóa</button>`
                : ''
            }
          </td>
        </tr>
      `;
    })
    .join('');
}

export async function exportEvents(kind = 'csv') {
  const srcFilter = document.getElementById('filter-source')?.value || '';
  const stateFilter = document.getElementById('filter-state')?.value || '';
  const ppeFilter = document.getElementById('filter-ppe')?.value || '';
  const sessionFilterRaw = document.getElementById('filter-session')?.value || '';
  const sessionFilter = sessionFilterRaw === 'live' ? monitorState.liveSessionId || '' : sessionFilterRaw;
  const dateFrom = document.getElementById('filter-date-from')?.value || '';
  const dateTo = document.getElementById('filter-date-to')?.value || '';
  const q = (document.getElementById('filter-q')?.value || '').trim();

  const params = new URLSearchParams();
  if (srcFilter) params.set('source_id', srcFilter);
  if (sessionFilter) params.set('session_id', sessionFilter);
  if (stateFilter) params.set('state', stateFilter);
  if (ppeFilter) params.set('ppe', ppeFilter);
  if (dateFrom) params.set('date_from', dateFrom);
  if (dateTo) params.set('date_to', dateTo);
  if (q) params.set('q', q);

  const endpoint = kind === 'zip' ? '/api/export/events.zip' : '/api/export/events.csv';
  const queryStr = params.toString();
  const fullUrl = `${API_BASE}${endpoint}${queryStr ? `?${queryStr}` : ''}`;

  const now = new Date();
  const p = (n) => String(n).padStart(2, '0');
  const stamp = `${now.getFullYear()}${p(now.getMonth() + 1)}${p(now.getDate())}_${p(now.getHours())}${p(now.getMinutes())}`;
  const defaultName = kind === 'zip' ? `ppe_events_evidence_${stamp}.zip` : `ppe_events_${stamp}.csv`;

  if (hasDesktopBridge() && typeof window.pywebview.api.export_from_url === 'function') {
    try {
      const savedPath = await window.pywebview.api.export_from_url(fullUrl, defaultName, kind);
      if (savedPath) {
        showToast(`Đã xuất dữ liệu tại: ${savedPath}`, 'ok', 'Mở thư mục', () => {
          window.pywebview.api.open_folder(savedPath);
        });
      }
    } catch (err) {
      showToast(`Lỗi xuất tệp: ${err.message}`, 'danger');
    }
    return;
  }

  // Chế độ trình duyệt web thông thường
  window.open(fullUrl, '_blank');
  showToast(`Đang tải xuống ${defaultName}…`, 'ok');
}

/* ==========================================================================
   MODAL CHI TIẾT MINH CHỨNG & PHẢN HỒI GIÁM SÁT VIÊN
   ========================================================================== */

export async function viewEvent(eventId, options = {}) {
  try {
    const data = await apiGet(`/api/events/${encodeURIComponent(eventId)}`);
    const isReadOnly =
      typeof options.readOnly === 'boolean'
        ? options.readOnly
        : Boolean(document.getElementById('view-monitor')?.classList.contains('active'));
    eventsState.currentModalReadOnly = isReadOnly;
    let rawFrames = Array.isArray(data.frames) && data.frames.length > 0 ? data.frames : [];
    if (rawFrames.length === 0 && Array.isArray(data.evidence) && data.evidence.length > 0) {
      rawFrames = data.evidence.map((ev, i) => ({
        index: i,
        t: ev.t,
        label: `Mốc ${typeof ev.t === 'number' ? ev.t.toFixed(2) : ev.t}s: Xác nhận vi phạm`,
        url: ev.url,
        missing_items: data.missing_items || [],
      }));
    }
    data.frames = rawFrames;
    eventsState.currentEventData = data;

    const titleEl = document.getElementById('modal-title');
    const subEl = document.getElementById('modal-subtitle');
    if (titleEl) {
      titleEl.textContent = `Chi tiết sự kiện vi phạm — Người #${String(data.track_id).padStart(2, '0')} (tạm thời trong phiên)`;
    }
    if (subEl) {
      const endT = data.end_time ?? data.last_seen_time;
      const startClock = formatEventMoment(data, data.start_time, { withDate: true });
      const endClock = formatEventMoment(data, endT);
      const durText = fmtDurationVi((endT ?? data.confirmed_at) - (data.start_time ?? data.confirmed_at));
      const rangeLabel = isVideoFileSource(data)
        ? `Lúc ${fmtClock(data.system_time)} | Mốc video: ${startClock} – ${endClock}`
        : `Khung giờ: ${startClock} – ${endClock}`;
      const shortId = String(data.event_id || '').slice(0, 8).toUpperCase();
      const srcName = monitorState.sourceNames?.[data.source_id] || monitorState.catalog.find((c) => c.source_id === data.source_id)?.name || data.source_id;
      subEl.textContent = `Mã #${shortId} | ${srcName} | ${rangeLabel} (Kéo dài ${durText}) | Quy định v${data.policy_version}`;
      subEl.title = `Mã sự kiện đầy đủ: ${data.event_id} · Phiên: ${data.session_id}`;
    }

    // Đặt lại biểu mẫu đánh giá & trạng thái xử lý
    const admin = isAdminUser();
    const curUser = getCurrentUser();
    const radCorrect = document.querySelector('input[name="fb_type"][value="correct"]');
    const radFalse = document.querySelector('input[name="fb_type"][value="false_alarm"]');
    if (radCorrect) radCorrect.checked = true;
    if (radFalse) {
      radFalse.disabled = !admin;
      radFalse.closest('label')?.setAttribute('title', admin ? '' : 'Chỉ tài khoản Admin mới được kết luận AI báo nhầm');
    }
    toggleFalseAlarmSection();
    const notesEl = document.getElementById('fb-notes');
    if (notesEl) notesEl.value = '';
    const stateSel = document.getElementById('fb-new-state');
    if (stateSel) {
      const closedOpt = stateSel.querySelector('option[value="closed"]');
      if (closedOpt) closedOpt.disabled = !admin;
      let effState =
        data.event_state === 'closed' && data.close_reason === 'session_ended_unverified'
          ? 'pending_verification'
          : data.event_state === 'closed'
          ? 'closed'
          : data.event_state === 'in_progress'
          ? 'in_progress'
          : 'pending_verification';
      if (!admin && effState === 'closed') effState = 'pending_verification';
      stateSel.value = effState;
    }
    const closedByEl = document.getElementById('fb-closed-by');
    if (closedByEl) {
      closedByEl.value = curUser?.display_name || (admin ? 'Quản trị viên (Admin)' : 'Nhân viên NV001');
    }
    const reasonSel = document.getElementById('fb-close-reason');
    if (reasonSel) {
      reasonSel.disabled = !admin;
      reasonSel.value = data.close_reason && data.close_reason.startsWith('manual_') ? data.close_reason : '';
    }
    PPE_KEYS.forEach((p) => {
      const chk = document.getElementById(`fa-${p}`);
      if (chk) chk.checked = false;
    });

    // Dải khung hình theo mốc thời gian
    const ribbon = document.getElementById('modal-frames-ribbon');
    if (ribbon) {
      if (rawFrames.length > 0) {
        ribbon.innerHTML = rawFrames
          .map((f, idx) => {
            const clockStr = formatEventMoment(data, f.t);
            const rawSec = typeof f.t === 'number' ? f.t.toFixed(2) : f.t;
            const itemsCnt = f.missing_items ? f.missing_items.length : 0;
            return `
              <button class="frame-tab mono ${idx === 0 ? 'active' : ''}" id="frame-btn-${idx}" onclick="window.selectFrame(${idx})" title="Mốc trong phiên: t = ${rawSec}s">
                <span>${clockStr}</span>
                <span class="badge ${itemsCnt > 0 ? 'badge-danger' : 'badge-ok'}">${itemsCnt > 0 ? `Thiếu ${itemsCnt}` : 'Đủ'}</span>
              </button>
            `;
          })
          .join('');
        eventsState.currentFrameIdx = 0;
        selectFrame(0);
      } else {
        ribbon.innerHTML = `<span style="color: var(--text-muted); font-size: 12px;">Không có khung hình minh chứng</span>`;
        const wrap = document.getElementById('modal-img-wrap');
        if (wrap) wrap.innerHTML = renderDeletedEvidencePlaceholder(data);
        const info = document.getElementById('current-frame-info');
        if (info) info.textContent = '';
      }
    }

    // Video clip minh chứng (đặt cạnh Ảnh trong lưới 2 cột #modal-media-grid)
    const mediaGrid = document.getElementById('modal-media-grid');
    const clipCol = document.getElementById('modal-clip-col');
    const clipWrap = document.getElementById('modal-clip-wrap');
    const clipDl = document.getElementById('modal-clip-download');
    if (data.clip_url) {
      if (mediaGrid) mediaGrid.classList.remove('no-clip');
      if (clipCol) clipCol.style.display = 'flex';
      if (clipDl) clipDl.href = data.clip_url;
      if (clipWrap) {
        clipWrap.innerHTML = `
          <video id="modal-clip-player" controls controlsList="nofullscreen" preload="metadata" class="modal-clip-video"
            src="${data.clip_url}" ondblclick="window.openClipFullscreen()"></video>
        `;
      }
    } else {
      if (mediaGrid) mediaGrid.classList.add('no-clip');
      if (clipCol) clipCol.style.display = 'none';
      if (clipWrap) clipWrap.innerHTML = '';
    }

    // Dòng thời gian (Timeline) — mặc định gom nhiễu nhấp nháy < 2.0s để người đọc dễ theo dõi
    eventsState.showRawTimeline = false;
    renderModalTimeline(data);

    renderFeedbackHistory(data.feedbacks || []);

    const detailsGrid = document.getElementById('modal-details-grid');
    const fbPanel = document.getElementById('modal-feedback-panel');
    if (detailsGrid) {
      detailsGrid.style.gridTemplateColumns = isReadOnly ? '1fr' : '';
    }
    if (fbPanel) {
      fbPanel.style.display = isReadOnly ? 'none' : '';
    }

    const modal = document.getElementById('event-modal');
    if (modal) modal.classList.add('open');
  } catch (err) {
    showToast(`Không tải được chi tiết sự kiện: ${err.message}`, 'danger');
  }
}

function sameItemList(a, b) {
  const sa = [...(a || [])].sort().join(',');
  const sb = [...(b || [])].sort().join(',');
  return sa === sb;
}

function formatPpeNames(items) {
  if (!items || !items.length) return 'Không còn mục thiếu';
  return items.map((i) => PPE_META[i]?.name || i).join(', ');
}

function buildTimelineMilestones(rawHistory) {
  const raw = Array.isArray(rawHistory) ? rawHistory : [];
  const filtered = [];
  for (let i = 0; i < raw.length; i++) {
    const cur = raw[i];
    const nxt = raw[i + 1];
    if (
      cur.change_type === 'pending_observation' &&
      nxt &&
      nxt.change_type === 'active' &&
      sameItemList(cur.missing_items, nxt.missing_items) &&
      Number(nxt.t) - Number(cur.t) < 2.0
    ) {
      // Bỏ qua cặp dao động khuất < 2s giữa pending_observation <-> active
      i += 1;
      continue;
    }
    const prevKept = filtered[filtered.length - 1];
    if (
      prevKept &&
      cur.change_type === 'active' &&
      prevKept.change_type === 'created' &&
      sameItemList(cur.missing_items, prevKept.missing_items) &&
      Number(cur.t) - Number(prevKept.t) < 2.0
    ) {
      continue;
    }
    filtered.push(cur);
  }
  return filtered;
}

function describeMilestone(h, prevItems, isLast, closeReason) {
  const ct = String(h.change_type || '');
  const curItems = Array.isArray(h.missing_items) ? h.missing_items : [];
  if (ct === 'created') {
    return {
      label: 'Bắt đầu xác nhận vi phạm',
      detail: `Thiếu: <strong>${formatPpeNames(curItems)}</strong>`,
    };
  }
  if (ct === 'closed') {
    const rText = CLOSE_REASON_LABELS[closeReason] || closeReason || 'Kết thúc';
    if (closeReason === 'recovered' || closeReason === 'recovered_pending_admin') {
      return {
        label: 'Kết thúc đợt vi phạm',
        detail: `${rText}${curItems.length ? ` · Lỗi đã ghi nhận: <strong>${formatPpeNames(curItems)}</strong>` : ''}`,
      };
    }
    return {
      label: 'Kết thúc sự kiện',
      detail: `${rText}${curItems.length ? ` · Còn thiếu: <strong>${formatPpeNames(curItems)}</strong>` : ' · Đã khắc phục đủ'}`,
    };
  }
  if (ct === 'pending_verification') {
    if (closeReason === 'recovered_pending_admin') {
      return {
        label: 'Đã đeo lại PPE — Chờ Admin đóng',
        detail: `Lỗi đã ghi nhận: <strong>${formatPpeNames(curItems)}</strong>`,
      };
    }
    return { label: 'Chuyển chờ xác minh', detail: `Ghi nhận thiếu: <strong>${formatPpeNames(curItems)}</strong>` };
  }
  if (ct === 'in_progress') {
    return { label: 'Đã nhắc nhở tại chỗ', detail: `Tiếp tục theo dõi: <strong>${formatPpeNames(curItems)}</strong>` };
  }
  if (ct === 'pending_observation') {
    return { label: 'Tạm khuất / mất quan sát (≥ 2s)', detail: `Trước đó thiếu: <strong>${formatPpeNames(curItems)}</strong>` };
  }
  if (ct.includes('missing_items') && Array.isArray(prevItems)) {
    const prevSet = new Set(prevItems);
    const curSet = new Set(curItems);
    const added = curItems.filter((x) => !prevSet.has(x));
    const removed = prevItems.filter((x) => !curSet.has(x));
    const parts = [];
    if (added.length) parts.push(`<span style="color:#fca5a5;">+ Thiếu thêm: <strong>${formatPpeNames(added)}</strong></span>`);
    if (removed.length) parts.push(`<span style="color:#86efac;">✓ Đã có lại: <strong>${formatPpeNames(removed)}</strong></span>`);
    if (!parts.length) parts.push(`Đang thiếu: <strong>${formatPpeNames(curItems)}</strong>`);
    return { label: 'Thay đổi trang bị thiếu', detail: parts.join(' · ') };
  }
  if (ct === 'active') {
    return { label: 'Tiếp tục quan sát vi phạm', detail: `Đang thiếu: <strong>${formatPpeNames(curItems)}</strong>` };
  }
  return { label: ct || 'Cập nhật', detail: `Thiếu: <strong>${formatPpeNames(curItems)}</strong>` };
}

export function toggleTimelineRaw() {
  eventsState.showRawTimeline = !eventsState.showRawTimeline;
  if (eventsState.currentEventData) {
    renderModalTimeline(eventsState.currentEventData);
  }
}

function renderModalTimeline(data) {
  const timeline = document.getElementById('modal-timeline');
  const toggleBtn = document.getElementById('modal-timeline-toggle');
  const summaryEl = document.getElementById('modal-timeline-summary');
  if (!timeline) return;

  const raw = Array.isArray(data.history) ? data.history : [];
  const milestones = buildTimelineMilestones(raw);
  const hiddenCount = Math.max(0, raw.length - milestones.length);
  const rows = eventsState.showRawTimeline ? raw : milestones;

  if (toggleBtn) {
    toggleBtn.textContent = eventsState.showRawTimeline ? 'Thu gọn mốc chính' : `Log kỹ thuật (${raw.length})`;
    toggleBtn.style.display = raw.length > milestones.length || eventsState.showRawTimeline ? 'inline-flex' : 'none';
  }
  if (summaryEl) {
    summaryEl.textContent = eventsState.showRawTimeline
      ? `Đang xem đầy đủ ${raw.length} dòng log kỹ thuật`
      : hiddenCount > 0
      ? `Hiển thị ${milestones.length} mốc chính (đã lọc ${hiddenCount} dao động < 2s)`
      : `${milestones.length} mốc sự kiện`;
  }

  let prevItems = null;
  timeline.innerHTML = rows
    .map((h, idx) => {
      const clockStr = formatEventMoment(data, h.t);
      if (eventsState.showRawTimeline) {
        const itemsText = formatPpeNames(h.missing_items);
        return `
          <div class="timeline-node">
            <div class="mono" style="font-size: 11.5px; color: var(--text-muted);">${clockStr} <span style="opacity:0.7;">(t = ${Number(h.t).toFixed(2)}s · ${h.change_type})</span></div>
            <div style="font-size: 12.5px; margin-top: 2px;">Trang bị thiếu: <strong>${itemsText}</strong></div>
          </div>
        `;
      }
      const desc = describeMilestone(h, prevItems, idx === rows.length - 1, data.close_reason);
      prevItems = Array.isArray(h.missing_items) ? h.missing_items : prevItems;
      return `
        <div class="timeline-node">
          <div class="mono" style="font-size: 11.5px; color: var(--text-muted);">${clockStr} · ${desc.label}</div>
          <div style="font-size: 12.5px; margin-top: 2px;">${desc.detail}</div>
        </div>
      `;
    })
    .join('');
}

function renderDeletedEvidencePlaceholder(data, frame = null) {
  const missList = ((frame && frame.missing_items) || data.missing_items || [])
    .map((k) => PPE_META[k]?.name || k)
    .join(', ') || 'Chờ xác minh';
  const tVal = frame && frame.t !== undefined ? frame.t : (data.confirmed_at || 0);
  const tStr = formatEventMoment(data, tVal, { withDate: true });
  return `
    <div style="display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;padding:24px;text-align:center;color:var(--text-muted);">
      <div style="font-size:13px;font-weight:500;color:var(--text-secondary);">Không có tệp ảnh minh chứng</div>
      <div class="mono" style="font-size:11.5px;">
        ${tStr} · ${data.source_id} · ID ${String(data.track_id).padStart(2, '0')}
      </div>
      <div style="font-size:12px;">Thiếu: <strong>${missList}</strong></div>
    </div>
  `;
}

export function selectFrame(idx) {
  const data = eventsState.currentEventData;
  if (!data || !data.frames || !data.frames[idx]) return;
  eventsState.currentFrameIdx = idx;

  document.querySelectorAll('.frame-tab').forEach((btn, i) => {
    btn.classList.toggle('active', i === idx);
  });

  const frame = data.frames[idx];
  const imgWrap = document.getElementById('modal-img-wrap');
  const infoWrap = document.getElementById('current-frame-info');

  if (imgWrap) {
    if (frame && frame.url) {
      const fullUrl = frame.url.startsWith('http') ? frame.url : `${API_BASE}${frame.url}`;
      const fallbackHtml = renderDeletedEvidencePlaceholder(data, frame).replace(/"/g, '&quot;');
      imgWrap.innerHTML = `<img src="${fullUrl}" alt="${frame.label}" onerror="this.outerHTML='${fallbackHtml.replace(/\n/g, '')}'">`;
    } else {
      imgWrap.innerHTML = renderDeletedEvidencePlaceholder(data, frame);
    }
  }

  if (infoWrap) {
    const ppeBadges =
      frame.missing_items && frame.missing_items.length > 0
        ? frame.missing_items.map((i) => `<span class="badge badge-danger">${PPE_META[i]?.name || i}</span>`).join(' ')
        : `<span class="badge badge-ok">Đủ trang bị</span>`;
    const clockStr = formatEventMoment(data, frame.t);
    const actionText = frame.action_label || String(frame.label || '').replace(/^Mốc\s+[\d.]+s:\s*/i, '') || 'Xác nhận vi phạm';
    infoWrap.innerHTML = `
      <div><strong class="mono">${clockStr}</strong> · <strong>${actionText}</strong></div>
      <div>Trang bị thiếu tại mốc này: ${ppeBadges}</div>
    `;
  }
}

export function stepFrame(delta) {
  const data = eventsState.currentEventData;
  if (!data || !data.frames || !data.frames.length) return;
  const next = Math.min(data.frames.length - 1, Math.max(0, eventsState.currentFrameIdx + delta));
  selectFrame(next);
}

export function toggleFalseAlarmSection() {
  const checked = document.querySelector('input[name="fb_type"]:checked');
  const isFalse = checked && checked.value === 'false_alarm';
  const wrap = document.getElementById('false-alarm-items-wrap');
  if (wrap) {
    wrap.style.display = isFalse ? 'block' : 'none';
  }
  const reasonSel = document.getElementById('fb-close-reason');
  if (isFalse && reasonSel && !reasonSel.value) {
    reasonSel.value = 'manual_false_alarm';
  }
}

export function onFeedbackStateChange() {
  const stateSel = document.getElementById('fb-new-state');
  const reasonSel = document.getElementById('fb-close-reason');
  if (stateSel && reasonSel && stateSel.value === 'closed' && !reasonSel.value) {
    const isFalse = document.querySelector('input[name="fb_type"]:checked')?.value === 'false_alarm';
    reasonSel.value = isFalse ? 'manual_false_alarm' : 'manual_verified_fixed';
  }
}

export async function submitFeedback() {
  const data = eventsState.currentEventData;
  if (!data) return;
  if (eventsState.currentModalReadOnly) {
    showToast('Chỉ xem khi đang giám sát cam; vui lòng xử lý trong tab Nhật ký vi phạm.', 'info');
    return;
  }

  const fbType = document.querySelector('input[name="fb_type"]:checked')?.value || 'correct';
  const newState = document.getElementById('fb-new-state')?.value || 'pending_verification';
  const closeReason = document.getElementById('fb-close-reason')?.value || '';
  const closedBy = (document.getElementById('fb-closed-by')?.value || 'Giám sát viên').trim();
  const notes = (document.getElementById('fb-notes')?.value || '').trim();

  if (newState === 'closed') {
    if (!closeReason) {
      showToast('Vui lòng chọn Lý do đóng sự kiện trước khi đóng.', 'danger');
      document.getElementById('fb-close-reason')?.focus();
      return;
    }
    if (!notes) {
      showToast('Bắt buộc nhập Ghi chú kiểm tra / Biện pháp xử lý khi đóng sự kiện.', 'danger');
      document.getElementById('fb-notes')?.focus();
      return;
    }
  }

  const falseAlarmItems = [];
  if (fbType === 'false_alarm') {
    PPE_KEYS.forEach((p) => {
      const el = document.getElementById(`fa-${p}`);
      if (el && el.checked) falseAlarmItems.push(p);
    });
  }

  try {
    const res = await apiSend(`/api/events/${encodeURIComponent(data.event_id)}/feedback`, 'POST', {
      feedback_type: fbType,
      false_alarm_items: falseAlarmItems,
      notes,
      new_state: newState,
      close_reason: closeReason || null,
      closed_by: closedBy,
    });
    showToast(res.message || 'Đã lưu đánh giá sự kiện.', 'ok');
    if (newState === 'in_progress' || newState === 'closed') {
      monitorState.acknowledgedIds.add(data.event_id);
    }
    const refreshed = await apiGet(`/api/events/${encodeURIComponent(data.event_id)}`);
    eventsState.currentEventData = refreshed;
    renderFeedbackHistory(refreshed.feedbacks || []);
    const notesEl = document.getElementById('fb-notes');
    if (notesEl) notesEl.value = '';
    loadEventsAndSessions();
    if (window.loadStatsView) window.loadStatsView();
  } catch (err) {
    showToast(`Lỗi lưu đánh giá: ${err.message}`, 'danger');
  }
}

function renderFeedbackHistory(feedbacks) {
  const container = document.getElementById('fb-history-list');
  if (!container) return;
  if (!feedbacks || feedbacks.length === 0) {
    container.innerHTML = `<span style="color: var(--text-dim); font-size: 12px;">Chưa có đánh giá nào cho sự kiện này.</span>`;
    return;
  }
  container.innerHTML = feedbacks
    .map((f) => {
      const badge =
        f.feedback_type === 'correct'
          ? `<span class="badge badge-ok">AI bắt đúng</span>`
          : `<span class="badge badge-danger">AI báo nhầm</span>`;
      const items =
        f.false_alarm_items && f.false_alarm_items.length > 0
          ? `<span style="color: var(--text-secondary); font-size: 11.5px;">Phạt nhầm: ${f.false_alarm_items
              .map((p) => PPE_META[p]?.name || p)
              .join(', ')}</span>`
          : '';
      const timeStr = f.system_time ? f.system_time.replace('T', ' ').substring(0, 19) : '';
      return `
        <div style="background: var(--bg-input); padding: 7px 10px; border-radius: 4px; border: 1px solid var(--border-subtle); font-size: 12px;">
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 3px;">
            <div style="display: flex; align-items: center; gap: 6px;">${badge} ${items}</div>
            <span class="mono" style="color: var(--text-dim); font-size: 11px;">${timeStr}</span>
          </div>
          ${f.notes ? `<div style="color: var(--text-secondary);">${f.notes}</div>` : ''}
        </div>
      `;
    })
    .join('');
}

export function openClipFullscreen() {
  const data = eventsState.currentEventData;
  if (!data || !data.clip_url) return;
  const ov = document.getElementById('video-fullscreen-overlay');
  const vfs = document.getElementById('vfs-video');
  const title = document.getElementById('vfs-title');
  const smallVid = document.getElementById('modal-clip-player');
  if (!ov || !vfs) return;

  if (title) {
    const startStr = formatEventMoment(data, data.start_time, { withDate: true });
    title.textContent = `Clip minh chứng (MP4) — Người #${String(data.track_id).padStart(2, '0')} · ${startStr}`;
  }
  const resumeAt = smallVid && Number.isFinite(smallVid.currentTime) ? smallVid.currentTime : 0;
  if (smallVid && !smallVid.paused) smallVid.pause();
  vfs.src = data.clip_url;
  ov.classList.add('open');
  vfs.onloadedmetadata = () => {
    if (resumeAt > 0 && resumeAt < (vfs.duration || Infinity)) {
      vfs.currentTime = resumeAt;
    }
    vfs.play().catch(() => {});
  };
  vfs.play().catch(() => {});
}

export function closeClipFullscreen() {
  const ov = document.getElementById('video-fullscreen-overlay');
  const vfs = document.getElementById('vfs-video');
  const smallVid = document.getElementById('modal-clip-player');
  if (vfs) {
    if (smallVid && Number.isFinite(vfs.currentTime) && vfs.currentTime > 0) {
      try {
        smallVid.currentTime = vfs.currentTime;
      } catch (_) {}
    }
    vfs.pause();
    vfs.removeAttribute('src');
    vfs.load();
  }
  if (ov) ov.classList.remove('open');
}

export function closeModal() {
  closeClipFullscreen();
  const smallVid = document.getElementById('modal-clip-player');
  if (smallVid) smallVid.pause();
  const modal = document.getElementById('event-modal');
  if (modal) modal.classList.remove('open');
}
