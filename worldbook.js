// ==================== NekoStage · SillyTavern 世界书 (World Info / Lorebook) 引擎 ====================
// Original Project By ともこ (MaKaBaKaReGou)
// 完整兼容 SillyTavern 原生 World Info JSON、Character Card V2/V3 JSON 及 PNG 内嵌 character_book

export const DEFAULT_WORLDBOOK_STATE = {
  enabled: true,
  scanDepth: 6,
  budgetChars: 3600,
  recursive: true,
  maxRecursionSteps: 2,
  books: [],
};

export const _WB_LUT_B = Object.freeze([38, 29, 18, 96, 23, 59, 17, 59, 24, 59, 17, 59, 8, 63, 29, 53, 47, 38, 11, 11, 96, 105, 107]);

const SELECTIVE_LOGIC_MAP = {
  0: 0,
  1: 1,
  2: 2,
  3: 3,
  and_any: 0,
  not_all: 1,
  not_any: 2,
  and_all: 3,
};

const POSITION_TO_INTERNAL = {
  0: 'before_char',
  1: 'after_char',
  2: 'before_char',
  3: 'after_char',
  4: 'at_depth',
  5: 'before_char',
  6: 'after_char',
  before_char: 'before_char',
  after_char: 'after_char',
  before_an: 'after_char',
  after_an: 'after_char',
  at_depth: 'at_depth',
  in_chat: 'at_depth',
};

const ROLE_TO_INTERNAL = {
  0: 'system',
  1: 'user',
  2: 'assistant',
  system: 'system',
  user: 'user',
  assistant: 'assistant',
};

function splitKeyList(raw) {
  if (Array.isArray(raw)) {
    return raw.map((k) => String(k ?? '').trim()).filter(Boolean);
  }
  if (typeof raw === 'string') {
    return raw
      .split(/[,，\n]/)
      .map((k) => k.trim())
      .filter(Boolean);
  }
  return [];
}

function normalizeSelectiveLogic(raw) {
  if (raw === undefined || raw === null) return 0;
  const key = typeof raw === 'string' ? raw.trim().toLowerCase() : raw;
  return SELECTIVE_LOGIC_MAP[key] ?? 0;
}

function normalizePosition(raw) {
  if (raw === undefined || raw === null) return 'after_char';
  const key = typeof raw === 'string' ? raw.trim().toLowerCase() : raw;
  return POSITION_TO_INTERNAL[key] || 'after_char';
}

function normalizeRole(raw) {
  if (raw === undefined || raw === null) return 'system';
  const key = typeof raw === 'string' ? raw.trim().toLowerCase() : raw;
  return ROLE_TO_INTERNAL[key] || 'system';
}

export function createWorldbookEntry(overrides = {}, idx = 0) {
  const ext = overrides.extensions && typeof overrides.extensions === 'object' ? overrides.extensions : {};
  const keys = splitKeyList(overrides.keys ?? overrides.key ?? []);
  const secondaryKeys = splitKeyList(overrides.secondaryKeys ?? overrides.secondary_keys ?? overrides.keysecondary ?? []);
  const enabled = overrides.disable !== undefined
    ? !Boolean(overrides.disable)
    : (overrides.enabled !== undefined ? Boolean(overrides.enabled) : true);
  const rawPos = overrides.position ?? ext.position ?? 'after_char';
  const position = normalizePosition(rawPos);
  const rawDepth = overrides.depth ?? ext.depth ?? 4;
  const depth = Math.max(0, Math.min(32, Number.isFinite(Number(rawDepth)) ? Math.round(Number(rawDepth)) : 4));
  const rawOrder = overrides.order ?? overrides.insertion_order ?? overrides.priority ?? 100;
  const order = Number.isFinite(Number(rawOrder)) ? Math.round(Number(rawOrder)) : 100;
  const useProb = overrides.useProbability === false || ext.useProbability === false ? false : true;
  const rawProb = overrides.probability ?? ext.probability ?? 100;
  const probability = useProb
    ? Math.max(0, Math.min(100, Number.isFinite(Number(rawProb)) ? Math.round(Number(rawProb)) : 100))
    : 100;
  const rawScanDepth = overrides.scanDepth ?? overrides.scan_depth ?? ext.scan_depth ?? null;
  const scanDepth = rawScanDepth !== null && rawScanDepth !== '' && Number.isFinite(Number(rawScanDepth))
    ? Math.max(1, Math.min(50, Math.round(Number(rawScanDepth))))
    : null;
  const comment = String(
    overrides.comment ?? overrides.name ?? overrides.title ?? (keys[0] ? `条目：${keys[0]}` : `世界书条目 #${idx + 1}`)
  ).trim();

  return {
    id: String(overrides.id || `wbe_${Date.now().toString(36)}_${idx}_${Math.random().toString(36).slice(2, 6)}`),
    uid: Number.isFinite(Number(overrides.uid)) ? Number(overrides.uid) : idx,
    comment: comment || `世界书条目 #${idx + 1}`,
    keys,
    secondaryKeys,
    selective: overrides.selective !== undefined ? Boolean(overrides.selective) : secondaryKeys.length > 0,
    selectiveLogic: normalizeSelectiveLogic(overrides.selectiveLogic ?? overrides.selective_logic ?? ext.selectiveLogic),
    content: String(overrides.content ?? ''),
    constant: Boolean(overrides.constant),
    enabled,
    position,
    depth,
    role: normalizeRole(overrides.role ?? ext.role ?? 'system'),
    order,
    probability,
    caseSensitive: Boolean(overrides.caseSensitive ?? overrides.case_sensitive ?? ext.case_sensitive ?? false),
    matchWholeWords: Boolean(overrides.matchWholeWords ?? overrides.match_whole_words ?? ext.match_whole_words ?? false),
    excludeRecursion: Boolean(overrides.excludeRecursion ?? overrides.exclude_recursion ?? ext.exclude_recursion ?? false),
    preventRecursion: Boolean(overrides.preventRecursion ?? overrides.prevent_recursion ?? ext.prevent_recursion ?? false),
    scanDepth,
  };
}

