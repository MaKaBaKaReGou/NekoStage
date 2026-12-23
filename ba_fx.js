// NekoStage — 碧蓝档案风 (Blue Archive) 情绪气泡 SVG + 自定义导入特效 + 立绘演出 + 柔和音效引擎
// Original Project By ともこ (MaKaBaKaReGou)
// 支持内置特效目录、情绪默认特效绑定、AI 自主按语境选择（含 none 无特效）及用户导入自定义动图/贴纸特效

export const BUILTIN_FX_CATALOG = [
  { id: 'happy', name: '音符跃动', desc: '开心、愉悦、轻快哼歌或得意时', sfx: 'happy', motion: 'ba-act-hop' },
  { id: 'shy', name: '粉色爱心', desc: '害羞、脸红、心动、撒娇或被撩到时', sfx: 'shy', motion: 'ba-act-shy' },
  { id: 'surprised', name: '感叹闪电', desc: '吃惊、吓一跳、突然发现或大受震撼时', sfx: 'surprised', motion: 'ba-act-jump' },
  { id: 'think', name: '蓝色问号', desc: '疑惑、歪头思考、好奇追问或犯迷糊时', sfx: 'think', motion: 'ba-act-tilt' },
  { id: 'angry', name: '十字青筋', desc: '生气、炸毛、鼓起腮帮子或吐槽不满时', sfx: 'angry', motion: 'ba-act-shake' },
  { id: 'sad', name: '蓝泪水滴', desc: '委屈、难过、失落或眼眶湿润时', sfx: 'sad', motion: 'ba-act-droop' },
  { id: 'sweat', name: '无语黑线', desc: '无语、尴尬、流冷汗或无奈叹气时', sfx: 'sweat', motion: 'ba-act-droop' },
  { id: 'sparkle', name: '闪耀星光', desc: '期待、眼睛发亮、崇拜或灵光一闪时', sfx: 'sparkle', motion: 'ba-act-hop' },
];

export const CUSTOM_FX_ANIMATIONS = [
  { id: 'pop', label: 'Q弹弹出', motion: 'ba-act-hop', sfx: 'happy' },
  { id: 'float', label: '轻盈漂浮', motion: 'ba-act-shy', sfx: 'shy' },
  { id: 'bounce', label: '活泼跳跃', motion: 'ba-act-jump', sfx: 'sparkle' },
  { id: 'shake', label: '抖动强调', motion: 'ba-act-shake', sfx: 'surprised' },
  { id: 'pulse', label: '柔和微光', motion: 'ba-act-nod', sfx: 'think' },
];

export const CUSTOM_FX_SFX_OPTIONS = [
  { id: 'auto', label: '跟随动效默认音' },
  { id: 'none', label: '静音（无音效）' },
  { id: 'custom', label: '自定义音频文件' },
  { id: 'happy', label: '内置 · 轻快音符' },
  { id: 'shy', label: '内置 · 柔粉心动' },
  { id: 'surprised', label: '内置 · 惊喜叮咚' },
  { id: 'think', label: '内置 · 歪头思考' },
  { id: 'angry', label: '内置 · 鼓腮生气' },
  { id: 'sad', label: '内置 · 轻柔水滴' },
  { id: 'sweat', label: '内置 · 汗颜叹气' },
  { id: 'sparkle', label: '内置 · 闪耀星光' },
];

const BA_EMOTION_KEYWORDS = [
  { key: 'happy', re: /happy|joy|smile|laugh|glad|开心|高兴|笑|喜|乐|兴奋|雀跃/i },
  { key: 'shy', re: /shy|blush|love|embarrass|害羞|脸红|娇|心动|喜欢|不好意思|委婉/i },
  { key: 'surprised', re: /surprised|shock|wow|惊|吓|震惊|诶|懵|意外/i },
  { key: 'think', re: /think|wonder|hmm|question|思考|困惑|疑惑|沉思|发呆|好奇/i },
  { key: 'angry', re: /angry|mad|annoy|pout|生气|怒|气鼓鼓|恼|烦|不满|炸毛/i },
  { key: 'sad', re: /sad|cry|tear|depress|down|难过|伤心|委屈|哭|失落|低落/i },
  { key: 'sweat', re: /sweat|awkward|speechless|汗|无语|尴尬|无奈|叹气/i },
  { key: 'sparkle', re: /sparkle|star|expect|shine|期待|闪亮|崇拜|星星眼/i },
];

