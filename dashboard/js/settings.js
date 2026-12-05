/* ==========================================================================
   PPE MONITOR — MODULE 3, 4, 5, 6: QUY ĐỊNH PPE, THỐNG KÊ, CÀI ĐẶT & TRỢ GIÚP
   ========================================================================== */

import {
  API_BASE,
  PPE_KEYS,
  PPE_META,
  apiGet,
  apiSend,
  clearAuthSession,
  closeHelpModal,
  getAuthToken,
  getCurrentUser,
  hasDesktopBridge,
  isAdminUser,
  openHelpModal,
  playAlertBeep,
  setAuthSession,
  showToast,
  toggleAppFullscreen,
} from './api.js';
import {
  changeEventsPage,
  closeClipFullscreen,
  closeModal,
  deleteEventItem,
  eventsState,
  exportEvents,
  isSessionFilterUntouched,
  loadEventsAndSessions,
  onFeedbackStateChange,
  onSessionFilterAutoChanged,
  openClipFullscreen,
  pruneMissingEvents,
  renderEventsTable,
  resetEventFilters,
  runEventSearch,
  selectFrame,
  stepFrame,
  submitFeedback,
  toggleEventFilterPopover,
  toggleFalseAlarmSection,
  toggleTimelineRaw,
  viewEvent,
} from './events.js';
import {
  acknowledgeLiveAlert,
  addCameraUrl,
  addDiscoveredCam,
  discoverLanCams,
  initMonitorModule,
  loadCamerasList,
  monitorState,
  onCameraCheckChange,
  openDatePicker,
  openEvidenceFolder,
  pickVideoFile,
  pollLive,
  focusCamTile,
  quickStartLive,
  sourceColor,
  startLive,
  stopLive,
  stopLiveSource,
  switchSourceMode,
  toggleCameraPicker,
  togglePauseLive,
  toggleQuickPolicyDrawer,
  toggleSoundQuick,
  updateSoundButtonUI,
  renameSourcePrompt,
} from './monitor.js';

const VIEW_METADATA = {
  monitor: {
    title: 'Giám sát trực tiếp',
    subtitle: 'Trung tâm phát hiện vi phạm PPE thời gian thực qua Camera & Tệp Video',
  },
  events: {
    title: 'Nhật ký vi phạm & Minh chứng',
    subtitle: 'Tra cứu lịch sử sự kiện, kiểm tra khung hình theo mốc thời gian và xuất dữ liệu báo cáo',
  },
  policy: {
    title: 'Quy định PPE theo nguồn',
    subtitle: 'Thiết lập trang bị bảo hộ bắt buộc và các mẫu quy định nhanh cho từng nguồn phát',
  },
  stats: {
    title: 'Thống kê & Phân tích',
    subtitle: 'Tổng hợp tần suất vi phạm theo loại trang bị, khung giờ, nguồn phát và độ chính xác cảnh báo',
  },
  settings: {
    title: 'Cài đặt hệ thống',
    subtitle: 'Cấu hình thiết bị Camera, bộ xử lý GPU/CPU, lưu trữ dữ liệu và thông số mô hình',
  },
  help: {
    title: 'Trợ giúp & Thông tin hệ thống (F1)',
    subtitle: 'Hướng dẫn vận hành, quy ước màu sắc, câu hỏi thường gặp và giới hạn kỹ thuật',
  },
};

let policySaveTimer = null;
let policySaveInFlight = false;
let policyLockUntil = 0;
let policyPendingTarget = null;

export function isPolicySyncLocked(sourceId = null, liveVersion = 0) {
  if (policySaveTimer !== null || policySaveInFlight) return true;
  const drawerOpen = document.getElementById('quick-policy-drawer')?.classList.contains('open');
  if (drawerOpen && Date.now() < policyLockUntil) return true;
  if (policyPendingTarget && sourceId && policyPendingTarget.sourceId === sourceId) {
    if (policyPendingTarget.minVersion && (liveVersion || 0) < policyPendingTarget.minVersion) {
      return Date.now() < policyLockUntil;
    }
    if (Date.now() < policyLockUntil) return true;
    policyPendingTarget = null;
  }
  return Date.now() < policyLockUntil;
}

export function toggleSidebar() {
  const shell = document.getElementById('app-shell');
  if (!shell) return;
  const collapsed = shell.classList.toggle('sidebar-collapsed');
  try {
    localStorage.setItem('ppe_sidebar_collapsed', collapsed ? '1' : '0');
  } catch (_) { }
}

export function switchView(viewId) {
  if (!VIEW_METADATA[viewId]) return;

  document.querySelectorAll('.nav-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.view === viewId);
  });

  document.querySelectorAll('.view-pane').forEach((pane) => {
    pane.classList.toggle('active', pane.id === `view-${viewId}`);
  });

  const titleEl = document.getElementById('topbar-title');
  const subEl = document.getElementById('topbar-subtitle');
  if (titleEl) titleEl.textContent = VIEW_METADATA[viewId].title;
  if (subEl) subEl.textContent = VIEW_METADATA[viewId].subtitle;

  if (viewId === 'monitor') {
    pollLive();
  } else if (viewId === 'events') {
    loadEventsAndSessions();
  } else if (viewId === 'stats') {
    loadStatsView({ withLoading: true }).then(() => requestAnimationFrame(resizeAllStatsCharts));
  } else if (viewId === 'policy') {
    refreshSourcesAndPolicies().then(() => loadPolicyForCurrentSource());
  } else if (viewId === 'settings') {
    loadSettingsAndSystemInfo();
  }
}

/* ==========================================================================
   MODULE 3: QUY ĐỊNH PPE & MẪU NHANH (PRESETS)
   ========================================================================== */

const sourceNameLookup = {};

export async function refreshSourcesAndPolicies() {
  try {
    const sources = await apiGet('/api/sources');
    sources.forEach((s) => {
      if (s?.source_id) {
        const displayName = s.name || s.source_id;
        sourceNameLookup[s.source_id] = displayName;
        monitorState.sourceNames[s.source_id] = displayName;
      }
    });
    const polSel = document.getElementById('policy-source');
    const filSel = document.getElementById('filter-source');
    const stSel = document.getElementById('stats-source-filter');
    const prevPol = polSel?.value;
    const prevFil = filSel?.value;
    const prevSt = stSel?.value;

    if (polSel) {
      polSel.innerHTML = sources
        .map((s) => `<option value="${s.source_id}">${s.name} (${s.source_id})</option>`)
        .join('');
      const cam = sources.find((s) => s.source_type === 'camera');
      polSel.value =
        prevPol && sources.some((s) => s.source_id === prevPol)
          ? prevPol
          : cam
            ? cam.source_id
            : sources[0]?.source_id || '';
    }

    if (filSel) {
      filSel.innerHTML =
        `<option value="">Tất cả nguồn phát</option>` +
        sources.map((s) => `<option value="${s.source_id}">${s.name}</option>`).join('');
      if (prevFil && sources.some((s) => s.source_id === prevFil)) {
        filSel.value = prevFil;
      }
    }

    if (stSel) {
      stSel.innerHTML =
        `<option value="">Tất cả khu vực / camera</option>` +
        sources.map((s) => `<option value="${s.source_id}">${s.name}</option>`).join('');
      if (prevSt && sources.some((s) => s.source_id === prevSt)) {
        stSel.value = prevSt;
      }
    }

    await loadPolicyForCurrentSource();
  } catch (err) {
    console.error('Lỗi tải danh sách nguồn:', err);
  }
}

export function getActivePolicySourceId() {
  const onPolicyView = document.getElementById('view-policy')?.classList.contains('active');
  const polSel = document.getElementById('policy-source');
  if (onPolicyView && polSel && polSel.value) return polSel.value;
  if (monitorState.focusedSourceId) return monitorState.focusedSourceId;
  if (polSel && polSel.value) return polSel.value;
  if (monitorState.liveSourceId) return monitorState.liveSourceId;
  return 'cam0';
}

export async function loadPolicyForCurrentSource(forceSourceId = null) {
  const polSel = document.getElementById('policy-source');
  if (forceSourceId && polSel && [...polSel.options].some((o) => o.value === forceSourceId)) {
    polSel.value = forceSourceId;
  }
  const src = getActivePolicySourceId();
  if (!src) return;
  try {
    const pol = await apiGet(`/api/sources/${encodeURIComponent(src)}/policy`);
    syncPolicyCheckboxes(pol.required_ppe || []);
    updatePolicyNoteText(`Nguồn ${src} · Quy định phiên bản v${pol.version}. Thay đổi được lưu và áp dụng tự động.`);
  } catch (err) {
    console.error('Lỗi tải quy định PPE:', err);
  }
}