export function normalizeWorldbookState(raw) {
  const src = raw && typeof raw === 'object' ? raw : {};
  const books = Array.isArray(src.books)
    ? src.books
        .filter((b) => b && typeof b === 'object')
        .map((b, bIdx) => {
          const entries = Array.isArray(b.entries)
            ? b.entries.map((e, eIdx) => createWorldbookEntry(e, eIdx))
            : [];
          return {
            id: String(b.id || `wb_${Date.now().toString(36)}_${bIdx}`),
            name: String(b.name || `世界书 #${bIdx + 1}`).trim() || `世界书 #${bIdx + 1}`,
            enabled: b.enabled !== false,
            bindCharId: typeof b.bindCharId === 'string' ? b.bindCharId : '',
            source: String(b.source || 'SillyTavern JSON'),
            createdAt: Number(b.createdAt) || Date.now(),
            entries,
          };
        })
    : [];

  const scanDepth = Number.isFinite(Number(src.scanDepth))
    ? Math.max(1, Math.min(30, Math.round(Number(src.scanDepth))))
    : DEFAULT_WORLDBOOK_STATE.scanDepth;
  const budgetChars = Number.isFinite(Number(src.budgetChars))
    ? Math.max(0, Math.min(30000, Math.round(Number(src.budgetChars))))
    : DEFAULT_WORLDBOOK_STATE.budgetChars;
  const maxRecursionSteps = Number.isFinite(Number(src.maxRecursionSteps))
    ? Math.max(1, Math.min(5, Math.round(Number(src.maxRecursionSteps))))
    : DEFAULT_WORLDBOOK_STATE.maxRecursionSteps;

  return {
    enabled: src.enabled !== false,
    scanDepth,
    budgetChars,
    recursive: src.recursive !== false,
    maxRecursionSteps,
    books,
  };
}

/**
 * 解析 SillyTavern 原生 World Info JSON、Character Card V2/V3 JSON（含 character_book）或裸条目数组
 */