export function resolveBaStyle(emoId = '', emoLabel = '') {
  const probe = `${emoId} ${emoLabel}`;
  for (const item of BA_EMOTION_KEYWORDS) {
    if (item.re.test(probe)) return item.key;
  }
  return 'neutral';
}

// 碧蓝档案经典角色头顶情绪气泡 SVG 模板
const BA_BUBBLE_SVG = {
  happy: `
    <div class="ba-bubble ba-b-happy" aria-hidden="true">
      <svg viewBox="0 0 88 80" width="76" height="68" fill="none">
        <g class="ba-note-1">
          <path d="M28 54V22l20-6v28" stroke="#FFD166" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
          <ellipse cx="22" cy="54" rx="8" ry="6" transform="rotate(-18 22 54)" fill="#FFD166" stroke="#232B42" stroke-width="2.4"/>
          <ellipse cx="42" cy="46" rx="8" ry="6" transform="rotate(-18 42 46)" fill="#FFD166" stroke="#232B42" stroke-width="2.4"/>
        </g>
        <path class="ba-star-1" d="M68 14l3 8 8 3-8 3-3 8-3-8-8-3 8-3 3-8z" fill="#FFF3B0" stroke="#E89E24" stroke-width="1.6"/>
        <circle class="ba-dot-1" cx="72" cy="46" r="3.5" fill="#FFDF85"/>
      </svg>
    </div>`,
  shy: `
    <div class="ba-bubble ba-b-shy" aria-hidden="true">
      <svg viewBox="0 0 88 80" width="76" height="68" fill="none">
        <path class="ba-heart-main" d="M40 60C40 60 16 44 16 28c0-8.5 6.8-14 14-14 5.2 0 8.5 3.1 10 6.4 1.5-3.3 4.8-6.4 10-6.4 7.2 0 14 5.5 14 14 0 16-24 32-24 32z" fill="#FF8FB3" stroke="#FFFFFF" stroke-width="3.2" stroke-linejoin="round"/>
        <path class="ba-heart-mini" d="M69 30c0 0-9-5.8-9-11.8 0-3.2 2.5-5.2 5.2-5.2 1.9 0 3.2 1.2 3.8 2.4.6-1.2 1.9-2.4 3.8-2.4 2.7 0 5.2 2 5.2 5.2 0 6-9 11.8-9 11.8z" fill="#FFC4D8" stroke="#FFFFFF" stroke-width="2"/>
      </svg>
    </div>`,
  surprised: `
    <div class="ba-bubble ba-b-surprised" aria-hidden="true">
      <svg viewBox="0 0 88 84" width="76" height="72" fill="none">
        <path d="M18 28L8 20M70 28L80 20M44 12V3" stroke="#FFE066" stroke-width="4" stroke-linecap="round"/>
        <rect x="36" y="18" width="16" height="36" rx="8" fill="#FFD43B" stroke="#242C44" stroke-width="3"/>
        <circle cx="44" cy="67" r="7.5" fill="#FFD43B" stroke="#242C44" stroke-width="3"/>
      </svg>
    </div>`,
  think: `
    <div class="ba-bubble ba-b-think" aria-hidden="true">
      <svg viewBox="0 0 88 84" width="76" height="72" fill="none">
        <path d="M29 31c0-9.5 7.2-15.5 16.2-15.5 8.8 0 15.3 5.2 15.3 13 0 6.5-3.8 10.2-9.2 13.1-3.9 2.1-5.8 4.1-5.8 8.4v2" stroke="#90D5FF" stroke-width="9" stroke-linecap="round"/>
        <path d="M29 31c0-9.5 7.2-15.5 16.2-15.5 8.8 0 15.3 5.2 15.3 13 0 6.5-3.8 10.2-9.2 13.1-3.9 2.1-5.8 4.1-5.8 8.4v2" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round"/>
        <circle cx="45.5" cy="67" r="6" fill="#90D5FF" stroke="#FFFFFF" stroke-width="2.6"/>
      </svg>
    </div>`,
  angry: `
    <div class="ba-bubble ba-b-angry" aria-hidden="true">
      <svg viewBox="0 0 84 84" width="72" height="72" fill="none">
        <path d="M34 14v14c0 4-3 7-7 7H13" stroke="#FF5E78" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M50 14v14c0 4 3 7 7 7h14" stroke="#FF5E78" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M34 70V56c0-4-3-7-7-7H13" stroke="#FF5E78" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M50 70V56c0-4 3-7 7-7h14" stroke="#FF5E78" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
    </div>`,
  sad: `
    <div class="ba-bubble ba-b-sad" aria-hidden="true">
      <svg viewBox="0 0 80 84" width="68" height="72" fill="none">
        <path d="M40 12C40 12 19 39 19 54a21 21 0 0 0 42 0c0-15-21-42-21-42z" fill="#7CC4FA" stroke="#FFFFFF" stroke-width="3.2"/>
        <path d="M31 53c0 5.5 3.6 9.6 8.5 10.6" stroke="#E8F6FF" stroke-width="3.2" stroke-linecap="round"/>
      </svg>
    </div>`,
  sweat: `
    <div class="ba-bubble ba-b-sweat" aria-hidden="true">
      <svg viewBox="0 0 88 84" width="74" height="70" fill="none">
        <line x1="20" y1="16" x2="20" y2="50" stroke="#7B8BA8" stroke-width="4.5" stroke-linecap="round"/>
        <line x1="32" y1="12" x2="32" y2="56" stroke="#7B8BA8" stroke-width="4.5" stroke-linecap="round"/>
        <line x1="44" y1="18" x2="44" y2="48" stroke="#7B8BA8" stroke-width="4.5" stroke-linecap="round"/>
        <path d="M64 26c0 0-10 15-10 23a10 10 0 0 0 20 0c0-8-10-23-10-23z" fill="#89D4FF" stroke="#FFFFFF" stroke-width="2.4"/>
      </svg>
    </div>`,
  sparkle: `
    <div class="ba-bubble ba-b-sparkle" aria-hidden="true">
      <svg viewBox="0 0 92 82" width="78" height="70" fill="none">
        <path class="ba-star-1" d="M36 10l6 18 18 6-18 6-6 18-6-18-18-6 18-6 6-18z" fill="#FFE680" stroke="#FFFFFF" stroke-width="2.4" stroke-linejoin="round"/>
        <path class="ba-star-2" d="M68 40l3.5 10.5L82 54l-10.5 3.5L68 68l-3.5-10.5L54 54l10.5-3.5L68 40z" fill="#B8E1FF" stroke="#FFFFFF" stroke-width="2" stroke-linejoin="round"/>
      </svg>
    </div>`,
};

