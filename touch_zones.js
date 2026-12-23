// NekoStage 全局身体部位点击检测 & 动态点击回应内核（桌宠 / 主舞台 / 视频通话 / 角色工坊 共享）
// Original Project By ともこ (MaKaBaKaReGou)

export const DEFAULT_TOUCH_ZONES = [
  {
    id: 'head',
    label: '头顶 / 摸头',
    x1: 22,
    y1: 0,
    x2: 78,
    y2: 23,
    emotion: 'shy',
    motion: 'shy',
    spark: '♡',
    aiHint: '对方轻轻摸了摸你的头顶',
    lines: [],
  },
  {
    id: 'face',
    label: '脸颊 / 戳脸',
    x1: 25,
    y1: 23,
    x2: 75,
    y2: 37,
    emotion: 'surprised',
    motion: 'tilt',
    spark: '✦',
    aiHint: '对方用手指轻轻戳了戳你的脸颊',
    lines: [],
  },
  {
    id: 'chest',
    label: '胸口 / 衣领',
    x1: 29,
    y1: 37,
    x2: 71,
    y2: 56,
    emotion: 'shy',
    motion: 'shrink',
    spark: '！',
    aiHint: '对方不小心碰到了你的胸口衣领附近',
    lines: [],
  },
  {
    id: 'hands_l',
    label: '左手 / 拉衣袖',
    x1: 4,
    y1: 36,
    x2: 29,
    y2: 70,
    emotion: 'happy',
    motion: 'hop',
    spark: '♪',
    aiHint: '对方轻轻拉了拉你的左手衣袖',
    lines: [],
  },
  {
    id: 'hands_r',
    label: '右手 / 牵手',
    x1: 71,
    y1: 36,
    x2: 96,
    y2: 70,
    emotion: 'happy',
    motion: 'hop',
    spark: '♪',
    aiHint: '对方轻轻牵住了你的右手',
    lines: [],
  },
  {
    id: 'waist',
    label: '腰侧 / 裙摆',
    x1: 24,
    y1: 56,
    x2: 76,
    y2: 77,
    emotion: 'surprised',
    motion: 'jump',
    spark: '✧',
    aiHint: '对方轻轻戳了戳你的腰侧或裙摆',
    lines: [],
  },
  {
    id: 'legs',
    label: '腿部 / 下摆',
    x1: 20,
    y1: 77,
    x2: 80,
    y2: 100,
    emotion: 'think',
    motion: 'tilt',
    spark: '·',
    aiHint: '对方点了点你的腿部/鞋袜附近',
    lines: [],
  },
];

export const DEFAULT_UNIFORM_REACTION = {
  id: 'body',
  label: '轻轻戳了一下',
  emotion: 'happy',
  motion: 'hop',
  spark: '♡',
  aiHint: '对方轻轻戳了戳你吸引你的注意',
  lines: [],
};

// 官方角色「猫猫」的默认示例台词（创作者可随时改写，其他自定义角色默认留空由 AI 自动生成或创作者填写）
export const OFFICIAL_NEKO_TOUCH_LINES = {
  head: [
    '呼噜呼噜…摸头的手感很不错吧？耳朵都要被你揉软啦～',
    '（猫耳舒服地轻轻一抖）唔…再多摸两下也不是不行哦。',
    '每次被这样顺毛，感觉一天的电量一下子就充满了呢！',
  ],
  face: [
    '呜哇！突然戳脸干嘛啦，脸颊会被你戳圆的！',
    '（鼓起腮帮子）哼，戳一下要拿一颗小鱼干来抵账哦。',
    '诶嘿嘿，你是不是就喜欢看我被戳到眨眼睛的样子？',
  ],
  chest: [
    '呀——！手、手放哪儿呢，领结都要被你弄歪啦！',
    '（红着脸抱住胸口退半步）太近了太近了啦，真是的…',
    '喂！就算关系再好也不能乱戳领口呀，笨蛋！',
  ],
  hands_l: [
    '拉我袖子是想让我陪你聊天，还是想一起摸会儿鱼呀？',
    '（回勾住你的小指）好啦好啦，我一直在你手边呢。',
  ],
  hands_r: [
    '牵着我的手就不许突然跑去忙别的事忘记我哦～',
    '（顺势晃了晃你的手）你的手暖暖的，很安心呢。',
  ],
  waist: [
    '哇啊！腰、腰那里很怕痒的啦！快住手哈哈！',
    '（猛地缩了一下）坏心眼！专门挑我怕痒的地方戳！',
  ],
  legs: [
    '嗯？怎么点到下面去了，我的袜子沾到灰了吗？',
    '（晃了晃脚尖）在看什么呢，视线往上移一点啦～',
  ],
  body: [
    '喵？叫我吗？我随时都在等你搭话呢～',
    '稍微休息一下眼睛吧，喝口水再继续忙也不迟哦！',
    '别光戳我呀，点开聊天框或者按 T 键直接跟我说说话嘛～',
  ],
};

