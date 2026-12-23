// NekoStage Live2D 渲染与参数驱动引擎（离线 PixiJS v6 + Cubism 2/3/4/5 双版支持）
// Original Project By ともこ (MaKaBaKaReGou)
// 支持：单共享 WebGL 画布多角色同台、表情/动作映射、实时参数微调、鼠标视线跟随、HitArea 点击、TTS 音频口型同步

const VENDOR_SCRIPTS = [
  './assets/vendor/live2d/live2d.min.js',
  './assets/vendor/live2d/live2dcubismcore.min.js',
  './assets/vendor/live2d/pixi.min.js',
  './assets/vendor/live2d/pixi-live2d-display.min.js',
];

let runtimePromise = null;

function loadScriptOnce(src) {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[data-l2d-src="${src}"]`);
    if (existing) {
      if (existing.dataset.loaded === '1') {
        resolve();
        return;
      }
      existing.addEventListener('load', () => resolve(), { once: true });
      existing.addEventListener('error', () => reject(new Error(`加载失败: ${src}`)), { once: true });
      return;
    }
    const script = document.createElement('script');
    script.src = src;
    script.async = false;
    script.dataset.l2dSrc = src;
    script.addEventListener('load', () => {
      script.dataset.loaded = '1';
      resolve();
    }, { once: true });
    script.addEventListener('error', () => reject(new Error(`无法加载脚本: ${src}`)), { once: true });
    document.head.appendChild(script);
  });
}

export async function ensureLive2DRuntime() {
  if (runtimePromise) return runtimePromise;
  runtimePromise = (async () => {
    for (const src of VENDOR_SCRIPTS) {
      await loadScriptOnce(src);
    }
    const PIXI = window.PIXI;
    if (!PIXI || !PIXI.live2d || !PIXI.live2d.Live2DModel) {
      throw new Error('Live2D 运行时初始化失败：未找到 PIXI.live2d.Live2DModel');
    }
    if (PIXI.Ticker && typeof PIXI.live2d.Live2DModel.registerTicker === 'function') {
      PIXI.live2d.Live2DModel.registerTicker(PIXI.Ticker);
    }
    return PIXI;
  })().catch((err) => {
    runtimePromise = null;
    throw err;
  });
  return runtimePromise;
}

// 常见 Cubism 3/4 与 Cubism 2 表情/姿态参数中文标签与排序权重
export const COMMON_L2D_PARAM_META = [
  { ids: ['ParamAngleX', 'PARAM_ANGLE_X'], label: '头部左右转', group: '姿态' },
  { ids: ['ParamAngleY', 'PARAM_ANGLE_Y'], label: '抬头 / 低头', group: '姿态' },
  { ids: ['ParamAngleZ', 'PARAM_ANGLE_Z'], label: '歪头角度', group: '姿态' },
  { ids: ['ParamEyeLOpen', 'PARAM_EYE_L_OPEN'], label: '左眼开合', group: '眉眼' },
  { ids: ['ParamEyeROpen', 'PARAM_EYE_R_OPEN'], label: '右眼开合', group: '眉眼' },
  { ids: ['ParamEyeLSmile', 'PARAM_EYE_L_SMILE'], label: '左眼笑眼', group: '眉眼' },
  { ids: ['ParamEyeRSmile', 'PARAM_EYE_R_SMILE'], label: '右眼笑眼', group: '眉眼' },
  { ids: ['ParamEyeBallX', 'PARAM_EYE_BALL_X'], label: '视线左右', group: '眉眼' },
  { ids: ['ParamEyeBallY', 'PARAM_EYE_BALL_Y'], label: '视线上下', group: '眉眼' },
  { ids: ['ParamBrowLY', 'PARAM_BROW_L_Y'], label: '左眉高低', group: '眉眼' },
  { ids: ['ParamBrowRY', 'PARAM_BROW_R_Y'], label: '右眉高低', group: '眉眼' },
  { ids: ['ParamBrowLAngle', 'PARAM_BROW_L_ANGLE'], label: '左眉角度', group: '眉眼' },
  { ids: ['ParamBrowRAngle', 'PARAM_BROW_R_ANGLE'], label: '右眉角度', group: '眉眼' },
  { ids: ['ParamBrowLForm', 'PARAM_BROW_L_FORM'], label: '左眉形变', group: '眉眼' },
  { ids: ['ParamBrowRForm', 'PARAM_BROW_R_FORM'], label: '右眉形变', group: '眉眼' },
  { ids: ['ParamMouthForm', 'PARAM_MOUTH_FORM'], label: '嘴角笑/委屈', group: '嘴与脸颊' },
  { ids: ['ParamMouthOpenY', 'PARAM_MOUTH_OPEN_Y'], label: '张嘴幅度', group: '嘴与脸颊' },
  { ids: ['ParamCheek', 'PARAM_CHEEK'], label: '脸红红晕', group: '嘴与脸颊' },
  { ids: ['ParamBodyAngleX', 'PARAM_BODY_ANGLE_X'], label: '身体左右倾', group: '姿态' },
  { ids: ['ParamBodyAngleY', 'PARAM_BODY_ANGLE_Y'], label: '身体前后倾', group: '姿态' },
  { ids: ['ParamBodyAngleZ', 'PARAM_BODY_ANGLE_Z'], label: '身体摆动', group: '姿态' },
];

const PARAM_META_LOOKUP = new Map();
COMMON_L2D_PARAM_META.forEach((meta, idx) => {
  meta.ids.forEach((id) => {
    PARAM_META_LOOKUP.set(id, { label: meta.label, group: meta.group, rank: idx });
  });
});

function isCubism4Core(coreModel) {
  return Boolean(coreModel && typeof coreModel.setParameterValueById === 'function');
}

function setCoreParam(coreModel, paramId, value) {
  if (!coreModel || !paramId) return;
  try {
    if (isCubism4Core(coreModel)) {
      coreModel.setParameterValueById(paramId, value);
    } else if (typeof coreModel.setParamFloat === 'function') {
      coreModel.setParamFloat(paramId, value);
    }
  } catch {
    // ignore missing param
  }
}

function getCoreParamValue(coreModel, paramId) {
  if (!coreModel || !paramId) return 0;
  try {
    if (typeof coreModel.getParameterValueById === 'function') {
      return Number(coreModel.getParameterValueById(paramId)) || 0;
    }
    if (typeof coreModel.getParamFloat === 'function') {
      return Number(coreModel.getParamFloat(paramId)) || 0;
    }
  } catch {
    return 0;
  }
  return 0;
}

export function extractModelParameters(model) {
  const core = model?.internalModel?.coreModel;
  if (!core) return [];
  const results = [];
  try {
    // Cubism 4: _parameterIds / _parameterMinimumValues / _parameterMaximumValues / _parameterDefaultValues
    if (Array.isArray(core._parameterIds) && core._parameterIds.length) {
      const ids = core._parameterIds;
      const mins = core._parameterMinimumValues || [];
      const maxs = core._parameterMaximumValues || [];
      const defs = core._parameterDefaultValues || [];
      for (let i = 0; i < ids.length; i += 1) {
        const id = String(ids[i] || '');
        if (!id) continue;
        const meta = PARAM_META_LOOKUP.get(id);
        const min = Number.isFinite(mins[i]) ? Number(mins[i]) : -1;
        const max = Number.isFinite(maxs[i]) ? Number(maxs[i]) : 1;
        const def = Number.isFinite(defs[i]) ? Number(defs[i]) : 0;
        const val = getCoreParamValue(core, id);
        results.push({
          id,
          label: meta ? meta.label : id,
          group: meta ? meta.group : '模型扩展参数',
          common: Boolean(meta),
          rank: meta ? meta.rank : 1000 + i,
          min,
          max,
          defaultValue: def,
          value: val,
        });
      }
    } else if (typeof core.getParameterCount === 'function' && typeof core.getParameterId === 'function') {
      const count = core.getParameterCount();
      for (let i = 0; i < count; i += 1) {
        const id = String(core.getParameterId(i) || '');
        if (!id) continue;
        const meta = PARAM_META_LOOKUP.get(id);
        const min = typeof core.getParameterMinimumValue === 'function' ? Number(core.getParameterMinimumValue(i)) : -1;
        const max = typeof core.getParameterMaximumValue === 'function' ? Number(core.getParameterMaximumValue(i)) : 1;
        const def = typeof core.getParameterDefaultValue === 'function' ? Number(core.getParameterDefaultValue(i)) : 0;
        const val = getCoreParamValue(core, id);
        results.push({
          id,
          label: meta ? meta.label : id,
          group: meta ? meta.group : '模型扩展参数',
          common: Boolean(meta),
          rank: meta ? meta.rank : 1000 + i,
          min,
          max,
          defaultValue: def,
          value: val,
        });
      }
    } else {
      // Cubism 2 fallback：列出标准已知参数
      COMMON_L2D_PARAM_META.forEach((meta, idx) => {
        const id = meta.ids[1] || meta.ids[0];
        const isAngle = id.includes('ANGLE');
        const isOpen = id.includes('OPEN') || id.includes('SMILE') || id.includes('CHEEK');
        results.push({
          id,
          label: meta.label,
          group: meta.group,
          common: true,
          rank: idx,
          min: isAngle ? -30 : (isOpen ? 0 : -1),
          max: isAngle ? 30 : 1,
          defaultValue: id.includes('EYE_') && id.includes('OPEN') ? 1 : 0,
          value: getCoreParamValue(core, id),
        });
      });
    }
  } catch {
    // ignore
  }
  results.sort((a, b) => a.rank - b.rank);
  return results;
}

export function createLive2DStageRenderer(canvas, { transparent = true, interactivePointer = true } = {}) {
  let app = null;
  let PIXI = null;
  let destroyed = false;
  let width = 1;
  let height = 1;

  // key -> { model, modelUrl, spec, loadingUrl, paramTargets, paramCurrent, mouthLevel, pulseUntil, beforeUpdateHandler, colorFilter, lastAppliedExp }
  const entries = new Map();
  let pointerX = 0;
  let pointerY = 0;
  let pointerActive = false;

  async function initApp() {
    if (destroyed) return false;
    if (app) return true;
    PIXI = await ensureLive2DRuntime();
    if (destroyed) return false;

    const rect = canvas.getBoundingClientRect();
    width = Math.max(2, Math.round(rect.width || canvas.parentElement?.clientWidth || window.innerWidth || 800));
    height = Math.max(2, Math.round(rect.height || canvas.parentElement?.clientHeight || window.innerHeight || 600));

    app = new PIXI.Application({
      view: canvas,
      width,
      height,
      transparent: true,
      backgroundAlpha: transparent ? 0 : 1,
      antialias: true,
      autoDensity: true,
      resolution: Math.min(window.devicePixelRatio || 1, 2),
      preserveDrawingBuffer: false,
    });

    app.ticker.add(onFrameTick);
    return true;
  }

  function resize() {
    if (!app || destroyed || !canvas) return;
    const rect = canvas.getBoundingClientRect();
    const nextW = Math.max(2, Math.round(rect.width || canvas.parentElement?.clientWidth || 0));
    const nextH = Math.max(2, Math.round(rect.height || canvas.parentElement?.clientHeight || 0));
    if (nextW > 2 && nextH > 2 && (Math.abs(nextW - width) > 1 || Math.abs(nextH - height) > 1)) {
      width = nextW;
      height = nextH;
      app.renderer.resize(width, height);
      layoutAll();
    }
  }

  function handlePointerMove(ev) {
    if (!interactivePointer || destroyed || !entries.size) return;
    pointerX = ev.clientX;
    pointerY = ev.clientY;
    pointerActive = true;
    const canvasRect = canvas.getBoundingClientRect();
    if (canvasRect.width <= 0 || canvasRect.height <= 0) return;
    const localX = pointerX - canvasRect.left;
    const localY = pointerY - canvasRect.top;
    entries.forEach((entry) => {
      if (!entry.model || entry.spec?.lookAtMouse === false) return;
      try {
        entry.model.focus(localX, localY);
      } catch {
        // ignore
      }
    });
  }

  if (interactivePointer) {
    window.addEventListener('pointermove', handlePointerMove, { passive: true });
  }

  function layoutEntry(entry) {
    const model = entry.model;
    const spec = entry.spec;
    if (!model || !spec) return;

    const canvasRect = canvas.getBoundingClientRect();
    const cw = Math.max(2, width || canvasRect.width || 800);
    const ch = Math.max(2, height || canvasRect.height || 600);

    // 获取模型原始逻辑尺寸
    const origW = Math.max(1, model.internalModel?.originalWidth || model.width / (model.scale.x || 1) || 800);
    const origH = Math.max(1, model.internalModel?.originalHeight || model.height / (model.scale.y || 1) || 1200);

    const slot = spec.rect || { x: cw / 2, y: ch, width: cw, height: ch };
    const targetH = Math.max(120, slot.height || ch * 0.92);
    const userScale = Math.max(0.25, Math.min(3.0, Number(spec.scale) || 1.0));
    const cameraScale = Math.max(0.5, Math.min(2.2, Number(spec.cameraScale) || 1.0));
    const baseScale = (targetH / origH) * 0.96;
    const finalScale = baseScale * userScale * cameraScale;

    model.anchor.set(0.5, 1.0);
    model.scale.set(finalScale, finalScale);

    const offX = Number(spec.offsetX) || 0;
    const offY = Number(spec.offsetY) || 0;
    const camY = Number(spec.cameraOffsetY) || 0;
    model.position.set(slot.x + offX, slot.y + offY + camY);

    model.alpha = spec.alpha !== undefined ? Number(spec.alpha) : 1;

    // 说话高亮 / 非说话微暗
    const brightness = spec.brightness !== undefined ? Number(spec.brightness) : 1;
    if (PIXI?.filters?.ColorMatrixFilter) {
      if (Math.abs(brightness - 1) > 0.02) {
        if (!entry.colorFilter) {
          entry.colorFilter = new PIXI.filters.ColorMatrixFilter();
        }
        entry.colorFilter.brightness(brightness, false);
        model.filters = [entry.colorFilter];
      } else if (model.filters && model.filters.length) {
        model.filters = null;
      }
    }
  }

  function layoutAll() {
    entries.forEach((entry) => layoutEntry(entry));
  }

  function updateActorRect(key, rect) {
    const entry = entries.get(key);
    if (!entry || !entry.spec || !rect) return;
    entry.spec.rect = rect;
  }

  function applyOverridesToCore(entry, dtSec) {
    const model = entry.model;
    const core = model?.internalModel?.coreModel;
    if (!core) return;

    const lerpRate = Math.min(1, dtSec * 10.5);
    const targets = entry.paramTargets || {};
    const current = entry.paramCurrent || {};

    // 1) 自定义参数微调（平滑过渡）
    for (const [pid, targetVal] of Object.entries(targets)) {
      const numTarget = Number(targetVal);
      if (!Number.isFinite(numTarget)) continue;
      const prev = Number.isFinite(current[pid]) ? current[pid] : getCoreParamValue(core, pid);
      const next = prev + (numTarget - prev) * lerpRate;
      current[pid] = next;
      setCoreParam(core, pid, next);
    }

    // 清理已移除的参数缓存
    for (const pid of Object.keys(current)) {
      if (!(pid in targets)) {
        delete current[pid];
      }
    }

    // 2) 口型同步（实时音频电平优先，其次打字机说话律动）
    if (entry.spec?.lipSync !== false) {
      let mouth = entry.mouthLevel || 0;
      const now = performance.now();
      if (mouth <= 0.01 && entry.pulseUntil && now < entry.pulseUntil) {
        const wave = 0.34 + 0.28 * Math.sin(now * 0.024) + 0.16 * Math.sin(now * 0.041);
        mouth = Math.max(0.08, Math.min(0.85, wave));
      }
      if (mouth > 0.005) {
        if (isCubism4Core(core)) {
          setCoreParam(core, 'ParamMouthOpenY', mouth);
        } else {
          setCoreParam(core, 'PARAM_MOUTH_OPEN_Y', mouth);
        }
      }
    }
  }

  function onFrameTick(delta) {
    if (destroyed) return;
    const dtSec = Math.min(0.08, (Number(delta) || 1) / 60);
    entries.forEach((entry) => {
      if (!entry.model) return;
      if (!entry.hasBeforeUpdateHook) {
        applyOverridesToCore(entry, dtSec);
      }
    });
  }

  async function loadModelForEntry(key, entry, modelUrl) {
    entry.loadingUrl = modelUrl;
    const ready = await initApp();
    if (!ready || destroyed) return null;
    // 如果请求已被更新的 URL 替代则放弃
    if (entry.loadingUrl !== modelUrl) return null;

    try {
      const cacheBust = modelUrl.includes('?') ? `${modelUrl}&_t=${Date.now()}` : `${modelUrl}?_t=${Date.now()}`;
      const model = await PIXI.live2d.Live2DModel.from(cacheBust, {
        autoInteract: false,
        autoUpdate: true,
      });

      if (destroyed || entry.loadingUrl !== modelUrl || !entries.has(key)) {
        try { model.destroy({ children: true, texture: true, baseTexture: true }); } catch {}
        return null;
      }

      // 销毁旧模型
      if (entry.model) {
        try {
          app.stage.removeChild(entry.model);
          entry.model.destroy({ children: true, texture: true, baseTexture: true });
        } catch {}
      }

      entry.model = model;
      entry.modelUrl = modelUrl;
      entry.lastAppliedExp = null;
      entry.hasBeforeUpdateHook = false;

      if (model.internalModel && typeof model.internalModel.on === 'function') {
        entry.hasBeforeUpdateHook = true;
        model.internalModel.on('beforeModelUpdate', () => {
          applyOverridesToCore(entry, 1 / 60);
        });
      }

      app.stage.addChild(model);
      resize();
      layoutEntry(entry);

      if (entry.pendingEmotion) {
        const pending = entry.pendingEmotion;
        entry.pendingEmotion = null;
        applyEmotion(key, pending);
      }
      if (typeof entry.onLoaded === 'function') {
        entry.onLoaded(model);
      }
      return model;
    } catch (err) {
      if (typeof entry.onError === 'function') {
        entry.onError(err);
      }
      console.error('[Live2D] 加载模型失败:', modelUrl, err);
      return null;
    }
  }

  async function syncActors(specs = []) {
    if (destroyed) return;
    const activeKeys = new Set();
    for (const spec of specs) {
      if (!spec || !spec.key || !spec.modelUrl) continue;
      activeKeys.add(spec.key);
      let entry = entries.get(spec.key);
      if (!entry) {
        entry = {
          model: null,
          modelUrl: '',
          loadingUrl: '',
          spec,
          paramTargets: {},
          paramCurrent: {},
          mouthLevel: 0,
          pulseUntil: 0,
          pendingEmotion: null,
          lastAppliedExp: null,
          colorFilter: null,
          hasBeforeUpdateHook: false,
          onLoaded: spec.onLoaded || null,
          onError: spec.onError || null,
        };
        entries.set(spec.key, entry);
      } else {
        entry.spec = spec;
        if (spec.onLoaded) entry.onLoaded = spec.onLoaded;
        if (spec.onError) entry.onError = spec.onError;
      }

      const needReload = spec.forceReload || (entry.modelUrl !== spec.modelUrl && entry.loadingUrl !== spec.modelUrl);
      if (needReload) {
        loadModelForEntry(spec.key, entry, spec.modelUrl);
      } else if (entry.model) {
        layoutEntry(entry);
      }
    }

    // 清理已离场角色
    for (const [k, entry] of entries.entries()) {
      if (!activeKeys.has(k)) {
        entries.delete(k);
        if (entry.model && app) {
          try {
            app.stage.removeChild(entry.model);
            entry.model.destroy({ children: true, texture: true, baseTexture: true });
          } catch {}
        }
      }
    }

    if (activeKeys.size > 0 && app) {
      resize();
      layoutAll();
    }
  }

  function applyEmotion(key, mapping = {}) {
    const entry = entries.get(key);
    if (!entry) return;
    if (!entry.model) {
      entry.pendingEmotion = mapping;
      return;
    }
    const model = entry.model;
    const expName = String(mapping.expression || '').trim();
    const motionGroup = String(mapping.motionGroup || '').trim();
    const motionIndex = Number.isFinite(Number(mapping.motionIndex)) ? Number(mapping.motionIndex) : 0;
    const overrides = mapping.paramOverrides && typeof mapping.paramOverrides === 'object'
      ? { ...mapping.paramOverrides }
      : {};

    entry.paramTargets = overrides;

    try {
      if (expName) {
        model.expression(expName);
        entry.lastAppliedExp = expName;
      } else if (entry.lastAppliedExp && model.internalModel?.motionManager?.expressionManager) {
        model.internalModel.motionManager.expressionManager.resetExpression?.();
        entry.lastAppliedExp = null;
      }
    } catch {
      // ignore expression error
    }

    if (motionGroup) {
      try {
        const priority = PIXI?.live2d?.MotionPriority?.FORCE ?? 3;
        model.motion(motionGroup, motionIndex, priority);
      } catch {
        // ignore motion error
      }
    }
  }

  function setParamOverrides(key, overrides = {}) {
    const entry = entries.get(key);
    if (!entry) return;
    entry.paramTargets = overrides && typeof overrides === 'object' ? { ...overrides } : {};
  }

  function playMotion(key, group, index = 0) {
    const entry = entries.get(key);
    if (!entry?.model || !group) return;
    try {
      const priority = PIXI?.live2d?.MotionPriority?.FORCE ?? 3;
      entry.model.motion(group, Number(index) || 0, priority);
    } catch {
      // ignore
    }
  }

  function playExpression(key, name) {
    const entry = entries.get(key);
    if (!entry?.model) return;
    try {
      if (name) {
        entry.model.expression(name);
        entry.lastAppliedExp = name;
      } else {
        entry.model.internalModel?.motionManager?.expressionManager?.resetExpression?.();
        entry.lastAppliedExp = null;
      }
    } catch {
      // ignore
    }
  }

  function tapAt(key, clientX, clientY) {
    const entry = entries.get(key);
    if (!entry?.model || !canvas) return;
    const rect = canvas.getBoundingClientRect();
    try {
      entry.model.tap(clientX - rect.left, clientY - rect.top);
    } catch {
      // ignore
    }
  }

  function setMouthOpen(key, level) {
    const entry = entries.get(key);
    if (!entry) return;
    entry.mouthLevel = Math.max(0, Math.min(1, Number(level) || 0));
  }

  function pulseSpeech(key, durationMs = 260) {
    const entry = entries.get(key);
    if (!entry) return;
    entry.pulseUntil = performance.now() + Math.max(80, durationMs);
  }

  function getModelParameters(key) {
    const entry = entries.get(key);
    if (!entry?.model) return [];
    return extractModelParameters(entry.model);
  }

  function hasModel(key) {
    return Boolean(entries.get(key)?.model);
  }

  function clear() {
    syncActors([]);
  }

  function destroy() {
    destroyed = true;
    if (interactivePointer) {
      window.removeEventListener('pointermove', handlePointerMove);
    }
    clear();
    if (app) {
      try {
        app.ticker.remove(onFrameTick);
        app.destroy(false, { children: true, texture: true, baseTexture: true });
      } catch {}
      app = null;
    }
  }

  function captureSnapshot() {
    if (!app || destroyed || !entries.size) return '';
    try {
      app.renderer.render(app.stage);
      if (app.renderer.extract && typeof app.renderer.extract.canvas === 'function') {
        const extracted = app.renderer.extract.canvas(app.stage);
        if (extracted && extracted.width > 1 && extracted.height > 1) {
          return extracted.toDataURL('image/png');
        }
      }
      if (canvas && typeof canvas.toDataURL === 'function') {
        return canvas.toDataURL('image/png');
      }
    } catch {
      // 忽略 WebGL 截帧异常
    }
    return '';
  }

  return {
    syncActors,
    resize,
    layoutAll,
    updateActorRect,
    applyEmotion,
    setParamOverrides,
    playMotion,
    playExpression,
    tapAt,
    setMouthOpen,
    pulseSpeech,
    getModelParameters,
    hasModel,
    captureSnapshot,
    clear,
    destroy,
  };
}

// 轻量 TTS 音频口型同步 + 9频段声波驱动器（同时供给 Live2D 口型与语音通话实时声波）
export function createAudioLipSyncDriver(onLevel, onSpectrum = null) {
  const ZERO_BANDS = [0, 0, 0, 0, 0, 0, 0, 0, 0];
  let audioCtx = null;
  let rafId = 0;
  let currentAnalyser = null;
  let currentData = null;
  let currentFreq = null;
  let currentAudio = null;
  const connectedMap = new WeakMap();

  function emitSpectrum(bands, level) {
    if (typeof onSpectrum === 'function') {
      try { onSpectrum(bands, level); } catch {}
    }
  }

  function extractTtsBands9(analyser, freqBuf, rmsLevel) {
    if (rmsLevel < 0.015) return ZERO_BANDS.slice();
    analyser.getByteFrequencyData(freqBuf);
    const len = freqBuf.length;
    const ranges = [
      [1, 3],
      [3, 6],
      [6, 11],
      [11, 18],
      [18, 28],
    ];
    const raw5 = ranges.map(([a, b]) => {
      const start = Math.min(len - 1, a);
      const end = Math.min(len, Math.max(start + 1, b));
      let sum = 0;
      for (let i = start; i < end; i += 1) sum += freqBuf[i];
      const avg = sum / Math.max(1, end - start) / 255;
      return avg < 0.035 ? 0 : Math.min(1, (avg - 0.03) * 1.55);
    });
    return [
      raw5[4] * 0.72,
      raw5[3] * 0.88,
      raw5[2] * 0.96,
      raw5[1],
      raw5[0],
      raw5[1] * 0.95,
      raw5[2] * 0.92,
      raw5[3] * 0.84,
      raw5[4] * 0.68,
    ].map((v) => Math.max(0, Math.min(1, v)));
  }

  function stop() {
    if (rafId) {
      cancelAnimationFrame(rafId);
      rafId = 0;
    }
    currentAnalyser = null;
    currentAudio = null;
    try { onLevel(0); } catch {}
    emitSpectrum(ZERO_BANDS.slice(), 0);
  }

  function attach(audioEl) {
    stop();
    if (!audioEl) return;
    currentAudio = audioEl;
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      if (!audioCtx) audioCtx = new Ctx();
      if (audioCtx.state === 'suspended') audioCtx.resume().catch(() => {});

      let nodeInfo = connectedMap.get(audioEl);
      if (!nodeInfo) {
        const source = audioCtx.createMediaElementSource(audioEl);
        const analyser = audioCtx.createAnalyser();
        analyser.fftSize = 256;
        analyser.smoothingTimeConstant = 0.55;
        source.connect(analyser);
        analyser.connect(audioCtx.destination);
        nodeInfo = {
          source,
          analyser,
          data: new Uint8Array(analyser.fftSize),
          freq: new Uint8Array(analyser.frequencyBinCount),
        };
        connectedMap.set(audioEl, nodeInfo);
      }
      currentAnalyser = nodeInfo.analyser;
      currentData = nodeInfo.data;
      currentFreq = nodeInfo.freq;

      const loop = () => {
        if (!currentAudio || currentAudio !== audioEl || audioEl.paused || audioEl.ended) {
          onLevel(0);
          emitSpectrum(ZERO_BANDS.slice(), 0);
          rafId = 0;
          return;
        }
        currentAnalyser.getByteTimeDomainData(currentData);
        let sum = 0;
        for (let i = 0; i < currentData.length; i += 1) {
          const v = (currentData[i] - 128) / 128;
          sum += v * v;
        }
        const rms = Math.sqrt(sum / currentData.length);
        const mouth = Math.max(0, Math.min(1, (rms - 0.015) * 5.2));
        onLevel(mouth);
        emitSpectrum(extractTtsBands9(currentAnalyser, currentFreq, rms), mouth);
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
      audioEl.addEventListener('ended', stop, { once: true });
      audioEl.addEventListener('pause', stop, { once: true });
    } catch {
      // 跨域音频无法接入 AnalyserNode 时降级为温和模拟律动（仅限有真实音频播放时）
      const fallbackLoop = () => {
        if (!currentAudio || currentAudio !== audioEl || audioEl.paused || audioEl.ended) {
          onLevel(0);
          emitSpectrum(ZERO_BANDS.slice(), 0);
          rafId = 0;
          return;
        }
        const t = performance.now();
        const mouth = Math.max(0.05, Math.min(0.88, 0.35 + 0.3 * Math.sin(t * 0.022) + 0.18 * Math.sin(t * 0.039)));
        onLevel(mouth);
        const fbBands = ZERO_BANDS.map((_, i) => {
          const centerWeight = 1 - Math.abs(i - 4) * 0.14;
          const wave = 0.5 + 0.5 * Math.sin(t * 0.018 + i * 0.85);
          return Math.max(0.06, Math.min(0.95, mouth * centerWeight * (0.55 + 0.45 * wave)));
        });
        emitSpectrum(fbBands, mouth);
        rafId = requestAnimationFrame(fallbackLoop);
      };
      rafId = requestAnimationFrame(fallbackLoop);
      audioEl.addEventListener('ended', stop, { once: true });
      audioEl.addEventListener('pause', stop, { once: true });
    }
  }

  return { attach, stop };
}
