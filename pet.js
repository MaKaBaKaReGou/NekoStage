// NekoStage 透明置顶桌宠前端逻辑（微动效 + BA 情绪特效 + AI 自主控情绪 + 共享磁盘状态）
// Original Project By ともこ (MaKaBaKaReGou)
import { triggerBaEmotionEffect, setBaFxVolume, BUILTIN_FX_CATALOG } from './ba_fx.js';
import { evaluateWorldbookEntries, applyAtDepthInjections } from './worldbook.js';
import { createLive2DStageRenderer, createAudioLipSyncDriver } from './live2d_engine.js';
import { createAsrController, normalizeAsrConfig, checkMicHardwareAvailable } from './asr_client.js';
import {
  normalizeTouchConfig,
  detectTouchZone,
  computeTouchContextFingerprint,
  countAiPoolLines,
  pickLocalTouchReaction,
  generateAiTouchPool,
  buildLivePokePrompt,
} from './touch_zones.js';

const STORAGE_KEY = 'nekostage_v05_state';
const SYNC_PING_KEY = 'nekostage_sync_ping';

const els = {
  bubble: document.getElementById('pet-bubble'),
  charName: document.getElementById('pet-char-name'),
  emoTag: document.getElementById('pet-emo-tag'),
  zonePill: document.getElementById('pet-zone-pill'),
  bubbleText: document.getElementById('pet-bubble-text'),
  btnCloseBubble: document.getElementById('btn-pet-close-bubble'),
  hitArea: document.getElementById('pet-character-hit'),
  stage: document.getElementById('pet-stage'),
  dock: document.getElementById('pet-dock'),
  l2dCanvas: document.getElementById('pet-live2d-canvas'),
  sprite: document.getElementById('pet-sprite'),
  fallback: document.getElementById('pet-badge-fallback'),
  avatar: document.getElementById('pet-avatar'),
  badgeLabel: document.getElementById('pet-badge-label'),
  fxLayer: document.getElementById('pet-fx-layer'),
  btnHideUi: document.getElementById('btn-pet-hide-ui'),
  btnChat: document.getElementById('btn-pet-chat'),
  btnMic: document.getElementById('btn-pet-mic'),
  btnInputMic: document.getElementById('btn-pet-input-mic'),
  btnScreen: document.getElementById('btn-pet-screen'),
  btnCam: document.getElementById('btn-pet-cam'),
  btnDevices: document.getElementById('btn-pet-devices'),
  btnSpeak: document.getElementById('btn-pet-speak'),
  btnPin: document.getElementById('btn-pet-pin'),
  btnMain: document.getElementById('btn-pet-main'),
  camPill: document.getElementById('pet-cam-pill'),
  btnCamLook: document.getElementById('btn-pet-cam-look'),
  btnCamOff: document.getElementById('btn-pet-cam-off'),
  camVideo: document.getElementById('pet-cam-video'),
  devicePopover: document.getElementById('pet-device-popover'),
  btnTabTouch: document.getElementById('btn-pet-tab-touch'),
  btnTabDev: document.getElementById('btn-pet-tab-dev'),
  panelTouch: document.getElementById('pet-panel-touch'),
  panelDev: document.getElementById('pet-panel-dev'),
  selectReplyMode: document.getElementById('pet-select-reply-mode'),
  btnDetectZones: document.getElementById('btn-pet-detect-zones'),
  btnDetectNone: document.getElementById('btn-pet-detect-none'),
  zoneModeHint: document.getElementById('pet-zone-mode-hint'),
  chkAutoPool: document.getElementById('chk-pet-auto-pool'),
  aiPoolStatus: document.getElementById('pet-ai-pool-status'),
  btnRefreshPool: document.getElementById('btn-pet-refresh-pool'),
  btnReplayGuide: document.getElementById('btn-pet-replay-guide'),
  btnDevRefresh: document.getElementById('btn-pet-dev-refresh'),
  btnDevClose: document.getElementById('btn-pet-dev-close'),
  selectMic: document.getElementById('pet-select-mic'),
  selectCam: document.getElementById('pet-select-cam'),
  micStatus: document.getElementById('pet-mic-status'),
  camStatus: document.getElementById('pet-cam-status'),
  sfxVolume: document.getElementById('pet-sfx-volume'),
  sfxVolumeVal: document.getElementById('pet-sfx-volume-val'),
  btnSfxToggle: document.getElementById('btn-pet-sfx-toggle'),
  inputBar: document.getElementById('pet-input-bar'),
  input: document.getElementById('pet-input'),
  btnSend: document.getElementById('btn-pet-send'),
  attachStrip: document.getElementById('pet-attach-strip'),
  btnAttach: document.getElementById('btn-pet-attach'),
  fileAttach: document.getElementById('file-pet-attach'),
  root: document.getElementById('pet-root'),
};

let pendingPetAttachments = [];

let petState = null;
let petStateRev = 0;
let isBusy = false;
let isPinned = true;
let isDockHidden = false;
let lastSpokenText = '';
let lastTtsTagText = '';
let bubbleHideTimer = null;
let currentAudio = null;
let regionRaf = null;
let cachedSpriteUrl = '';
let cachedSpriteBands = null; // [{ny, nh, left, right}] 归一化每条水平带的左右跨度（用于抗动画裁剪的安全包络）
let petLive2dRenderer = null;
let petLipSyncDriver = null;
let petCamStream = null;
let petCamActive = false;
let petMediaInventory = { checked: false, mics: [], cams: [] };
let petPoolGenerating = false;
let petLastPoolCheckedFp = '';
let petLastPokeAt = 0;
let petZonePillTimer = null;

// ==================== 桌宠全量 osu!lazer UI 音效引擎（同步主程序开关与音量） ====================
const PET_OSU_SFX = {
  hover:          { url: './assets/sfx/menu_hover.wav',     gain: 0.22, cooldown: 72 },
  click:          { url: './assets/sfx/btn_select.wav',     gain: 0.52, cooldown: 35 },
  tap:            { url: './assets/sfx/btn_select.wav',     gain: 0.44, cooldown: 35 },
  tab:            { url: './assets/sfx/tab_select.wav',     gain: 0.46, cooldown: 40 },
  submit:         { url: './assets/sfx/submit_select.wav',  gain: 0.52, cooldown: 40 },
  check_on:       { url: './assets/sfx/check_on.wav',       gain: 0.46, cooldown: 35 },
  check_off:      { url: './assets/sfx/check_off.wav',      gain: 0.44, cooldown: 35 },
  dialog_in:      { url: './assets/sfx/dialog_in.wav',      gain: 0.42, cooldown: 80 },
  dialog_out:     { url: './assets/sfx/dialog_out.wav',     gain: 0.44, cooldown: 80 },
  dropdown_open:  { url: './assets/sfx/dropdown_open.wav',  gain: 0.42, cooldown: 45 },
  dropdown_close: { url: './assets/sfx/dropdown_close.wav', gain: 0.42, cooldown: 45 },
  confirm:        { url: './assets/sfx/dialog_ok.wav',      gain: 0.52, cooldown: 50 },
  cancel:         { url: './assets/sfx/dialog_cancel.wav',  gain: 0.46, cooldown: 50 },
  deny:           { url: './assets/sfx/dialog_cancel.wav',  gain: 0.54, cooldown: 90 },
  back:           { url: './assets/sfx/screen_back.wav',    gain: 0.54, cooldown: 80 },
  shutter:        { url: './assets/sfx/shutter.wav',        gain: 0.52, cooldown: 80 },
  notify_done:    { url: './assets/sfx/notify_done.wav',    gain: 0.34, cooldown: 160 },
  notify_error:   { url: './assets/sfx/notify_error.wav',   gain: 0.40, cooldown: 160 },
};

let petAudioCtx = null;
let petMasterOut = null;
const petSfxCache = new Map();
const petSfxLoading = new Map();
const petSfxLastAt = new Map();

function getPetSfxVol() {
  if (petState?.sfxEnabled === false) return 0;
  const v = Number(petState?.sfxVolume);
  return Number.isFinite(v) ? Math.max(0, Math.min(1, v)) : 0.8;
}

function getPetFxVol() {
  if (petState?.sfxEnabled === false) return 0;
  const fx = Number(petState?.fxSfxVolume);
  if (Number.isFinite(fx)) return Math.max(0, Math.min(1, fx));
  return getPetSfxVol();
}

function getPetTtsVol() {
  const v = Number(petState?.ttsVolume);
  return Number.isFinite(v) ? Math.max(0, Math.min(1, v)) : 1.0;
}

function syncPetAudioUI() {
  const enabled = petState?.sfxEnabled !== false;
  const v = Number(petState?.sfxVolume);
  const pct = Math.round((Number.isFinite(v) ? Math.max(0, Math.min(1, v)) : 0.8) * 100);
  setBaFxVolume(enabled ? getPetFxVol() : 0);
  if (currentAudio) {
    try { currentAudio.volume = getPetTtsVol(); } catch {}
  }
  if (els.sfxVolume) {
    els.sfxVolume.value = String(pct);
    els.sfxVolume.style.setProperty('--pct', `${pct}%`);
  }
  if (els.sfxVolumeVal) {
    els.sfxVolumeVal.textContent = enabled ? `${pct}%` : '静音';
    els.sfxVolumeVal.classList.toggle('ok', enabled && pct > 0);
  }
  if (els.btnSfxToggle) {
    els.btnSfxToggle.textContent = enabled ? '已开启' : '已静音';
    els.btnSfxToggle.classList.toggle('accent', enabled);
  }
}

function ensurePetAudio() {
  if (!petAudioCtx) {
    petAudioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const comp = petAudioCtx.createDynamicsCompressor();
    comp.threshold.setValueAtTime(-14, petAudioCtx.currentTime);
    comp.ratio.setValueAtTime(5, petAudioCtx.currentTime);
    comp.connect(petAudioCtx.destination);
    petMasterOut = comp;
  }
  if (petAudioCtx.state === 'suspended') petAudioCtx.resume().catch(() => {});
  return petAudioCtx;
}

function loadPetSfxBuffer(url) {
  if (!url) return Promise.resolve(null);
  if (petSfxCache.has(url)) return Promise.resolve(petSfxCache.get(url));
  if (petSfxLoading.has(url)) return petSfxLoading.get(url);
  const p = fetch(url)
    .then((r) => (r.ok ? r.arrayBuffer() : null))
    .then((arr) => (arr ? ensurePetAudio().decodeAudioData(arr.slice(0)) : null))
    .then((buf) => {
      if (buf) petSfxCache.set(url, buf);
      petSfxLoading.delete(url);
      return buf || null;
    })
    .catch(() => {
      petSfxLoading.delete(url);
      return null;
    });
  petSfxLoading.set(url, p);
  return p;
}

function preloadPetSfx() {
  if (getPetSfxVol() <= 0.001) return;
  const urls = Array.from(new Set(Object.values(PET_OSU_SFX).map((m) => m.url)));
  let i = 0;
  const step = () => {
    const end = Math.min(i + 2, urls.length);
    for (; i < end; i += 1) loadPetSfxBuffer(urls[i]);
    if (i < urls.length) setTimeout(step, 60);
  };
  setTimeout(step, 160);
}

function playPetSfx(kind = 'click') {
  const master = getPetSfxVol();
  if (master <= 0.001) return;
  const spec = PET_OSU_SFX[kind] || PET_OSU_SFX.click;
  if (!spec) return;
  const nowMs = performance.now();
  const prevMs = petSfxLastAt.get(kind) || 0;
  if (nowMs - prevMs < (spec.cooldown || 35)) return;
  petSfxLastAt.set(kind, nowMs);
  try {
    const ctx = ensurePetAudio();
    const cached = petSfxCache.get(spec.url);
    if (cached) {
      const src = ctx.createBufferSource();
      src.buffer = cached;
      const g = ctx.createGain();
      g.gain.setValueAtTime(Math.max(0.01, Math.min(1, spec.gain * master)), ctx.currentTime);
      src.connect(g);
      g.connect(petMasterOut);
      src.start(ctx.currentTime);
      return;
    }
    loadPetSfxBuffer(spec.url).then((buf) => {
      if (!buf || getPetSfxVol() <= 0.001) return;
      try {
        const c2 = ensurePetAudio();
        const src = c2.createBufferSource();
        src.buffer = buf;
        const g = c2.createGain();
        g.gain.setValueAtTime(Math.max(0.01, Math.min(1, spec.gain * getPetSfxVol())), c2.currentTime);
        src.connect(g);
        g.connect(petMasterOut);
        src.start(c2.currentTime);
      } catch {}
    });
  } catch {
    // ignore
  }
}

function getPetCharTouchConfig() {
  const ch = getActiveChar(petState);
  return normalizeTouchConfig(ch?.touchConfig, ch?.id || '');
}

function mutatePetCharTouchConfig(updater) {
  if (!petState) return null;
  const ch = getActiveChar(petState);
  if (!ch) return null;
  const next = normalizeTouchConfig(ch.touchConfig, ch.id);
  updater(next, ch);
  ch.touchConfig = next;
  saveAppState(petState);
  syncPetTouchConfigUI();
  return next;
}

function syncPetTouchConfigUI() {
  const ch = getActiveChar(petState);
  const cfg = getPetCharTouchConfig();
  if (els.selectReplyMode) els.selectReplyMode.value = cfg.replyMode || 'hybrid';
  const isZones = cfg.detectionMode !== 'none';
  els.btnDetectZones?.classList.toggle('active', isZones);
  els.btnDetectNone?.classList.toggle('active', !isZones);
  if (els.zoneModeHint) {
    els.zoneModeHint.textContent = isZones ? `${cfg.zones.length} 处热区` : '全身统一';
    els.zoneModeHint.className = `pet-dev-status ${isZones ? 'ok' : ''}`;
  }
  if (els.chkAutoPool) els.chkAutoPool.checked = cfg.autoRefreshPool !== false;
  if (els.aiPoolStatus) {
    if (petPoolGenerating) {
      els.aiPoolStatus.textContent = 'AI 正在按人设/剧情生成…';
      els.aiPoolStatus.className = 'pet-dev-status';
    } else {
      const cnt = countAiPoolLines(cfg);
      const curFp = ch ? computeTouchContextFingerprint(petState, ch) : '';
      const fresh = cnt > 0 && cfg.aiPool?.fingerprint === curFp;
      if (cnt > 0 && fresh) {
        els.aiPoolStatus.textContent = `AI 词库已同步 · ${cnt} 句`;
        els.aiPoolStatus.className = 'pet-dev-status ok';
      } else if (cnt > 0) {
        els.aiPoolStatus.textContent = `已缓存 ${cnt} 句（剧情有更新）`;
        els.aiPoolStatus.className = 'pet-dev-status';
      } else {
        els.aiPoolStatus.textContent = (petState?.mode === 'openai' && petState?.apiKey)
          ? '尚未生成 AI 词库'
          : '演示模式 · 使用本地词库';
        els.aiPoolStatus.className = 'pet-dev-status';
      }
    }
  }
  if (els.btnRefreshPool) {
    els.btnRefreshPool.disabled = petPoolGenerating;
    els.btnRefreshPool.textContent = petPoolGenerating ? '生成中…' : 'AI 生成台词';
  }
}