export function syncPolicyCheckboxes(requiredList) {
  const reqSet = new Set(requiredList || []);
  PPE_KEYS.forEach((p) => {
    const checked = reqSet.has(p);
    const mainChk = document.getElementById(`pol-${p}`);
    const quickChk = document.getElementById(`qpol-${p}`);
    const statusCell = document.getElementById(`pol-status-${p}`);
    if (mainChk) mainChk.checked = checked;
    if (quickChk) quickChk.checked = checked;
    if (statusCell) {
      statusCell.innerHTML = checked
        ? `<span class="badge badge-ok">Đang kiểm (Bắt buộc)</span>`
        : `<span class="badge badge-neutral">Không kiểm</span>`;
    }
  });
  const quickSummary = document.getElementById('quick-policy-summary');
  if (quickSummary) {
    quickSummary.textContent = `Quy định PPE: ${reqSet.size}/5`;
  }
}

function updatePolicyNoteText(text) {
  const note1 = document.getElementById('policy-note');
  const note2 = document.getElementById('quick-policy-note');
  if (note1) note1.textContent = text;
  if (note2) note2.textContent = text;
}

export function onPolicyCheckboxToggle(ppeKey, fromQuick = false) {
  const srcEl = document.getElementById(fromQuick ? `qpol-${ppeKey}` : `pol-${ppeKey}`);
  const dstEl = document.getElementById(fromQuick ? `pol-${ppeKey}` : `qpol-${ppeKey}`);
  if (srcEl && dstEl) {
    dstEl.checked = srcEl.checked;
  }
  const currentItems = PPE_KEYS.filter((p) => document.getElementById(`pol-${p}`)?.checked);
  if (currentItems.length === 0) {
    const ok = window.confirm(
      'Không kiểm trang bị nào: hệ thống chỉ theo dõi người và không tạo cảnh báo vi phạm. Bạn có muốn tiếp tục?'
    );
    if (!ok) {
      if (srcEl) srcEl.checked = true;
      if (dstEl) dstEl.checked = true;
      return;
    }
  }
  syncPolicyCheckboxes(PPE_KEYS.filter((p) => document.getElementById(`pol-${p}`)?.checked));
  policyLockUntil = Date.now() + 2500;
  schedulePolicySave(300);
}

export function applyPolicyPreset(items, confirmEmpty = false) {
  if (confirmEmpty && items.length === 0) {
    const ok = window.confirm(
      'Tắt toàn bộ PPE bắt buộc: hệ thống chỉ theo dõi người trên khung hình và không sinh cảnh báo. Tiếp tục?'
    );
    if (!ok) return;
  }
  syncPolicyCheckboxes(items);
  policyLockUntil = Date.now() + 2500;
  schedulePolicySave(100);
}

export function schedulePolicySave(delayMs = 350) {
  updatePolicyNoteText('Đang lưu quy định…');
  clearTimeout(policySaveTimer);
  policySaveTimer = setTimeout(() => {
    policySaveTimer = null;
    savePolicyNow();
  }, delayMs);
}

export async function savePolicyNow() {
  const src = getActivePolicySourceId();
  const items = PPE_KEYS.filter((p) => document.getElementById(`pol-${p}`)?.checked);
  policySaveInFlight = true;
  policyLockUntil = Date.now() + 2500;
  policyPendingTarget = { sourceId: src, requiredPpe: items, minVersion: 0 };
  try {
    const data = await apiSend(`/api/sources/${encodeURIComponent(src)}/policy`, 'PUT', {
      required_ppe: items,
    });
    const saved = data.required_ppe || items;
    policyPendingTarget = { sourceId: src, requiredPpe: saved, minVersion: data.version || 0 };
    policyLockUntil = Date.now() + 1800;
    syncPolicyCheckboxes(saved);
    const msg = data.applied_live
      ? `Đã áp dụng quy định v${data.version} (${saved.length}/5 món) cho luồng đang chạy. Các sự kiện đang mở được đóng với lý do "Đổi quy định PPE".`
      : `Đã lưu quy định v${data.version} (${saved.length}/5 món) cho nguồn ${src}.`;
    updatePolicyNoteText(msg);
    showToast(`Đã áp dụng quy định PPE v${data.version} (${saved.length}/5 trang bị).`, 'ok');
    pollLive();
  } catch (err) {
    policyPendingTarget = null;
    policyLockUntil = 0;
    updatePolicyNoteText(`Lỗi lưu quy định: ${err.message}`);
    showToast(`Lỗi lưu quy định: ${err.message}`, 'danger');
  } finally {
    policySaveInFlight = false;
  }
}

/* ==========================================================================
   MODULE 4: THỐNG KÊ AN TOÀN & PHÂN TÍCH MÔ HÌNH AI (APACHE ECHARTS OFFLINE)
   ========================================================================== */

let statsDaysFilter = null;
let statsTrendMode = 'hourly';       // 'hourly' | 'daily'
let statsTrendTouched = false;
let statsBreakdownMode = 'duration'; // 'duration' | 'shift'
let statsAiMode = 'ppe_quality';     // 'ppe_quality' | 'lifecycle'
let lastStatsPayload = null;
let lastStatsSignature = null;
let lastStatsQueryKey = null;
const chartRegistry = {};

const CHART_COLORS = {
  text: '#e4e6eb',
  muted: '#b0b3b8',
  grid: '#3a3b3c',
  bgTooltip: '#18191a',
  borderTooltip: '#3a3b3c',
  blue: '#2d88ff',
  blueSoft: '#539df8',
  red: '#f02849',
  amber: '#f7b928',
  green: '#31a24c',
  neutral: '#8a8d91',
};

const CLOSE_REASON_CHART_META = {
  recovered: { label: 'Tự khắc phục (T_off)', color: '#31a24c' },
  recovered_pending_admin: { label: 'Đã đeo lại (Chờ Admin)', color: '#f7b928' },
  manual_verified_fixed: { label: 'Admin xác nhận đã sửa', color: '#31a24c' },
  manual_reminded: { label: 'Đã nhắc nhở tại chỗ', color: '#2d88ff' },
  policy_changed: { label: 'Đổi quy định PPE', color: '#2d88ff' },
  session_ended_unverified: { label: 'Hết phiên (Chờ xác minh)', color: '#f7b928' },
  still_open: { label: 'Đang mở / Đang xử lý', color: '#f7b928' },
  app_crash_recovered: { label: 'Khôi phục phiên lỗi', color: '#8a8d91' },
  manual_false_alarm: { label: 'Xác nhận AI báo nhầm', color: '#f02849' },
};

function getOrInitChart(domId) {
  const el = document.getElementById(domId);
  if (!el || typeof window.echarts === 'undefined') return null;
  let inst = window.echarts.getInstanceByDom(el) || chartRegistry[domId];
  if (!inst) {
    inst = window.echarts.init(el, null, { renderer: 'canvas' });
    chartRegistry[domId] = inst;
  }
  return inst;
}

function resizeAllStatsCharts() {
  Object.values(chartRegistry).forEach((inst) => {
    try {
      inst?.resize();
    } catch (_) { }
  });
}

window.addEventListener('resize', resizeAllStatsCharts);

function localIsoDateOffset(daysBack = 0) {
  const dt = new Date();
  dt.setDate(dt.getDate() - Math.max(0, daysBack));
  const p = (n) => String(n).padStart(2, '0');
  return `${dt.getFullYear()}-${p(dt.getMonth() + 1)}-${p(dt.getDate())}`;
}

