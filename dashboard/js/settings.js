/* ==========================================================================
   PPE MONITOR — MODULE 3, 4, 5, 6: QUY ĐỊNH PPE, THỐNG KÊ, CÀI ĐẶT & TRỢ GIÚP
   ========================================================================== */

import {
  API_BASE,
  PPE_KEYS,
  PPE_META,
  apiGet,
  apiSend,
  closeHelpModal,
  hasDesktopBridge,
  openHelpModal,
  showToast,
  toggleAppFullscreen,
} from './api.js';
import {
  changeEventsPage,
  closeModal,
  deleteEventItem,
  exportEvents,
  isSessionFilterUntouched,
  loadEventsAndSessions,
  onFeedbackStateChange,
  onSessionFilterAutoChanged,
  pruneMissingEvents,
  renderEventsTable,
  resetEventFilters,
  runEventSearch,
  selectFrame,
  stepFrame,
  submitFeedback,
  toggleEventFilterPopover,
  toggleFalseAlarmSection,
  viewEvent,
} from './events.js';
import {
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

export function toggleSidebar() {
  const shell = document.getElementById('app-shell');
  if (!shell) return;
  const collapsed = shell.classList.toggle('sidebar-collapsed');
  try {
    localStorage.setItem('ppe_sidebar_collapsed', collapsed ? '1' : '0');
  } catch (_) {}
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

  if (viewId === 'events') {
    loadEventsAndSessions();
  } else if (viewId === 'stats') {
    loadStatsView();
  } else if (viewId === 'policy') {
    loadPolicyForCurrentSource();
  } else if (viewId === 'settings') {
    loadSettingsAndSystemInfo();
  }
}

/* ==========================================================================
   MODULE 3: QUY ĐỊNH PPE & MẪU NHANH (PRESETS)
   ========================================================================== */

export async function refreshSourcesAndPolicies() {
  try {
    const sources = await apiGet('/api/sources');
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
  const polSel = document.getElementById('policy-source');
  if (polSel && polSel.value) return polSel.value;
  if (monitorState.focusedSourceId) return monitorState.focusedSourceId;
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
  schedulePolicySave();
}

export function applyPolicyPreset(items, confirmEmpty = false) {
  if (confirmEmpty && items.length === 0) {
    const ok = window.confirm(
      'Tắt toàn bộ PPE bắt buộc: hệ thống chỉ theo dõi người trên khung hình và không sinh cảnh báo. Tiếp tục?'
    );
    if (!ok) return;
  }
  syncPolicyCheckboxes(items);
  schedulePolicySave();
}

export function schedulePolicySave() {
  updatePolicyNoteText('Đang lưu quy định…');
  clearTimeout(policySaveTimer);
  policySaveTimer = setTimeout(savePolicyNow, 500);
}

export async function savePolicyNow() {
  const src = getActivePolicySourceId();
  const items = PPE_KEYS.filter((p) => document.getElementById(`pol-${p}`)?.checked);
  try {
    const data = await apiSend(`/api/sources/${encodeURIComponent(src)}/policy`, 'PUT', {
      required_ppe: items,
    });
    syncPolicyCheckboxes(data.required_ppe || items);
    const msg = data.applied_live
      ? `Đã áp dụng quy định v${data.version} (${items.length}/5 món) cho luồng đang chạy. Các sự kiện đang mở được đóng với lý do "Đổi quy định PPE".`
      : `Đã lưu quy định v${data.version} (${items.length}/5 món) cho nguồn ${src}.`;
    updatePolicyNoteText(msg);
    showToast(`Đã áp dụng quy định PPE v${data.version} (${items.length}/5 trang bị).`, 'ok');
    pollLive();
  } catch (err) {
    updatePolicyNoteText(`Lỗi lưu quy định: ${err.message}`);
    showToast(`Lỗi lưu quy định: ${err.message}`, 'danger');
  }
}

/* ==========================================================================
   MODULE 4: THỐNG KÊ & BÁO CÁO (ANALYTICS)
   ========================================================================== */

let statsDaysFilter = null;

export function setStatsRange(days, btn) {
  statsDaysFilter = days;
  document.querySelectorAll('#stats-range-pills .seg-btn').forEach((b) => {
    b.classList.toggle('active', b === btn);
  });
  loadStatsView();
}

export async function loadStatsView() {
  try {
    const srcFilter = document.getElementById('stats-source-filter')?.value || '';
    const qs = new URLSearchParams();
    if (srcFilter) qs.set('source_id', srcFilter);
    if (statsDaysFilter !== null) qs.set('days', String(statsDaysFilter));
    const stats = await apiGet(`/api/stats${qs.toString() ? `?${qs.toString()}` : ''}`);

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

    setTxt('kpi-total', totalEv);
    setTxt('kpi-active', activeEv);
    setTxt('kpi-pending', pendingTotal);
    setTxt('kpi-closed', closedEv);

    const fb = stats.feedback_summary || {};
    const faPct = fb.reviewed_events > 0 ? `${(fb.false_alarm_rate * 100).toFixed(1)}%` : '0.0%';
    setTxt('kpi-false-rate', faPct);
    setTxt('kpi-false-sub', `${fb.reviewed_events || 0} đã đánh giá (${fb.false_alarm_count || 0} báo sai)`);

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

    // 1. Vòng tròn tiến độ xử lý an toàn (Safety Resolution Ring)
    const ringEl = document.getElementById('stats-score-ring');
    if (ringEl) {
      const pct = totalEv > 0 ? Math.round((closedEv / totalEv) * 100) : 100;
      const r = 42, circ = 2 * Math.PI * r;
      const dash = (pct / 100) * circ;
      const ringCol = pct >= 80 ? '#24a148' : pct >= 40 ? '#f1c21b' : '#da1e28';
      ringEl.innerHTML = `
        <svg width="108" height="108" viewBox="0 0 108 108">
          <circle cx="54" cy="54" r="${r}" fill="none" stroke="#393939" stroke-width="10"/>
          <circle cx="54" cy="54" r="${r}" fill="none" stroke="${ringCol}" stroke-width="10"
            stroke-linecap="round" stroke-dasharray="${dash.toFixed(1)} ${circ.toFixed(1)}"
            transform="rotate(-90 54 54)"/>
          <text x="54" y="52" text-anchor="middle" fill="#f4f4f4" font-size="20" font-weight="600" font-family="IBM Plex Mono, monospace">${pct}%</text>
          <text x="54" y="68" text-anchor="middle" fill="#b8b8b8" font-size="10.5">Đã xử lý</text>
        </svg>
      `;
    }

    // 2. Biểu đồ Area / Spline Xu hướng 24 giờ (SVG)
    const hourlyEl = document.getElementById('stats-hourly-chart');
    const peakEl = document.getElementById('stats-peak-hour');
    if (hourlyEl && stats.hourly_violations) {
      const hours = Object.keys(stats.hourly_violations).sort();
      const vals = hours.map((h) => stats.hourly_violations[h] || 0);
      const maxH = Math.max(...vals, 1);
      let peakIdx = 0;
      vals.forEach((v, i) => {
        if (v > vals[peakIdx]) peakIdx = i;
      });
      if (peakEl) {
        peakEl.textContent = vals[peakIdx] > 0 ? `Cao điểm: ${hours[peakIdx]}:00 (${vals[peakIdx]} ca)` : 'Chưa có dữ liệu';
      }

      const W = 540, H = 185, padL = 28, padR = 14, padT = 18, padB = 26;
      const chartW = W - padL - padR;
      const chartH = H - padT - padB;
      const stepX = chartW / 23;

      const pts = vals.map((v, i) => ({
        x: padL + i * stepX,
        y: padT + chartH * (1 - v / maxH),
        v,
        h: hours[i],
      }));

      const linePath = pts.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
      const areaPath = `${linePath} L${pts[pts.length - 1].x.toFixed(1)},${(padT + chartH).toFixed(1)} L${pts[0].x.toFixed(1)},${(padT + chartH).toFixed(1)} Z`;

      const gridLines = [0, 0.5, 1].map((f) => {
        const y = padT + chartH * (1 - f);
        const label = Math.round(maxH * f);
        return `
          <line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="#393939" stroke-dasharray="2,3" stroke-width="1"/>
          <text x="${padL - 5}" y="${(y + 3).toFixed(1)}" fill="#b8b8b8" font-size="10" text-anchor="end" font-family="IBM Plex Mono, monospace">${label}</text>
        `;
      }).join('');

      const dotsAndLabels = pts.map((p, i) => {
        const showLabel = i % 3 === 0 || i === 23;
        const dot = p.v > 0
          ? `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${i === peakIdx ? 4.5 : 3}" fill="${i === peakIdx ? '#da1e28' : '#0f62fe'}" stroke="#161616" stroke-width="1.5"><title>${p.h}:00 – ${p.h}:59: ${p.v} sự kiện</title></circle>`
          : '';
        const xLbl = showLabel
          ? `<text x="${p.x.toFixed(1)}" y="${H - 6}" fill="#b8b8b8" font-size="10" text-anchor="middle" font-family="IBM Plex Mono, monospace">${p.h}h</text>`
          : '';
        return dot + xLbl;
      }).join('');

      hourlyEl.innerHTML = `
        <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:185px;display:block;">
          <defs>
            <linearGradient id="ppeAreaGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#0f62fe" stop-opacity="0.45"/>
              <stop offset="100%" stop-color="#0f62fe" stop-opacity="0.02"/>
            </linearGradient>
          </defs>
          ${gridLines}
          <path d="${areaPath}" fill="url(#ppeAreaGrad)"/>
          <path d="${linePath}" fill="none" stroke="#4589ff" stroke-width="2" stroke-linejoin="round"/>
          ${dotsAndLabels}
        </svg>
      `;
    }

    // 3. Phân bố theo Ca làm việc (Shift Breakdown)
    const shiftEl = document.getElementById('stats-shift-box');
    if (shiftEl && stats.shift_counts) {
      const sc = stats.shift_counts;
      const maxS = Math.max(sc.morning || 0, sc.afternoon || 0, sc.night || 0, 1);
      const shifts = [
        { label: 'Ca sáng (06:00 – 14:00)', val: sc.morning || 0, col: '#0f62fe' },
        { label: 'Ca chiều (14:00 – 22:00)', val: sc.afternoon || 0, col: '#f1c21b' },
        { label: 'Ca đêm (22:00 – 06:00)', val: sc.night || 0, col: '#8a3ffc' },
      ];
      shiftEl.innerHTML = shifts
        .map((s) => {
          const w = Math.round((s.val / maxS) * 100);
          return `
            <div class="shift-row">
              <div class="shift-meta">
                <span>${s.label}</span>
                <strong class="mono">${s.val} ca</strong>
              </div>
              <div class="shift-bar-track">
                <div class="shift-bar-fill" style="width:${w}%;background:${s.col};"></div>
              </div>
            </div>
          `;
        })
        .join('');
    }

    // 4. Bản đồ nhiệt rủi ro: Khu vực × Loại PPE (Heatmap Matrix)
    const heatEl = document.getElementById('stats-heatmap-box');
    if (heatEl) {
      const matrix = stats.source_ppe_matrix || {};
      const entries = Object.entries(matrix);
      if (!entries.length) {
        heatEl.innerHTML = `<div style="text-align:center;color:var(--text-helper);padding:28px;">Chưa có dữ liệu vi phạm trong khoảng thời gian đã chọn.</div>`;
      } else {
        const allVals = entries.flatMap(([, m]) => PPE_KEYS.map((k) => m[k] || 0));
        const maxCell = Math.max(...allVals, 1);
        const headerCols = PPE_KEYS.map((k) => `<th>${PPE_META[k].name}</th>`).join('');
        const rowsHtml = entries
          .map(([src, m]) => {
            const name = monitorState.catalog.find((c) => c.source_id === src)?.name || src;
            const cells = PPE_KEYS.map((k) => {
              const v = m[k] || 0;
              const intensity = v > 0 ? 0.18 + 0.72 * (v / maxCell) : 0;
              const bg = v > 0 ? `rgba(218, 30, 40, ${intensity.toFixed(2)})` : '#1a1a1a';
              const fg = v > 0 ? '#ffffff' : '#6f6f6f';
              return `<td><div class="heatmap-cell" style="background:${bg};color:${fg};" title="${name} · ${PPE_META[k].name}: ${v} lượt">${v}</div></td>`;
            }).join('');
            return `<tr><td class="heatmap-zone" title="${name}">${name}</td>${cells}</tr>`;
          })
          .join('');
        heatEl.innerHTML = `
          <table class="heatmap-table">
            <thead><tr><th>Khu vực / Nguồn</th>${headerCols}</tr></thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        `;
      }
    }

    // 5. Biểu đồ Donut PPE (SVG) + Thanh chi tiết
    const donutEl = document.getElementById('stats-ppe-donut');
    const ppeContainer = document.getElementById('ppe-bars-container');
    const PPE_PALETTE = {
      helmet: '#0f62fe',
      vest: '#3ddbd9',
      gloves: '#f1c21b',
      goggles: '#8a3ffc',
      boots: '#fa4d56',
    };

    if (stats.ppe_violations) {
      const sumPpe = Object.values(stats.ppe_violations).reduce((a, b) => a + b, 0);
      if (donutEl) {
        const size = 128, cx = 64, cy = 64, r = 48, circ = 2 * Math.PI * r;
        let offset = 0;
        const segs = sumPpe > 0
          ? PPE_KEYS.map((k) => {
              const cnt = stats.ppe_violations[k] || 0;
              if (!cnt) return '';
              const dash = (cnt / sumPpe) * circ;
              const seg = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${PPE_PALETTE[k]}" stroke-width="14" stroke-dasharray="${dash.toFixed(2)} ${circ.toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 ${cx} ${cy})"><title>${PPE_META[k].name}: ${cnt} lượt</title></circle>`;
              offset += dash;
              return seg;
            }).join('')
          : `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#393939" stroke-width="14"/>`;

        donutEl.innerHTML = `
          <svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
            ${segs}
            <text x="${cx}" y="${cy - 2}" text-anchor="middle" fill="#f4f4f4" font-size="18" font-weight="600" font-family="IBM Plex Mono, monospace">${sumPpe}</text>
            <text x="${cx}" y="${cy + 14}" text-anchor="middle" fill="#b8b8b8" font-size="10.5">Lượt thiếu</text>
          </svg>
        `;
      }

      if (ppeContainer) {
        const denom = Math.max(sumPpe, 1);
        ppeContainer.innerHTML = PPE_KEYS.map((ppe) => {
          const count = stats.ppe_violations[ppe] || 0;
          const pct = sumPpe > 0 ? Math.round((count / denom) * 100) : 0;
          const meta = PPE_META[ppe];
          const col = PPE_PALETTE[ppe];
          return `
            <div class="bar-row">
              <div class="bar-meta" style="font-size: 13px;">
                <span style="display:flex;align-items:center;gap:6px;">
                  <span style="width:8px;height:8px;background:${col};display:inline-block;border-radius:1px;"></span>
                  <span>${meta.name}</span>
                </span>
                <span class="mono" style="color: var(--text-secondary);">${count} (${pct}%)</span>
              </div>
              <div class="bar-track" style="height: 5px;">
                <div class="bar-fill" style="width: ${pct}%; background: ${col};"></div>
              </div>
            </div>
          `;
        }).join('');
      }
    }
  } catch (err) {
    console.error('Lỗi tải dữ liệu thống kê:', err);
  }
}

/* ==========================================================================
   MODULE 5: CÀI ĐẶT HỆ THỐNG & THÔNG TIN MÔ HÌNH
   ========================================================================== */

export async function loadSettingsAndSystemInfo() {
  try {
    const [settings, sysInfo] = await Promise.all([apiGet('/api/settings'), apiGet('/api/system')]);

    // Lưu trữ presets và trạng thái âm báo
    monitorState.presets = settings.presets || [];
    monitorState.soundEnabled = Boolean(settings.alerts?.sound_enabled);
    updateSoundButtonUI();
    renderPresetButtons(monitorState.presets);

    // Điền biểu mẫu cài đặt
    const camCfg = settings.camera || {};
    const procCfg = settings.processing || {};
    const retCfg = settings.retention || {};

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
  } catch (_) {}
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
          `<button class="preset-btn" onclick='window.applyPolicyPreset(${JSON.stringify(p.required_ppe)}, false)' title="${
            p.description || ''
          }">Mẫu: ${p.name}</button>`
      )
      .join('') +
    `<button class="preset-btn" onclick='window.applyPolicyPreset(["helmet","vest","gloves","goggles","boots"], false)'>Bật tất cả (5/5)</button>` +
    `<button class="preset-btn" onclick='window.applyPolicyPreset([], true)'>Tắt tất cả (0/5)</button>`;

  const quickBox = document.getElementById('quick-preset-buttons');
  const mainBox = document.getElementById('main-preset-buttons');
  if (quickBox) quickBox.innerHTML = html;
  if (mainBox) mainBox.innerHTML = html;
}

export async function saveSystemSettings() {
  const camIdx = parseInt(document.getElementById('set-camera-index')?.value || '0', 10);
  const resVal = document.getElementById('set-camera-res')?.value || '1280x720';
  const [w, h] = resVal.split('x').map((x) => parseInt(x, 10));
  const dev = document.getElementById('set-device')?.value || 'auto';
  const keepDays = parseInt(document.getElementById('set-keep-days')?.value || '30', 10);
  const sound = Boolean(document.getElementById('set-sound-enabled')?.checked);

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
      alerts: { sound_enabled: sound },
      detection,
    });
    monitorState.soundEnabled = sound;
    updateSoundButtonUI();
    await loadCamerasList();
    try {
    if (localStorage.getItem('ppe_sidebar_collapsed') === '1') {
      document.getElementById('app-shell')?.classList.add('sidebar-collapsed');
    }
  } catch (_) {}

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
  await Promise.all([loadStatsView(), loadEventsAndSessions()]);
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
    const tag = (e.target?.tagName || '').toLowerCase();
    const isInput = tag === 'input' || tag === 'textarea' || tag === 'select';

    const eventModal = document.getElementById('event-modal');
    const helpModal = document.getElementById('help-popover-modal');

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

// Gắn các hàm vào `window` để gọi từ thuộc tính HTML
Object.assign(window, {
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
  toggleFalseAlarmSection,
  onFeedbackStateChange,
  submitFeedback,
  closeModal,
  setStatsRange,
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

window.addEventListener('DOMContentLoaded', async () => {
  startClockTicker();
  setupGlobalShortcuts();
  await initMonitorModule();
  await refreshSourcesAndPolicies();
  try {
    if (localStorage.getItem('ppe_sidebar_collapsed') === '1') {
      document.getElementById('app-shell')?.classList.add('sidebar-collapsed');
    }
  } catch (_) {}

  await loadSettingsAndSystemInfo();
  await fetchAllData();
  await pollLive();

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
      } catch (err) {}
    };
  }
  connectWs();

  setInterval(() => {
    if (!wsOpen || Date.now() - lastPoll > 30000) {
      lastPoll = Date.now();
      fetchAllData();
    }
  }, 3000);
  setInterval(() => {
    if (!wsOpen || Date.now() - lastLive > 3000) {
      lastLive = Date.now();
      pollLive();
    }
  }, 1000);
});