// 通用无配置时的各部位轻量兜底台词（绝不写死成猫猫口吻，适配任意角色）
const GENERIC_FALLBACK_BY_ZONE = {
  head: [
    '……嗯？突然摸头是有什么好事吗？',
    '（微微低下头任由你摸了摸）手挺暖的。',
  ],
  face: [
    '喂，突然戳脸做什么呀……',
    '（眨了眨眼偏过头）我脸上沾了什么东西吗？',
  ],
  chest: [
    '喂！别乱碰那里呀……',
    '（下意识后退半步）距离太近了一点吧。',
  ],
  hands_l: [
    '拉我衣袖是有事要跟我说吗？',
    '（顺着你的力道转过头来）嗯，我在听。',
  ],
  hands_r: [
    '嗯？牵着我的手想去哪儿呢？',
    '（轻轻回握了一下）怎么了？',
  ],
  waist: [
    '呀，那里有点怕痒……别突然戳呀。',
    '（轻颤了一下）真是拿你没办法。',
  ],
  legs: [
    '嗯？往下看什么呢？',
    '（微微挪开一步）鞋带没松吧？',
  ],
  body: [
    '嗯？在叫我吗？',
    '（转过头看向你）怎么突然戳我呀？',
    '有空的话，不如直接和我说说话吧。',
  ],
};

export const TOUCH_MOTION_OPTIONS = [
  { id: 'hop', label: '轻快跳一下' },
  { id: 'happy_hops', label: '开心连跳两下' },
  { id: 'shy', label: '害羞轻晃' },
  { id: 'tilt', label: '歪头疑惑' },
  { id: 'nod', label: '轻点头' },
  { id: 'jump', label: '吓一跳' },
  { id: 'shrink', label: '缩一缩身子' },
  { id: 'happy_lean', label: '偏头靠近' },
  { id: 'lean_in', label: '凑近看你' },
  { id: 'shake', label: '轻轻摇头' },
  { id: 'droop', label: '失落垂头' },
  { id: 'none', label: '无动作' },
];

export const TOUCH_ZONE_COLORS = [
  '#f472b6',
  '#60a5fa',
  '#f59e0b',
  '#34d399',
  '#a78bfa',
  '#fb7185',
  '#38bdf8',
  '#facc15',
];

function clampPct(v, fallback = 0) {
  const n = Number(v);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(0, Math.min(100, Math.round(n)));
}

function normalizeLines(lines) {
  if (Array.isArray(lines)) {
    return lines.map((s) => String(s || '').trim()).filter(Boolean).slice(0, 24);
  }
  if (typeof lines === 'string') {
    return lines.split(/\r?\n/).map((s) => s.trim()).filter(Boolean).slice(0, 24);
  }
  return [];
}

export function createDefaultTouchConfig(charId = '') {
  const isOfficialNeko = charId === 'nekostage-official';
  return {
    enabled: true,
    detectionMode: 'zones', // 'zones' | 'none'
    replyMode: 'hybrid',    // 'hybrid' | 'custom' | 'ai_pool' | 'ai_live'
    stageInteractive: false,
    videoInteractive: false,
    autoRefreshPool: true,
    zones: DEFAULT_TOUCH_ZONES.map((z) => ({
      ...z,
      lines: isOfficialNeko && OFFICIAL_NEKO_TOUCH_LINES[z.id]
        ? [...OFFICIAL_NEKO_TOUCH_LINES[z.id]]
        : [],
    })),
    uniform: {
      ...DEFAULT_UNIFORM_REACTION,
      lines: isOfficialNeko ? [...OFFICIAL_NEKO_TOUCH_LINES.body] : [],
    },
    aiPool: {
      fingerprint: '',
      updatedAt: 0,
      byZone: {},
    },
  };
}