async function drilldownToEvents(sourceId = '', ppeKey = '') {
  const srcSel = document.getElementById('filter-source');
  const ppeSel = document.getElementById('filter-ppe');
  const stSel = document.getElementById('filter-state');
  const sessSel = document.getElementById('filter-session');
  const qEl = document.getElementById('filter-q');
  const dfEl = document.getElementById('filter-date-from');
  const dtEl = document.getElementById('filter-date-to');

  // Xóa bộ lọc tìm kiếm gốc cũ và đồng bộ đúng phạm vi thời gian đang xem trên Dashboard
  if (qEl) qEl.value = '';
  if (stSel) stSel.value = '';
  if (dtEl) dtEl.value = '';
  if (dfEl) {
    dfEl.value = statsDaysFilter && Number(statsDaysFilter) > 0 ? localIsoDateOffset(Number(statsDaysFilter) - 1) : '';
  }
  eventsState.sessionFilterTouched = true;
  if (sessSel) sessSel.value = '';

  const targetSrc = sourceId || '';
  if (srcSel) {
    if (targetSrc && ![...srcSel.options].some((o) => o.value === targetSrc)) {
      const opt = document.createElement('option');
      opt.value = targetSrc;
      opt.textContent = sourceNameLookup[targetSrc] || monitorState.catalog.find((c) => c.source_id === targetSrc)?.name || targetSrc;
      srcSel.appendChild(opt);
    }
    srcSel.value = targetSrc;
  }
  if (ppeSel) ppeSel.value = ppeKey || '';

  switchView('events');
  await loadEventsAndSessions();
  // Khẳng định lại giá trị lọc sau khi loadEventsAndSessions dựng lại dropdown phiên
  if (sessSel) sessSel.value = '';
  if (srcSel) srcSel.value = targetSrc;
  if (ppeSel) ppeSel.value = ppeKey || '';
  runEventSearch();
}

export function setStatsRange(days, btn) {
  statsDaysFilter = days;
  statsTrendTouched = false;
  document.querySelectorAll('#stats-range-pills .seg-btn').forEach((b) => {
    b.classList.toggle('active', b === btn);
  });
  loadStatsView();
}

export function setTrendMode(mode, btn) {
  statsTrendMode = mode === 'daily' ? 'daily' : 'hourly';
  statsTrendTouched = true;
  document.querySelectorAll('#stats-trend-pills .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.mode === statsTrendMode || b === btn);
  });
  if (lastStatsPayload) renderTrendChart(lastStatsPayload);
}

export function setBreakdownMode(mode, btn) {
  statsBreakdownMode = mode === 'shift' ? 'shift' : 'duration';
  document.querySelectorAll('#stats-breakdown-pills .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.mode === statsBreakdownMode || b === btn);
  });
  if (lastStatsPayload) renderBreakdownChart(lastStatsPayload);
}

export function setAiMode(mode, btn) {
  statsAiMode = mode === 'lifecycle' ? 'lifecycle' : 'ppe_quality';
  document.querySelectorAll('#stats-ai-pills .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.mode === statsAiMode || b === btn);
  });
  if (lastStatsPayload) renderAiQualityChart(lastStatsPayload);
}

function baseTooltip(trigger = 'axis') {
  return {
    trigger,
    backgroundColor: CHART_COLORS.bgTooltip,
    borderColor: CHART_COLORS.borderTooltip,
    borderWidth: 1,
    textStyle: { color: '#f4f4f4', fontSize: 12 },
  };
}

function renderTrendChart(stats) {
  const chart = getOrInitChart('stats-trend-chart');
  const peakEl = document.getElementById('stats-peak-hour');
  if (!chart) return;

  const dailyKeys = Object.keys(stats.daily_violations || {}).sort();
  if (!statsTrendTouched) {
    statsTrendMode = statsDaysFilter !== 1 && dailyKeys.length > 1 ? 'daily' : 'hourly';
    document.querySelectorAll('#stats-trend-pills .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.mode === statsTrendMode);
    });
  }

  if (statsTrendMode === 'daily') {
    if (!dailyKeys.length) {
      chart.clear();
      chart.setOption({
        title: { text: 'Chưa có dữ liệu theo ngày', left: 'center', top: 'middle', textStyle: { color: CHART_COLORS.muted, fontSize: 13 } },
      });
      if (peakEl) peakEl.textContent = 'Chưa có dữ liệu ngày';
      return;
    }
    const labels = dailyKeys.map((d) => `${d.slice(8, 10)}/${d.slice(5, 7)}`);
    const totals = dailyKeys.map((d) => stats.daily_violations[d] || 0);
    let maxIdx = 0;
    totals.forEach((v, i) => {
      if (v > totals[maxIdx]) maxIdx = i;
    });
    if (peakEl) {
      peakEl.textContent = totals[maxIdx] > 0 ? `Ngày cao điểm: ${labels[maxIdx]} (${totals[maxIdx]} sự kiện)` : 'Chưa có dữ liệu';
    }

    chart.clear();
    chart.setOption({
      tooltip: {
        ...baseTooltip('axis'),
        formatter: (items) => {
          const it = items?.[0];
          return it ? `<div class="mono">Ngày ${it.name}<br/><b>${it.value} sự kiện vi phạm</b></div>` : '';
        },
      },
      grid: { top: 24, left: 36, right: 18, bottom: 28 },
      xAxis: {
        type: 'category',
        data: labels,
        axisLine: { lineStyle: { color: CHART_COLORS.grid } },
        axisLabel: { color: CHART_COLORS.text, fontSize: 11.5 },
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine: { lineStyle: { color: CHART_COLORS.grid, type: 'dashed' } },
        axisLabel: { color: CHART_COLORS.muted, fontSize: 11 },
      },
      series: [
        {
          name: 'Số sự kiện',
          type: 'bar',
          barMaxWidth: 34,
          label: { show: true, position: 'top', color: CHART_COLORS.text, fontSize: 11 },
          data: totals.map((v, i) => ({
            value: v,
            itemStyle: {
              color: i === maxIdx && v > 0 ? CHART_COLORS.red : CHART_COLORS.blue,
              borderRadius: [4, 4, 0, 0],
            },
          })),
        },
      ],
    });
    return;
  }

  // Hourly mode: Bar chart 24h (không nối gai line giữa các giờ 0)
  const hours = Object.keys(stats.hourly_violations || {}).sort();
  const vals = hours.map((h) => stats.hourly_violations[h] || 0);
  let peakIdx = 0;
  vals.forEach((v, i) => {
    if (v > vals[peakIdx]) peakIdx = i;
  });
  if (peakEl) {
    peakEl.textContent = vals[peakIdx] > 0 ? `Cao điểm: ${hours[peakIdx]}:00 (${vals[peakIdx]} ca)` : 'Chưa có dữ liệu';
  }
  chart.clear();
  chart.setOption({
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (items) => {
        const it = items?.[0];
        if (!it) return '';
        return `<div class="mono">${it.name}:00 – ${it.name}:59<br/><b>${it.value} sự kiện vi phạm</b></div>`;
      },
    },
    grid: { top: 20, left: 36, right: 16, bottom: 28 },
    xAxis: {
      type: 'category',
      data: hours,
      axisLine: { lineStyle: { color: CHART_COLORS.grid } },
      axisLabel: {
        color: CHART_COLORS.text,
        fontSize: 11,
        interval: 2,
        formatter: (v) => `${v}h`,
      },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: CHART_COLORS.grid, type: 'dashed' } },
      axisLabel: { color: CHART_COLORS.text, fontSize: 11 },
    },
    series: [
      {
        name: 'Sự kiện',
        type: 'bar',
        barMaxWidth: 16,
        data: vals.map((v, i) => ({
          value: v,
          itemStyle: {
            color: i === peakIdx && v > 0 ? CHART_COLORS.red : CHART_COLORS.blue,
            borderRadius: [3, 3, 0, 0],
          },
        })),
      },
    ],
  });
}