export function getBuiltinFxSvg(fxId) {
  return BA_BUBBLE_SVG[fxId] || '';
}

const BA_MOTION_MAP = {
  happy: 'ba-act-hop',
  shy: 'ba-act-shy',
  surprised: 'ba-act-jump',
  think: 'ba-act-tilt',
  angry: 'ba-act-shake',
  sad: 'ba-act-droop',
  sweat: 'ba-act-droop',
  sparkle: 'ba-act-hop',
  neutral: 'ba-act-nod',
};

const ALL_MOTION_CLASSES = [...new Set(Object.values(BA_MOTION_MAP))];

let baAudioCtx = null;
function getBaAudioCtx() {
  if (!baAudioCtx) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (Ctx) baAudioCtx = new Ctx();
  }
  if (baAudioCtx && baAudioCtx.state === 'suspended') {
    baAudioCtx.resume().catch(() => {});
  }
  return baAudioCtx;
}

let baFxMasterVolume = 0.85;

export function setBaFxVolume(vol) {
  const n = Number(vol);
  baFxMasterVolume = Number.isFinite(n) ? Math.max(0, Math.min(1, n)) : 0.85;
}

export function getBaFxVolume() {
  return baFxMasterVolume;
}

// 柔和马林巴 / 钟琴 / 水滴风现代二次元合成音色（无刺耳 8bit 锯齿/方波）
function playSoftBellNote(ctx, freq, startOffset, duration, peakGain = 0.08, endFreq = null, wave = 'sine') {
  const effGain = peakGain * baFxMasterVolume;
  if (effGain <= 0.0005) return;
  const now = ctx.currentTime + startOffset;
  const osc = ctx.createOscillator();
  const overtone = ctx.createOscillator();
  const gain = ctx.createGain();
  const overGain = ctx.createGain();
  const filter = ctx.createBiquadFilter();

  filter.type = 'lowpass';
  filter.frequency.setValueAtTime(3400, now);

  osc.type = wave;
  osc.frequency.setValueAtTime(freq, now);
  if (endFreq) {
    osc.frequency.exponentialRampToValueAtTime(endFreq, now + duration * 0.72);
  }

  overtone.type = 'triangle';
  overtone.frequency.setValueAtTime(freq * 2, now);
  if (endFreq) {
    overtone.frequency.exponentialRampToValueAtTime(endFreq * 2, now + duration * 0.72);
  }

  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.linearRampToValueAtTime(effGain, now + 0.012);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);

  overGain.gain.setValueAtTime(0.0001, now);
  overGain.gain.linearRampToValueAtTime(effGain * 0.22, now + 0.009);
  overGain.gain.exponentialRampToValueAtTime(0.0001, now + duration * 0.55);

  osc.connect(gain);
  overtone.connect(overGain);
  gain.connect(filter);
  overGain.connect(filter);
  filter.connect(ctx.destination);

  osc.start(now);
  overtone.start(now);
  osc.stop(now + duration + 0.03);
  overtone.stop(now + duration + 0.03);
}