async function ensurePetAiTouchPoolFresh({ force = false, silent = true } = {}) {
  if (petPoolGenerating || !petState) return false;
  const ch = getActiveChar(petState);
  if (!ch) return false;
  const cfg = normalizeTouchConfig(ch.touchConfig, ch.id);
  if (!force && !cfg.autoRefreshPool) return false;
  if (!force && cfg.replyMode === 'custom') return false;
  const isLocalEndpoint = /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?(\/|$)/i.test(String(petState.baseUrl || '').trim());
  if (petState.mode !== 'openai' || (!petState.apiKey && !isLocalEndpoint)) {
    if (!silent) {
      playPetSfx('notify_error');
      showBubble('当前是演示模式，填上 API Key 后我就能按人设和近期剧情现场生成专属戳一戳台词啦～', 5200);
    }
    return false;
  }
  const curFp = computeTouchContextFingerprint(petState, ch);
  const existingCount = countAiPoolLines(cfg);
  if (!force && existingCount > 0 && cfg.aiPool?.fingerprint === curFp) {
    return true;
  }
  if (!force && petLastPoolCheckedFp === curFp) return false;
  petLastPoolCheckedFp = curFp;

  petPoolGenerating = true;
  syncPetTouchConfigUI();
  if (!silent) {
    showBubble('正在结合我的人设和最近聊过的故事，现写一批新的互动反应…', 0, { thinking: true });
  } else if (!petGuideActive) {
    const startMsg = existingCount === 0
      ? '刚进桌宠，我先结合人设和最新剧情为你预生成几句专属互动台词，稍等几秒哦～'
      : '检测到人设或最新剧情有了变化，我正在重新生成一批新的互动台词，马上好哦～';
    showBubble(startMsg, 0, { thinking: true });
  }
  try {
    const res = await generateAiTouchPool({
      appState: petState,
      charObj: ch,
      emotions: getEmotionList(petState),
    });
    if (res.ok && res.byZone) {
      mutatePetCharTouchConfig((c) => {
        c.aiPool = {
          fingerprint: res.fingerprint,
          updatedAt: Date.now(),
          byZone: res.byZone,
        };
      });
      if (!silent) {
        playPetSfx('notify_done');
        showBubble(`好啦！我刚结合人设和最近的故事更新了 ${res.count} 句专属互动反应，快来戳戳看～`, 5500);
      } else if (!petGuideActive) {
        playPetSfx('notify_done');
        showBubble(`好啦！我刚结合最新人设和故事预生成了 ${res.count} 句专属互动反应，现在戳戳我试试看～`, 6000);
      }
      return true;
    }
    if (!silent) {
      playPetSfx('notify_error');
      showBubble(`AI 生成台词未完成（${res.error || '请稍后再试'}），先用已有词库陪你～`, 5200);
    } else if (!petGuideActive && els.bubble?.classList.contains('thinking')) {
      showBubble('预生成台词暂时没连上模型，先用默认互动陪你，稍后点快捷设置里「AI 生成台词」可重试～', 5200);
    }
    return false;
  } finally {
    petPoolGenerating = false;
    syncPetTouchConfigUI();
  }
}

function getPetLive2DRenderer() {
  if (!petLive2dRenderer && els.l2dCanvas) {
    petLive2dRenderer = createLive2DStageRenderer(els.l2dCanvas, {
      transparent: true,
      interactivePointer: true,
    });
  }
  return petLive2dRenderer;
}

function getPetLipSyncDriver() {
  if (!petLipSyncDriver) {
    petLipSyncDriver = createAudioLipSyncDriver((level) => {
      petLive2dRenderer?.setMouthOpen('pet', level);
    });
  }
  return petLipSyncDriver;
}

function getPetActiveOutfit(st) {
  const ch = getActiveChar(st);
  if (!ch) return null;
  const outfits = getCharOutfits(ch);
  return outfits.find((o) => o.id === ch.currentOutfitId) || outfits[0] || null;
}

function resolvePetLive2DMapping(l2d, emoId) {
  if (!l2d) return {};
  const map = l2d.emotionMap || {};
  const explicit = map[emoId];
  if (explicit && (explicit.expression || explicit.motionGroup || Object.keys(explicit.paramOverrides || {}).length)) {
    return explicit;
  }
  const exps = Array.isArray(l2d.expressions) ? l2d.expressions : [];
  const low = String(emoId || '').toLowerCase();
  if (low && low !== 'neutral') {
    const matched = exps.find((e) => String(e.name || '').toLowerCase().includes(low));
    if (matched) return { expression: matched.name, motionGroup: '', motionIndex: 0, paramOverrides: {} };
  }
  return explicit || { expression: '', motionGroup: '', motionIndex: 0, paramOverrides: {} };
}

// 对透明立绘提取 40 条水平包络带（保留细发丝与半透明边缘），彻底避免细手臂/发梢被像素级碎片裁掉
function buildSpriteEnvelopeBands(imgEl) {
  try {
    if (!imgEl || !imgEl.naturalWidth || !imgEl.naturalHeight) return null;
    const nw = imgEl.naturalWidth;
    const nh = imgEl.naturalHeight;
    const maxDim = 220;
    const scale = Math.min(1, maxDim / Math.max(nw, nh));
    const w = Math.max(24, Math.round(nw * scale));
    const h = Math.max(24, Math.round(nh * scale));
    const canvas = document.createElement('canvas');
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(imgEl, 0, 0, w, h);
    const data = ctx.getImageData(0, 0, w, h).data;

    const bandCount = 36;
    const bands = [];
    for (let b = 0; b < bandCount; b++) {
      const y0 = Math.floor((b * h) / bandCount);
      const y1 = Math.max(y0 + 1, Math.floor(((b + 1) * h) / bandCount));
      let minX = w;
      let maxX = -1;
      for (let y = y0; y < y1; y++) {
        const rowOff = y * w * 4;
        for (let x = 0; x < w; x++) {
          if (data[rowOff + x * 4 + 3] > 8) {
            if (x < minX) minX = x;
            if (x > maxX) maxX = x;
          }
        }
      }
      if (maxX >= minX) {
        bands.push({
          ny: y0 / h,
          nh: (y1 - y0) / h,
          left: minX / w,
          right: (maxX + 1) / w,
        });
      }
    }
    return bands.length ? bands : null;
  } catch {
    return null;
  }
}

// 计算立绘在「无任何 CSS transform 呼吸/跳跃/摇摆变形」时的真实静止内容矩形
// 彻底杜绝动画中途调用 syncPetRegion 把窗口裁剪区焊歪导致手臂、发梢被切残
function getStableSpriteContentRect() {
  const hitRect = els.hitArea?.getBoundingClientRect();
  if (!hitRect || hitRect.width < 2 || hitRect.height < 2) return null;

  const boxW = els.sprite.offsetWidth || hitRect.width;
  const boxH = els.sprite.offsetHeight || hitRect.height;
  const boxLeft = hitRect.left + (hitRect.width - boxW) / 2;
  const boxTop = hitRect.bottom - boxH;

  const natW = els.sprite.naturalWidth || boxW;
  const natH = els.sprite.naturalHeight || boxH;
  if (!natW || !natH) {
    return { left: boxLeft, top: boxTop, width: boxW, height: boxH };
  }
  // 还原 object-fit: contain 的真实绘制框
  const imgRatio = natW / natH;
  const boxRatio = boxW / boxH;
  let drawW = boxW;
  let drawH = boxH;
  if (imgRatio > boxRatio) {
    drawH = boxW / imgRatio;
  } else {
    drawW = boxH * imgRatio;
  }
  return {
    left: boxLeft + (boxW - drawW) / 2,
    top: boxTop + (boxH - drawH) / 2,
    width: drawW,
    height: drawH,
  };
}

// 读取不受 CSS transform（弹入/缩放/微浮动画）影响的静止排版矩形，彻底杜绝动画中途 SetWindowRgn 裁缺圆角与边沿
function getUntransformedLayoutRect(el) {
  if (!el) return null;
  const w = el.offsetWidth;
  const h = el.offsetHeight;
  if (w < 2 || h < 2) return null;
  const pos = window.getComputedStyle(el).position;
  if (pos === 'fixed') {
    const r = el.getBoundingClientRect();
    // 对 fixed 居中弹窗（含 translateX(-50%)）按中心点回推未缩放真实宽高
    const cx = r.left + r.width / 2;
    const bottom = r.bottom;
    return { left: cx - w / 2, top: bottom - h, width: w, height: h };
  }
  let left = 0;
  let top = 0;
  let cur = el;
  while (cur && cur !== document.body && cur !== document.documentElement) {
    left += cur.offsetLeft || 0;
    top += cur.offsetTop || 0;
    cur = cur.offsetParent;
  }
  return { left, top, width: w, height: h };
}

function collectVisibleShapes() {
  const shapes = [];
  const pushRect = (el, type, r = 0, inset = 0, { stable = false } = {}) => {
    if (!el || el.classList.contains('hidden')) return;
    const b = stable ? (getUntransformedLayoutRect(el) || el.getBoundingClientRect()) : el.getBoundingClientRect();
    if (b.width < 2 || b.height < 2) return;
    shapes.push({
      type,
      x: b.left + inset,
      y: b.top + inset,
      w: Math.max(2, b.width - inset * 2),
      h: Math.max(2, b.height - inset * 2),
      r,
    });
  };

  // 对话气泡（使用静止排版矩形 + 顶部悬浮名牌与底部小尖角安全余量，避免浮动/弹入动画期被裁切）
  if (els.bubble && !els.bubble.classList.contains('hidden')) {
    const b = getUntransformedLayoutRect(els.bubble) || els.bubble.getBoundingClientRect();
    if (b.width > 2 && b.height > 2) {
      shapes.push({
        type: 'roundrect',
        x: b.left - 3,
        y: b.top - 16,
        w: b.width + 6,
        h: b.height + 26,
        r: 14,
      });
    }
  }
  // 底部输入框（静止排版矩形 + 2px 抗锯齿外扩，彻底消除四角被斜切与发送按钮缺口）
  pushRect(els.inputBar, 'roundrect', 12, -2, { stable: true });

  // BA 情绪气泡正在播放时：基于静止角色锚点留出充裕的头顶弹跳区，避免图标弹跳时被裁
  const activeBaBubble = els.hitArea?.querySelector('.ba-bubble');
  if (activeBaBubble) {
    const anchorRect = els.hitArea?.querySelector('.pet-ba-anchor')?.getBoundingClientRect();
    const hitRect = els.hitArea?.getBoundingClientRect();
    if (hitRect && hitRect.width > 2) {
      const bx = anchorRect ? Math.min(anchorRect.left, hitRect.right - 72) : (hitRect.right - 68);
      const by = anchorRect ? Math.min(anchorRect.top, hitRect.top - 18) : (hitRect.top - 18);
      shapes.push({
        type: 'roundrect',
        x: bx - 16,
        y: by - 22,
        w: 108,
        h: 104,
        r: 22,
      });
    } else {
      pushRect(activeBaBubble, 'roundrect', 18, -14);
    }
  }

  // 角色本体：Live2D 画布或静态透明立绘
  if (els.l2dCanvas && !els.l2dCanvas.classList.contains('hidden')) {
    pushRect(els.l2dCanvas, 'roundrect', 24, -8);
  } else if (!els.sprite.classList.contains('hidden')) {
    const b = getStableSpriteContentRect();
    if (b && b.width > 2 && b.height > 2) {
      // 横向扩 ±18px 覆盖 ba-act-shy/shake/tilt 旋转与缩放；纵向向上扩 26px 覆盖 ba-act-jump(-18px)+呼吸，向下扩 10px 覆盖 ba-act-droop(+7px)
      const padX = 18;
      const padTop = 26;
      const padBottom = 10;
      if (cachedSpriteBands && cachedSpriteBands.length) {
        for (const s of cachedSpriteBands) {
          const x1 = b.left + s.left * b.width - padX;
          const x2 = b.left + s.right * b.width + padX;
          const y1 = b.top + s.ny * b.height - padTop;
          const y2 = b.top + (s.ny + s.nh) * b.height + padBottom;
          shapes.push({
            type: 'rect',
            x: x1,
            y: y1,
            w: Math.max(4, x2 - x1),
            h: Math.max(4, y2 - y1 + 1),
          });
        }
      } else {
        shapes.push({
          type: 'roundrect',
          x: b.left - padX,
          y: b.top - padTop,
          w: b.width + padX * 2,
          h: b.height + padTop + padBottom,
          r: 18,
        });
      }
    }
  } else {
    pushRect(els.fallback, 'ellipse', 0, -14);
    pushRect(els.badgeLabel, 'roundrect', 10, -8);
  }

  // 右侧统一玻璃工具底座（静止排版矩形，隐藏后整片区域彻底穿透桌面）
  if (!isDockHidden && !els.dock?.classList.contains('hidden')) {
    pushRect(els.dock, 'roundrect', 13, -2, { stable: true });
  }
  if (els.attachStrip && !els.attachStrip.classList.contains('hidden')) {
    pushRect(els.attachStrip, 'roundrect', 11, -2, { stable: true });
  }
  if (els.camPill && !els.camPill.classList.contains('hidden')) {
    pushRect(els.camPill, 'roundrect', 14, -2, { stable: true });
  }
  if (els.devicePopover && !els.devicePopover.classList.contains('hidden')) {
    pushRect(els.devicePopover, 'roundrect', 13, -3, { stable: true });
  }
  const openPetMenu = document.querySelector('.pet-m3-menu:not(.hidden)');
  if (openPetMenu) {
    pushRect(openPetMenu, 'roundrect', 13, -4);
  }

  return shapes;
}

function syncPetRegion() {
  if (regionRaf) cancelAnimationFrame(regionRaf);
  regionRaf = requestAnimationFrame(() => {
    regionRaf = null;
    const api = window.pywebview?.api?.set_pet_region;
    if (!api) return;
    const shapes = collectVisibleShapes();
    if (!shapes.length) return;
    api({
      cssW: window.innerWidth,
      cssH: window.innerHeight,
      shapes,
    }).catch?.(() => {});
  });
}

function readAppState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY) || localStorage.getItem('nekostage_state_v1');
    if (!raw) return null;
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

function saveAppState(st) {
  if (!st || typeof st !== 'object') return;
  petStateRev += 1;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(st));
  } catch {
    // 忽略 localStorage 超限，以本地磁盘 API 为准
  }
  fetch('/api/storage/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ state: st }),
  })
    .then((r) => (r.ok ? r.json() : null))
    .then(() => {
      try {
        localStorage.setItem(SYNC_PING_KEY, String(Date.now()));
      } catch {
        // ignore
      }
    })
    .catch(() => {});
}

function getActiveChar(st) {
  if (!st || !Array.isArray(st.characters)) return null;
  return st.characters.find((c) => c.id === st.activeCharId) || st.characters[0] || null;
}

function getEmotionList(st) {
  const ch = getActiveChar(st);
  if (ch && Array.isArray(ch.emotions) && ch.emotions.length) return ch.emotions;
  if (st && Array.isArray(st.emotions) && st.emotions.length) return st.emotions;
  return [
    { id: 'neutral', label: '默认', desc: '平静自然' },
    { id: 'happy', label: '开心', desc: '微笑愉快' },
    { id: 'shy', label: '害羞', desc: '脸红不好意思' },
    { id: 'surprised', label: '惊讶', desc: '吃惊意外' },
    { id: 'think', label: '思考', desc: '思索认真' },
  ];
}

function getEmotionLabel(st, emoId) {
  const list = getEmotionList(st);
  const found = list.find((e) => e.id === emoId);
  return found ? found.label : (emoId || '默认');
}