function renderBreakdownChart(stats) {
  const chart = getOrInitChart('stats-breakdown-chart');
  const titleEl = document.getElementById('stats-breakdown-title');
  const subEl = document.getElementById('stats-breakdown-sub');
  if (!chart) return;

  chart.clear();
  if (statsBreakdownMode === 'shift') {
    if (titleEl) titleEl.textContent = 'Phân bố theo ca làm việc';
    if (subEl) subEl.textContent = 'So sánh mật độ vi phạm Sáng / Chiều / Đêm';
    const sc = stats.shift_counts || {};
    const labels = ['Ca sáng\n(06–14h)', 'Ca chiều\n(14–22h)', 'Ca đêm\n(22–06h)'];
    const values = [sc.morning || 0, sc.afternoon || 0, sc.night || 0];
    const maxS = Math.max(...values, 0);
    chart.setOption({
      tooltip: baseTooltip('axis'),
      grid: { top: 20, left: 36, right: 18, bottom: 38 },
      xAxis: {
        type: 'category',
        data: labels,
        axisLine: { lineStyle: { color: CHART_COLORS.grid } },
        axisLabel: { color: CHART_COLORS.text, fontSize: 11, interval: 0 },
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine: { lineStyle: { color: CHART_COLORS.grid, type: 'dashed' } },
        axisLabel: { color: CHART_COLORS.muted, fontSize: 11 },
      },
      series: [
        {
          type: 'bar',
          barMaxWidth: 42,
          data: values.map((v) => ({
            value: v,
            itemStyle: {
              color: maxS > 0 && v === maxS ? CHART_COLORS.amber : CHART_COLORS.blue,
              borderRadius: [4, 4, 0, 0],
            },
          })),
          label: { show: true, position: 'top', color: CHART_COLORS.text, fontSize: 11 },
        },
      ],
    });
    return;
  }

  // Phân bố thời lượng đợt vi phạm
  if (titleEl) titleEl.textContent = 'Phân bố thời lượng đợt vi phạm';
  if (subEl) subEl.textContent = `Trung vị ${stats.median_duration_s ?? 0}s · P95 ${stats.p95_duration_s ?? 0}s`;
  const db = stats.duration_buckets || {};
  const labels = ['< 15s', '15–30s', '30–60s', '> 60s'];
  const vals = [db['0_15s'] || 0, db['15_30s'] || 0, db['30_60s'] || 0, db['60s_plus'] || 0];
  const cols = [CHART_COLORS.blue, CHART_COLORS.blue, CHART_COLORS.amber, CHART_COLORS.red];
  chart.setOption({
    tooltip: {
      ...baseTooltip('axis'),
      formatter: (items) => {
        const it = items?.[0];
        return it ? `<div class="mono">Thời lượng ${it.name}: <b>${it.value} sự kiện</b></div>` : '';
      },
    },
    grid: { top: 24, left: 36, right: 18, bottom: 28 },
    xAxis: {
      type: 'category',
      data: labels,
      axisLine: { lineStyle: { color: CHART_COLORS.grid } },
      axisLabel: { color: CHART_COLORS.text, fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: CHART_COLORS.grid, type: 'dashed' } },
      axisLabel: { color: CHART_COLORS.text, fontSize: 11 },
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 38,
        data: vals.map((v, i) => ({ value: v, itemStyle: { color: cols[i], borderRadius: [4, 4, 0, 0] } })),
        label: { show: true, position: 'top', color: '#f4f4f4', fontSize: 11 },
      },
    ],
  });
}

function renderHeatmapChart(stats) {
  const chart = getOrInitChart('stats-heatmap-chart');
  const hotspotEl = document.getElementById('stats-hotspot-label');
  if (!chart) return;

  const matrix = stats.source_ppe_matrix || {};
  const entries = Object.entries(matrix);
  chart.off('click');

  if (!entries.length) {
    chart.clear();
    chart.setOption({
      title: { text: 'Chưa có dữ liệu khu vực × PPE', left: 'center', top: 'middle', textStyle: { color: CHART_COLORS.muted, fontSize: 13 } },
    });
    if (hotspotEl) hotspotEl.textContent = 'Chưa có điểm nóng';
    return;
  }

  const xLabels = PPE_KEYS.map((k) => PPE_META[k].name.replace(' bảo hộ', '').replace(' phản quang', ''));
  const yIds = entries.map(([src]) => src);
  const labelForSource = (src) =>
    sourceNameLookup[src] || monitorState.catalog.find((c) => c.source_id === src)?.name || src;
  const yLabels = yIds.map((src) => {
    const full = labelForSource(src);
    return full.length > 26 ? `${full.slice(0, 25)}…` : full;
  });

  const data = [];
  let maxVal = 0;
  let hotspot = null;
  yIds.forEach((src, yi) => {
    const row = matrix[src] || {};
    PPE_KEYS.forEach((k, xi) => {
      const val = row[k] || 0;
      data.push([xi, yi, val]);
      if (val > maxVal) {
        maxVal = val;
        hotspot = `${yLabels[yi]} · ${PPE_META[k].name} (${val})`;
      }
    });
  });

  if (hotspotEl) hotspotEl.textContent = hotspot ? `Điểm nóng: ${hotspot}` : '0 lượt thiếu';

  chart.clear();
  chart.setOption({
    tooltip: {
      ...baseTooltip('item'),
      formatter: (p) => {
        const xi = p.value[0];
        const yi = p.value[1];
        const v = p.value[2];
        const fullZone = labelForSource(yIds[yi]);
        return `<div class="mono"><b>${fullZone}</b><br/>${PPE_META[PPE_KEYS[xi]].name}: <b>${v} lượt</b><br/><span style="color:#8d8d8d">Click để lọc Nhật ký</span></div>`;
      },
    },
    grid: { top: 14, left: 185, right: 56, bottom: 28 },
    xAxis: {
      type: 'category',
      data: xLabels,
      splitArea: { show: true },
      axisLine: { lineStyle: { color: CHART_COLORS.grid } },
      axisLabel: { color: CHART_COLORS.text, fontSize: 11.5 },
    },
    yAxis: {
      type: 'category',
      data: yLabels,
      inverse: true,
      splitArea: { show: true },
      axisLine: { lineStyle: { color: CHART_COLORS.grid } },
      axisLabel: { color: CHART_COLORS.text, fontSize: 11.5 },
    },
    visualMap: {
      min: 0,
      max: Math.max(maxVal, 1),
      calculable: false,
      orient: 'vertical',
      right: 4,
      top: 'center',
      itemHeight: 140,
      textStyle: { color: CHART_COLORS.muted, fontSize: 10 },
      inRange: {
        color: ['#242526', '#26436e', '#2d88ff', '#f7b928', '#f02849'],
      },
    },
    series: [
      {
        name: 'Điểm nóng PPE',
        type: 'heatmap',
        data,
        label: {
          show: true,
          color: '#ffffff',
          fontWeight: 600,
          formatter: (p) => (p.value[2] > 0 ? String(p.value[2]) : '0'),
        },
        itemStyle: { borderColor: '#18191a', borderWidth: 3, borderRadius: 4 },
        emphasis: { itemStyle: { shadowBlur: 8, shadowColor: 'rgba(45, 136, 255, 0.45)' } },
      },
    ],
  });

  chart.on('click', (p) => {
    if (!p || !Array.isArray(p.value)) return;
    const ppeKey = PPE_KEYS[p.value[0]];
    const srcId = yIds[p.value[1]];
    if (srcId && ppeKey) {
      drilldownToEvents(srcId, ppeKey);
    }
  });
}