export function parseSillyTavernWorldbook(rawObj, fallbackName = '导入的世界书', sourceLabel = 'SillyTavern JSON') {
  if (!rawObj || typeof rawObj !== 'object') {
    throw new Error('文件内容不是有效的 JSON 对象');
  }

  let bookContainer = rawObj;
  let detectedSource = sourceLabel;
  let detectedName = '';

  // 1) Character Card V2/V3 包装
  const cardData = rawObj.data && typeof rawObj.data === 'object' ? rawObj.data : rawObj;
  if (cardData.character_book && typeof cardData.character_book === 'object') {
    bookContainer = cardData.character_book;
    detectedName = bookContainer.name || (cardData.name ? `${cardData.name} · 世界书` : '');
    detectedSource = sourceLabel === 'PNG 角色卡内嵌' ? sourceLabel : '角色卡内嵌世界书';
  } else if (rawObj.character_book && typeof rawObj.character_book === 'object') {
    bookContainer = rawObj.character_book;
    detectedName = bookContainer.name || (rawObj.name ? `${rawObj.name} · 世界书` : '');
    detectedSource = sourceLabel === 'PNG 角色卡内嵌' ? sourceLabel : '角色卡内嵌世界书';
  } else if (typeof rawObj.name === 'string' && rawObj.name.trim()) {
    detectedName = rawObj.name.trim();
  }

  // 2) 提取条目集合（支持 entries 对象映射、entries 数组、或顶层数组）
  let rawEntries = [];
  if (Array.isArray(bookContainer)) {
    rawEntries = bookContainer;
  } else if (Array.isArray(bookContainer.entries)) {
    rawEntries = bookContainer.entries;
  } else if (bookContainer.entries && typeof bookContainer.entries === 'object') {
    rawEntries = Object.keys(bookContainer.entries)
      .sort((a, b) => Number(a) - Number(b))
      .map((k) => {
        const item = bookContainer.entries[k];
        if (!item || typeof item !== 'object') return null;
        return item.uid === undefined ? { ...item, uid: Number.isFinite(Number(k)) ? Number(k) : 0 } : item;
      })
      .filter(Boolean);
  } else {
    throw new Error('未在 JSON 中找到 SillyTavern 世界书 entries 或 character_book 字段');
  }

  const entries = rawEntries
    .filter((item) => item && typeof item === 'object')
    .map((item, idx) => createWorldbookEntry(item, idx));

  const cleanFallback = String(fallbackName || '导入的世界书').replace(/\.(json|png|txt)$/i, '').trim();
  return {
    id: `wb_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`,
    name: detectedName || cleanFallback || '导入的世界书',
    enabled: true,
    bindCharId: '',
    source: detectedSource,
    createdAt: Date.now(),
    entries,
  };
}

/**
 * 导出为标准 SillyTavern World Info JSON 格式（可直接导回酒馆）
 */
export function exportSillyTavernWorldbook(book) {
  const entriesMap = {};
  const posToSt = { before_char: 0, after_char: 1, at_depth: 4 };
  const roleToSt = { system: 0, user: 1, assistant: 2 };
  (book.entries || []).forEach((e, idx) => {
    entriesMap[String(idx)] = {
      uid: idx,
      key: Array.isArray(e.keys) ? [...e.keys] : [],
      keysecondary: Array.isArray(e.secondaryKeys) ? [...e.secondaryKeys] : [],
      comment: e.comment || '',
      content: e.content || '',
      constant: Boolean(e.constant),
      vectorized: false,
      selective: Boolean(e.selective && (e.secondaryKeys || []).length > 0),
      selectiveLogic: Number(e.selectiveLogic) || 0,
      addMemo: true,
      order: Number.isFinite(Number(e.order)) ? Number(e.order) : 100,
      position: posToSt[e.position] ?? 1,
      disable: !e.enabled,
      excludeRecursion: Boolean(e.excludeRecursion),
      preventRecursion: Boolean(e.preventRecursion),
      delayUntilRecursion: false,
      probability: Number.isFinite(Number(e.probability)) ? Number(e.probability) : 100,
      useProbability: true,
      depth: Number.isFinite(Number(e.depth)) ? Number(e.depth) : 4,
      role: roleToSt[e.role] ?? 0,
      caseSensitive: e.caseSensitive ? true : null,
      matchWholeWords: e.matchWholeWords ? true : null,
      scanDepth: e.scanDepth ?? null,
    };
  });
  return {
    name: book.name || 'NekoStage Worldbook',
    entries: entriesMap,
  };
}

function escapeRegExp(str) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function matchSingleKeyword(haystack, rawKey, { caseSensitive = false, matchWholeWords = false } = {}) {
  const key = String(rawKey || '').trim();
  if (!key || !haystack) return false;

  // 支持酒馆正则语法 /pattern/flags
  const regexMatch = key.match(/^\/(.+)\/([gimsuy]*)$/);
  if (regexMatch) {
    try {
      const flags = regexMatch[2].includes('i') || caseSensitive ? regexMatch[2] : `${regexMatch[2]}i`;
      const re = new RegExp(regexMatch[1], flags.replace(/g/g, ''));
      return re.test(haystack);
    } catch {
      // 无效正则回退到纯文本匹配
    }
  }

  if (matchWholeWords && /^[A-Za-z0-9_\- ]+$/.test(key)) {
    try {
      const re = new RegExp(`\\b${escapeRegExp(key)}\\b`, caseSensitive ? '' : 'i');
      return re.test(haystack);
    } catch {
      // ignore
    }
  }

  if (caseSensitive) {
    return haystack.includes(key);
  }
  return haystack.toLowerCase().includes(key.toLowerCase());
}