function getEmotionObj(st, emoId) {
  const list = getEmotionList(st);
  return list.find((e) => e.id === emoId) || null;
}

function getCharOutfits(ch) {
  if (!ch || !Array.isArray(ch.outfits) || !ch.outfits.length) return [];
  return ch.outfits;
}

function getCharSprites(st) {
  const ch = getActiveChar(st);
  if (!ch) return st?.sprites || {};
  const outfits = getCharOutfits(ch);
  const defOutfit = outfits[0];
  const curOutfit = outfits.find((o) => o.id === ch.currentOutfitId) || defOutfit;
  const merged = {
    ...(st?.sprites || {}),
    ...(ch.sprites || {}),
    ...(defOutfit?.sprites || {}),
  };
  if (curOutfit?.sprites) {
    Object.entries(curOutfit.sprites).forEach(([k, v]) => {
      if (v) merged[k] = v;
    });
  }
  return merged;
}

function applyPetOutfitByRef(st, outfitRef) {
  const ch = getActiveChar(st);
  if (!ch || !outfitRef) return false;
  const outfits = getCharOutfits(ch);
  const key = String(outfitRef).trim().toLowerCase();
  const target = outfits.find((o) => o.id.toLowerCase() === key || (o.name || '').toLowerCase() === key)
    || outfits.find((o) => (o.name || '').toLowerCase().includes(key));
  if (!target || target.id === ch.currentOutfitId) return false;
  ch.currentOutfitId = target.id;
  return true;
}

function triggerPetEmotionFx(emoId, { showBubble = true, playSfx = true, fxId = '' } = {}) {
  const emoObj = getEmotionObj(petState, emoId);
  const label = emoObj ? emoObj.label : getEmotionLabel(petState, emoId);
  const allowSfx = playSfx && petState?.sfxEnabled !== false;
  triggerBaEmotionEffect(els.hitArea, emoId, label, {
    playSfx: allowSfx,
    showBubble,
    fxId,
    boundFxId: emoObj?.fx || (emoId === 'neutral' ? 'none' : 'auto'),
    customFxList: petState?.customFxList || [],
  });
  syncPetRegion();
  // 气泡弹出与淡出后分别刷新一次裁剪区，确保不留残影
  setTimeout(syncPetRegion, 120);
  setTimeout(syncPetRegion, 1950);
}

function getPetRealTimePeriod() {
  const h = new Date().getHours();
  if (h >= 5 && h < 9) return 'dawn';
  if (h >= 9 && h < 17) return 'day';
  if (h >= 17 && h < 20) return 'dusk';
  return 'night';
}

function resolvePetTheme(st) {
  const validPeriods = ['dawn', 'day', 'dusk', 'night'];
  const sceneMode = st?.sceneMode || 'auto';
  const period = validPeriods.includes(sceneMode) ? sceneMode : getPetRealTimePeriod();
  const isPeriodDark = period === 'night';
  const pref = ['auto', 'cinema', 'minimal', 'glass'].includes(st?.stageTheme) ? st.stageTheme : 'auto';
  const resolvedTheme = pref === 'auto' ? (isPeriodDark ? 'cinema' : 'glass') : pref;
  let tone = 'dark';
  if (resolvedTheme === 'glass') {
    tone = 'light';
  } else if (resolvedTheme === 'minimal') {
    tone = isPeriodDark ? 'dark' : 'light';
  }
  return { period, resolvedTheme, tone };
}

function applyPetTheme(st) {
  const info = resolvePetTheme(st);
  document.documentElement.dataset.petTone = info.tone;
  document.documentElement.dataset.petPeriod = info.period;
  document.documentElement.dataset.petTheme = info.resolvedTheme;
  if (document.body) {
    document.body.dataset.petTone = info.tone;
    document.body.dataset.petPeriod = info.period;
    document.body.dataset.petTheme = info.resolvedTheme;
  }
}

function applyPetVisuals(st, { animateEmo = false, fxId = '' } = {}) {
  petState = st || {
    charName: '猫猫',
    playerName: '你',
    currentEmotion: 'neutral',
    sprites: {},
    messages: [],
    mode: 'demo',
    sfxEnabled: true,
  };
  applyPetTheme(petState);
  const ch = getActiveChar(petState);
  const name = ch?.name || petState.charName || '猫猫';
  const emo = petState.currentEmotion || 'neutral';
  const sprites = getCharSprites(petState);
  const spriteUrl = sprites[emo] || sprites.neutral || Object.values(sprites)[0] || '';

  els.charName.textContent = name;
  els.badgeLabel.textContent = name;
  els.emoTag.textContent = getEmotionLabel(petState, emo);
  syncPetAudioUI();

  const activeOutfit = getPetActiveOutfit(petState);
  const isL2d = Boolean(activeOutfit && activeOutfit.renderMode === 'live2d' && activeOutfit.live2d?.modelUrl && els.l2dCanvas);

  if (isL2d) {
    const l2d = activeOutfit.live2d;
    els.sprite.classList.add('hidden');
    els.fallback.classList.add('hidden');
    els.l2dCanvas.classList.remove('hidden');
    const mapping = resolvePetLive2DMapping(l2d, emo);
    const renderer = getPetLive2DRenderer();
    if (renderer) {
      renderer.syncActors([{
        key: 'pet',
        modelUrl: l2d.modelUrl,
        rect: { x: 118, y: 274, width: 236, height: 256 },
        scale: Number(l2d.scale) || 1.0,
        offsetX: (Number(l2d.offsetX) || 0) * 0.35,
        offsetY: (Number(l2d.offsetY) || 0) * 0.35,
        cameraScale: 1.0,
        cameraOffsetY: 0,
        alpha: 1,
        brightness: 1,
        lookAtMouse: l2d.lookAtMouse !== false,
        lipSync: l2d.lipSync !== false,
        onLoaded: () => {
          renderer.applyEmotion('pet', mapping);
          syncPetRegion();
        },
      }]);
      renderer.applyEmotion('pet', mapping);
    }
  } else {
    if (els.l2dCanvas) els.l2dCanvas.classList.add('hidden');
    if (petLive2dRenderer) petLive2dRenderer.clear();
    if (spriteUrl) {
      if (cachedSpriteUrl !== spriteUrl) {
        cachedSpriteUrl = spriteUrl;
        cachedSpriteBands = null;
      }
      if (els.sprite.getAttribute('src') !== spriteUrl) {
        els.sprite.src = spriteUrl;
      } else if (!cachedSpriteBands && els.sprite.complete && els.sprite.naturalWidth) {
        cachedSpriteBands = buildSpriteEnvelopeBands(els.sprite);
      }
      els.sprite.classList.remove('hidden');
      els.fallback.classList.add('hidden');
    } else {
      cachedSpriteUrl = '';
      cachedSpriteBands = null;
      els.sprite.classList.add('hidden');
      els.fallback.classList.remove('hidden');
      const av = ch?.avatar && ch.avatar !== './assets/logo.png' ? ch.avatar : './assets/scenes/gemini_avatar.jpg';
      if (els.avatar.getAttribute('src') !== av) {
        els.avatar.src = av;
      }
    }
  }
  if (animateEmo) {
    triggerPetEmotionFx(emo, { showBubble: true, playSfx: true, fxId });
  } else {
    syncPetRegion();
  }
  syncPetTouchConfigUI();
}

async function syncPetState() {
  const reqRev = petStateRev;
  const cached = readAppState();
  if (cached || !petState) {
    applyPetVisuals(cached || petState);
  }
  try {
    const res = await fetch('/api/storage/load', { cache: 'no-store' });
    if (res.ok) {
      const data = await res.json();
      if (reqRev !== petStateRev) return;
      if (data?.ok && data.exists && data.state) {
        try {
          localStorage.setItem(STORAGE_KEY, JSON.stringify(data.state));
        } catch {
          // ignore
        }
        applyPetVisuals(data.state);
      }
    }
  } catch {
    // 离线回退到 localStorage 缓存
  }
}

window.syncPetState = syncPetState;

function formatPetBubbleHtml(raw) {
  const esc = (s) => String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
  const txt = String(raw || '').trim();
  if (!txt) return '';
  const parts = [];
  const re = /([（(][^）)\n]{1,60}[）)])/g;
  let last = 0;
  let m;
  while ((m = re.exec(txt)) !== null) {
    if (m.index > last) {
      parts.push(`<span class="pet-say">${esc(txt.slice(last, m.index))}</span>`);
    }
    parts.push(`<span class="pet-act">${esc(m[1])}</span>`);
    last = m.index + m[0].length;
  }
  if (last < txt.length) {
    parts.push(`<span class="pet-say">${esc(txt.slice(last))}</span>`);
  }
  return parts.join('');
}

// ==================== 桌宠丝滑唤出/唤入与点击波纹助手 ====================
const petDismissTimers = new WeakMap();

function petIsOpen(el) {
  return Boolean(el && !el.classList.contains('hidden') && !el.classList.contains('ui-closing'));
}

function petReveal(el) {
  if (!el) return el;
  const pending = petDismissTimers.get(el);
  if (pending) {
    clearTimeout(pending);
    petDismissTimers.delete(el);
  }
  el.classList.remove('ui-closing');
  el.classList.remove('hidden');
  // 动画落稳后再补刷一次窗口裁剪区，双重兜底防边角残缺
  setTimeout(syncPetRegion, 290);
  return el;
}

function petDismiss(el, { duration = 180, immediate = false, onDone = null } = {}) {
  if (!el) {
    if (typeof onDone === 'function') onDone();
    return;
  }
  const pending = petDismissTimers.get(el);
  if (pending) {
    clearTimeout(pending);
    petDismissTimers.delete(el);
  }
  if (el.classList.contains('hidden')) {
    el.classList.remove('ui-closing');
    if (typeof onDone === 'function') onDone();
    return;
  }
  if (immediate || duration <= 0) {
    el.classList.remove('ui-closing');
    el.classList.add('hidden');
    if (typeof onDone === 'function') onDone();
    return;
  }
  el.classList.add('ui-closing');
  const timer = setTimeout(() => {
    petDismissTimers.delete(el);
    el.classList.remove('ui-closing');
    el.classList.add('hidden');
    if (typeof onDone === 'function') onDone();
  }, duration);
  petDismissTimers.set(el, timer);
}

function initPetMicroInteractions() {
  const SEL = '.pet-fab, .pet-guide-btn, .pet-send-btn, .pet-attach-btn, .pet-mini-x, .pet-cam-look-btn, .pet-cam-off-btn, .pet-pop-tab, .pet-seg-opt, .pet-dev-mini-btn';
  let lastHoverHost = null;
  document.addEventListener('pointerover', (e) => {
    const host = e.target?.closest?.(SEL);
    if (!host || host.disabled || host === lastHoverHost) return;
    lastHoverHost = host;
    playPetSfx('hover');
  }, { passive: true });
  document.addEventListener('pointerout', (e) => {
    if (lastHoverHost && (!e.relatedTarget || !lastHoverHost.contains(e.relatedTarget))) {
      lastHoverHost = null;
    }
  }, { passive: true });
  document.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 && e.pointerType === 'mouse') return;
    const host = e.target?.closest?.(SEL);
    if (!host || host.disabled) return;
    const rect = host.getBoundingClientRect();
    if (rect.width < 12 || rect.height < 12) return;
    if (window.getComputedStyle(host).position === 'static') {
      host.classList.add('ui-ripple-rel');
    }
    host.classList.add('ui-ripple-host');
    const ripple = document.createElement('span');
    ripple.className = 'ui-ripple';
    const size = Math.min(140, Math.max(40, Math.max(rect.width, rect.height) * 2.1));
    ripple.style.width = `${Math.round(size)}px`;
    ripple.style.height = `${Math.round(size)}px`;
    ripple.style.left = `${Math.round(e.clientX - rect.left)}px`;
    ripple.style.top = `${Math.round(e.clientY - rect.top)}px`;
    host.appendChild(ripple);
    setTimeout(() => ripple.remove(), 480);
  }, { passive: true });
}

let petBubbleTypeTimer = null;
let petBubbleFullText = '';
let petBubblePendingHideMs = 0;

function schedulePetBubbleAutoHide(autoHideMs) {
  if (bubbleHideTimer) clearTimeout(bubbleHideTimer);
  bubbleHideTimer = null;
  if (autoHideMs > 0) {
    bubbleHideTimer = setTimeout(() => {
      if (petIsOpen(els.inputBar)) return;
      petDismiss(els.bubble, { duration: 185, onDone: syncPetRegion });
    }, autoHideMs);
  }
}

function parsePetBubbleTokens(raw) {
  const txt = String(raw || '').trim();
  if (!txt) return [];
  const tokens = [];
  const re = /([（(][^）)\n]{1,60}[）)])/g;
  let last = 0;
  let m;
  while ((m = re.exec(txt)) !== null) {
    if (m.index > last) {
      tokens.push({ cls: 'pet-say', chars: Array.from(txt.slice(last, m.index)) });
    }
    tokens.push({ cls: 'pet-act', chars: Array.from(m[1]) });
    last = m.index + m[0].length;
  }
  if (last < txt.length) {
    tokens.push({ cls: 'pet-say', chars: Array.from(txt.slice(last)) });
  }
  return tokens;
}

function stopPetBubbleTyping({ finishText = false } = {}) {
  if (petBubbleTypeTimer) {
    clearInterval(petBubbleTypeTimer);
    petBubbleTypeTimer = null;
  }
  if (finishText && petBubbleFullText && els.bubbleText) {
    els.bubbleText.innerHTML = formatPetBubbleHtml(petBubbleFullText);
    syncPetRegion();
    if (petBubblePendingHideMs > 0) {
      schedulePetBubbleAutoHide(petBubblePendingHideMs);
      petBubblePendingHideMs = 0;
    }
  }
}

function showBubble(text, autoHideMs = 14000, { thinking = false, keepGuide = false, instant = false } = {}) {
  if (!keepGuide && typeof endPetGuide === 'function' && petGuideActive) {
    endPetGuide({ markDone: false, silent: true });
  }
  stopPetBubbleTyping({ finishText: false });
  if (bubbleHideTimer) clearTimeout(bubbleHideTimer);
  bubbleHideTimer = null;

  const cleanText = String(text || '').trim();
  petBubbleFullText = cleanText;
  petBubblePendingHideMs = autoHideMs;
  els.bubble.classList.toggle('thinking', Boolean(thinking));

  if (thinking || instant || !cleanText) {
    if (thinking) {
      els.bubbleText.textContent = cleanText;
    } else {
      els.bubbleText.innerHTML = formatPetBubbleHtml(cleanText);
    }
    petReveal(els.bubble);
    syncPetRegion();
    schedulePetBubbleAutoHide(autoHideMs);
    return;
  }

  const esc = (s) => String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
  const tokens = parsePetBubbleTokens(cleanText);
  const totalLen = tokens.reduce((sum, t) => sum + t.chars.length, 0);
  if (totalLen <= 2) {
    els.bubbleText.innerHTML = formatPetBubbleHtml(cleanText);
    petReveal(els.bubble);
    syncPetRegion();
    schedulePetBubbleAutoHide(autoHideMs);
    return;
  }

  // 柔和逐字打字机 + 末尾单字微浮淡入动效（与主舞台速度同步）
  const baseSpeed = Math.max(12, Math.min(48, Number(petState?.typeSpeed) || 24));
  const stepMs = totalLen > 90 ? Math.min(baseSpeed, 16) : baseSpeed;
  let idx = 0;
  els.bubbleText.innerHTML = '<span class="pet-inline-caret" aria-hidden="true"></span>';
  petReveal(els.bubble);
  syncPetRegion();

  petBubbleTypeTimer = setInterval(() => {
    idx += totalLen > 120 ? 2 : 1;
    const done = idx >= totalLen;
    let remaining = Math.min(idx, totalLen);
    const parts = [];
    for (let i = 0; i < tokens.length && remaining > 0; i++) {
      const tk = tokens[i];
      const take = Math.min(remaining, tk.chars.length);
      remaining -= take;
      const isActive = remaining === 0;
      const shown = tk.chars.slice(0, take);
      if (isActive && !done && shown.length > 0) {
        const settled = esc(shown.slice(0, -1).join(''));
        const fresh = esc(shown[shown.length - 1]);
        parts.push(`<span class="${tk.cls}">${settled}<span class="pet-char-pop">${fresh}</span></span>`);
      } else {
        parts.push(`<span class="${tk.cls}">${esc(shown.join(''))}</span>`);
      }
    }
    if (!done) parts.push('<span class="pet-inline-caret" aria-hidden="true"></span>');
    els.bubbleText.innerHTML = parts.join('');
    if (done || idx % 10 === 0) {
      syncPetRegion();
    }
    if (done) {
      stopPetBubbleTyping({ finishText: false });
      els.bubbleText.innerHTML = formatPetBubbleHtml(cleanText);
      syncPetRegion();
      schedulePetBubbleAutoHide(petBubblePendingHideMs);
      petBubblePendingHideMs = 0;
    }
  }, stepMs);
}