function renderAiQualityChart(stats) {
  const chart = getOrInitChart('stats-ai-chart');
  const titleEl = document.getElementById('stats-ai-title');
  const subEl = document.getElementById('stats-ai-sub');
  if (!chart) return;

  chart.off('click');
  chart.clear();
  if (statsAiMode === 'lifecycle') {
    if (titleEl) titleEl.textContent = 'Cơ chế kết thúc vòng đời sự kiện';
    if (subEl) subEl.textContent = 'Phân biệt tự khắc phục (T_off), đóng tay và hết phiên';
    const crc = stats.close_reason_counts || {};
    const pieData = Object.entries(crc)
      .filter(([, v]) => v > 0)
      .map(([k, v]) => {
        const meta = CLOSE_REASON_CHART_META[k] || { label: k, color: '#6f6f6f' };
        return { name: meta.label, value: v, itemStyle: { color: meta.color } };
      });
    if (!pieData.length) {
      chart.setOption({
        title: { text: 'Chưa có sự kiện nào', left: 'center', top: 'middle', textStyle: { color: CHART_COLORS.muted, fontSize: 13 } },
      });
      return;
    }
    chart.setOption({
      tooltip: { ...baseTooltip('item'), formatter: '{b}: <b>{c}</b> ({d}%)' },
      legend: { orient: 'vertical', right: 6, top: 'center', textStyle: { color: CHART_COLORS.text, fontSize: 11 }, itemWidth: 10, itemHeight: 10 },
      series: [
        {
          type: 'pie',
          radius: ['46%', '74%'],
          center: ['32%', '50%'],
          itemStyle: { borderColor: '#18191a', borderWidth: 2 },
          label: { show: false },
          data: pieData,
        },
      ],
    });
    return;
  }

  // Mặc định: Top PPE thiếu xếp hạng giảm dần (đơn sắc xanh #2d88ff + đỏ #f02849 nếu có báo nhầm)
  if (titleEl) titleEl.textContent = 'Xếp hạng PPE hay thiếu nhất';
  if (subEl) subEl.textContent = 'Sắp xếp từ cao xuống thấp · Bấm vào thanh để lọc sang Nhật ký';
  const ppeCounts = stats.ppe_violations || {};
  const faCounts = stats.false_alarm_by_ppe || {};
  const sortedKeys = [...PPE_KEYS].sort((a, b) => (ppeCounts[b] || 0) - (ppeCounts[a] || 0));
  const labels = sortedKeys.map((k) => PPE_META[k].name);
  const falseData = sortedKeys.map((k) => faCounts[k] || 0);
  const validOrUncheckedData = sortedKeys.map((k, idx) => Math.max(0, (ppeCounts[k] || 0) - falseData[idx]));

  chart.setOption({
    tooltip: baseTooltip('axis'),
    legend: { bottom: 0, textStyle: { color: CHART_COLORS.text, fontSize: 11 }, itemWidth: 10, itemHeight: 10 },
    grid: { top: 14, left: 120, right: 24, bottom: 34 },
    xAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: CHART_COLORS.grid, type: 'dashed' } },
      axisLabel: { color: CHART_COLORS.muted, fontSize: 11 },
    },
    yAxis: {
      type: 'category',
      data: labels,
      inverse: true,
      axisLine: { lineStyle: { color: CHART_COLORS.grid } },
      axisLabel: { color: CHART_COLORS.text, fontSize: 11.5 },
    },
    series: [
      {
        name: 'Lượt thiếu ghi nhận',
        type: 'bar',
        stack: 'ppe_qa',
        barMaxWidth: 20,
        itemStyle: { color: CHART_COLORS.blue },
        data: validOrUncheckedData,
      },
      {
        name: 'AI báo nhầm',
        type: 'bar',
        stack: 'ppe_qa',
        barMaxWidth: 20,
        itemStyle: { color: CHART_COLORS.red, borderRadius: [0, 3, 3, 0] },
        data: falseData,
      },
    ],
  });

  chart.on('click', (p) => {
    if (!p || typeof p.dataIndex !== 'number') return;
    const ppeKey = sortedKeys[p.dataIndex];
    const activeSrc = document.getElementById('stats-source-filter')?.value || '';
    if (ppeKey) drilldownToEvents(activeSrc, ppeKey);
  });
}

export async function loadStatsView({ withLoading = false, force = false } = {}) {
  const chartIds = ['stats-trend-chart', 'stats-breakdown-chart', 'stats-heatmap-chart', 'stats-ai-chart'];
  if (withLoading) {
    chartIds.forEach((cid) => {
      const ch = getOrInitChart(cid);
      ch?.showLoading('default', {
        text: 'Đang cập nhật…',
        color: CHART_COLORS.blue,
        textColor: CHART_COLORS.text,
        maskColor: 'rgba(36, 37, 38, 0.72)',
      });
    });
  }
  try {
    const srcFilter = document.getElementById('stats-source-filter')?.value || '';
    const qs = new URLSearchParams();
    if (srcFilter) qs.set('source_id', srcFilter);
    if (statsDaysFilter !== null) qs.set('days', String(statsDaysFilter));
    const queryKey = qs.toString();
    const stats = await apiGet(`/api/stats${queryKey ? `?${queryKey}` : ''}`);
    const sig = JSON.stringify(stats);
    const unchanged = !force && !withLoading && sig === lastStatsSignature && queryKey === lastStatsQueryKey;
    lastStatsPayload = stats;
    lastStatsSignature = sig;
    lastStatsQueryKey = queryKey;
    chartIds.forEach((cid) => getOrInitChart(cid)?.hideLoading());

    const setTxt = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };

    const totalEv = stats.total_events ?? 0;
    const activeEv = stats.active_events ?? 0;
    const pendingTotal =
      (stats.pending_verification_events ?? 0) +
      (stats.in_progress_events ?? 0) +
      (stats.pending_events ?? 0);
    const closedEv = stats.closed_events ?? 0;
    const resPct = totalEv > 0 ? Math.round((closedEv / totalEv) * 100) : 100;

    setTxt('kpi-total', totalEv);
    setTxt('kpi-sessions', `${stats.session_count ?? 0} phiên`);
    setTxt('kpi-active', activeEv);
    setTxt('kpi-pending', pendingTotal);
    setTxt('kpi-pending-inline', `${pendingTotal} chờ xử lý`);
    setTxt('kpi-closed', closedEv);
    setTxt('kpi-resolution-pct', `${resPct}% hoàn tất`);
    setTxt('kpi-avg-duration', `${Number(stats.median_duration_s ?? stats.avg_duration_s ?? 0).toFixed(1)}s`);
    setTxt('kpi-p95-duration', `P95: ${Number(stats.p95_duration_s ?? 0).toFixed(1)}s`);

    const fb = stats.feedback_summary || {};
    const reviewed = fb.reviewed_events || 0;
    const precPct = reviewed > 0 ? `${((1 - (fb.false_alarm_rate || 0)) * 100).toFixed(1)}%` : '—';
    setTxt('kpi-false-rate', precPct);
    setTxt('kpi-false-sub', `${reviewed} kiểm định (${fb.false_alarm_count || 0} báo sai)`);

    const navBadge = document.getElementById('nav-active-badge');
    const sbActive = document.getElementById('sb-active-events');
    const openOrPending = activeEv + (stats.pending_verification_events ?? 0);
    if (navBadge) {
      navBadge.textContent = String(openOrPending);
      navBadge.classList.toggle('danger', activeEv > 0);
    }
    if (sbActive) {
      sbActive.textContent = String(activeEv);
      sbActive.style.color = activeEv > 0 ? 'var(--status-danger)' : 'var(--text-secondary)';
    }

    if (unchanged) {
      return;
    }

    renderTrendChart(stats);
    renderBreakdownChart(stats);
    renderHeatmapChart(stats);
    renderAiQualityChart(stats);
  } catch (err) {
    chartIds.forEach((cid) => getOrInitChart(cid)?.hideLoading());
    console.error('Lỗi tải dữ liệu thống kê:', err);
  }
}

/* ==========================================================================
   MODULE 5: CÀI ĐẶT HỆ THỐNG & THÔNG TIN MÔ HÌNH
   ========================================================================== */