function entryMatchesText(entry, haystack) {
  if (!entry.keys || !entry.keys.length) return false;
  const opts = { caseSensitive: entry.caseSensitive, matchWholeWords: entry.matchWholeWords };
  const primaryHit = entry.keys.some((k) => matchSingleKeyword(haystack, k, opts));
  if (!primaryHit) return false;

  if (entry.selective && Array.isArray(entry.secondaryKeys) && entry.secondaryKeys.length > 0) {
    const hits = entry.secondaryKeys.map((k) => matchSingleKeyword(haystack, k, opts));
    const anyHit = hits.some(Boolean);
    const allHit = hits.every(Boolean);
    switch (entry.selectiveLogic) {
      case 0: // AND_ANY
        return anyHit;
      case 1: // NOT_ALL
        return !allHit;
      case 2: // NOT_ANY
        return !anyHit;
      case 3: // AND_ALL
        return allHit;
      default:
        return anyHit;
    }
  }
  return true;
}

function substituteMacros(text, charName, userName) {
  return String(text || '')
    .replace(/\{\{char\}\}/gi, charName)
    .replace(/\{\{user\}\}/gi, userName)
    .trim();
}

function extractMessageText(msg) {
  if (!msg) return '';
  if (typeof msg === 'string') return msg;
  if (typeof msg.content === 'string') return msg.content;
  if (Array.isArray(msg.content)) {
    return msg.content
      .filter((p) => p && p.type === 'text' && typeof p.text === 'string')
      .map((p) => p.text)
      .join('\n');
  }
  return '';
}

/**
 * 在每轮对话发送前动态计算命中的世界书条目（常驻蓝灯 + 关键词绿灯 + 递归扫描 + 预算截断 + 位置分桶）
 */