// 点击正在打字的桌宠气泡正文时立即显示完整文本
els.bubbleText?.addEventListener('click', (e) => {
  if (petBubbleTypeTimer) {
    e.stopPropagation();
    stopPetBubbleTyping({ finishText: true });
    playPetSfx('tap');
  }
});

function spawnSpark(x, y, symbol = '✦') {
  const el = document.createElement('span');
  el.className = 'pet-fx-spark';
  el.textContent = symbol;
  el.style.left = `${x}px`;
  el.style.top = `${y}px`;
  els.fxLayer.appendChild(el);
  setTimeout(() => el.remove(), 800);
}

function playPetMotionAnim(motionId) {
  const box = els.hitArea?.querySelector('.actor-motion-box');
  if (!box || !motionId || motionId === 'none') return;
  const clsMap = {
    hop: 'ba-act-hop',
    happy_hops: 'ba-act-happy_hops',
    jump: 'ba-act-jump',
    shy: 'ba-act-shy',
    tilt: 'ba-act-tilt',
    shake: 'ba-act-shake',
    droop: 'ba-act-droop',
    nod: 'ba-act-nod',
    shrink: 'ba-act-shrink',
    happy_lean: 'ba-act-happy_lean',
    lean_in: 'ba-act-lean_in',
  };
  const cls = clsMap[motionId] || 'ba-act-hop';
  Object.values(clsMap).forEach((c) => box.classList.remove(c));
  void box.offsetWidth;
  box.classList.add(cls);
  setTimeout(() => box.classList.remove(cls), 900);
}

function flashPetZonePill() {
  if (!els.zonePill) return;
  if (petZonePillTimer) clearTimeout(petZonePillTimer);
  els.zonePill.classList.add('hidden');
}

function triggerBoing(clientX, clientY, emoForFx = '', { spark = '', motion = '' } = {}) {
  els.hitArea.classList.remove('boing');
  void els.hitArea.offsetWidth;
  els.hitArea.classList.add('boing');
  const rect = els.hitArea.getBoundingClientRect();
  const lx = clientX ? clientX - rect.left : rect.width / 2;
  const ly = clientY ? clientY - rect.top : rect.height * 0.36;
  const marks = ['♡', '✦', '♪', '✧'];
  spawnSpark(lx, ly, spark || marks[Math.floor(Math.random() * marks.length)]);
  if (motion) playPetMotionAnim(motion);
  if (emoForFx) {
    triggerPetEmotionFx(emoForFx, { showBubble: true, playSfx: true });
  }
}

function getPetMediaRectForTouch() {
  if (els.l2dCanvas && !els.l2dCanvas.classList.contains('hidden')) {
    return els.l2dCanvas.getBoundingClientRect();
  }
  if (els.sprite && !els.sprite.classList.contains('hidden')) {
    return getStableSpriteContentRect() || els.sprite.getBoundingClientRect();
  }
  return els.fallback?.getBoundingClientRect() || els.hitArea?.getBoundingClientRect() || null;
}

async function handlePetSpritePoke(cx, cy, { guideDemo = false } = {}) {
  const now = Date.now();
  if (now - petLastPokeAt < 260) return;
  petLastPokeAt = now;

  const cfg = getPetCharTouchConfig();
  if (!cfg.enabled) return;

  const mediaRect = getPetMediaRectForTouch();
  const hit = detectTouchZone(cx, cy, mediaRect, cfg, { allowOutside: true });
  if (!hit) return;

  playPetSfx(guideDemo ? 'confirm' : 'tap');
  const tagText = cfg.detectionMode === 'none' ? '' : hit.label;
  flashPetZonePill();

  // 导览第 2 步体验模式：只演示部位命中、表情与动作反馈，不打断导览气泡
  if (guideDemo) {
    const picked = pickLocalTouchReaction(hit, cfg, {
      lastText: petLastPokeText,
      playerName: petState?.playerName || '你',
    });
    const targetEmo = picked.emotion || hit.emotion || 'happy';
    if (petState && getEmotionList(petState).some((e) => e.id === targetEmo)) {
      petState.currentEmotion = targetEmo;
      applyPetVisuals(petState, { animateEmo: false });
    }
    triggerBoing(cx, cy, targetEmo, { spark: hit.spark, motion: hit.motion });
    const hitName = tagText ? `「${tagText}」` : '全身互动';
    if (typeof showPetGuideHint === 'function') {
      showPetGuideHint(`✦ 已体验命中${hitName}！「${picked.text.slice(0, 26)}${picked.text.length > 26 ? '…' : ''}」点「下一条 →」继续`, { isOk: true });
    }
    return;
  }

  // 模式 A：AI 每次点击现场思考回复并由 AI 自主决定情绪（带冷却与离线演示回退）
  if (cfg.replyMode === 'ai_live') {
    if (isBusy) {
      triggerBoing(cx, cy, '', { spark: hit.spark, motion: hit.motion });
      return;
    }
    const isLocalEndpoint = /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?(\/|$)/i.test(String(petState?.baseUrl || '').trim());
    if (petState?.mode === 'openai' && (petState?.apiKey || isLocalEndpoint)) {
      // 不抢先覆盖固定部位情绪，交由 AI 返回的情绪标签 [emotion] 与 [fx:...] 自主演出
      triggerBoing(cx, cy, '', { spark: hit.spark, motion: hit.motion });
      const prompt = buildLivePokePrompt(hit, {
        scene: 'pet',
        playerName: petState?.playerName || '你',
      });
      await runPetChat(prompt, '', [], { imageSource: '' });
      return;
    }
    // 演示模式没有 API Key 时优雅退回到部位专属台词
  }

  // 模式 B：创作者自定义 / AI 预生成动态词库 / 智能混合
  const picked = pickLocalTouchReaction(hit, cfg, {
    lastText: lastSpokenText,
    playerName: petState?.playerName || '你',
  });
  const targetEmo = picked.emotion || hit.emotion || 'happy';
  lastSpokenText = picked.text;
  lastTtsTagText = '';
  if (petState && getEmotionList(petState).some((e) => e.id === targetEmo)) {
    petState.currentEmotion = targetEmo;
    applyPetVisuals(petState, { animateEmo: false });
  }
  triggerBoing(cx, cy, targetEmo, { spark: hit.spark, motion: hit.motion });
  showBubble(picked.text, 9500);

  // 若开启自动刷新且 AI 词库还没覆盖当前剧情，顺手后台刷新一次，下次戳就是最新台词
  if (cfg.autoRefreshPool && cfg.replyMode !== 'custom') {
    ensurePetAiTouchPoolFresh({ force: false, silent: true });
  }
}

// 拖拽 vs 单击部位互动智能区分（按下位移 > 5px 立即切换原生 Win32 窗口拖动）
let dragStart = null;
let dragInvoked = false;

els.hitArea.addEventListener('pointerdown', (e) => {
  if (e.button !== 0) return;
  dragStart = { x: e.screenX, y: e.screenY, cx: e.clientX, cy: e.clientY };
  dragInvoked = false;
});

window.addEventListener('pointermove', (e) => {
  if (!dragStart || dragInvoked) return;
  const dx = Math.abs(e.screenX - dragStart.x);
  const dy = Math.abs(e.screenY - dragStart.y);
  if (dx > 5 || dy > 5) {
    dragInvoked = true;
    dragStart = null;
    window.pywebview?.api?.drag_pet_window?.();
  }
});

window.addEventListener('pointerup', () => {
  if (!dragStart) return;
  const { cx, cy } = dragStart;
  dragStart = null;
  if (!dragInvoked) {
    if (typeof petGuideActive !== 'undefined' && petGuideActive) {
      const curStep = PET_GUIDE_STEPS[petGuideIdx];
      if (curStep?.allowPoke) {
        handlePetSpritePoke(cx, cy, { guideDemo: true });
      } else if (typeof nudgePetGuideDeny === 'function') {
        nudgePetGuideDeny(curStep?.blockedHint || '导览中按住我可以拖动位置；点「下一条」或「跳过」后再自由互动哦～');
      }
      return;
    }
    handlePetSpritePoke(cx, cy);
  }
});

// 解析情绪、特效、换装与 [tts:...] 双语标签（同时剥离可能残留的 <think>）
function parseReplyTags(raw) {
  let text = String(raw || '')
    .replace(/<think>[\s\S]*?<\/think>/gi, '')
    .replace(/<think>[\s\S]*$/i, '')
    .trim();
  let emotion = null;
  let fx = '';
  let outfit = '';
  let ttsText = '';

  const validIds = getEmotionList(petState).map((e) => e.id.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const emoMatch = text.match(/^\s*\[([a-zA-Z0-9_-]{1,24})\]\s*/);
  if (emoMatch) {
    const cand = emoMatch[1].toLowerCase();
    if (!validIds.length || validIds.some((v) => v.toLowerCase() === cand)) {
      emotion = cand;
    }
    text = text.slice(emoMatch[0].length);
  }
  const fxMatch = text.match(/\[fx\s*:\s*([^\]]+)\]/i);
  if (fxMatch) {
    fx = fxMatch[1].trim();
    text = text.replace(fxMatch[0], '').trim();
  }
  const outfitMatch = text.match(/\[(?:outfit|换装|装扮)\s*:\s*([^\]]+)\]/i);
  if (outfitMatch) {
    outfit = outfitMatch[1].trim();
    text = text.replace(outfitMatch[0], '').trim();
  }
  const ttsMatch = text.match(/\[tts:\s*([^\]]+)\]/i);
  if (ttsMatch) {
    ttsText = ttsMatch[1].trim();
    text = text.replace(ttsMatch[0], '').trim();
  }
  text = text.replace(/\[(bg|gen_cg|gen_bg|web_search|agent|choices|mood|camera|memo|recall|calendar|enter|leave|speaker):[^\]]+\]/gi, '').trim();
  text = text.replace(/\s*\|\|\|\s*/g, ' ').trim();
  return { emotion, fx, outfit, text, ttsText };
}

async function speakPetText(displayText, tagText = '') {
  syncPetState();
  const tts = petState?.tts;
  const ch = getActiveChar(petState);
  if (!tts || tts.provider === 'off') {
    showBubble('语音引擎还没开哦，回主舞台「系统设置 → 语音合成 TTS」开启就能说话啦。', 6000);
    return;
  }
  let textToSpeak = (tagText || displayText || '').trim();
  if (!textToSpeak) return;

  const targetLang = ch?.ttsLang && ch.ttsLang !== 'inherit' ? ch.ttsLang : (tts.lang || 'auto');
  const voice = (ch?.ttsVoice || '').trim() || tts.voice || 'ja-JP-NanamiNeural';

  if (!tagText && targetLang !== 'auto' && petState.mode === 'openai' && petState.apiKey) {
    try {
      const trRes = await fetch('/api/translate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text: displayText,
          targetLang,
          baseUrl: petState.baseUrl,
          apiKey: petState.apiKey,
          model: petState.model,
        }),
      });
      const trData = await trRes.json();
      if (trData.ok && trData.translated) textToSpeak = trData.translated;
    } catch {
      // 兜底直接朗读原文
    }
  }

  try {
    const res = await fetch('/api/tts/synthesize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        provider: tts.provider,
        text: textToSpeak,
        voice,
        url: tts.url,
        apiKey: tts.apiKey,
        rate: tts.rate || 1.0,
        lang: targetLang,
      }),
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    if (currentAudio) {
      currentAudio.pause();
      currentAudio = null;
    }
    currentAudio = new Audio(url);
    currentAudio.volume = getPetTtsVol();
    currentAudio.play().catch(() => {});
    getPetLipSyncDriver()?.attach(currentAudio);
  } catch {
    // 静默忽略音频播放失败
  }
}

function resolvePetJailbreak(st, ch) {
  const jb = st?.jailbreak;
  if (!jb || !jb.enabled) return { systemPrompt: '', postHistoryPrompt: '' };
  const charName = ch?.name || st?.charName || '猫猫';
  const userName = (st?.playerName || '你').trim() || '你';
  const sub = (txt) => String(txt || '')
    .replace(/\{\{char\}\}/gi, charName)
    .replace(/\{\{user\}\}/gi, userName)
    .trim();
  return {
    systemPrompt: sub(jb.systemPrompt),
    postHistoryPrompt: sub(jb.postHistoryPrompt),
  };
}

function buildPetSystemPrompt(st, wbEval = null) {
  const ch = getActiveChar(st);
  const parts = [];
  const jb = resolvePetJailbreak(st, ch);
  if (jb.systemPrompt) parts.push(jb.systemPrompt);
  if (wbEval?.beforeCharText) parts.push(wbEval.beforeCharText);
  if (ch?.systemPrompt) parts.push(ch.systemPrompt);
  if (st.playerName && st.playerName !== '你') {
    parts.push(`请称呼对方为「${st.playerName}」。`);
  }
  if (st.userPersona) {
    parts.push(`【关于对话对象】\n${st.userPersona}`);
  }
  if (wbEval?.afterCharText) parts.push(wbEval.afterCharText);
  const emoLines = getEmotionList(st)
    .map((e) => `- [${e.id}] ${e.label}${e.desc ? `：${e.desc}` : ''}`)
    .join('\n');
  const fxList = [...BUILTIN_FX_CATALOG, ...(st.customFxList || [])];
  const fxLine = fxList.map((f) => `${f.id}(${f.name})`).join('、');
  const outfits = getCharOutfits(ch);
  let outfitHint = '';
  if (outfits.length > 1) {
    const cur = outfits.find((o) => o.id === ch?.currentOutfitId) || outfits[0];
    outfitHint = `\n当前穿着「${cur.name}」，可用装扮：${outfits.map((o) => `[outfit:${o.id}]${o.name}`).join(' / ')}（按需自主换装）。`;
  }
  parts.push(
    `【桌面宠物模式 · 自主情绪与特效演出】\n你现在正以透明桌宠形态停在对方电脑桌面角落陪伴ta。回复请简短、灵动、有陪伴感（1~2句即可）。\n` +
    (petCamActive ? `对方已为你开启摄像头视角，如果消息里附带了摄像头画面，那就是对方此刻正面对着镜头的实时样子，请自然观察ta的神情、举动或身边环境并回应！\n` : '') +
    `回复最开头必须输出情绪标签驱动表情，并按需附带头顶特效 [fx:特效ID]（没有合适特效时写 [fx:none] 或不写）：\n${emoLines}\n可选特效：none(无)、${fxLine}${outfitHint}`
  );
  const tts = st.tts;
  const targetLang = ch?.ttsLang && ch.ttsLang !== 'inherit' ? ch.ttsLang : (tts?.lang || 'auto');
  if (tts && tts.provider !== 'off' && targetLang && targetLang !== 'auto' && tts.bilingualMode !== 'translate') {
    parts.push(`回复最末尾附带 [tts: 对应${targetLang}口语配音文本] 供语音引擎朗读。`);
  }
  return parts.join('\n\n');
}