export async function loadSettingsAndSystemInfo() {
  try {
    const [settings, sysInfo] = await Promise.all([apiGet('/api/settings'), apiGet('/api/system')]);

    // Lưu trữ presets, chế độ nhắc lại và trạng thái âm báo
    monitorState.presets = settings.presets || [];
    monitorState.soundEnabled = Boolean(settings.alerts?.sound_enabled);
    const rawRealert = settings.alerts?.realert_interval_s;
    monitorState.realertIntervalS = Number.isFinite(Number(rawRealert)) ? Number(rawRealert) : 30;
    updateSoundButtonUI();
    renderPresetButtons(monitorState.presets);

    // Điền biểu mẫu cài đặt
    const camCfg = settings.camera || {};
    const procCfg = settings.processing || {};
    const retCfg = settings.retention || {};

    const realertEl = document.getElementById('set-realert-interval');
    if (realertEl) {
      realertEl.value = String(monitorState.realertIntervalS);
    }
    const autoCloseEl = document.getElementById('set-auto-close-recover');
    if (autoCloseEl) {
      autoCloseEl.checked = settings.alerts?.auto_close_on_recover !== false;
    }

    const camIdxEl = document.getElementById('set-camera-index');
    if (camIdxEl && camCfg.default_index !== undefined) {
      camIdxEl.value = String(camCfg.default_index);
    }
    const resEl = document.getElementById('set-camera-res');
    if (resEl) {
      resEl.value = `${camCfg.width || 1280}x${camCfg.height || 720}`;
    }
    const devEl = document.getElementById('set-device');
    if (devEl) {
      devEl.value = procCfg.device || 'auto';
    }
    const keepDaysEl = document.getElementById('set-keep-days');
    if (keepDaysEl) {
      keepDaysEl.value = String(retCfg.keep_days ?? 30);
    }
    const dataDirEl = document.getElementById('set-data-dir');
    if (dataDirEl) {
      dataDirEl.value = sysInfo.storage?.data_dir || settings.paths?.data_dir || '';
    }

    // Cập nhật thông tin hệ thống và Status Bar
    const sbDevice = document.getElementById('sb-device');
    const sbDisk = document.getElementById('sb-disk');
    const sideVer = document.getElementById('sidebar-version');
    const sideModel = document.getElementById('sidebar-model');

    if (sbDevice) sbDevice.textContent = sysInfo.compute?.active_device || 'CPU';
    if (sbDisk) {
      const freeGb = sysInfo.storage?.disk_free_gb;
      sbDisk.textContent = freeGb !== null && freeGb !== undefined ? `${freeGb} GB trống` : '—';
      sbDisk.style.color = sysInfo.storage?.low_disk_warning ? '#fbbf24' : 'var(--text-secondary)';
    }
    if (sideVer) {
      sideVer.textContent = `v${sysInfo.app_version || '1.0.0'} (${sysInfo.git_commit || 'release'})`;
    }
    if (sideModel) {
      sideModel.textContent = sysInfo.model?.detector_model_name || 'YOLO11s PPE-6';
    }

    // Bảng thông số Phát hiện & Mô hình (Editable + lưu Ctrl+S)
    const m = sysInfo.model || {};
    const detSet = settings.detection || {};
    const setSysTxt = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };
    const setInputVal = (id, val, fallback) => {
      const el = document.getElementById(id);
      if (el) {
        const v = val !== undefined && val !== null && typeof val !== 'object' ? val : fallback;
        el.value = String(v);
      }
    };

    const imgszVal = detSet.imgsz ?? m.imgsz ?? 960;
    const confPersonVal = detSet.conf_person ?? m.conf_person ?? 0.40;
    const confPpeVal = detSet.conf_ppe ?? m.conf_ppe ?? 0.30;
    const tauInVal = detSet.tau_in ?? (typeof m.compliance?.tau_in === 'number' ? m.compliance.tau_in : 0.70);
    const tauOccVal = detSet.tau_occ ?? (typeof m.compliance?.tau_occ === 'number' ? m.compliance.tau_occ : 0.40);
    const areaMinVal = detSet.area_min_px ?? (typeof m.compliance?.area_min_px === 'number' ? m.compliance.area_min_px : 900);
    const tOnVal = detSet.T_on ?? m.temporal?.T_on ?? 5.0;
    const tOffVal = detSet.T_off ?? m.temporal?.T_off ?? 2.0;
    const thetaOnVal = detSet.theta_on ?? m.temporal?.theta_on ?? 0.70;
    const evIntervalVal = detSet.evidence_interval_s ?? 3.0;
    const evRelinkVal = detSet.relink_max_gap_s ?? 10.0;

    setInputVal('set-det-imgsz', imgszVal, 960);
    setInputVal('set-det-conf-person', confPersonVal, 0.40);
    setInputVal('set-det-conf-ppe', confPpeVal, 0.30);
    setInputVal('set-comp-tau-in', tauInVal, 0.70);
    setInputVal('set-comp-tau-occ', tauOccVal, 0.40);
    setInputVal('set-comp-area-min', areaMinVal, 900);
    setInputVal('set-temp-ton', tOnVal, 5.0);
    setInputVal('set-temp-toff', tOffVal, 2.0);
    setInputVal('set-temp-theta', thetaOnVal, 0.70);
    setInputVal('set-ev-interval', evIntervalVal, 3.0);
    setInputVal('set-ev-relink', evRelinkVal, 10.0);

    setSysTxt('sys-det-weights', m.detector_weights || 'outputs/train/yolo11s_ppe6_c6_ft/weights/best.pt');
    setSysTxt('sys-det-sha', m.detector_sha256 ? `${m.detector_sha256} (Đã xác thực)` : 'Đã xác thực');
    setSysTxt('sys-det-params', `imgsz=${imgszVal}, conf_person=${confPersonVal}, conf_ppe=${confPpeVal}`);
    setSysTxt(
      'sys-temporal-params',
      `T_on=${tOnVal}s (n_on=${m.temporal?.n_on ?? 15}, theta_on=${thetaOnVal}) · T_off=${tOffVal}s`
    );
    setSysTxt(
      'sys-comp-params',
      `tau_in=${tauInVal}, tau_occ=${tauOccVal}, area_min=${areaMinVal} px²`
    );
    setSysTxt('sys-gpu-info', sysInfo.compute?.active_device || 'CPU');

    await renderSettingsSourcesList();
    applyRolePermissionsUI();
  } catch (err) {
    console.error('Lỗi tải cài đặt hệ thống:', err);
  }
}

export async function renderSettingsSourcesList() {
  const box = document.getElementById('settings-sources-list');
  if (!box) return;
  try {
    const sources = await apiGet('/api/sources');
    if (!sources.length) {
      box.innerHTML = `<div style="color:var(--text-muted);font-size:13px;">Chưa có nguồn nào. Thêm nguồn camera bên dưới.</div>`;
      return;
    }
    box.innerHTML = sources
      .map(
        (s) => `
      <div class="form-row" style="padding: 8px 0;">
        <div>
          <div class="form-label" style="font-size: 13.5px;">${s.name}</div>
          <div class="mono form-hint">${s.source_id}${s.rtsp_url ? ` · ${s.rtsp_url}` : ''}</div>
        </div>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-sm" onclick="window.renameSourcePrompt('${s.source_id}')">Đổi tên</button>
          <button class="btn btn-sm btn-danger" onclick="window.deleteSourceItem('${s.source_id}')">Xóa</button>
        </div>
      </div>`
      )
      .join('');
  } catch (_) { }
}

export async function deleteSourceItem(sourceId) {
  const ok = window.confirm(`Xóa nguồn "${sourceId}" khỏi danh sách?`);
  if (!ok) return;
  try {
    await apiSend(`/api/sources/${encodeURIComponent(sourceId)}`, 'DELETE');
    showToast(`Đã xóa nguồn ${sourceId}.`, 'ok');
    await Promise.all([loadCamerasList(), refreshSourcesAndPolicies(), renderSettingsSourcesList()]);
  } catch (err) {
    showToast(`Không xóa được nguồn: ${err.message}`, 'danger');
  }
}

export async function addCameraFromSettings() {
  const nameEl = document.getElementById('set-add-cam-name');
  const urlEl = document.getElementById('set-add-cam-url');
  const name = (nameEl?.value || '').trim() || 'Camera ngoài';
  const url = (urlEl?.value || '').trim();
  if (!url) {
    showToast('Vui lòng nhập URL stream (rtsp:// hoặc http://)', 'danger');
    return;
  }
  try {
    const data = await apiSend('/api/cameras/url', 'POST', { name, url });
    showToast(`Đã thêm nguồn "${data.name}" (${data.source_id}).`, 'ok');
    if (nameEl) nameEl.value = '';
    if (urlEl) urlEl.value = '';
    await Promise.all([loadCamerasList(), refreshSourcesAndPolicies(), renderSettingsSourcesList()]);
  } catch (err) {
    showToast(`Không thêm được camera: ${err.message}`, 'danger');
  }
}

function renderPresetButtons(presets) {
  const list = Array.isArray(presets) && presets.length > 0
    ? presets
    : [
      { id: 'cong_truong', name: 'Công trường', required_ppe: ['helmet', 'vest', 'gloves', 'boots'] },
      { id: 'han_mai', name: 'Hàn / mài', required_ppe: ['helmet', 'vest', 'gloves', 'goggles', 'boots'] },
      { id: 'kho', name: 'Kho bãi', required_ppe: ['helmet', 'vest'] },
    ];

  const html =
    list
      .map(
        (p) =>
          `<button class="preset-btn" onclick='window.applyPolicyPreset(${JSON.stringify(p.required_ppe)}, false)' title="${p.description || ''
          }">Mẫu: ${p.name}</button>`
      )
      .join('') +
    `<button class="preset-btn" onclick='window.applyPolicyPreset(["helmet","vest","gloves","goggles","boots"], false)'>Bật tất cả (5/5)</button>` +
    `<button class="preset-btn" onclick='window.applyPolicyPreset([], true)'>Tắt tất cả (0/5)</button>`;

  const quickBox = document.getElementById('quick-preset-buttons');
  const mainBox = document.getElementById('main-preset-buttons');
  if (quickBox) quickBox.innerHTML = html;
  if (mainBox) mainBox.innerHTML = html;
  const admin = isAdminUser();
  document.querySelectorAll('#quick-preset-buttons button, #main-preset-buttons button').forEach((b) => {
    b.disabled = !admin;
  });
}