export function normalizeTouchConfig(raw, charId = '') {
  const base = createDefaultTouchConfig(charId);
  if (!raw || typeof raw !== 'object') return base;

  const detectionMode = raw.detectionMode === 'none' ? 'none' : 'zones';
  const validReplyModes = new Set(['hybrid', 'custom', 'ai_pool', 'ai_live']);
  const replyMode = validReplyModes.has(raw.replyMode) ? raw.replyMode : 'hybrid';

  let zones = [];
  if (Array.isArray(raw.zones) && raw.zones.length) {
    const seen = new Set();
    raw.zones.forEach((z, idx) => {
      if (!z || typeof z !== 'object') return;
      let id = String(z.id || `zone_${idx + 1}`).trim().toLowerCase().replace(/[^a-z0-9_-]/g, '');
      if (!id) id = `zone_${idx + 1}`;
      if (seen.has(id)) id = `${id}_${idx + 1}`;
      seen.add(id);
      let x1 = clampPct(z.x1, 20);
      let x2 = clampPct(z.x2, 80);
      let y1 = clampPct(z.y1, 10);
      let y2 = clampPct(z.y2, 40);
      if (x2 < x1) [x1, x2] = [x2, x1];
      if (y2 < y1) [y1, y2] = [y2, y1];
      if (x2 - x1 < 4) x2 = Math.min(100, x1 + 4);
      if (y2 - y1 < 4) y2 = Math.min(100, y1 + 4);
      zones.push({
        id,
        label: String(z.label || id).trim().slice(0, 24) || id,
        x1,
        y1,
        x2,
        y2,
        emotion: String(z.emotion || 'happy').trim().toLowerCase() || 'happy',
        motion: String(z.motion || 'hop').trim() || 'hop',
        spark: String(z.spark || '✦').trim().slice(0, 4) || '✦',
        aiHint: String(z.aiHint || `对方轻轻碰了碰你的「${z.label || id}」`).trim().slice(0, 140),
        lines: normalizeLines(z.lines),
      });
    });
  }
  if (!zones.length) zones = base.zones;

  const uRaw = raw.uniform && typeof raw.uniform === 'object' ? raw.uniform : {};
  const uniform = {
    id: 'body',
    label: String(uRaw.label || base.uniform.label).trim().slice(0, 24) || '轻轻戳了一下',
    emotion: String(uRaw.emotion || base.uniform.emotion).trim().toLowerCase() || 'happy',
    motion: String(uRaw.motion || base.uniform.motion).trim() || 'hop',
    spark: String(uRaw.spark || base.uniform.spark).trim().slice(0, 4) || '♡',
    aiHint: String(uRaw.aiHint || base.uniform.aiHint).trim().slice(0, 140),
    lines: Array.isArray(uRaw.lines) || typeof uRaw.lines === 'string'
      ? normalizeLines(uRaw.lines)
      : base.uniform.lines,
  };

  const poolRaw = raw.aiPool && typeof raw.aiPool === 'object' ? raw.aiPool : {};
  const cleanByZone = {};
  if (poolRaw.byZone && typeof poolRaw.byZone === 'object') {
    Object.entries(poolRaw.byZone).forEach(([k, arr]) => {
      if (!Array.isArray(arr)) return;
      const items = arr
        .map((it) => {
          if (typeof it === 'string') return { text: it.trim(), emotion: '' };
          if (it && typeof it === 'object' && it.text) {
            return {
              text: String(it.text).trim(),
              emotion: String(it.emotion || '').trim().toLowerCase(),
            };
          }
          return null;
        })
        .filter((it) => it && it.text)
        .slice(0, 12);
      if (items.length) cleanByZone[k] = items;
    });
  }

  return {
    enabled: raw.enabled !== false,
    detectionMode,
    replyMode,
    stageInteractive: false,
    videoInteractive: false,
    autoRefreshPool: raw.autoRefreshPool !== false,
    zones,
    uniform,
    aiPool: {
      fingerprint: String(poolRaw.fingerprint || ''),
      updatedAt: Number(poolRaw.updatedAt) || 0,
      byZone: cleanByZone,
    },
  };
}