function pickPetThinkingText(st) {
  const ch = getActiveChar(st);
  const raw = (ch?.thinkingText || '').trim() || (st?.thinkingText || '').trim() || '思考中…';
  const lines = raw.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
  const picked = lines.length ? lines[Math.floor(Math.random() * lines.length)] : '思考中…';
  return picked
    .replace(/\{\{char\}\}/gi, ch?.name || st?.charName || '猫猫')
    .replace(/\{\{user\}\}/gi, (st?.playerName || '你').trim() || '你');
}

async function petFileToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result || ''));
    r.onerror = () => reject(new Error('读取失败'));
    r.readAsDataURL(file);
  });
}

async function petExtractVideoFrames(file, maxFrames = 4) {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const video = document.createElement('video');
    video.muted = true;
    video.playsInline = true;
    video.preload = 'auto';
    let done = false;
    const finish = (v) => { if (!done) { done = true; URL.revokeObjectURL(url); resolve(v); } };
    const timer = setTimeout(() => finish({ duration: 0, frames: [] }), 12000);
    video.onloadedmetadata = async () => {
      const dur = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : 0;
      const vw = video.videoWidth || 640;
      const vh = video.videoHeight || 360;
      const sc = Math.min(1, 800 / Math.max(vw, vh));
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(vw * sc));
      canvas.height = Math.max(1, Math.round(vh * sc));
      const ctx = canvas.getContext('2d');
      const cnt = dur > 0 ? Math.min(maxFrames, Math.max(2, Math.ceil(dur / 6))) : 1;
      const times = dur > 0 ? Array.from({ length: cnt }, (_, i) => Math.max(0.05, dur * ((i + 0.5) / cnt))) : [0];
      const frames = [];
      for (const t of times) {
        try {
          await new Promise((ok) => {
            video.addEventListener('seeked', () => ok(), { once: true });
            try { video.currentTime = t; } catch { ok(); }
            setTimeout(ok, 1400);
          });
          ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
          frames.push({ timeSec: t, dataUrl: canvas.toDataURL('image/jpeg', 0.8) });
        } catch {
          // ignore
        }
      }
      clearTimeout(timer);
      finish({ duration: dur, frames });
    };
    video.onerror = () => { clearTimeout(timer); finish({ duration: 0, frames: [] }); };
    video.src = url;
  });
}

function renderPetAttachStrip() {
  if (!els.attachStrip) return;
  els.attachStrip.innerHTML = '';
  if (!pendingPetAttachments.length) {
    els.attachStrip.classList.add('hidden');
    syncPetRegion();
    return;
  }
  els.attachStrip.classList.remove('hidden');
  pendingPetAttachments.forEach((att) => {
    const chip = document.createElement('div');
    chip.className = 'pet-attach-chip';
    const thumb = att.previewDataUrl || att.frames?.[0]?.dataUrl || '';
    if (thumb && (att.kind === 'image' || att.kind === 'video')) {
      const im = document.createElement('img');
      im.src = thumb;
      chip.appendChild(im);
    }
    const sp = document.createElement('span');
    const ic = att.kind === 'video' ? '🎬' : att.kind === 'audio' ? '🎵' : att.kind === 'image' ? '🖼' : '📄';
    sp.textContent = `${ic} ${att.name}`;
    sp.title = att.name;
    const rm = document.createElement('button');
    rm.type = 'button';
    rm.textContent = '×';
    rm.addEventListener('click', () => {
      pendingPetAttachments = pendingPetAttachments.filter((x) => x.id !== att.id);
      renderPetAttachStrip();
    });
    chip.append(sp, rm);
    els.attachStrip.appendChild(chip);
  });
  syncPetRegion();
}