export async function saveSystemSettings() {
  const camIdx = parseInt(document.getElementById('set-camera-index')?.value || '0', 10);
  const resVal = document.getElementById('set-camera-res')?.value || '1280x720';
  const [w, h] = resVal.split('x').map((x) => parseInt(x, 10));
  const dev = document.getElementById('set-device')?.value || 'auto';
  const keepDays = parseInt(document.getElementById('set-keep-days')?.value || '30', 10);
  const sound = Boolean(document.getElementById('set-sound-enabled')?.checked);
  const realertVal = parseInt(document.getElementById('set-realert-interval')?.value ?? '30', 10);
  const realertS = Number.isFinite(realertVal) ? Math.max(0, realertVal) : 30;
  const autoCloseEl = document.getElementById('set-auto-close-recover');
  const autoCloseOnRecover = autoCloseEl ? Boolean(autoCloseEl.checked) : true;

  const numOr = (id, fb) => {
    const v = parseFloat(document.getElementById(id)?.value);
    return Number.isFinite(v) ? v : fb;
  };

  const detection = {
    imgsz: Math.round(numOr('set-det-imgsz', 960)),
    conf_person: numOr('set-det-conf-person', 0.40),
    conf_ppe: numOr('set-det-conf-ppe', 0.30),
    tau_in: numOr('set-comp-tau-in', 0.70),
    tau_occ: numOr('set-comp-tau-occ', 0.40),
    area_min_px: Math.round(numOr('set-comp-area-min', 900)),
    T_on: numOr('set-temp-ton', 5.0),
    T_off: numOr('set-temp-toff', 2.0),
    theta_on: numOr('set-temp-theta', 0.70),
    evidence_interval_s: numOr('set-ev-interval', 3.0),
    relink_max_gap_s: numOr('set-ev-relink', 10.0),
  };

  try {
    await apiSend('/api/settings', 'PUT', {
      camera: { default_index: camIdx, width: w || 1280, height: h || 720 },
      processing: { device: dev },
      retention: { keep_days: Math.max(1, keepDays) },
      alerts: { sound_enabled: sound, realert_interval_s: realertS, auto_close_on_recover: autoCloseOnRecover },
      detection,
    });
    monitorState.soundEnabled = sound;
    monitorState.realertIntervalS = realertS;
    updateSoundButtonUI();
    renderEventsTable();
    await loadCamerasList();
    try {
      if (localStorage.getItem('ppe_sidebar_collapsed') === '1') {
        document.getElementById('app-shell')?.classList.add('sidebar-collapsed');
      }
    } catch (_) { }

    await loadSettingsAndSystemInfo();
    showToast('Đã lưu cài đặt hệ thống (Ctrl+S).', 'ok');
  } catch (err) {
    showToast(`Lỗi lưu cài đặt: ${err.message}`, 'danger');
  }
}

export async function runCleanupOldData() {
  const keepDays = parseInt(document.getElementById('set-keep-days')?.value || '30', 10);
  const ok = window.confirm(
    `Xác nhận xóa vĩnh viễn các sự kiện đã đóng và ảnh minh chứng cũ hơn ${keepDays} ngày? Hành động này không thể hoàn tác.`
  );
  if (!ok) return;
  try {
    const res = await apiSend('/api/settings/cleanup', 'POST', { keep_days: keepDays });
    showToast(`Đã dọn dẹp ${res.deleted_events} sự kiện và ${res.deleted_files} tệp ảnh cũ.`, 'ok');
    loadEventsAndSessions();
    loadStatsView();
  } catch (err) {
    showToast(`Lỗi dọn dữ liệu: ${err.message}`, 'danger');
  }
}

export async function openDataFolder() {
  if (hasDesktopBridge() && typeof window.pywebview.api.open_folder === 'function') {
    await window.pywebview.api.open_folder('');
    return;
  }
  const dir = document.getElementById('set-data-dir')?.value || 'outputs/';
  showToast(`Thư mục dữ liệu trên máy chủ: ${dir}`, 'info');
}

export async function saveDiagnosticBundle() {
  if (hasDesktopBridge() && typeof window.pywebview.api.save_diagnostic_bundle === 'function') {
    const out = await window.pywebview.api.save_diagnostic_bundle();
    if (out) {
      showToast(`Đã lưu gói chẩn đoán kỹ thuật tại: ${out}`, 'ok');
    }
    return;
  }
  showToast('Chức năng lưu gói chẩn đoán trực tiếp hoạt động trong cửa sổ ứng dụng Desktop.', 'info');
}

export function filterHelpTopics() {
  const q = (document.getElementById('help-search-input')?.value || '').trim().toLowerCase();
  document.querySelectorAll('.help-section-card').forEach((card) => {
    const text = card.textContent.toLowerCase();
    card.style.display = !q || text.includes(q) ? 'flex' : 'none';
  });
}

/* ==========================================================================
   KHỞI ĐỘNG TOÀN BỘ ỨNG DỤNG & GẮN SỰ KIỆN BÀN PHÍM
   ========================================================================== */

export async function fetchAllData() {
  // Chỉ làm mới danh sách sự kiện & badge nền; tránh tự vẽ lại biểu đồ Thống kê gây giật/tắt tooltip khi đang xem
  await loadEventsAndSessions();
  if (!document.getElementById('view-stats')?.classList.contains('active')) {
    await loadStatsView();
  }
}

function startClockTicker() {
  const updateClock = () => {
    const el = document.getElementById('sb-clock');
    if (!el) return;
    const now = new Date();
    const p = (n) => String(n).padStart(2, '0');
    el.textContent = `${p(now.getHours())}:${p(now.getMinutes())}:${p(now.getSeconds())} ${p(now.getDate())}/${p(
      now.getMonth() + 1
    )}/${now.getFullYear()}`;
  };
  updateClock();
  setInterval(updateClock, 1000);
}

function setupGlobalShortcuts() {
  document.addEventListener('keydown', (e) => {
    if (!getAuthToken()) return;
    const tag = (e.target?.tagName || '').toLowerCase();
    const isInput = tag === 'input' || tag === 'textarea' || tag === 'select';

    const vfsOverlay = document.getElementById('video-fullscreen-overlay');
    const eventModal = document.getElementById('event-modal');
    const helpModal = document.getElementById('help-popover-modal');

    if (vfsOverlay && vfsOverlay.classList.contains('open')) {
      if (e.key === 'Escape') {
        e.preventDefault();
        closeClipFullscreen();
      }
      return;
    }

    if (eventModal && eventModal.classList.contains('open')) {
      if (e.key === 'ArrowLeft' && !isInput) {
        e.preventDefault();
        stepFrame(-1);
      } else if (e.key === 'ArrowRight' && !isInput) {
        e.preventDefault();
        stepFrame(1);
      } else if (e.key === 'Escape') {
        e.preventDefault();
        closeModal();
      }
      return;
    }

    if (helpModal && helpModal.classList.contains('open') && e.key === 'Escape') {
      e.preventDefault();
      closeHelpModal();
      return;
    }

    if (e.key === 'F1') {
      e.preventDefault();
      switchView('help');
    } else if (e.key === 'F11') {
      e.preventDefault();
      toggleAppFullscreen();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'e') {
      e.preventDefault();
      exportEvents('csv');
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
      const settingsPane = document.getElementById('view-settings');
      if (settingsPane && settingsPane.classList.contains('active')) {
        e.preventDefault();
        saveSystemSettings();
      }
    } else if (e.key === ' ' && !isInput) {
      const monitorPane = document.getElementById('view-monitor');
      if (monitorPane && monitorPane.classList.contains('active')) {
        e.preventDefault();
        const fileStatus = (monitorState.liveStatuses || []).find((s) => s.source_type === 'file');
        if (fileStatus && fileStatus.state === 'running') {
          togglePauseLive();
        } else {
          startLive();
        }
      }
    }
  });
}

export function testAlertSound() {
  playAlertBeep('new');
  showToast('Đã phát thử còi cảnh báo 2 tông.', 'info');
}