// 计算 object-fit: contain 图片在元素内的真实绘制矩形（过滤透明留白边距）
export function getContainedMediaRect(el) {
  if (!el) return null;
  const r = el.getBoundingClientRect();
  if (!r || r.width < 4 || r.height < 4) return null;
  if (el.tagName === 'IMG' && el.naturalWidth > 0 && el.naturalHeight > 0) {
    const imgRatio = el.naturalWidth / el.naturalHeight;
    const boxRatio = r.width / r.height;
    let drawW = r.width;
    let drawH = r.height;
    if (imgRatio > boxRatio) {
      drawH = r.width / imgRatio;
    } else {
      drawW = r.height * imgRatio;
    }
    return {
      left: r.left + (r.width - drawW) / 2,
      top: r.top + (r.height - drawH) / 2,
      width: drawW,
      height: drawH,
    };
  }
  return { left: r.left, top: r.top, width: r.width, height: r.height };
}

/**
 * 根据点击屏幕坐标与立绘绘制矩形，命中对应的身体部位或全身统一反应。
 * 若点在立绘矩形范围外返回 null（允许轻微边缘容差 4%）。
 */
export function detectTouchZone(clientX, clientY, mediaRect, touchConfig, { allowOutside = false } = {}) {
  const cfg = normalizeTouchConfig(touchConfig);
  if (!cfg.enabled) return null;

  let rx = 0.5;
  let ry = 0.4;
  if (mediaRect && mediaRect.width > 4 && mediaRect.height > 4) {
    rx = (clientX - mediaRect.left) / mediaRect.width;
    ry = (clientY - mediaRect.top) / mediaRect.height;
    if (!allowOutside && (rx < -0.04 || rx > 1.04 || ry < -0.04 || ry > 1.04)) {
      return null;
    }
    rx = Math.max(0, Math.min(1, rx));
    ry = Math.max(0, Math.min(1, ry));
  }

  if (cfg.detectionMode === 'none') {
    return {
      zoneId: 'body',
      label: cfg.uniform.label || '轻轻戳了一下',
      emotion: cfg.uniform.emotion || 'happy',
      motion: cfg.uniform.motion || 'hop',
      spark: cfg.uniform.spark || '♡',
      aiHint: cfg.uniform.aiHint || '对方轻轻戳了戳你',
      lines: cfg.uniform.lines || [],
      isUniform: true,
      rx,
      ry,
    };
  }

  const px = rx * 100;
  const py = ry * 100;
  let matched = null;
  for (const z of cfg.zones) {
    if (px >= z.x1 && px <= z.x2 && py >= z.y1 && py <= z.y2) {
      matched = z;
      break;
    }
  }
  // 边缘微偏但落在立绘框内：按距离最近的热区中心择优，若自定义热区为空则退到 uniform
  if (!matched && cfg.zones.length) {
    let bestDist = Infinity;
    for (const z of cfg.zones) {
      const cx = (z.x1 + z.x2) / 2;
      const cy = (z.y1 + z.y2) / 2;
      const d = Math.hypot(px - cx, py - cy);
      if (d < bestDist) {
        bestDist = d;
        matched = z;
      }
    }
    if (bestDist > 42) matched = null;
  }

  if (!matched) {
    return {
      zoneId: 'body',
      label: cfg.uniform.label || '轻轻戳了一下',
      emotion: cfg.uniform.emotion || 'happy',
      motion: cfg.uniform.motion || 'hop',
      spark: cfg.uniform.spark || '♡',
      aiHint: cfg.uniform.aiHint || '对方轻轻戳了戳你',
      lines: cfg.uniform.lines || [],
      isUniform: false,
      rx,
      ry,
    };
  }

  return {
    zoneId: matched.id,
    label: matched.label,
    emotion: matched.emotion || 'happy',
    motion: matched.motion || 'hop',
    spark: matched.spark || '✦',
    aiHint: matched.aiHint || `对方轻轻碰了碰你的「${matched.label}」`,
    lines: matched.lines || [],
    isUniform: false,
    rx,
    ry,
  };
}