export function playBaEmotionSfx(style, enabled = true) {
  if (!enabled) return;
  const ctx = getBaAudioCtx();
  if (!ctx) return;

  switch (style) {
    case 'happy':
    case 'sparkle':
      playSoftBellNote(ctx, 1046.5, 0.0, 0.16, 0.075);
      playSoftBellNote(ctx, 1318.5, 0.065, 0.18, 0.08);
      playSoftBellNote(ctx, 1568.0, 0.135, 0.28, 0.09);
      break;
    case 'shy':
      playSoftBellNote(ctx, 659.25, 0.0, 0.2, 0.065, 783.99);
      playSoftBellNote(ctx, 987.77, 0.095, 0.3, 0.07);
      break;
    case 'surprised':
      playSoftBellNote(ctx, 622.25, 0.0, 0.14, 0.095, 1174.66, 'triangle');
      playSoftBellNote(ctx, 1396.9, 0.07, 0.18, 0.065);
      break;
    case 'think':
      playSoftBellNote(ctx, 783.99, 0.0, 0.15, 0.065, 739.99);
      playSoftBellNote(ctx, 880.0, 0.105, 0.22, 0.06, 987.77);
      break;
    case 'angry':
      playSoftBellNote(ctx, 311.13, 0.0, 0.12, 0.09, 233.08, 'triangle');
      playSoftBellNote(ctx, 277.18, 0.095, 0.15, 0.085, 196.0, 'triangle');
      break;
    case 'sad':
    case 'sweat':
      playSoftBellNote(ctx, 659.25, 0.0, 0.22, 0.055, 587.33);
      playSoftBellNote(ctx, 523.25, 0.12, 0.32, 0.05, 466.16);
      break;
    case 'outfit':
      // 轻柔布料换装风铃音
      playSoftBellNote(ctx, 740.0, 0.0, 0.14, 0.05, 987.77);
      playSoftBellNote(ctx, 1174.66, 0.07, 0.22, 0.06, 1318.5);
      break;
    case 'enter':
      playSoftBellNote(ctx, 587.33, 0.0, 0.16, 0.055, 880.0);
      playSoftBellNote(ctx, 1174.66, 0.075, 0.24, 0.06);
      break;
    case 'leave':
      playSoftBellNote(ctx, 880.0, 0.0, 0.16, 0.05, 587.33);
      playSoftBellNote(ctx, 493.88, 0.08, 0.22, 0.045);
      break;
    case 'page':
      playSoftBellNote(ctx, 840.0, 0.0, 0.08, 0.042, 960.0);
      break;
    default:
      break;
  }
}