async function addPetFiles(fileList) {
  const files = Array.from(fileList || []).slice(0, 4);
  if (!files.length) return;
  if (els.inputBar?.classList.contains('hidden')) {
    els.inputBar.classList.remove('hidden');
    els.btnChat?.classList.add('active');
  }
  for (const file of files) {
    try {
      const rawUrl = await petFileToDataUrl(file);
      let info = null;
      try {
        const res = await fetch('/api/files/inspect', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: file.name, mime: file.type || '', dataBase64: rawUrl }),
        });
        info = await res.json();
      } catch {
        info = null;
      }
      const kind = info?.ok ? info.kind : (
        (file.type || '').startsWith('image/') ? 'image'
          : (file.type || '').startsWith('video/') ? 'video'
            : (file.type || '').startsWith('audio/') ? 'audio'
              : 'document'
      );
      const att = {
        id: `pa_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        kind,
        name: file.name || '附件',
        savedPath: info?.savedPath || '',
        textPreview: info?.textPreview || '',
        previewDataUrl: kind === 'image' ? rawUrl : '',
        frames: [],
        audioBase64: '',
        audioFormat: '',
      };
      if (kind === 'video') {
        showBubble(`正在帮视频「${file.name}」抽关键帧…`, 2400, { thinking: true });
        const vf = await petExtractVideoFrames(file, 4);
        att.frames = vf.frames || [];
        att.previewDataUrl = att.frames[0]?.dataUrl || '';
      } else if (kind === 'audio') {
        const ext = (file.name.split('.').pop() || '').toLowerCase();
        if (file.size <= 6 * 1024 * 1024 && (ext === 'wav' || ext === 'mp3')) {
          att.audioBase64 = rawUrl.includes(',') ? rawUrl.split(',', 2)[1] : rawUrl;
          att.audioFormat = ext;
        }
      }
      pendingPetAttachments.push(att);
      renderPetAttachStrip();
    } catch {
      // ignore single file failure
    }
  }
  showBubble(`收到 ${files.length} 个文件啦！直接按 Enter 就可以让我看～`, 4500);
  els.input?.focus();
}

async function runPetChat(userContent, extraImageDataUrl = '', attachments = [], { imageSource = 'screen' } = {}) {
  if (isBusy) return;
  syncPetState();
  // 若桌宠摄像头已开启且本次未传屏幕截图，自动抓一帧实时镜头画面让角色看到你
  let effectiveImage = extraImageDataUrl;
  let effectiveSource = extraImageDataUrl ? imageSource : '';
  if (!effectiveImage && petCamActive) {
    const camFrame = capturePetCameraFrame();
    if (camFrame) {
      effectiveImage = camFrame;
      effectiveSource = 'camera';
    }
  }
  isBusy = true;
  els.btnSend.disabled = true;
  const thinkingLine = pickPetThinkingText(petState);
  showBubble(thinkingLine, 0, { thinking: true });

  try {
    // 本地演示模式：根据语境自动决定情绪并演微动效
    if (petState.mode !== 'openai' || !petState.apiKey) {
      await new Promise((r) => setTimeout(r, 320));
      const hasMedia = Boolean(effectiveImage) || attachments.length > 0;
      const demoEmo = hasMedia
        ? 'surprised'
        : (/喜欢|可爱|抱|贴/.test(userContent) ? 'shy' : (/怎么|为什么|帮/.test(userContent) ? 'think' : 'happy'));
      const reply = attachments.length
        ? `我收到你拖来的 ${attachments.map((a) => `《${a.name}》`).join('、')} 啦！填上多模态 API Key 之后我就能真正看图、看视频和读文件陪你聊哦～`
        : effectiveImage
          ? (effectiveSource === 'camera'
            ? `镜头画面我收到啦！现在在本地演示模式，填上多模态 API Key 后我就能透过摄像头真正看清你的表情和动作陪你聊天哦～`
            : `我瞄了一眼你的屏幕！现在在本地演示模式，填上多模态 API Key 之后我就能真正看清画面吐槽你啦～`)
          : `收到「${userContent.slice(0, 20)}」啦！目前是本地演示模式，去主舞台填好 API Key 我就能真正陪你聊天了哦。`;
      petState.currentEmotion = demoEmo;
      applyPetVisuals(petState, { animateEmo: true });
      lastSpokenText = reply;
      lastTtsTagText = '';
      showBubble(reply, 12000);
      return;
    }

    const history = (petState.messages || []).slice(-8).map((m) => ({
      role: m.role === 'user' ? 'user' : 'assistant',
      content: m.content || '',
    }));

    const parts = [];
    const docBits = [];
    attachments.forEach((a) => {
      if (a.kind === 'document' && a.textPreview) {
        docBits.push(`【附带文件 ${a.name}】\n${a.textPreview}`);
      } else if (a.kind === 'video') {
        docBits.push(`【附带视频 ${a.name}，已截取 ${a.frames?.length || 0} 张关键帧】`);
      } else if (a.kind === 'audio') {
        docBits.push(`【附带音频 ${a.name}，路径：${a.savedPath || '无'}】`);
      }
    });
    const fullText = [userContent, ...docBits].filter(Boolean).join('\n\n');
    parts.push({ type: 'text', text: fullText });
    let hasRich = false;
    if (effectiveImage) {
      hasRich = true;
      if (effectiveSource === 'camera') {
        parts.push({ type: 'text', text: '[桌宠实时摄像头画面：这是对方此刻面对镜头的画面]' });
      }
      parts.push({ type: 'image_url', image_url: { url: effectiveImage } });
    }
    attachments.forEach((a) => {
      if (a.kind === 'image' && a.previewDataUrl) {
        hasRich = true;
        parts.push({ type: 'image_url', image_url: { url: a.previewDataUrl } });
      } else if (a.kind === 'video' && Array.isArray(a.frames)) {
        a.frames.forEach((fr, i) => {
          hasRich = true;
          parts.push({ type: 'text', text: `[视频 ${a.name} 帧 ${i + 1}/${a.frames.length}]` });
          parts.push({ type: 'image_url', image_url: { url: fr.dataUrl } });
        });
      } else if (a.kind === 'audio' && a.audioBase64 && a.audioFormat) {
        hasRich = true;
        parts.push({ type: 'input_audio', input_audio: { data: a.audioBase64, format: a.audioFormat } });
      }
    });

    const userMsg = hasRich
      ? { role: 'user', content: parts }
      : { role: 'user', content: fullText };

    const activeChar = getActiveChar(petState);
    const petWb = evaluateWorldbookEntries(petState.worldbook, {
      messages: history,
      currentInput: userContent,
      activeCharId: activeChar?.id || '',
      charName: activeChar?.name || petState.charName || '猫猫',
      userName: petState.playerName || '你',
    });
    const historyWithLore = applyAtDepthInjections([...history, userMsg], petWb.atDepthInjections);
    const petJb = resolvePetJailbreak(petState, activeChar);
    const reqMessages = [
      { role: 'system', content: buildPetSystemPrompt(petState, petWb) },
      ...historyWithLore,
    ];
    if (petJb.postHistoryPrompt) {
      reqMessages.push({ role: 'system', content: petJb.postHistoryPrompt });
    }
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        baseUrl: petState.baseUrl,
        apiKey: petState.apiKey,
        model: petState.model,
        reasoningEffort: petState.reasoningEffort || 'default',
        messages: reqMessages,
      }),
    });

    if (!res.ok) {
      const errText = await res.text();
      showBubble(`请求失败 (${res.status})：${errText.slice(0, 120)}`, 10000);
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let full = '';
    let buf = '';
    let streamEmoApplied = false;
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const lines = buf.split('\n');
      buf = lines.pop() || '';
      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed.startsWith('data:')) continue;
        const payload = trimmed.slice(5).trim();
        if (payload === '[DONE]') continue;
        try {
          const j = JSON.parse(payload);
          const delta = j.choices?.[0]?.delta?.content || '';
          if (delta) {
            full += delta;
            const parsed = parseReplyTags(full);
            if (parsed.outfit) applyPetOutfitByRef(petState, parsed.outfit);
            if (parsed.emotion && !streamEmoApplied) {
              streamEmoApplied = true;
              petState.currentEmotion = parsed.emotion;
              applyPetVisuals(petState, { animateEmo: true, fxId: parsed.fx });
            }
            showBubble(parsed.text || thinkingLine, 0, { thinking: !parsed.text, instant: true });
          }
        } catch {
          // 忽略半包
        }
      }
    }

    const finalParsed = parseReplyTags(full);
    if (finalParsed.outfit) applyPetOutfitByRef(petState, finalParsed.outfit);
    const finalEmo = finalParsed.emotion || petState.currentEmotion || 'neutral';
    petState.currentEmotion = finalEmo;
    petState.messages = [
      ...(petState.messages || []),
      { role: 'user', content: extraImageDataUrl ? (effectiveSource === 'camera' ? '（桌宠摄像头互动）' : '（桌宠看屏吐槽）') : userContent },
      { role: 'assistant', emotion: finalEmo, content: finalParsed.text },
    ].slice(-80);
    saveAppState(petState);
    applyPetVisuals(petState, { animateEmo: !streamEmoApplied, fxId: finalParsed.fx });

    lastSpokenText = finalParsed.text;
    lastTtsTagText = finalParsed.ttsText;
    showBubble(finalParsed.text || '（无内容）', 15000, { instant: Boolean(full) });

    if (petState.tts?.provider && petState.tts.provider !== 'off' && petState.tts.autoPlay !== false && finalParsed.text) {
      speakPetText(finalParsed.text, finalParsed.ttsText);
    }
  } catch (err) {
    showBubble(`出错了：${err.message}`, 10000);
  } finally {
    isBusy = false;
    els.btnSend.disabled = false;
  }
}

function setDockHidden(hidden, announce = true) {
  isDockHidden = Boolean(hidden);
  els.stage?.classList.toggle('dock-hidden', isDockHidden);
  if (isDockHidden) {
    petDismiss(els.dock, { duration: 185, onDone: syncPetRegion });
    petDismiss(els.inputBar, { duration: 175, onDone: syncPetRegion });
    els.btnChat?.classList.remove('active');
    petDismiss(els.devicePopover, { duration: 175, onDone: syncPetRegion });
    els.btnDevices?.classList.remove('active');
    if (announce) {
      showBubble('工具栏已收起～右键点我或双击我就能随时叫出来！', 4200);
    }
  } else {
    petReveal(els.dock);
    if (announce) {
      triggerBoing(null, null, 'happy');
      showBubble('工具栏回来啦～', 2200);
    }
  }
  syncPetRegion();
}

// 右键单击角色：随时切换工具栏显隐
els.hitArea.addEventListener('contextmenu', (e) => {
  e.preventDefault();
  playPetSfx(isDockHidden ? 'dropdown_open' : 'dropdown_close');
  setDockHidden(!isDockHidden, true);
});

// 双击角色：若工具栏处于隐藏状态，立即呼出
els.hitArea.addEventListener('dblclick', (e) => {
  e.preventDefault();
  if (isDockHidden) {
    playPetSfx('dropdown_open');
    setDockHidden(false, true);
  }
});

// 事件绑定
els.btnHideUi?.addEventListener('click', () => {
  playPetSfx('dropdown_close');
  setDockHidden(true, true);
});

els.btnCloseBubble.addEventListener('click', () => {
  playPetSfx('dialog_out');
  petDismiss(els.bubble, { duration: 185, onDone: syncPetRegion });
});

els.btnChat.addEventListener('click', () => {
  const willOpen = !petIsOpen(els.inputBar);
  playPetSfx(willOpen ? 'dropdown_open' : 'dropdown_close');
  if (willOpen) {
    petReveal(els.inputBar);
    els.btnChat.classList.add('active');
    syncPetRegion();
    els.input.focus();
  } else {
    els.btnChat.classList.remove('active');
    petDismiss(els.inputBar, { duration: 175, onDone: syncPetRegion });
  }
});

els.inputBar.addEventListener('submit', (e) => {
  e.preventDefault();
  const txt = els.input.value.trim();
  const atts = pendingPetAttachments.slice();
  if ((!txt && !atts.length) || isBusy) return;
  playPetSfx('submit');
  els.input.value = '';
  pendingPetAttachments = [];
  renderPetAttachStrip();
  const effective = txt || `我给你发了 ${atts.map((a) => `「${a.name}」`).join('、')}，帮我看看吧～`;
  runPetChat(effective, '', atts);
});

els.btnAttach?.addEventListener('click', () => {
  playPetSfx('click');
  els.fileAttach?.click();
});
els.fileAttach?.addEventListener('change', async (e) => {
  if (e.target.files?.length) await addPetFiles(e.target.files);
  e.target.value = '';
});

if (els.root) {
  ['dragenter', 'dragover'].forEach((evt) => {
    els.root.addEventListener(evt, (e) => {
      if (!Array.from(e.dataTransfer?.types || []).includes('Files')) return;
      e.preventDefault();
      els.root.classList.add('drag-over');
    });
  });
  ['dragleave', 'drop'].forEach((evt) => {
    els.root.addEventListener(evt, (e) => {
      if (!Array.from(e.dataTransfer?.types || []).includes('Files')) return;
      e.preventDefault();
      els.root.classList.remove('drag-over');
    });
  });
  els.root.addEventListener('drop', async (e) => {
    if (e.dataTransfer?.files?.length) {
      await addPetFiles(e.dataTransfer.files);
    }
  });
}

els.btnScreen.addEventListener('click', async () => {
  if (isBusy) return;
  playPetSfx('shutter');
  syncPetState();
  showBubble('让我探头看看你在干嘛…', 0, { thinking: true });
  try {
    const obsRes = await fetch('/api/agent/exec', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'observe', workdir: petState.agent?.workdir || '' }),
    });
    const obs = await obsRes.json();

    let shotDataUrl = '';
    if (petState.agent?.allowScreen !== false) {
      const scrRes = await fetch('/api/agent/exec', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'screen', workdir: petState.agent?.workdir || '' }),
      });
      const scr = await scrRes.json();
      if (scr.ok && scr.dataUrl) shotDataUrl = scr.dataUrl;
    }

    if (petState.mode !== 'openai' || !petState.apiKey) {
      const msg = `我偷看到啦！\n${obs.summary || '正在电脑前摸鱼～'}\n（填上 API Key 后我就能结合画面给你实时吐槽！）`;
      lastSpokenText = msg;
      lastTtsTagText = '';
      petState.currentEmotion = 'surprised';
      applyPetVisuals(petState, { animateEmo: true });
      showBubble(msg, 12000);
      return;
    }

    const prompt = `请你结合当前屏幕截图和以下窗口信息，用符合你性格的简短口吻吐槽或关心一下对方正在做什么（1~3句）：\n${obs.summary || ''}`;
    await runPetChat(prompt, shotDataUrl);
  } catch (err) {
    showBubble(`看屏失败：${err.message}`, 8000);
  }
});

els.btnSpeak.addEventListener('click', () => {
  playPetSfx('tap');
  if (!lastSpokenText) {
    syncPetState();
    const lastAst = [...(petState?.messages || [])].reverse().find((m) => m.role === 'assistant');
    lastSpokenText = lastAst?.content || '主人，我在这里陪着你呢！';
  }
  speakPetText(lastSpokenText, lastTtsTagText);
});

const petAsr = createAsrController({
  getConfig: () => {
    syncPetState();
    return normalizeAsrConfig(petState?.asr, {
      baseUrl: petState?.baseUrl || '',
      apiKey: petState?.apiKey || '',
    });
  },
  onStateChange: (st, detail) => {
    const isList = st === 'listening';
    const isProc = st === 'processing';
    [els.btnMic, els.btnInputMic].forEach((b) => {
      if (!b) return;
      b.classList.toggle('listening', isList);
      b.classList.toggle('processing', isProc);
    });
    if (isList) {
      showBubble(`🎙️ ${detail || '正在听你说话…'}`, 0, { thinking: true });
    } else if (isProc) {
      showBubble('✨ 正在识别语音…', 0, { thinking: true });
    }
  },
  onInterim: (txt) => {
    if (txt) {
      showBubble(`🎙️ 「${txt}」`, 0, { thinking: true });
      if (els.input && !els.inputBar.classList.contains('hidden')) {
        els.input.value = txt;
      }
    }
  },
  onResult: (text) => {
    const clean = String(text || '').trim();
    if (!clean) return;
    syncPetState();
    const autoSend = petState?.asr?.autoSend !== false;
    if (autoSend) {
      const atts = pendingPetAttachments.slice();
      pendingPetAttachments = [];
      renderPetAttachStrip();
      if (els.input) els.input.value = '';
      runPetChat(clean, '', atts);
    } else {
      els.inputBar?.classList.remove('hidden');
      els.btnChat?.classList.add('active');
      if (els.input) {
        els.input.value = clean;
        els.input.focus();
      }
      showBubble(`已识别：「${clean}」，可修改后按 Enter 发送～`, 5200);
      syncPetRegion();
    }
  },
  onAudioReady: (payload) => {
    if (!payload?.audioBase64) return;
    syncPetState();
    const dur = payload.durationSec ? `${Math.max(1, Math.round(payload.durationSec))}秒` : '语音';
    const voiceAtt = {
      id: `pet_voice_${Date.now()}`,
      kind: 'audio',
      name: `桌宠语音_${dur}.${payload.audioFormat || 'wav'}`,
      size: Number(payload.size || 0),
      meta: `实时原声 · ${dur}`,
      audioBase64: payload.audioBase64,
      audioFormat: payload.audioFormat || 'wav',
      dataUrl: payload.dataUrl || '',
    };
    const autoSend = petState?.asr?.autoSend !== false;
    if (autoSend) {
      const atts = [...pendingPetAttachments, voiceAtt];
      pendingPetAttachments = [];
      renderPetAttachStrip();
      runPetChat('（桌宠语音消息：请直接听我这段语音并回应）', '', atts);
    } else {
      pendingPetAttachments.push(voiceAtt);
      els.inputBar?.classList.remove('hidden');
      els.btnChat?.classList.add('active');
      renderPetAttachStrip();
      els.input?.focus();
      showBubble('原声已录好，可补一句话后按 Enter 发送～', 5200);
      syncPetRegion();
    }
  },
  onError: (msg) => {
    showBubble(msg || '语音识别未能完成', 6500);
  },
});

// ==================== 桌宠摄像头视角与快捷麦克风/摄像头设备切换 ====================
function syncPetDeviceUI() {
  const mics = petMediaInventory.mics || [];
  const cams = petMediaInventory.cams || [];
  const curMic = petState?.asr?.micDeviceId || '';
  const curCam = petState?.videoCall?.camDeviceId || '';

  const fill = (sel, list, curVal, fallbackLabel, itemPrefix) => {
    if (!sel) return;
    sel.innerHTML = '';
    const opt0 = document.createElement('option');
    opt0.value = '';
    opt0.textContent = list.length ? fallbackLabel : `未检测到${itemPrefix}`;
    sel.appendChild(opt0);
    list.forEach((d, idx) => {
      const o = document.createElement('option');
      o.value = d.deviceId;
      o.textContent = d.label || `${itemPrefix} ${idx + 1}`;
      sel.appendChild(o);
    });
    sel.disabled = list.length === 0;
    sel.value = list.some((d) => d.deviceId === curVal) ? curVal : '';
  };

  fill(els.selectMic, mics, curMic, '跟随系统默认麦克风', '麦克风');
  fill(els.selectCam, cams, curCam, '跟随系统默认摄像头', '摄像头');

  if (els.micStatus) {
    els.micStatus.textContent = mics.length ? `已检测到 ${mics.length} 个` : '未检测到麦克风';
    els.micStatus.className = `pet-dev-status ${mics.length ? 'ok' : 'missing'}`;
  }
  if (els.camStatus) {
    els.camStatus.textContent = cams.length ? `已检测到 ${cams.length} 个` : '未检测到摄像头';
    els.camStatus.className = `pet-dev-status ${cams.length ? 'ok' : 'missing'}`;
  }
  const noMic = petMediaInventory.checked && mics.length === 0;
  const noCam = petMediaInventory.checked && cams.length === 0;
  [els.btnMic, els.btnInputMic].forEach((b) => {
    b?.classList.toggle('is-unavailable', noMic);
  });
  els.btnCam?.classList.toggle('is-unavailable', noCam);
}

async function refreshPetMediaDevices({ requestLabels = false, silent = true } = {}) {
  if (!navigator.mediaDevices?.enumerateDevices) {
    petMediaInventory = { checked: true, mics: [], cams: [] };
    syncPetDeviceUI();
    return petMediaInventory;
  }
  try {
    let list = await navigator.mediaDevices.enumerateDevices();
    let mics = list.filter((d) => d.kind === 'audioinput');
    let cams = list.filter((d) => d.kind === 'videoinput');
    if (requestLabels && (mics.some((d) => !d.label) || cams.some((d) => !d.label))) {
      const tryProbe = async (constraints) => {
        try {
          const s = await navigator.mediaDevices.getUserMedia(constraints);
          s.getTracks().forEach((t) => { try { t.stop(); } catch {} });
        } catch {}
      };
      if (mics.length) await tryProbe({ audio: true });
      if (cams.length && !petCamActive) await tryProbe({ video: true });
      list = await navigator.mediaDevices.enumerateDevices();
      mics = list.filter((d) => d.kind === 'audioinput');
      cams = list.filter((d) => d.kind === 'videoinput');
    }
    petMediaInventory = { checked: true, mics, cams };
    syncPetDeviceUI();
    if (!silent) {
      showBubble(`设备已更新：麦克风 ${mics.length} 个 · 摄像头 ${cams.length} 个`, 3600);
    }
  } catch {
    petMediaInventory = { checked: true, mics: [], cams: [] };
    syncPetDeviceUI();
  }
  return petMediaInventory;
}

function stopPetCamera({ silent = false } = {}) {
  if (petCamStream) {
    petCamStream.getTracks().forEach((t) => { try { t.stop(); } catch {} });
    petCamStream = null;
  }
  if (els.camVideo) {
    try { els.camVideo.pause(); } catch {}
    els.camVideo.srcObject = null;
  }
  const wasActive = petCamActive;
  petCamActive = false;
  els.btnCam?.classList.remove('cam-live');
  petDismiss(els.camPill, { duration: 175, onDone: syncPetRegion });
  if (wasActive && !silent) {
    showBubble('摄像头已关闭，不再采集画面啦～', 3200);
  }
}

async function startPetCamera({ silent = false } = {}) {
  syncPetState();
  const inv = await refreshPetMediaDevices({ requestLabels: false, silent: true });
  if (!inv.cams.length) {
    showBubble('未检测到可用摄像头，无法开启摄像头视角哦～', 4800);
    return false;
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    showBubble('当前环境不支持摄像头采集。', 4500);
    return false;
  }
  stopPetCamera({ silent: true });
  const preferredCamId = String(petState?.videoCall?.camDeviceId || '').trim();
  const baseVideo = { width: { ideal: 640 }, height: { ideal: 360 }, frameRate: { ideal: 15 } };
  let stream = null;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: preferredCamId ? { ...baseVideo, deviceId: { exact: preferredCamId } } : baseVideo,
      audio: false,
    });
  } catch (err) {
    if (preferredCamId && (err?.name === 'OverconstrainedError' || err?.name === 'NotFoundError')) {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: baseVideo, audio: false });
      } catch (e2) {
        showBubble(`摄像头打开失败：${e2?.message || e2}`, 5200);
        return false;
      }
    } else {
      showBubble(`摄像头打开失败：${err?.name === 'NotAllowedError' ? '权限被拒绝' : (err?.message || err)}`, 5200);
      return false;
    }
  }
  petCamStream = stream;
  petCamActive = true;
  if (els.camVideo) {
    els.camVideo.srcObject = stream;
    try { await els.camVideo.play(); } catch {}
  }
  els.btnCam?.classList.add('cam-live');
  petReveal(els.camPill);
  syncPetRegion();
  refreshPetMediaDevices({ requestLabels: false, silent: true });
  if (!silent) {
    showBubble('摄像头视角已开启！现在聊天时我就能看到你啦，也可以点下面绿点让我立刻看你一眼～', 5500);
  }
  return true;
}

function capturePetCameraFrame() {
  if (!petCamActive || !els.camVideo || !els.camVideo.videoWidth) return '';
  try {
    const vw = els.camVideo.videoWidth;
    const vh = els.camVideo.videoHeight;
    const scale = Math.min(1, 640 / Math.max(vw, vh));
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.round(vw * scale));
    c.height = Math.max(1, Math.round(vh * scale));
    const ctx = c.getContext('2d');
    ctx.drawImage(els.camVideo, 0, 0, c.width, c.height);
    return c.toDataURL('image/jpeg', 0.78);
  } catch {
    return '';
  }
}

els.btnCam?.addEventListener('click', async () => {
  if (petCamActive) {
    playPetSfx('check_off');
    stopPetCamera({ silent: false });
  } else {
    playPetSfx('check_on');
    await startPetCamera({ silent: false });
  }
});

els.btnCamOff?.addEventListener('click', () => {
  playPetSfx('check_off');
  stopPetCamera({ silent: false });
});

els.btnCamLook?.addEventListener('click', async () => {
  if (isBusy || !petCamActive) return;
  playPetSfx('shutter');
  const frame = capturePetCameraFrame();
  if (!frame) {
    showBubble('镜头还在对焦，等半秒再点我看看你～', 3200);
    return;
  }
  await runPetChat('请你透过摄像头看一眼我现在的样子，自然地跟我打个招呼、夸夸我或者吐槽一下吧（1~2句）！', frame, [], { imageSource: 'camera' });
});

function switchPetPopoverTab(tabName = 'touch') {
  const isTouch = tabName !== 'dev';
  els.btnTabTouch?.classList.toggle('active', isTouch);
  els.btnTabDev?.classList.toggle('active', !isTouch);
  els.panelTouch?.classList.toggle('hidden', !isTouch);
  els.panelDev?.classList.toggle('hidden', isTouch);
  syncPetRegion();
}

els.btnTabTouch?.addEventListener('click', () => {
  playPetSfx('tab');
  switchPetPopoverTab('touch');
  syncPetTouchConfigUI();
});

els.btnTabDev?.addEventListener('click', async () => {
  playPetSfx('tab');
  switchPetPopoverTab('dev');
  await refreshPetMediaDevices({ requestLabels: false, silent: true });
  syncPetRegion();
});

els.selectReplyMode?.addEventListener('change', () => {
  playPetSfx('click');
  const mode = els.selectReplyMode.value;
  mutatePetCharTouchConfig((c) => { c.replyMode = mode; });
  const labelMap = {
    hybrid: '智能混合（优先创作者台词，空缺走 AI 词库）',
    ai_pool: 'AI 动态预生成池（随人设与剧情自动更新）',
    ai_live: 'AI 每次点击现场思考回复',
    custom: '仅使用创作者自定义台词',
  };
  showBubble(`已切换点击回应方式：${labelMap[mode] || mode}`, 4200);
  if (mode === 'ai_pool' || mode === 'hybrid') {
    ensurePetAiTouchPoolFresh({ force: false, silent: true });
  }
});

els.btnDetectZones?.addEventListener('click', () => {
  playPetSfx('check_on');
  mutatePetCharTouchConfig((c) => { c.detectionMode = 'zones'; });
  showBubble('已开启身体部位检测：摸头、戳脸、拉袖子、碰裙摆都会有不同反应哦～', 4200);
});

els.btnDetectNone?.addEventListener('click', () => {
  playPetSfx('check_off');
  mutatePetCharTouchConfig((c) => { c.detectionMode = 'none'; });
  showBubble('已切换为「全身统一」，点击任意位置都会触发一致的互动反应。', 4200);
});

els.chkAutoPool?.addEventListener('change', () => {
  playPetSfx(els.chkAutoPool.checked ? 'check_on' : 'check_off');
  const on = Boolean(els.chkAutoPool.checked);
  mutatePetCharTouchConfig((c) => { c.autoRefreshPool = on; });
  if (on) ensurePetAiTouchPoolFresh({ force: false, silent: true });
});

els.btnRefreshPool?.addEventListener('click', async () => {
  playPetSfx('submit');
  await ensurePetAiTouchPoolFresh({ force: true, silent: false });
});

els.btnReplayGuide?.addEventListener('click', () => {
  playPetSfx('confirm');
  els.btnDevices?.classList.remove('active');
  petDismiss(els.devicePopover, { duration: 150, onDone: syncPetRegion });
  renderPetGuideStep(0);
});

els.btnDevices?.addEventListener('click', async () => {
  const willOpen = !petIsOpen(els.devicePopover);
  playPetSfx(willOpen ? 'dialog_in' : 'dialog_out');
  if (willOpen) {
    syncPetTouchConfigUI();
    petReveal(els.devicePopover);
    els.btnDevices?.classList.add('active');
    syncPetRegion();
    await refreshPetMediaDevices({ requestLabels: false, silent: true });
    syncPetRegion();
  } else {
    els.btnDevices?.classList.remove('active');
    petDismiss(els.devicePopover, { duration: 175, onDone: syncPetRegion });
  }
});

els.btnDevClose?.addEventListener('click', () => {
  playPetSfx('dialog_out');
  els.btnDevices?.classList.remove('active');
  petDismiss(els.devicePopover, { duration: 175, onDone: syncPetRegion });
});

els.btnDevRefresh?.addEventListener('click', async () => {
  playPetSfx('click');
  await refreshPetMediaDevices({ requestLabels: true, silent: false });
  syncPetRegion();
});

els.btnSfxToggle?.addEventListener('click', () => {
  if (!petState) syncPetState();
  if (!petState) return;
  petState.sfxEnabled = petState.sfxEnabled === false;
  syncPetAudioUI();
  saveAppState(petState);
  if (petState.sfxEnabled) playPetSfx('check_on');
});

els.sfxVolume?.addEventListener('input', (e) => {
  if (!petState) syncPetState();
  if (!petState) return;
  const pct = Math.max(0, Math.min(100, Number(e.target.value) || 0));
  petState.sfxVolume = pct / 100;
  if (pct > 0 && petState.sfxEnabled === false) petState.sfxEnabled = true;
  syncPetAudioUI();
  saveAppState(petState);
});

els.sfxVolume?.addEventListener('change', () => {
  playPetSfx('click');
});

els.selectMic?.addEventListener('change', () => {
  playPetSfx('click');
  syncPetState();
  if (!petState) return;
  if (!petState.asr || typeof petState.asr !== 'object') petState.asr = {};
  petState.asr.micDeviceId = els.selectMic.value || '';
  saveAppState(petState);
  const label = els.selectMic.options[els.selectMic.selectedIndex]?.textContent || '系统默认麦克风';
  showBubble(`已切换麦克风：${label}`, 3200);
});

els.selectCam?.addEventListener('change', async () => {
  playPetSfx('click');
  syncPetState();
  if (!petState) return;
  if (!petState.videoCall || typeof petState.videoCall !== 'object') petState.videoCall = {};
  petState.videoCall.camDeviceId = els.selectCam.value || '';
  saveAppState(petState);
  const label = els.selectCam.options[els.selectCam.selectedIndex]?.textContent || '系统默认摄像头';
  if (petCamActive) {
    await startPetCamera({ silent: true });
    showBubble(`已热切换摄像头：${label}`, 3400);
  } else {
    showBubble(`已选择摄像头：${label}`, 3200);
  }
});

navigator.mediaDevices?.addEventListener?.('devicechange', () => {
  refreshPetMediaDevices({ requestLabels: false, silent: true });
});

const handlePetMicToggle = async () => {
  if (isBusy) return;
  playPetSfx('click');
  const hw = await checkMicHardwareAvailable();
  if (!hw.available) {
    playPetSfx('notify_error');
    showBubble('未检测到可用麦克风，无法开始语音识别哦～', 4600);
    refreshPetMediaDevices({ requestLabels: false, silent: true });
    return;
  }
  petAsr.toggle({ autoStopOnSilence: true });
};
els.btnMic?.addEventListener('click', handlePetMicToggle);
els.btnInputMic?.addEventListener('click', handlePetMicToggle);

// 桌宠窗口同样支持长按 T 键说话（不在输入框打字时触发）
let petPttDown = false;
window.addEventListener('keydown', (e) => {
  if (e.code !== 'KeyT' || e.repeat || e.ctrlKey || e.altKey || e.metaKey) return;
  const tag = String(document.activeElement?.tagName || '').toUpperCase();
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
  if (isBusy || petPttDown) return;
  e.preventDefault();
  petPttDown = true;
  petAsr.start({ pushToTalk: true, autoStopOnSilence: false });
});
const stopPetPtt = () => {
  if (!petPttDown) return;
  petPttDown = false;
  petAsr.stop();
};
window.addEventListener('keyup', (e) => {
  if (e.code === 'KeyT' && petPttDown) {
    e.preventDefault();
    stopPetPtt();
  }
});
window.addEventListener('blur', stopPetPtt);

els.btnPin.addEventListener('click', async () => {
  isPinned = !isPinned;
  playPetSfx(isPinned ? 'check_on' : 'check_off');
  els.btnPin.classList.toggle('active', isPinned);
  try {
    await window.pywebview?.api?.set_pet_topmost?.(isPinned);
  } catch {
    // ignore
  }
  showBubble(isPinned ? '已开启窗口置顶' : '已取消置顶（可被其他软件遮挡）', 3200);
});

els.btnMain.addEventListener('click', () => {
  playPetSfx('back');
  stopPetCamera({ silent: true });
  setTimeout(() => {
    window.pywebview?.api?.return_to_main?.();
  }, 110);
});

window.addEventListener('beforeunload', () => {
  stopPetCamera({ silent: true });
});

// 桌宠常驻跨时段自动同步昼夜主题
setInterval(() => {
  if (petState) applyPetTheme(petState);
}, 60000);

// 监听主窗口保存配置时的跨页同步
window.addEventListener('storage', (e) => {
  if (e.key === STORAGE_KEY || e.key === SYNC_PING_KEY) {
    syncPetState().then(() => {
      ensurePetAiTouchPoolFresh({ force: false, silent: true });
    });
  }
});

// 桌宠从隐藏状态被重新唤出时，立刻同步最新剧情并检查是否需要刷新 AI 戳一戳词库
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) {
    syncPetState().then(() => {
      ensurePetAiTouchPoolFresh({ force: false, silent: true });
    });
  }
});

// 立绘加载完后自动提取带运动安全包络的透明轮廓，重算窗口区域
els.sprite.addEventListener('load', () => {
  cachedSpriteBands = buildSpriteEnvelopeBands(els.sprite);
  syncPetRegion();
});

// 监听气泡与布局尺寸变动，实时更新裁剪区域
if (typeof ResizeObserver !== 'undefined') {
  const ro = new ResizeObserver(() => syncPetRegion());
  ro.observe(els.bubble);
  ro.observe(els.inputBar);
  ro.observe(els.hitArea);
  if (els.dock) ro.observe(els.dock);
  if (els.camPill) ro.observe(els.camPill);
  if (els.devicePopover) ro.observe(els.devicePopover);
}
window.addEventListener('resize', () => syncPetRegion());
window.addEventListener('pywebviewready', () => {
  syncPetRegion();
  setTimeout(syncPetRegion, 150);
  setTimeout(syncPetRegion, 500);
});

// ==================== 桌宠首次强制聚焦导览（6 步 + 防跳出护栏 + 拒绝音效 + 上一条回看） ====================
const PET_GUIDE_STORAGE_KEY = 'nekostage_pet_guide_done';
const PET_GUIDE_STEPS = [
  {
    focus: [],
    allowPoke: false,
    allowFocusClick: [],
    emo: 'happy',
    blockedHint: '导览中可以先按住我拖动位置，点「下一条 →」或「跳过」继续哦～',
    text: '（挥挥小手）欢迎来到透明置顶桌宠！按住我可以随意拖到桌面角落，右键或双击我随时收起/唤出工具栏；也可以直接把图片、视频或文档拖到我身上让我看哦～',
  },
  {
    focus: [],
    allowPoke: true,
    allowFocusClick: [],
    emo: 'shy',
    blockedHint: '这一步可以直接戳戳我的头顶、脸颊或衣袖体验一下，体验完点「下一条 →」哦～',
    text: '（指指头顶和脸颊）现在就可以戳戳我试试！透明桌宠专属的身体部位检测，单击我不同部位会触发不同表情、动作与台词；也能在角色工坊里自定义热区和台词，或切「全身统一」～',
  },
  {
    focus: ['#btn-pet-chat', '#btn-pet-mic'],
    allowPoke: false,
    allowFocusClick: ['#btn-pet-chat'],
    emo: 'happy',
    blockedHint: '先看看发光的气泡与麦克风按钮（可点气泡体验输入框），其余按钮等导览完解锁～',
    text: '（指指对话与麦克风）点发光的气泡可以展开打字框（现在就能点开看一眼）；点麦克风或随时长按键盘「T」键就能直接对我语音说话！',
  },
  {
    focus: ['#btn-pet-screen', '#btn-pet-cam'],
    allowPoke: false,
    allowFocusClick: [],
    emo: 'surprised',
    blockedHint: '导览期间先不触发截屏或开摄像头防跳出，走完导览就能随时使用啦～',
    text: '（探出小脑袋）点「眼睛」让我看一眼你的当前屏幕吐槽；点「摄像头」开启镜头视角后，聊天时我就能真正看见你啦！',
  },
  {
    focus: ['#btn-pet-devices', '#btn-pet-speak'],
    allowPoke: false,
    allowFocusClick: ['#btn-pet-devices'],
    emo: 'think',
    blockedHint: '可以点发光的「滑块」看看快捷互动与设备面板，看完点「下一条 →」继续哦～',
    text: '（眨了眨眼）点发光的「滑块」可以切换「戳一戳互动模式」（自定义 / AI 随剧情自动生成 / AI 每次现场思考）、开关部位检测、重播本导览及热切音视频设备；点「小喇叭」重播语音！',
  },
  {
    focus: ['#btn-pet-pin', '#btn-pet-main'],
    allowPoke: false,
    allowFocusClick: [],
    emo: 'shy',
    blockedHint: '点「我知道啦 ✦」完成桌宠导览后，就能随时点小房子回主舞台啦～',
    text: '（指指底部图钉和小房子）「图钉」控制窗口置顶；点最下面亮蓝色的「小房子」随时回到 NekoStage 主舞台！现在点「我知道啦 ✦」正式开始陪伴吧～',
  },
];

let petGuideActive = false;
let petGuideIdx = 0;
let petGuideHintTimer = null;

function clearPetGuideFocus() {
  document.querySelectorAll('.pet-guide-focus').forEach((el) => {
    el.classList.remove('pet-guide-focus', 'nudge');
  });
}

function hidePetGuideHint() {
  if (petGuideHintTimer) {
    clearTimeout(petGuideHintTimer);
    petGuideHintTimer = null;
  }
  const el = document.getElementById('pet-guide-deny-hint');
  if (el) {
    el.classList.add('hidden');
    el.classList.remove('is-ok');
  }
}

function showPetGuideHint(text, { isOk = false, duration = 2600 } = {}) {
  const el = document.getElementById('pet-guide-deny-hint');
  if (!el || !text) return;
  if (petGuideHintTimer) clearTimeout(petGuideHintTimer);
  el.textContent = text;
  el.classList.toggle('is-ok', Boolean(isOk));
  el.classList.remove('hidden');
  syncPetRegion();
  petGuideHintTimer = setTimeout(() => {
    el.classList.add('hidden');
    el.classList.remove('is-ok');
    syncPetRegion();
  }, duration);
}

function nudgePetGuideDeny(hintText = '') {
  playPetSfx('deny');
  if (els.bubble) {
    els.bubble.classList.remove('pet-guide-bubble-shake');
    void els.bubble.offsetWidth;
    els.bubble.classList.add('pet-guide-bubble-shake');
    setTimeout(() => els.bubble?.classList.remove('pet-guide-bubble-shake'), 380);
  }
  document.querySelectorAll('.pet-guide-focus').forEach((el) => {
    el.classList.remove('nudge');
    void el.offsetWidth;
    el.classList.add('nudge');
    setTimeout(() => el.classList.remove('nudge'), 440);
  });
  const curStep = PET_GUIDE_STEPS[petGuideIdx];
  const msg = hintText || curStep?.blockedHint || '导览中请先点「下一条 →」或「跳过」后再自由操作哦～';
  showPetGuideHint(`🔒 ${msg}`, { isOk: false, duration: 2800 });
}

function endPetGuide({ markDone = true, silent = false } = {}) {
  petGuideActive = false;
  document.body.classList.remove('pet-guide-lock', 'pet-guide-allow-poke');
  clearPetGuideFocus();
  hidePetGuideHint();
  document.getElementById('pet-guide-bar')?.classList.add('hidden');
  if (markDone) {
    try { localStorage.setItem(PET_GUIDE_STORAGE_KEY, '1'); } catch {}
  }
  if (!silent) {
    playPetSfx('confirm');
    showBubble(`好哒！${els.charName.textContent}就在桌面角落乖乖陪着你，摸摸我或者随时叫我哦～`, 5500, { keepGuide: true });
  }
  syncPetRegion();
}

function renderPetGuideStep(idx) {
  const step = PET_GUIDE_STEPS[idx];
  if (!step) {
    endPetGuide({ markDone: true });
    return;
  }
  petGuideActive = true;
  petGuideIdx = idx;
  document.body.classList.add('pet-guide-lock');
  document.body.classList.toggle('pet-guide-allow-poke', Boolean(step.allowPoke));
  hidePetGuideHint();
  if (els.dock?.classList.contains('hidden')) {
    els.dock.classList.remove('hidden');
  }
  // 切换步骤时收起上一步试看开的输入框/设置气泡，保持聚焦干净
  if (petIsOpen(els.inputBar) && !(step.allowFocusClick || []).includes('#btn-pet-chat')) {
    els.btnChat?.classList.remove('active');
    petDismiss(els.inputBar, { duration: 140, onDone: syncPetRegion });
  }
  if (petIsOpen(els.devicePopover) && !(step.allowFocusClick || []).includes('#btn-pet-devices')) {
    els.btnDevices?.classList.remove('active');
    petDismiss(els.devicePopover, { duration: 140, onDone: syncPetRegion });
  }
  clearPetGuideFocus();
  (step.focus || []).forEach((sel) => {
    document.querySelector(sel)?.classList.add('pet-guide-focus');
  });
  const bar = document.getElementById('pet-guide-bar');
  const stepEl = document.getElementById('pet-guide-step');
  const prevBtn = document.getElementById('btn-pet-guide-prev');
  const nextBtn = document.getElementById('btn-pet-guide-next');
  if (bar) bar.classList.remove('hidden');
  if (stepEl) stepEl.textContent = `桌宠导览 ${idx + 1}/${PET_GUIDE_STEPS.length}`;
  if (prevBtn) prevBtn.classList.toggle('hidden', idx <= 0);
  if (nextBtn) nextBtn.textContent = idx >= PET_GUIDE_STEPS.length - 1 ? '我知道啦 ✦' : '下一条 →';
  showBubble(step.text, 0, { keepGuide: true });
  triggerPetEmotionFx(step.emo || 'happy', { showBubble: true, playSfx: true });
  syncPetRegion();
}

// 桌宠导览防跳出捕获护栏：拦截非聚焦按钮、误点返回主舞台、右键藏工具栏及快捷键跳出
document.addEventListener('click', (e) => {
  if (!petGuideActive) return;
  const t = e.target;
  if (!t || typeof t.closest !== 'function') return;
  // 放行导览条本身按钮
  if (t.closest('#pet-guide-bar')) return;

  const step = PET_GUIDE_STEPS[petGuideIdx];
  const safeSels = Array.isArray(step?.allowFocusClick) ? step.allowFocusClick : [];
  for (const sel of safeSels) {
    if (t.closest(sel)) return;
  }
  // 若本步允许试看快捷设置或输入框，放行弹窗内安全浏览（拦截「重播导览」和表单提交防打断）
  if (safeSels.includes('#btn-pet-devices') && t.closest('#pet-device-popover')) {
    if (t.closest('#btn-pet-replay-guide') || t.closest('#btn-pet-touch-gen')) {
      e.preventDefault();
      e.stopImmediatePropagation();
      nudgePetGuideDeny('看完设置后点「下一条 →」继续，导览结束后就能随时使用全部按钮哦～');
    }
    return;
  }
  if (safeSels.includes('#btn-pet-chat') && t.closest('#pet-input-bar')) {
    if (t.closest('.pet-send-btn') || t.closest('#btn-pet-attach') || t.closest('#btn-pet-input-mic')) {
      e.preventDefault();
      e.stopImmediatePropagation();
      nudgePetGuideDeny('先看一眼输入框位置就好，点「下一条 →」走完导览再畅聊哦～');
    }
    return;
  }

  // 气泡右上角关闭按钮：引导中不允许误点直接关掉引导，提示点「跳过」
  if (t.closest('#btn-pet-close-bubble')) {
    e.preventDefault();
    e.stopImmediatePropagation();
    nudgePetGuideDeny('想跳过导览请直接点下方「跳过」按钮哦～');
    return;
  }

  // 其余按钮（含 #btn-pet-main 回主舞台 / 收起工具栏 / 截屏 / 摄像头 / 置顶等）一律柔和拦截
  if (t.closest('#pet-dock') || t.closest('button')) {
    e.preventDefault();
    e.stopImmediatePropagation();
    if (t.closest('#btn-pet-main')) {
      nudgePetGuideDeny('导览中先不返回主舞台，点「我知道啦 ✦」或「跳过」后再切回哦～');
    } else if (t.closest('#btn-pet-hide-ui')) {
      nudgePetGuideDeny('导览中工具栏需保持展开，点「跳过」后就能随时隐藏啦～');
    } else {
      nudgePetGuideDeny(step?.blockedHint || '');
    }
  }
}, true);

document.addEventListener('contextmenu', (e) => {
  if (!petGuideActive) return;
  e.preventDefault();
  e.stopImmediatePropagation();
  nudgePetGuideDeny('导览中先不收起工具栏，走完或点「跳过」后可随时右键隐藏～');
}, true);

document.addEventListener('dblclick', (e) => {
  if (!petGuideActive) return;
  e.preventDefault();
  e.stopImmediatePropagation();
  nudgePetGuideDeny('导览中双击已暂锁，点「下一条 →」或「跳过」继续哦～');
}, true);

window.addEventListener('keydown', (e) => {
  if (!petGuideActive) return;
  if (e.key === 'ArrowRight' || (e.key === 'Enter' && !e.shiftKey && document.activeElement?.tagName !== 'INPUT')) {
    e.preventDefault();
    e.stopImmediatePropagation();
    document.getElementById('btn-pet-guide-next')?.click();
    return;
  }
  if (e.key === 'ArrowLeft') {
    e.preventDefault();
    e.stopImmediatePropagation();
    if (petGuideIdx > 0) {
      document.getElementById('btn-pet-guide-prev')?.click();
    } else {
      nudgePetGuideDeny('已经是第一条啦，点「下一条 →」继续哦～');
    }
    return;
  }
  if (e.key === 'Escape' || e.code === 'KeyT' || (e.ctrlKey && e.key.toLowerCase() === 'w') || (e.altKey && e.key === 'F4')) {
    e.preventDefault();
    e.stopImmediatePropagation();
    nudgePetGuideDeny('导览中快捷键已暂锁，请点气泡里的「下一条 →」或「跳过」哦～');
  }
}, true);

// 桌宠前端未捕获异常同步上报至后端运行日志，主界面「系统设置 → 运行日志」可直接查看
function reportPetClientLog(level, source, message, detail = '') {
  try {
    if (!location.protocol.startsWith('http')) return;
    fetch('/api/logs/client', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ level, source, message, detail }),
      keepalive: true,
    }).catch(() => {});
  } catch {}
}

window.addEventListener('error', (ev) => {
  const msg = ev?.error?.message || ev?.message || '桌宠脚本运行异常';
  const loc = ev?.filename ? `${ev.filename.split('/').pop()}:${ev.lineno || 0}` : '';
  reportPetClientLog('error', '透明桌宠', loc ? `${msg} (${loc})` : msg);
});
window.addEventListener('unhandledrejection', (ev) => {
  const reason = ev?.reason;
  const msg = reason instanceof Error ? `${reason.name}: ${reason.message}` : String(reason || '桌宠异步异常');
  reportPetClientLog('error', '透明桌宠', msg);
});

document.getElementById('btn-pet-guide-prev')?.addEventListener('click', (e) => {
  e.stopPropagation();
  if (petGuideIdx > 0) {
    playPetSfx('back');
    renderPetGuideStep(petGuideIdx - 1);
  }
});

document.getElementById('btn-pet-guide-next')?.addEventListener('click', (e) => {
  e.stopPropagation();
  if (petGuideIdx + 1 < PET_GUIDE_STEPS.length) {
    playPetSfx('tab');
    renderPetGuideStep(petGuideIdx + 1);
  } else {
    endPetGuide({ markDone: true });
  }
});

document.getElementById('btn-pet-guide-skip')?.addEventListener('click', (e) => {
  e.stopPropagation();
  playPetSfx('cancel');
  endPetGuide({ markDone: true });
});

els.btnCloseBubble?.addEventListener('click', () => {
  if (petGuideActive) {
    endPetGuide({ markDone: true, silent: true });
  }
});

// ==================== 桌宠暗夜玻璃 M3 自定义下拉菜单 ====================
const petSelectRegistry = new Map();
let activePetSelectMenu = null;

function closePetSelectMenus() {
  if (!activePetSelectMenu) return;
  const { menu, trigger } = activePetSelectMenu;
  menu.classList.add('hidden');
  trigger.classList.remove('is-open');
  trigger.setAttribute('aria-expanded', 'false');
  activePetSelectMenu = null;
  syncPetRegion();
}

function syncPetCustomSelect(sel) {
  const entry = petSelectRegistry.get(sel);
  if (!entry) return;
  const opt = sel.options[sel.selectedIndex] || sel.options[0];
  entry.textEl.textContent = opt ? opt.textContent : '请选择';
}

function syncAllPetCustomSelects() {
  petSelectRegistry.forEach((_v, sel) => syncPetCustomSelect(sel));
}

function openPetCustomSelect(sel) {
  const entry = petSelectRegistry.get(sel);
  if (!entry) return;
  const { trigger, menu } = entry;
  if (activePetSelectMenu && activePetSelectMenu.sel === sel) {
    closePetSelectMenus();
    playPetSfx('dropdown_close');
    return;
  }
  closePetSelectMenus();

  menu.innerHTML = '';
  Array.from(sel.options).forEach((opt, idx) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    const isSel = idx === sel.selectedIndex;
    btn.className = `pet-m3-option${isSel ? ' is-selected' : ''}`;
    btn.innerHTML = `<span class="pet-m3-option-text"></span>${isSel ? '<span class="pet-m3-check">✓</span>' : ''}`;
    btn.querySelector('.pet-m3-option-text').textContent = opt.textContent || '';
    btn.addEventListener('click', (ev) => {
      ev.stopPropagation();
      closePetSelectMenus();
      if (sel.selectedIndex !== idx) {
        sel.selectedIndex = idx;
        syncPetCustomSelect(sel);
        sel.dispatchEvent(new Event('change', { bubbles: true }));
      }
      playPetSfx('select');
    });
    menu.appendChild(btn);
  });

  menu.classList.remove('hidden');
  const rect = trigger.getBoundingClientRect();
  const menuW = Math.max(rect.width, 200);
  const left = Math.max(8, Math.min(window.innerWidth - menuW - 8, rect.left));
  menu.style.width = `${menuW}px`;
  menu.style.left = `${left}px`;
  menu.style.top = `${rect.bottom + 5}px`;
  const mh = menu.offsetHeight || 160;
  if (rect.bottom + 5 + mh > window.innerHeight - 8 && rect.top - 5 - mh >= 8) {
    menu.style.top = `${rect.top - 5 - mh}px`;
  }
  trigger.classList.add('is-open');
  trigger.setAttribute('aria-expanded', 'true');
  activePetSelectMenu = { sel, trigger, menu };
  playPetSfx('dropdown_open');
  syncPetRegion();
}

function initPetCustomSelects() {
  const selects = document.querySelectorAll('#pet-device-popover select');
  selects.forEach((sel) => {
    if (petSelectRegistry.has(sel)) return;
    sel.classList.add('pet-m3-native');
    sel.setAttribute('aria-hidden', 'true');
    sel.tabIndex = -1;

    const wrap = document.createElement('div');
    wrap.className = 'pet-m3-select';
    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'pet-m3-trigger';
    trigger.setAttribute('aria-haspopup', 'listbox');
    trigger.setAttribute('aria-expanded', 'false');
    const textEl = document.createElement('span');
    textEl.className = 'pet-m3-trigger-text';
    const arrow = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    arrow.setAttribute('class', 'pet-m3-arrow');
    arrow.setAttribute('viewBox', '0 0 24 24');
    arrow.setAttribute('fill', 'none');
    arrow.setAttribute('stroke', 'currentColor');
    arrow.setAttribute('stroke-width', '2.2');
    arrow.setAttribute('stroke-linecap', 'round');
    arrow.setAttribute('stroke-linejoin', 'round');
    const poly = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
    poly.setAttribute('points', '6 9 12 15 18 9');
    arrow.appendChild(poly);
    trigger.append(textEl, arrow);
    wrap.appendChild(trigger);
    sel.insertAdjacentElement('afterend', wrap);

    const menu = document.createElement('div');
    menu.className = 'pet-m3-menu hidden';
    menu.setAttribute('role', 'listbox');
    document.body.appendChild(menu);

    petSelectRegistry.set(sel, { wrap, trigger, textEl, menu });
    syncPetCustomSelect(sel);

    trigger.addEventListener('click', (e) => {
      e.stopPropagation();
      openPetCustomSelect(sel);
    });
    sel.addEventListener('change', () => syncPetCustomSelect(sel));

    const mo = new MutationObserver(() => syncPetCustomSelect(sel));
    mo.observe(sel, { childList: true, subtree: true, characterData: true });
  });

  // 接管 <label for="..."> 点击，避免触发隐藏原生下拉框
  document.addEventListener('click', (e) => {
    const lbl = e.target?.closest?.('label[for]');
    if (lbl) {
      const target = document.getElementById(lbl.getAttribute('for') || '');
      if (target && petSelectRegistry.has(target)) {
        e.preventDefault();
        e.stopPropagation();
        openPetCustomSelect(target);
        return;
      }
    }
    if (activePetSelectMenu && !activePetSelectMenu.menu.contains(e.target) && !activePetSelectMenu.trigger.contains(e.target)) {
      closePetSelectMenus();
    }
  }, true);

  window.addEventListener('blur', closePetSelectMenus);
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && activePetSelectMenu) {
      e.stopPropagation();
      closePetSelectMenus();
    }
  }, true);
  if (els.devicePopover) {
    const popMo = new MutationObserver(() => {
      if (els.devicePopover.classList.contains('hidden')) closePetSelectMenus();
    });
    popMo.observe(els.devicePopover, { attributes: true, attributeFilter: ['class'] });
  }
  ['btn-pet-tab-touch', 'btn-pet-tab-dev', 'btn-pet-dev-close'].forEach((id) => {
    document.getElementById(id)?.addEventListener('click', closePetSelectMenus);
  });
}

// 初始化
initPetCustomSelects();
initPetMicroInteractions();
syncPetState().then(() => {
  preloadPetSfx();
  syncPetTouchConfigUI();
  syncAllPetCustomSelects();
  // 进入桌宠时自动检测当前角色人设与近期故事是否发生变化；有变化则静默刷新 AI 戳一戳词库
  setTimeout(() => {
    ensurePetAiTouchPoolFresh({ force: false, silent: true });
  }, 650);
});
refreshPetMediaDevices({ requestLabels: false, silent: true }).then(() => syncAllPetCustomSelects()).catch(() => {});
let petGuideDone = false;
try { petGuideDone = localStorage.getItem(PET_GUIDE_STORAGE_KEY) === '1'; } catch {}
if (!petGuideDone) {
  setTimeout(() => renderPetGuideStep(0), 320);
} else {
  showBubble(`主人，${els.charName.textContent}已经就位啦！点我不同部位试试看，按住可以随意拖动～`, 7500);
  setTimeout(() => triggerPetEmotionFx('happy', { showBubble: true, playSfx: true }), 260);
}
setTimeout(syncPetRegion, 120);
setTimeout(syncPetRegion, 480);