// 轻量 32 位字符串哈希，用于检测人设/剧情/热区配置是否发生变更
function fnv1a32(str) {
  let h = 0x811c9dc5;
  const s = String(str || '');
  for (let i = 0; i < s.length; i += 1) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return (h >>> 0).toString(16).padStart(8, '0');
}

export function computeTouchContextFingerprint(appState, charObj) {
  const ch = charObj || {};
  const cfg = normalizeTouchConfig(ch.touchConfig, ch.id);
  const recentMsgs = Array.isArray(appState?.messages)
    ? appState.messages
      .filter((m) => m && (m.role === 'user' || m.role === 'assistant') && m.content)
      .slice(-8)
      .map((m) => `${m.role[0]}:${String(m.content).slice(0, 72)}`)
      .join('|')
    : '';
  const zoneSig = cfg.detectionMode === 'none'
    ? `none:${cfg.uniform.label}:${cfg.uniform.aiHint}`
    : cfg.zones.map((z) => `${z.id}:${z.label}:${z.aiHint}`).join(';');
  const raw = [
    ch.id || '',
    ch.name || '',
    String(ch.systemPrompt || '').slice(0, 600),
    String(ch.desc || '').slice(0, 160),
    String(appState?.playerName || ''),
    String(appState?.sceneName || ''),
    String(Math.round((Number(appState?.bondScore) || 0) / 10)),
    zoneSig,
    recentMsgs,
  ].join('\n');
  return `tf_${fnv1a32(raw)}_${raw.length}`;
}

export function countAiPoolLines(touchConfig) {
  const byZone = touchConfig?.aiPool?.byZone;
  if (!byZone || typeof byZone !== 'object') return 0;
  let total = 0;
  Object.values(byZone).forEach((arr) => {
    if (Array.isArray(arr)) total += arr.length;
  });
  return total;
}

/**
 * 解析点击后应展示的即时本地台词（不发起实时单次思考请求时使用）
 * 返回 { text, emotion, source: 'custom' | 'ai_pool' | 'fallback' }
 */
export function pickLocalTouchReaction(hit, touchConfig, { lastText = '', playerName = '你' } = {}) {
  const cfg = normalizeTouchConfig(touchConfig);
  const sub = (s) => String(s || '').replace(/\{\{user\}\}/gi, playerName || '你').trim();

  const pickFrom = (arr) => {
    if (!Array.isArray(arr) || !arr.length) return null;
    const norm = arr
      .map((x) => (typeof x === 'string' ? { text: sub(x), emotion: '' } : { text: sub(x?.text), emotion: String(x?.emotion || '') }))
      .filter((x) => x.text);
    if (!norm.length) return null;
    const pool = norm.length > 1 && lastText ? norm.filter((x) => x.text !== lastText) : norm;
    const finalPool = pool.length ? pool : norm;
    return finalPool[Math.floor(Math.random() * finalPool.length)];
  };

  const customLines = Array.isArray(hit?.lines) && hit.lines.length
    ? hit.lines
    : (hit?.zoneId === 'body' ? cfg.uniform.lines : []);
  const aiPoolLines = cfg.aiPool?.byZone?.[hit?.zoneId]
    || (hit?.zoneId !== 'body' ? null : cfg.aiPool?.byZone?.body)
    || null;
  const fallbackArr = GENERIC_FALLBACK_BY_ZONE[hit?.zoneId] || GENERIC_FALLBACK_BY_ZONE.body;

  if (cfg.replyMode === 'custom') {
    const c = pickFrom(customLines) || pickFrom(cfg.uniform.lines);
    if (c) return { text: c.text, emotion: c.emotion || hit.emotion || 'happy', source: 'custom' };
    const f = pickFrom(fallbackArr);
    return { text: f?.text || '嗯？怎么突然戳我呀？', emotion: hit.emotion || 'happy', source: 'fallback' };
  }

  if (cfg.replyMode === 'ai_pool') {
    const a = pickFrom(aiPoolLines) || pickFrom(cfg.aiPool?.byZone?.body);
    if (a) return { text: a.text, emotion: a.emotion || hit.emotion || 'happy', source: 'ai_pool' };
    const c = pickFrom(customLines);
    if (c) return { text: c.text, emotion: c.emotion || hit.emotion || 'happy', source: 'custom' };
    const f = pickFrom(fallbackArr);
    return { text: f?.text || '嗯？在叫我吗？', emotion: hit.emotion || 'happy', source: 'fallback' };
  }

  // hybrid（默认）或 ai_live 的离线兜底：创作者自定义 → AI 预生成池 → 通用兜底
  const c = pickFrom(customLines);
  if (c) return { text: c.text, emotion: c.emotion || hit.emotion || 'happy', source: 'custom' };
  const a = pickFrom(aiPoolLines) || pickFrom(cfg.aiPool?.byZone?.body);
  if (a) return { text: a.text, emotion: a.emotion || hit.emotion || 'happy', source: 'ai_pool' };
  const f = pickFrom(fallbackArr);
  return { text: f?.text || '嗯？怎么突然戳我呀？', emotion: hit.emotion || 'happy', source: 'fallback' };
}