let currentCustomFxAudio = null;

export function playCustomAudioSfx(url, enabled = true) {
  if (!enabled || !url || baFxMasterVolume <= 0.001) return false;
  try {
    if (currentCustomFxAudio) {
      currentCustomFxAudio.pause();
      currentCustomFxAudio.currentTime = 0;
      currentCustomFxAudio = null;
    }
    const audio = new Audio(url);
    audio.volume = Math.max(0, Math.min(1, 0.78 * baFxMasterVolume));
    currentCustomFxAudio = audio;
    audio.play().catch(() => {});
    return true;
  } catch {
    return false;
  }
}

export function playCustomFxSound(customItem, enabled = true) {
  if (!enabled || !customItem) return;
  const mode = String(customItem.sfxMode || 'auto').trim().toLowerCase();
  if (mode === 'none' || mode === 'off') return;
  if (mode === 'custom' && customItem.sfxUrl) {
    playCustomAudioSfx(customItem.sfxUrl, true);
    return;
  }
  if (mode !== 'auto' && mode !== 'custom') {
    playBaEmotionSfx(mode, true);
    return;
  }
  if (customItem.sfxUrl && mode === 'auto') {
    playCustomAudioSfx(customItem.sfxUrl, true);
    return;
  }
  const animMeta = CUSTOM_FX_ANIMATIONS.find((a) => a.id === customItem.anim) || CUSTOM_FX_ANIMATIONS[0];
  if (animMeta?.sfx) playBaEmotionSfx(animMeta.sfx, true);
}

export function previewFxSfx(fxIdOrObj, customFxList = [], enabled = true) {
  if (!enabled || !fxIdOrObj) return;
  if (typeof fxIdOrObj === 'object') {
    playCustomFxSound(fxIdOrObj, true);
    return;
  }
  const key = String(fxIdOrObj).trim();
  if (!key || key === 'auto' || key === 'none') return;
  const customList = Array.isArray(customFxList) ? customFxList : [];
  const customMatch = customList.find((c) => c && (c.id === key || c.id.toLowerCase() === key.toLowerCase()));
  if (customMatch) {
    playCustomFxSound(customMatch, true);
    return;
  }
  playBaEmotionSfx(key, true);
}