export function applyRolePermissionsUI() {
  const admin = isAdminUser();
  const user = getCurrentUser();
  const roleBadge = document.getElementById('user-role-badge');
  if (roleBadge) {
    if (admin) {
      roleBadge.textContent = 'Admin';
      roleBadge.className = 'badge badge-info';
    } else {
      roleBadge.textContent = `${user?.username || 'NV001'} · Nhân viên`;
      roleBadge.className = 'badge badge-warn';
    }
  }

  const notice = document.getElementById('settings-role-notice');
  if (notice) notice.style.display = admin ? 'none' : 'block';

  // Khóa các điều khiển sửa Quy định PPE và Cài đặt hệ thống với tài khoản NV001
  document.querySelectorAll('#view-policy input, #view-policy button.preset-btn, #quick-policy-drawer input, #quick-policy-drawer button.preset-btn').forEach((el) => {
    el.disabled = !admin;
  });
  document.querySelectorAll('#view-settings input, #view-settings select, #view-settings button').forEach((el) => {
    const onclickAttr = el.getAttribute('onclick') || '';
    if (onclickAttr.includes('openDataFolder') || onclickAttr.includes('testAlertSound') || onclickAttr.includes('saveDiagnosticBundle')) {
      el.disabled = false;
      return;
    }
    el.disabled = !admin;
  });

  renderEventsTable();
}

let appDataBooted = false;
let realtimeStarted = false;

async function enterAuthenticatedApp() {
  const shell = document.getElementById('app-shell');
  const ov = document.getElementById('login-overlay');
  if (ov) ov.classList.remove('open');
  if (shell) shell.style.display = '';

  if (!appDataBooted) {
    appDataBooted = true;
    await initMonitorModule();
    await refreshSourcesAndPolicies();
  }
  applyRolePermissionsUI();
  await Promise.all([loadSettingsAndSystemInfo(), fetchAllData(), pollLive()]);

  if (!realtimeStarted) {
    realtimeStarted = true;
    startRealtimeSync();
  }
}

export async function performLogin(username, password) {
  const errEl = document.getElementById('login-error');
  if (errEl) errEl.style.display = 'none';
  try {
    const res = await apiSend('/api/auth/login', 'POST', { username, password });
    setAuthSession(res.token, res.user);
    const pwdEl = document.getElementById('login-password');
    if (pwdEl) pwdEl.value = '';
    await enterAuthenticatedApp();
    showToast(`Đã đăng nhập: ${res.user?.display_name || username}`, 'ok');
  } catch (err) {
    if (errEl) {
      errEl.textContent = err.message || 'Sai tài khoản hoặc mật khẩu';
      errEl.style.display = 'block';
    }
  }
}

export function submitLoginForm(e) {
  if (e) e.preventDefault();
  const u = (document.getElementById('login-username')?.value || '').trim();
  const p = document.getElementById('login-password')?.value || '';
  return performLogin(u, p);
}

export async function logoutUser() {
  try {
    await apiSend('/api/auth/logout', 'POST');
  } catch (_) { }
  clearAuthSession();
  const shell = document.getElementById('app-shell');
  if (shell) shell.style.display = 'none';
  document.getElementById('event-modal')?.classList.remove('open');
  document.getElementById('help-popover-modal')?.classList.remove('open');
  const errEl = document.getElementById('login-error');
  if (errEl) errEl.style.display = 'none';
  const userEl = document.getElementById('login-username');
  if (userEl) userEl.value = 'admin';
  const pwdEl = document.getElementById('login-password');
  if (pwdEl) pwdEl.value = '1234';
  const ov = document.getElementById('login-overlay');
  if (ov) ov.classList.add('open');
  document.getElementById('login-username')?.focus();
}

// Gắn các hàm vào `window` để gọi từ thuộc tính HTML
Object.assign(window, {
  testAlertSound,
  submitLoginForm,
  logoutUser,
  toggleSidebar,
  switchView,
  deleteEventItem,
  pruneMissingEvents,
  switchSourceMode,
  pickVideoFile,
  startLive,
  quickStartLive,
  togglePauseLive,
  stopLive,
  toggleCameraPicker,
  onCameraCheckChange,
  stopLiveSource,
  focusCamTile,
  discoverLanCams,
  addDiscoveredCam,
  addCameraUrl,
  openDatePicker,
  openEvidenceFolder,
  renameSourcePrompt,
  toggleQuickPolicyDrawer,
  toggleSoundQuick,
  pollLive,
  fetchAllData,
  fetchData: fetchAllData,
  refreshSourcesAndPolicies,
  loadPolicy: loadPolicyForCurrentSource,
  isPolicySyncLocked,
  syncPolicyCheckboxes,
  onPolicyCheckboxToggle,
  applyPolicyPreset,
  schedulePolicySave,
  renderEvents: renderEventsTable,
  renderEventsTable,
  runEventSearch,
  toggleEventFilterPopover,
  resetEventFilters,
  deleteSourceItem,
  addCameraFromSettings,
  changeEventsPage,
  exportEvents,
  viewEvent,
  selectFrame,
  stepFrame,
  toggleTimelineRaw,
  toggleFalseAlarmSection,
  onFeedbackStateChange,
  submitFeedback,
  openClipFullscreen,
  closeClipFullscreen,
  closeModal,
  acknowledgeLiveAlert,
  loadEventsAndSessions,
  setStatsRange,
  setTrendMode,
  setBreakdownMode,
  setAiMode,
  loadStatsView,
  saveSystemSettings,
  runCleanupOldData,
  openDataFolder,
  saveDiagnosticBundle,
  filterHelpTopics,
  openHelpModal,
  closeHelpModal,
  toggleAppFullscreen,
  isSessionFilterUntouched,
  onSessionFilterAutoChanged,
  onManualSessionFilterChange: () => {
    onSessionFilterAutoChanged(false);
    const el = document.getElementById('filter-session');
    if (el) {
      import('./events.js').then((m) => {
        m.eventsState.sessionFilterTouched = true;
        m.eventsState.currentPage = 1;
        m.renderEventsTable();
      });
    }
  },
});

let realtimePollTimer = null;

function startRealtimeSync() {
  // A3 (25/11/2026): WebSocket /ws đẩy "changed" (tải lại sự kiện ngay) và "live" (trạng thái camera mỗi giây).
  // Dự phòng khi WebSocket mất kết nối: hỏi định kỳ như cũ (sự kiện 3 giây, camera 1 giây); khi đang nối thì 30 giây / 3 giây.
  let wsOpen = false;
  let lastPoll = Date.now();
  let lastLive = Date.now();
  function connectWs() {
    const url = (API_BASE || window.location.origin).replace(/^http/, 'ws') + '/ws';
    let ws;
    try {
      ws = new WebSocket(url);
    } catch (err) {
      setTimeout(connectWs, 3000);
      return;
    }
    ws.onopen = () => {
      wsOpen = true;
    };
    ws.onmessage = (m) => {
      if (!getAuthToken()) return;
      let msg;
      try {
        msg = JSON.parse(m.data);
      } catch (err) {
        return;
      }
      if (msg.type === 'changed') {
        lastPoll = Date.now();
        fetchAllData();
      } else if (msg.type === 'live') {
        lastLive = Date.now();
        pollLive();
      }
    };
    ws.onclose = () => {
      wsOpen = false;
      setTimeout(connectWs, 3000);
    };
    ws.onerror = () => {
      try {
        ws.close();
      } catch (err) { }
    };
  }
  connectWs();

  if (realtimePollTimer) clearInterval(realtimePollTimer);
  realtimePollTimer = setInterval(() => {
    if (!getAuthToken()) return;
    if (!wsOpen || Date.now() - lastPoll > 30000) {
      lastPoll = Date.now();
      fetchAllData();
    }
  }, 3000);
  setInterval(() => {
    if (!getAuthToken()) return;
    if (!wsOpen || Date.now() - lastLive > 3000) {
      lastLive = Date.now();
      pollLive();
    }
  }, 1000);
}

window.addEventListener('DOMContentLoaded', async () => {
  startClockTicker();
  setupGlobalShortcuts();
  try {
    if (localStorage.getItem('ppe_sidebar_collapsed') === '1') {
      document.getElementById('app-shell')?.classList.add('sidebar-collapsed');
    }
  } catch (_) { }

  const tok = getAuthToken();
  if (tok) {
    try {
      const me = await apiGet('/api/auth/me');
      if (me?.user) {
        setAuthSession(tok, me.user);
        await enterAuthenticatedApp();
        return;
      }
    } catch (_) {
      clearAuthSession();
    }
  }
  // Chưa đăng nhập: ẩn toàn bộ giao diện ứng dụng, chỉ hiển thị form đăng nhập
  const shell = document.getElementById('app-shell');
  if (shell) shell.style.display = 'none';
  document.getElementById('login-overlay')?.classList.add('open');
  document.getElementById('login-username')?.focus();
});