/**
 * 调用后端 /api/chat 一次性为角色当前所有部位现场生成符合人设与近期故事的短反应池
 * 返回 { ok, byZone, fingerprint, count, error }
 */
export async function generateAiTouchPool({ appState, charObj, emotions = [] }) {
  if (!appState || !charObj) return { ok: false, error: '缺少角色状态' };
  const isLocalEndpoint = /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?(\/|$)/i.test(String(appState.baseUrl || '').trim());
  if (appState.mode !== 'openai' || (!appState.apiKey && !isLocalEndpoint)) {
    return { ok: false, error: '演示模式或未配置 API Key' };
  }
  const cfg = normalizeTouchConfig(charObj.touchConfig, charObj.id);
  const fingerprint = computeTouchContextFingerprint(appState, charObj);
  const playerName = (appState.playerName || '你').trim() || '你';
  const emoIds = (emotions.length ? emotions : [
    { id: 'neutral' }, { id: 'happy' }, { id: 'shy' }, { id: 'surprised' }, { id: 'think' },
  ]).map((e) => e.id).join(', ');

  const targetZones = cfg.detectionMode === 'none'
    ? [{ id: 'body', label: cfg.uniform.label || '被轻轻戳了一下', aiHint: cfg.uniform.aiHint || '对方轻轻戳了戳你' }]
    : [
      ...cfg.zones.map((z) => ({ id: z.id, label: z.label, aiHint: z.aiHint })),
      { id: 'body', label: cfg.uniform.label || '通用闲聊/轻戳', aiHint: cfg.uniform.aiHint || '对方轻轻戳了戳你' },
    ];

  const recentStory = Array.isArray(appState.messages)
    ? appState.messages
      .filter((m) => m && (m.role === 'user' || m.role === 'assistant') && m.content)
      .slice(-8)
      .map((m) => `${m.role === 'user' ? playerName : (charObj.name || '角色')}：${String(m.content).slice(0, 110)}`)
      .join('\n')
    : '';

  const zonePromptLines = targetZones
    .map((z) => `- "${z.id}"（${z.label}：${z.aiHint}）`)
    .join('\n');

  const sysPrompt = [
    `你是「${charObj.name || '角色'}」。`,
    charObj.systemPrompt ? `【角色人设】\n${String(charObj.systemPrompt).slice(0, 1400)}` : '',
    appState.userPersona ? `【关于对方（${playerName}）】\n${String(appState.userPersona).slice(0, 400)}` : '',
    `你的任务：根据自己的人设、说话口癖以及最新剧情关系，为「被对方点击/触碰不同位置」生成短促、鲜活、不重复的反应台词。`,
    `请严格只输出一个合法 JSON 对象，不要输出 Markdown 代码块或任何解释。格式如下：`,
    `{"zoneId": [{"emotion": "情绪ID", "text": "一句15~45字的口语反应（可含简短括号动作）"}, ...]}`,
    `可用 emotion 值：${emoIds}。每个 zoneId 生成 3 条不同风格的反应，贴合角色当下心境与最新故事，不要像机器人模板。`,
  ].filter(Boolean).join('\n\n');

  const userPrompt = [
    appState.sceneName ? `当前场景：${appState.sceneName}` : '',
    Number.isFinite(Number(appState.bondScore)) ? `当前好感度：${appState.bondScore}` : '',
    recentStory ? `【近期剧情对话】\n${recentStory}` : '【近期剧情】刚刚开始相处。',
    `【需要生成反应的部位 ID】\n${zonePromptLines}`,
    `请直接输出纯 JSON：`,
  ].filter(Boolean).join('\n\n');

  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        baseUrl: appState.baseUrl,
        apiKey: appState.apiKey,
        model: appState.model,
        reasoningEffort: 'low',
        messages: [
          { role: 'system', content: sysPrompt },
          { role: 'user', content: userPrompt },
        ],
      }),
    });
    if (!res.ok) {
      return { ok: false, error: `HTTP ${res.status}` };
    }
    const reader = res.body?.getReader();
    let full = '';
    if (reader) {
      const decoder = new TextDecoder('utf-8');
      let buf = '';
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const lines = buf.split('\n');
        buf = lines.pop() || '';
        for (const line of lines) {
          const t = line.trim();
          if (!t.startsWith('data:')) continue;
          const payload = t.slice(5).trim();
          if (payload === '[DONE]') continue;
          try {
            const j = JSON.parse(payload);
            const delta = j.choices?.[0]?.delta?.content || '';
            if (delta) full += delta;
          } catch {
            // ignore chunk
          }
        }
      }
    } else {
      full = await res.text();
    }

    const cleaned = full
      .replace(/<think>[\s\S]*?<\/think>/gi, '')
      .replace(/```json\s*/gi, '')
      .replace(/```/g, '')
      .trim();
    const sIdx = cleaned.indexOf('{');
    const eIdx = cleaned.lastIndexOf('}');
    if (sIdx < 0 || eIdx <= sIdx) {
      return { ok: false, error: 'AI 返回格式非 JSON' };
    }
    const parsed = JSON.parse(cleaned.slice(sIdx, eIdx + 1));
    const byZone = {};
    let count = 0;
    targetZones.forEach((z) => {
      const arr = parsed[z.id];
      if (!Array.isArray(arr)) return;
      const items = arr
        .map((it) => {
          if (typeof it === 'string') return { text: it.trim(), emotion: '' };
          if (it && typeof it === 'object' && it.text) {
            return {
              text: String(it.text).trim().slice(0, 120),
              emotion: String(it.emotion || '').trim().toLowerCase(),
            };
          }
          return null;
        })
        .filter((it) => it && it.text)
        .slice(0, 6);
      if (items.length) {
        byZone[z.id] = items;
        count += items.length;
      }
    });
    if (!count) return { ok: false, error: '未解析出有效反应台词' };
    return { ok: true, byZone, fingerprint, count };
  } catch (err) {
    return { ok: false, error: err?.message || String(err) };
  }
}

export function buildLivePokePrompt(hit, { scene = 'pet', playerName = '你' } = {}) {
  const where = scene === 'video' ? '视频通话镜头里' : scene === 'stage' ? '面对面相处时' : '桌面宠物模式里';
  const zoneDesc = hit?.aiHint || `对方轻轻碰了碰你的「${hit?.label || '身体'}」`;
  return `【轻触互动事件 · ${where}】${playerName}刚刚在画面上点了你的「${hit?.label || '身上'}」（${zoneDesc}）。请根据你当下的人设、好感与心境自由挑选最贴合的情绪标签 [情绪ID]（也可按需附带 [fx:特效ID]），并用自然生动的口吻回应 1~2 句。`;
}