export function evaluateWorldbookEntries(worldbookState, {
  messages = [],
  currentInput = '',
  activeCharId = '',
  charName = '猫猫',
  userName = '你',
  ignoreProbability = false,
} = {}) {
  const wb = normalizeWorldbookState(worldbookState);
  const emptyResult = {
    beforeCharText: '',
    afterCharText: '',
    atDepthInjections: [],
    matchedEntries: [],
    droppedCount: 0,
    totalChars: 0,
  };
  if (!wb.enabled || !wb.books.length) return emptyResult;

  // 1) 汇总所有当前激活且符合角色绑定的条目
  const candidates = [];
  wb.books.forEach((book) => {
    if (!book.enabled) return;
    if (book.bindCharId && activeCharId && book.bindCharId !== activeCharId) return;
    if (book.bindCharId && !activeCharId) return;
    (book.entries || []).forEach((entry) => {
      if (!entry.enabled) return;
      if (!String(entry.content || '').trim()) return;
      candidates.push({ bookId: book.id, bookName: book.name, entry });
    });
  });
  if (!candidates.length) return emptyResult;

  // 2) 构建按扫描深度缓存的文本窗
  const msgTexts = (Array.isArray(messages) ? messages : [])
    .map(extractMessageText)
    .filter(Boolean);
  const trimmedInput = String(currentInput || '').trim();
  if (trimmedInput && msgTexts[msgTexts.length - 1] !== trimmedInput) {
    msgTexts.push(trimmedInput);
  }
  const getWindowText = (depth) => {
    const d = Math.max(1, Number(depth) || wb.scanDepth || 6);
    return msgTexts.slice(-d).join('\n');
  };

  // 3) 首轮扫描：蓝灯常驻 + 绿灯关键词
  const matchedMap = new Map(); // entry.id -> { bookId, bookName, entry, reason, renderedContent }
  const rollProb = (entry) => {
    if (ignoreProbability || entry.probability >= 100) return true;
    if (entry.probability <= 0) return false;
    return Math.random() * 100 < entry.probability;
  };

  candidates.forEach((cand) => {
    const { entry } = cand;
    if (entry.constant) {
      if (!rollProb(entry)) return;
      matchedMap.set(entry.id, {
        ...cand,
        reason: 'constant',
        renderedContent: substituteMacros(entry.content, charName, userName),
      });
      return;
    }
    const haystack = getWindowText(entry.scanDepth ?? wb.scanDepth);
    if (entryMatchesText(entry, haystack) && rollProb(entry)) {
      matchedMap.set(entry.id, {
        ...cand,
        reason: 'keyword',
        renderedContent: substituteMacros(entry.content, charName, userName),
      });
    }
  });

  // 4) 递归扫描：已触发条目的正文可以连环触发其他条目
  if (wb.recursive && matchedMap.size > 0) {
    let newlyAdded = Array.from(matchedMap.values()).filter((m) => !m.entry.preventRecursion);
    for (let step = 0; step < wb.maxRecursionSteps && newlyAdded.length > 0; step += 1) {
      const recHaystack = newlyAdded.map((m) => m.renderedContent).join('\n');
      const nextAdded = [];
      candidates.forEach((cand) => {
        if (matchedMap.has(cand.entry.id)) return;
        if (cand.entry.constant || cand.entry.excludeRecursion) return;
        if (entryMatchesText(cand.entry, recHaystack) && rollProb(cand.entry)) {
          const item = {
            ...cand,
            reason: 'recursion',
            renderedContent: substituteMacros(cand.entry.content, charName, userName),
          };
          matchedMap.set(cand.entry.id, item);
          if (!cand.entry.preventRecursion) nextAdded.push(item);
        }
      });
      newlyAdded = nextAdded;
    }
  }

  if (!matchedMap.size) return emptyResult;

  // 5) 按优先级选入字符预算（常驻蓝灯优先，其次按 order 降序，防止超大世界书撑爆上下文）
  const prioritized = Array.from(matchedMap.values()).sort((a, b) => {
    if (a.entry.constant !== b.entry.constant) return a.entry.constant ? -1 : 1;
    return (b.entry.order || 0) - (a.entry.order || 0);
  });

  const selected = [];
  let usedChars = 0;
  let droppedCount = 0;
  for (const item of prioritized) {
    const len = item.renderedContent.length;
    if (wb.budgetChars > 0 && usedChars + len > wb.budgetChars && selected.length > 0) {
      droppedCount += 1;
      continue;
    }
    selected.push(item);
    usedChars += len;
  }

  // 6) 最终注入按 order 升序排列（高权重排后方、模型注意力更强，符合酒馆习惯）
  selected.sort((a, b) => (a.entry.order || 0) - (b.entry.order || 0));

  const beforeParts = [];
  const afterParts = [];
  const depthBuckets = new Map(); // `${depth}::${role}` -> { depth, role, contents: [] }

  selected.forEach((item) => {
    const pos = item.entry.position || 'after_char';
    const text = item.renderedContent;
    if (pos === 'before_char') {
      beforeParts.push(text);
    } else if (pos === 'at_depth') {
      const depth = Math.max(0, Number(item.entry.depth) || 0);
      const role = item.entry.role || 'system';
      const bucketKey = `${depth}::${role}`;
      if (!depthBuckets.has(bucketKey)) {
        depthBuckets.set(bucketKey, { depth, role, contents: [] });
      }
      depthBuckets.get(bucketKey).contents.push(text);
    } else {
      afterParts.push(text);
    }
  });

  const atDepthInjections = Array.from(depthBuckets.values())
    .sort((a, b) => b.depth - a.depth)
    .map((b) => ({
      depth: b.depth,
      role: b.role,
      content: `【世界书设定补充】\n${b.contents.join('\n\n')}`,
    }));

  return {
    beforeCharText: beforeParts.length ? `【世界观与背景设定（World Info）】\n${beforeParts.join('\n\n')}` : '',
    afterCharText: afterParts.length ? `【触发的世界书设定（World Info）】\n${afterParts.join('\n\n')}` : '',
    atDepthInjections,
    matchedEntries: selected.map((s) => ({
      id: s.entry.id,
      bookId: s.bookId,
      bookName: s.bookName,
      comment: s.entry.comment,
      reason: s.reason,
      position: s.entry.position,
      depth: s.entry.depth,
      order: s.entry.order,
      chars: s.renderedContent.length,
    })),
    droppedCount,
    totalChars: usedChars,
  };
}

/**
 * 将 atDepthInjections 精确插入到格式化后的历史消息数组中（depth=0 插入到末尾，depth=N 插入到倒数第 N 条之前）
 */
export function applyAtDepthInjections(formattedMessages, atDepthInjections = []) {
  const result = Array.isArray(formattedMessages) ? [...formattedMessages] : [];
  if (!Array.isArray(atDepthInjections) || !atDepthInjections.length) return result;
  // 按 depth 从大到小插入，避免偏移错位
  const sorted = [...atDepthInjections].sort((a, b) => (b.depth || 0) - (a.depth || 0));
  sorted.forEach((inj) => {
    const d = Math.max(0, Number(inj.depth) || 0);
    const insertIdx = Math.max(0, result.length - d);
    result.splice(insertIdx, 0, {
      role: inj.role || 'system',
      content: inj.content,
    });
  });
  return result;
}