function escapeAttr(str) {
  return String(str || '').replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

/**
 * 在指定角色立绘容器上触发情绪演出（支持 AI 显式 fxId、情绪绑定 boundFxId、无特效 none、以及用户导入的自定义动图/贴纸特效）
 */
export function triggerBaEmotionEffect(
  actorEl,
  emoId,
  emoLabel = '',
  { playSfx = true, showBubble = true, fxId = '', boundFxId = 'auto', customFxList = [] } = {}
) {
  if (!actorEl) return;

  // 决定最终要播放的特效：
  // 优先级：1. AI/调用方显式指定的 fxId（'none' 表示明确不播特效）
  //        2. 情绪上用户手动绑定的 boundFxId（'none' | 内置id | 自定义id；'auto' 则回退关键词匹配）
  //        3. 兜底根据 emoId/emoLabel 推断（neutral 默认不弹气泡）
  let resolvedFx = '';
  const explicit = String(fxId || '').trim().toLowerCase();
  const bound = String(boundFxId || 'auto').trim();

  if (explicit === 'none' || explicit === 'off' || explicit === '无') {
    resolvedFx = 'none';
  } else if (explicit) {
    resolvedFx = explicit;
  } else if (bound && bound !== 'auto') {
    resolvedFx = bound;
  } else {
    const inferred = resolveBaStyle(emoId, emoLabel);
    resolvedFx = inferred === 'neutral' ? 'none' : inferred;
  }

  const customList = Array.isArray(customFxList) ? customFxList : [];
  const customMatch = resolvedFx !== 'none'
    ? customList.find((c) => c && (c.id === resolvedFx || c.id.toLowerCase() === resolvedFx.toLowerCase() || (c.name || '').toLowerCase() === resolvedFx.toLowerCase()))
    : null;

  const builtinMatch = (!customMatch && resolvedFx !== 'none')
    ? (BUILTIN_FX_CATALOG.find((b) => b.id === resolvedFx || b.name === resolvedFx) || null)
    : null;

  const fallbackStyle = resolveBaStyle(emoId, emoLabel);
  let motionCls = BA_MOTION_MAP[fallbackStyle] || 'ba-act-nod';
  let sfxKey = '';

  if (customMatch) {
    const animMeta = CUSTOM_FX_ANIMATIONS.find((a) => a.id === customMatch.anim) || CUSTOM_FX_ANIMATIONS[0];
    motionCls = animMeta.motion;
    sfxKey = animMeta.sfx;
  } else if (builtinMatch) {
    motionCls = builtinMatch.motion;
    sfxKey = builtinMatch.sfx;
  } else if (resolvedFx === 'none') {
    motionCls = 'ba-act-nod';
    sfxKey = '';
  } else {
    motionCls = BA_MOTION_MAP[fallbackStyle] || 'ba-act-nod';
    sfxKey = fallbackStyle !== 'neutral' ? fallbackStyle : '';
  }

  // 1) 立绘弹性动画
  const animTarget = actorEl.querySelector('.actor-motion-box') || actorEl;
  animTarget.classList.remove(...ALL_MOTION_CLASSES);
  void animTarget.offsetWidth;
  animTarget.classList.add(motionCls);
  clearTimeout(animTarget._baMotionTimer);
  animTarget._baMotionTimer = setTimeout(() => {
    animTarget.classList.remove(motionCls);
  }, 720);

  // 2) 头顶情绪气泡（仅在 resolvedFx !== 'none' 且命中内置或自定义特效时弹出）
  const anchor = actorEl.querySelector('.ba-fx-anchor') || actorEl;
  anchor.querySelectorAll('.ba-bubble').forEach((n) => n.remove());

  if (showBubble && resolvedFx !== 'none') {
    let bubbleEl = null;
    if (customMatch && customMatch.dataUrl) {
      const animClass = `ba-custom-anim-${customMatch.anim || 'pop'}`;
      const holder = document.createElement('div');
      holder.innerHTML = `<div class="ba-bubble ba-b-custom ${animClass}" aria-hidden="true"><img class="ba-custom-fx-img" src="${escapeAttr(customMatch.dataUrl)}" alt="${escapeAttr(customMatch.name || 'fx')}" /></div>`;
      bubbleEl = holder.firstElementChild;
    } else if (builtinMatch && BA_BUBBLE_SVG[builtinMatch.id]) {
      const holder = document.createElement('div');
      holder.innerHTML = BA_BUBBLE_SVG[builtinMatch.id].trim();
      bubbleEl = holder.firstElementChild;
    }

    if (bubbleEl) {
      anchor.appendChild(bubbleEl);
      setTimeout(() => {
        bubbleEl.classList.add('ba-out');
        setTimeout(() => bubbleEl.remove(), 340);
      }, 1550);
    }
  }

  // 3) 现代二次元柔和情绪音效（支持自定义贴纸绑定自定义音频/预设音/静音）
  if (playSfx && resolvedFx !== 'none') {
    if (customMatch) {
      playCustomFxSound(customMatch, true);
    } else if (sfxKey) {
      playBaEmotionSfx(sfxKey, true);
    }
  }
}
