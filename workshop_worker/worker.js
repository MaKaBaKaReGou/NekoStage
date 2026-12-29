// NekoStage Creative Workshop · Zero-Login Submission Gateway (Cloudflare Worker v1.1.0)
// Supports both new submissions ("create") and creator-owned version updates ("update")
// via SHA-256 editKey verification. Zero external dependencies.

const GATEWAY_VERSION = '1.1.0';
const ALLOWED_TYPES = ['character', 'worldbook', 'jailbreak', 'background', 'plugin'];
const ALLOWED_FX = new Set([
  'auto',
  'sunbeam',
  'sunset',
  'rain',
  'moonlight',
  'sakura',
  'snow',
  'firefly',
  'none',
]);
const PLUGIN_ALLOWED_EXTS = new Set(['.json', '.js', '.css', '.md', '.txt']);
const PREVIEW_ALLOWED_EXTS = new Set(['.png', '.jpg', '.jpeg', '.webp']);
const BG_ALLOWED_EXTS = new Set(['.png', '.jpg', '.jpeg', '.webp', '.svg']);

const TYPE_META = {
  character: { label: '角色卡', dir: 'items/characters' },
  worldbook: { label: '酒馆世界书', dir: 'items/worldbooks' },
  jailbreak: { label: '破甲预设', dir: 'items/jailbreaks' },
  background: { label: '场景背景', dir: 'items/backgrounds' },
  plugin: { label: '扩展插件', dir: 'items/plugins' },
};

const DEFAULT_MAX_FILE_BYTES = 8 * 1024 * 1024;
const DEFAULT_MAX_TEXT_BYTES = 2 * 1024 * 1024;
const DEFAULT_MAX_PREVIEW_BYTES = 3 * 1024 * 1024;
const DEFAULT_MAX_JSON_BODY_BYTES = 14 * 1024 * 1024;
const DEFAULT_MAX_OPEN_PRS = 30;
const DEFAULT_RATE_LIMIT_PER_IP = 5;
const DEFAULT_RATE_LIMIT_WINDOW_SEC = 3600;
const DEFAULT_MAX_PLUGIN_FILES = 10;

const CORS_HEADERS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type, X-NekoStage-Client',
  'Access-Control-Max-Age': '86400',
};

const memoryRateBuckets = new Map();

function jsonResponse(body, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      ...CORS_HEADERS,
      ...extraHeaders,
    },
  });
}

function getConfig(env = {}) {
  const num = (raw, fallback) => {
    const n = Number(raw);
    return Number.isFinite(n) && n > 0 ? Math.floor(n) : fallback;
  };
  return {
    token: String(env.GITHUB_TOKEN || '').trim(),
    owner: String(env.GITHUB_OWNER || 'MaKaBaKaReGou').trim(),
    repo: String(env.GITHUB_REPO || 'NekoStage-Workshop').trim(),
    branch: String(env.GITHUB_BRANCH || 'main').trim(),
    maxOpenPrs: num(env.MAX_OPEN_PRS, DEFAULT_MAX_OPEN_PRS),
    maxFileBytes: num(env.MAX_FILE_BYTES, DEFAULT_MAX_FILE_BYTES),
    maxTextBytes: num(env.MAX_TEXT_BYTES, DEFAULT_MAX_TEXT_BYTES),
    maxPreviewBytes: num(env.MAX_PREVIEW_BYTES, DEFAULT_MAX_PREVIEW_BYTES),
    maxJsonBodyBytes: num(env.MAX_JSON_BODY_BYTES, DEFAULT_MAX_JSON_BODY_BYTES),
    rateLimitPerIp: num(env.RATE_LIMIT_PER_IP, DEFAULT_RATE_LIMIT_PER_IP),
    rateLimitWindowSec: num(env.RATE_LIMIT_WINDOW_SEC, DEFAULT_RATE_LIMIT_WINDOW_SEC),
  };
}

async function checkRateLimit(ip, cfg, env) {
  const nowSec = Math.floor(Date.now() / 1000);
  const windowBucket = Math.floor(nowSec / cfg.rateLimitWindowSec);
  const key = `rl:${ip}:${windowBucket}`;

  if (env && env.RATE_KV && typeof env.RATE_KV.get === 'function' && typeof env.RATE_KV.put === 'function') {
    const prev = Number(await env.RATE_KV.get(key)) || 0;
    if (prev >= cfg.rateLimitPerIp) {
      return { allowed: false, remaining: 0 };
    }
    await env.RATE_KV.put(key, String(prev + 1), {
      expirationTtl: cfg.rateLimitWindowSec + 60,
    });
    return { allowed: true, remaining: Math.max(0, cfg.rateLimitPerIp - prev - 1) };
  }

  const cutoff = Date.now() - cfg.rateLimitWindowSec * 1000;
  if (memoryRateBuckets.size > 5000) {
    for (const [k, stamps] of memoryRateBuckets.entries()) {
      const kept = stamps.filter((t) => t > cutoff);
      if (!kept.length) memoryRateBuckets.delete(k);
      else memoryRateBuckets.set(k, kept);
    }
  }
  const stamps = (memoryRateBuckets.get(ip) || []).filter((t) => t > cutoff);
  if (stamps.length >= cfg.rateLimitPerIp) {
    memoryRateBuckets.set(ip, stamps);
    return { allowed: false, remaining: 0 };
  }
  stamps.push(Date.now());
  memoryRateBuckets.set(ip, stamps);
  return { allowed: true, remaining: Math.max(0, cfg.rateLimitPerIp - stamps.length) };
}

function getExt(filename) {
  const name = String(filename || '').trim();
  const idx = name.lastIndexOf('.');
  return idx >= 0 ? name.slice(idx).toLowerCase() : '';
}

function sanitizeFlatFilename(rawName) {
  const name = String(rawName || '').trim();
  if (!name || name.length > 96) return '';
  if (name.includes('/') || name.includes('\\') || name.includes('..') || /[\x00-\x1f<>:"|?*]/.test(name)) {
    return '';
  }
  return name;
}

function sanitizeIdStrict(rawId) {
  const cleaned = String(rawId || '').trim();
  if (!/^[A-Za-z0-9][A-Za-z0-9_-]{1,63}$/.test(cleaned)) return '';
  return cleaned;
}

function slugifyId(rawId, type, title) {
  const tryClean = (val) =>
    String(val || '')
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, '-')
      .replace(/-+/g, '-')
      .replace(/^[-_]+|[-_]+$/g, '')
      .slice(0, 48);

  const direct = tryClean(rawId);
  if (direct && /^[a-z0-9][a-z0-9_-]{1,55}$/.test(direct)) return direct;

  const fromTitle = tryClean(title);
  if (fromTitle && /^[a-z0-9][a-z0-9_-]{1,40}$/.test(fromTitle)) {
    return `${type}-${fromTitle}`.slice(0, 52);
  }

  return `${type}-${Date.now().toString(36)}`;
}

function randomSuffix(len = 4) {
  const chars = 'abcdefghijklmnopqrstuvwxyz0123456789';
  const buf = new Uint8Array(len);
  crypto.getRandomValues(buf);
  let out = '';
  for (let i = 0; i < len; i += 1) {
    out += chars[buf[i] % chars.length];
  }
  return out;
}

function utf8ToBytes(str) {
  return new TextEncoder().encode(str);
}

function bytesToUtf8(bytes) {
  return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
}

async function sha256Hex(text) {
  const digest = await crypto.subtle.digest('SHA-256', utf8ToBytes(String(text || '')));
  const arr = new Uint8Array(digest);
  let hex = '';
  for (let i = 0; i < arr.length; i += 1) {
    hex += arr[i].toString(16).padStart(2, '0');
  }
  return hex;
}

async function computeEditHash(editKey, itemId) {
  const hex = await sha256Hex(`${editKey}:${itemId}`);
  return hex.slice(0, 32);
}

function decodeBase64(b64Raw, maxBytes) {
  const cleaned = String(b64Raw || '')
    .replace(/^data:[^;]+;base64,/i, '')
    .replace(/\s+/g, '');
  if (!cleaned) {
    throw new Error('文件内容为空');
  }
  if (!/^[A-Za-z0-9+/]*={0,2}$/.test(cleaned) || cleaned.length % 4 === 1) {
    throw new Error('Base64 编码格式无效');
  }
  const estimated = Math.floor((cleaned.length * 3) / 4);
  if (estimated > maxBytes + 64) {
    throw new Error(`文件体积超过上限 (${Math.round(maxBytes / (1024 * 1024))} MB)`);
  }
  let bin;
  try {
    bin = atob(cleaned);
  } catch {
    throw new Error('Base64 解码失败');
  }
  if (bin.length > maxBytes) {
    throw new Error(`文件体积超过上限 (${Math.round(maxBytes / (1024 * 1024))} MB)`);
  }
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) {
    bytes[i] = bin.charCodeAt(i);
  }
  return bytes;
}

function encodeBase64(bytes) {
  const CHUNK = 0x8000;
  let bin = '';
  for (let i = 0; i < bytes.length; i += CHUNK) {
    bin += String.fromCharCode(...bytes.subarray(i, i + CHUNK));
  }
  return btoa(bin);
}

function isPng(bytes) {
  if (bytes.length < 8) return false;
  const sig = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
  for (let i = 0; i < sig.length; i += 1) {
    if (bytes[i] !== sig[i]) return false;
  }
  return true;
}

function isJpeg(bytes) {
  return bytes.length >= 3 && bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff;
}

function isWebp(bytes) {
  if (bytes.length < 12) return false;
  return (
    bytes[0] === 0x52 &&
    bytes[1] === 0x49 &&
    bytes[2] === 0x46 &&
    bytes[3] === 0x46 &&
    bytes[8] === 0x57 &&
    bytes[9] === 0x45 &&
    bytes[10] === 0x42 &&
    bytes[11] === 0x50
  );
}

function validateSvgText(text) {
  const low = text.toLowerCase();
  if (!low.includes('<svg')) {
    throw new Error('SVG 文件缺少 <svg 根节点');
  }
  if (/<script\b/i.test(text) || /javascript\s*:/i.test(text) || /\son[a-z]+\s*=/i.test(text)) {
    throw new Error('SVG 文件包含不安全的脚本或事件属性，已拒绝上传');
  }
}

function validateImageBytes(bytes, ext) {
  if (ext === '.png') {
    if (!isPng(bytes)) throw new Error('PNG 文件头校验失败');
    return '.png';
  }
  if (ext === '.jpg' || ext === '.jpeg') {
    if (!isJpeg(bytes)) throw new Error('JPEG 文件头校验失败');
    return '.jpg';
  }
  if (ext === '.webp') {
    if (!isWebp(bytes)) throw new Error('WebP 文件头校验失败');
    return '.webp';
  }
  if (ext === '.svg') {
    let text;
    try {
      text = bytesToUtf8(bytes);
    } catch {
      throw new Error('SVG 必须是合法的 UTF-8 文本');
    }
    validateSvgText(text);
    return '.svg';
  }
  throw new Error(`不支持的图片格式：${ext || '(无后缀)'}`);
}

function parseUtf8JsonObject(bytes, label) {
  let text;
  try {
    text = bytesToUtf8(bytes).replace(/^\uFEFF/, '');
  } catch {
    throw new Error(`${label}必须是合法的 UTF-8 文本`);
  }
  let obj;
  try {
    obj = JSON.parse(text);
  } catch {
    throw new Error(`${label}不是合法的 JSON 格式`);
  }
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) {
    throw new Error(`${label}顶层必须是 JSON 对象`);
  }
  return obj;
}

function sanitizeTags(rawTags) {
  if (typeof rawTags === 'string') {
    return rawTags
      .split(/[,，、;；]+/)
      .map((s) => s.trim().slice(0, 24))
      .filter(Boolean)
      .slice(0, 8);
  }
  if (!Array.isArray(rawTags)) return [];
  const seen = new Set();
  const out = [];
  for (const t of rawTags) {
    const clean = String(t || '').trim().slice(0, 24);
    if (!clean || seen.has(clean)) continue;
    seen.add(clean);
    out.push(clean);
    if (out.length >= 8) break;
  }
  return out;
}

function escapeMdCell(str) {
  return String(str || '').replace(/\|/g, '\\|').replace(/\r?\n/g, ' ').trim();
}

export function validateSubmission(body, cfg) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    throw new Error('请求体必须是 JSON 对象');
  }

  const mode = String(body.mode || 'create').trim().toLowerCase();
  if (mode !== 'create' && mode !== 'update') {
    throw new Error(`不支持的提交模式：${mode}`);
  }

  const targetId = mode === 'update' ? sanitizeIdStrict(body.targetId || body.id) : '';
  if (mode === 'update' && !targetId) {
    throw new Error('更新模式必须提供合法的目标作品 ID');
  }

  let editKey = '';
  if (body.editKey !== undefined && body.editKey !== null && String(body.editKey).trim() !== '') {
    editKey = String(body.editKey).trim();
    if (editKey.length < 12 || editKey.length > 128 || /\s/.test(editKey)) {
      throw new Error('编辑密钥长度需在 12–128 位之间，且不能包含空白字符');
    }
  }

  const changelog = String(body.changelog || '').trim().slice(0, 240);

  const type = String(body.type || '').trim().toLowerCase();
  if (!ALLOWED_TYPES.includes(type)) {
    throw new Error(`不支持的作品分类：${type || '(空)'}`);
  }

  const title = String(body.title || '').trim();
  if (!title || title.length > 80) {
    throw new Error('作品标题必填，且不超过 80 个字符');
  }

  const author = String(body.author || '').trim();
  if (!author || author.length > 48) {
    throw new Error('作者署名必填，且不超过 48 个字符');
  }

  const description = String(body.description || '').trim();
  if (!description || description.length > 320) {
    throw new Error('作品简介必填，且不超过 320 个字符');
  }

  const version = String(body.version || '1.0.0').trim().slice(0, 24) || '1.0.0';
  const tags = sanitizeTags(body.tags);
  const rawFx = String(body.fx || 'auto').trim().toLowerCase();
  const fx = ALLOWED_FX.has(rawFx) ? rawFx : 'auto';
  const baseId = mode === 'update' ? targetId : slugifyId(body.id, type, title);

  const assets = [];
  let mainExt = '';
  let pluginFilenames = [];

  if (type === 'plugin') {
    const rawFiles = Array.isArray(body.files) ? body.files : [];
    if (!rawFiles.length) {
      throw new Error('插件投稿至少需要包含 1 个脚本文件');
    }
    if (rawFiles.length > DEFAULT_MAX_PLUGIN_FILES) {
      throw new Error(`单个插件最多允许上传 ${DEFAULT_MAX_PLUGIN_FILES} 个文件`);
    }
    let totalBytes = 0;
    const nameSet = new Set();
    for (const f of rawFiles) {
      if (!f || typeof f !== 'object') {
        throw new Error('插件文件条目格式无效');
      }
      const fname = sanitizeFlatFilename(f.filename);
      if (!fname) {
        throw new Error(`插件文件名不合法：${String(f.filename || '')}`);
      }
      const ext = getExt(fname);
      if (!PLUGIN_ALLOWED_EXTS.has(ext)) {
        throw new Error(`插件不允许上传该后缀文件：${fname}`);
      }
      if (nameSet.has(fname.toLowerCase())) {
        throw new Error(`插件存在重复文件名：${fname}`);
      }
      nameSet.add(fname.toLowerCase());
      const bytes = decodeBase64(f.contentBase64, cfg.maxTextBytes);
      totalBytes += bytes.length;
      if (totalBytes > cfg.maxTextBytes) {
        throw new Error(`插件总大小超过上限 (${Math.round(cfg.maxTextBytes / (1024 * 1024))} MB)`);
      }
      if (fname.toLowerCase() === 'plugin.json') {
        parseUtf8JsonObject(bytes, 'plugin.json ');
      } else {
        try {
          bytesToUtf8(bytes);
        } catch {
          throw new Error(`插件文件 ${fname} 必须是 UTF-8 文本`);
        }
      }
      assets.push({ role: 'plugin-file', filename: fname, bytes });
      pluginFilenames.push(fname);
    }
    if (!pluginFilenames.some((n) => n.toLowerCase().endsWith('.js'))) {
      throw new Error('插件包内至少需要包含一个 .js 入口脚本');
    }
  } else {
    const fileObj = body.file;
    if (!fileObj || typeof fileObj !== 'object') {
      throw new Error('缺少作品主文件');
    }
    const fname = sanitizeFlatFilename(fileObj.filename);
    const ext = getExt(fname);
    if (!fname || !ext) {
      throw new Error(`文件名或后缀无效：${String(fileObj.filename || '')}`);
    }

    if (type === 'character' || type === 'worldbook') {
      if (ext === '.json') {
        const bytes = decodeBase64(fileObj.contentBase64, cfg.maxTextBytes);
        parseUtf8JsonObject(bytes, TYPE_META[type].label + ' ');
        mainExt = '.json';
        assets.push({ role: 'main', filename: fname, ext: mainExt, bytes });
      } else if (ext === '.png') {
        const bytes = decodeBase64(fileObj.contentBase64, cfg.maxFileBytes);
        validateImageBytes(bytes, '.png');
        mainExt = '.png';
        assets.push({ role: 'main', filename: fname, ext: mainExt, bytes });
      } else {
        throw new Error(`${TYPE_META[type].label}仅支持 .json 或 .png 格式`);
      }
    } else if (type === 'jailbreak') {
      if (ext === '.json') {
        const bytes = decodeBase64(fileObj.contentBase64, cfg.maxTextBytes);
        parseUtf8JsonObject(bytes, '破甲预设 ');
        mainExt = '.json';
        assets.push({ role: 'main', filename: fname, ext: mainExt, bytes });
      } else if (ext === '.txt') {
        const bytes = decodeBase64(fileObj.contentBase64, cfg.maxTextBytes);
        try {
          bytesToUtf8(bytes);
        } catch {
          throw new Error('TXT 文件必须是合法的 UTF-8 文本');
        }
        mainExt = '.txt';
        assets.push({ role: 'main', filename: fname, ext: mainExt, bytes });
      } else {
        throw new Error('破甲预设仅支持 .json 或 .txt 格式');
      }
    } else if (type === 'background') {
      if (!BG_ALLOWED_EXTS.has(ext)) {
        throw new Error('场景背景仅支持 .png / .jpg / .webp / .svg 格式');
      }
      const bytes = decodeBase64(fileObj.contentBase64, cfg.maxFileBytes);
      mainExt = validateImageBytes(bytes, ext);
      assets.push({ role: 'main', filename: fname, ext: mainExt, bytes });
    }
  }

  let previewAsset = null;
  if (body.preview && typeof body.preview === 'object' && body.preview.contentBase64) {
    const pName = sanitizeFlatFilename(body.preview.filename);
    const pExt = getExt(pName);
    if (!pName || !PREVIEW_ALLOWED_EXTS.has(pExt)) {
      throw new Error('预览图仅支持 .png / .jpg / .webp 格式');
    }
    const pBytes = decodeBase64(body.preview.contentBase64, cfg.maxPreviewBytes);
    const normalizedExt = validateImageBytes(pBytes, pExt);
    previewAsset = { role: 'preview', ext: normalizedExt, bytes: pBytes };
  }

  return {
    mode,
    targetId,
    editKey,
    changelog,
    type,
    baseId,
    title,
    author,
    version,
    description,
    tags,
    fx,
    assets,
    mainExt,
    pluginFilenames,
    previewAsset,
  };
}

function encodeGitHubPath(relPath) {
  return relPath
    .split('/')
    .map((seg) => encodeURIComponent(seg))
    .join('/');
}

async function ghFetch(cfg, path, options = {}) {
  const url = `https://api.github.com${path}`;
  const resp = await fetch(url, {
    ...options,
    headers: {
      Accept: 'application/vnd.github+json',
      Authorization: `Bearer ${cfg.token}`,
      'User-Agent': `NekoStage-Workshop-Gateway/${GATEWAY_VERSION}`,
      'X-GitHub-Api-Version': '2022-11-28',
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(options.headers || {}),
    },
  });
  const rawText = await resp.text();
  let data = null;
  try {
    data = rawText ? JSON.parse(rawText) : null;
  } catch {
    data = { message: rawText };
  }
  if (!resp.ok) {
    const msg = (data && data.message) || `GitHub API HTTP ${resp.status}`;
    const err = new Error(msg);
    err.status = resp.status;
    err.response = data;
    throw err;
  }
  return data;
}

async function getRepoFileSha(cfg, repoBase, relPath, ref) {
  try {
    const file = await ghFetch(
      cfg,
      `${repoBase}/contents/${encodeGitHubPath(relPath)}?ref=${encodeURIComponent(ref)}`
    );
    return file && typeof file.sha === 'string' ? file.sha : null;
  } catch (err) {
    if (err && err.status === 404) return null;
    throw err;
  }
}

async function upsertRepoFile(cfg, repoBase, relPath, bytes, branchName, message) {
  const existingSha = await getRepoFileSha(cfg, repoBase, relPath, branchName);
  const body = {
    message,
    content: encodeBase64(bytes),
    branch: branchName,
  };
  if (existingSha) {
    body.sha = existingSha;
  }
  return ghFetch(cfg, `${repoBase}/contents/${encodeGitHubPath(relPath)}`, {
    method: 'PUT',
    body: JSON.stringify(body),
  });
}

async function deleteRepoFileIfExists(cfg, repoBase, relPath, branchName, message) {
  const existingSha = await getRepoFileSha(cfg, repoBase, relPath, branchName);
  if (!existingSha) return false;
  await ghFetch(cfg, `${repoBase}/contents/${encodeGitHubPath(relPath)}`, {
    method: 'DELETE',
    body: JSON.stringify({
      message,
      sha: existingSha,
      branch: branchName,
    }),
  });
  return true;
}

export async function handleSubmitRequest(request, env, ctx) {
  const cfg = getConfig(env);
  if (!cfg.token) {
    return jsonResponse(
      { ok: false, error: '投稿网关尚未配置 GITHUB_TOKEN，请联系维护者完成部署' },
      503
    );
  }

  const contentLength = Number(request.headers.get('Content-Length') || '0');
  if (contentLength > cfg.maxJsonBodyBytes) {
    return jsonResponse({ ok: false, error: '投稿数据包体积超过上限，请压缩图片后重试' }, 413);
  }

  const clientIp =
    request.headers.get('CF-Connecting-IP') ||
    (request.headers.get('X-Forwarded-For') || '').split(',')[0].trim() ||
    'unknown';

  const rl = await checkRateLimit(clientIp, cfg, env);
  if (!rl.allowed) {
    return jsonResponse(
      { ok: false, error: '提交过于频繁，请稍后再试' },
      429,
      { 'Retry-After': String(cfg.rateLimitWindowSec) }
    );
  }

  let rawBodyText;
  try {
    rawBodyText = await request.text();
  } catch {
    return jsonResponse({ ok: false, error: '读取请求体失败' }, 400);
  }
  if (rawBodyText.length > cfg.maxJsonBodyBytes) {
    return jsonResponse({ ok: false, error: '投稿数据包体积超过上限，请压缩图片后重试' }, 413);
  }

  let parsedBody;
  try {
    parsedBody = JSON.parse(rawBodyText);
  } catch {
    return jsonResponse({ ok: false, error: '请求体不是合法 JSON' }, 400);
  }

  let validated;
  try {
    validated = validateSubmission(parsedBody, cfg);
  } catch (err) {
    return jsonResponse({ ok: false, error: err.message || '投稿参数校验失败' }, 400);
  }

  const repoBase = `/repos/${encodeURIComponent(cfg.owner)}/${encodeURIComponent(cfg.repo)}`;

  try {
    // 1. Open PR circuit-breaker to protect repo from distributed flooding
    const openPrs = await ghFetch(cfg, `${repoBase}/pulls?state=open&per_page=50`);
    const workshopOpenCount = Array.isArray(openPrs)
      ? openPrs.filter((pr) => typeof pr?.title === 'string' && pr.title.startsWith('[Workshop')).length
      : 0;
    if (workshopOpenCount >= cfg.maxOpenPrs) {
      return jsonResponse(
        { ok: false, error: '当前待审核投稿队列已满，请稍后再试或加入交流群反馈' },
        429
      );
    }

    // 2. Get base branch HEAD commit SHA
    const refData = await ghFetch(cfg, `${repoBase}/git/ref/heads/${encodeGitHubPath(cfg.branch)}`);
    const baseSha = refData?.object?.sha;
    if (!baseSha) {
      throw new Error('无法读取仓库基准分支 SHA');
    }

    // 3. Read existing index.json
    const indexFile = await ghFetch(
      cfg,
      `${repoBase}/contents/index.json?ref=${encodeURIComponent(cfg.branch)}`
    );
    const indexSha = indexFile?.sha;
    if (!indexSha || typeof indexFile?.content !== 'string') {
      throw new Error('无法读取工坊仓库 index.json');
    }
    const indexBytes = decodeBase64(indexFile.content, 4 * 1024 * 1024);
    const indexObj = JSON.parse(bytesToUtf8(indexBytes).replace(/^\uFEFF/, ''));
    if (!Array.isArray(indexObj.items)) {
      indexObj.items = [];
    }

    const isUpdate = validated.mode === 'update';
    const shortTs = Date.now().toString(36);
    const today = new Date().toISOString().slice(0, 10);
    const typeDir = TYPE_META[validated.type].dir;
    const typeLabel = TYPE_META[validated.type].label;

    let finalId = validated.baseId;
    let existing = null;
    let existingIdx = -1;
    let unverifiedLegacyOwner = false;

    if (isUpdate) {
      existingIdx = indexObj.items.findIndex(
        (it) => String(it?.id || '').trim().toLowerCase() === validated.targetId.toLowerCase()
      );
      if (existingIdx < 0) {
        return jsonResponse(
          { ok: false, error: '找不到要更新的作品 ID，请确认该作品已审核上架' },
          404
        );
      }
      existing = indexObj.items[existingIdx];
      finalId = String(existing.id).trim();
      if (String(existing.type || '').trim().toLowerCase() !== validated.type) {
        return jsonResponse(
          { ok: false, error: '更新作品时不允许更改作品分类' },
          400
        );
      }
      if (existing.editHash) {
        if (!validated.editKey) {
          return jsonResponse(
            { ok: false, error: '此作品已绑定编辑密钥，请提供原投稿编辑密钥后再提交更新' },
            403
          );
        }
        const candidateHash = await computeEditHash(validated.editKey, finalId);
        if (candidateHash !== String(existing.editHash).trim()) {
          return jsonResponse(
            { ok: false, error: '编辑密钥不匹配，只有原投稿者才能提交此作品的更新' },
            403
          );
        }
      } else {
        unverifiedLegacyOwner = true;
      }
    } else {
      const existingIds = new Set(
        indexObj.items.map((it) => String(it?.id || '').trim().toLowerCase()).filter(Boolean)
      );
      if (existingIds.has(finalId.toLowerCase())) {
        finalId = `${finalId.slice(0, 48)}-${randomSuffix(4)}`;
      }
      while (existingIds.has(finalId.toLowerCase())) {
        finalId = `${validated.baseId.slice(0, 46)}-${randomSuffix(6)}`;
      }
    }

    // 4. Create dedicated branch
    const branchName = `${isUpdate ? 'update' : 'submit'}/${validated.type}-${finalId}-${shortTs}`;
    await ghFetch(cfg, `${repoBase}/git/refs`, {
      method: 'POST',
      body: JSON.stringify({
        ref: `refs/heads/${branchName}`,
        sha: baseSha,
      }),
    });

    // 5. Commit asset files onto the new branch
    const uploadedPaths = [];
    let mainRelPath = '';
    const filesMap = {};

    for (const asset of validated.assets) {
      let relPath;
      if (validated.type === 'plugin') {
        relPath = `${typeDir}/${finalId}/${asset.filename}`;
        filesMap[asset.filename] = relPath;
      } else {
        relPath = `${typeDir}/${finalId}${asset.ext}`;
        mainRelPath = relPath;
      }
      await upsertRepoFile(
        cfg,
        repoBase,
        relPath,
        asset.bytes,
        branchName,
        `chore(workshop): ${isUpdate ? 'update' : 'add'} ${validated.type} asset ${finalId}`
      );
      uploadedPaths.push(relPath);
    }

    // Clean stale files when updating extension or removing plugin files
    if (isUpdate && existing) {
      if (validated.type !== 'plugin' && existing.file && existing.file !== mainRelPath) {
        await deleteRepoFileIfExists(
          cfg,
          repoBase,
          String(existing.file),
          branchName,
          `chore(workshop): remove replaced asset ${existing.file}`
        );
      }
      if (validated.type === 'plugin' && existing.files && typeof existing.files === 'object') {
        const nextPaths = new Set(Object.values(filesMap));
        for (const oldPath of Object.values(existing.files)) {
          const op = String(oldPath || '').trim();
          if (op && !nextPaths.has(op)) {
            await deleteRepoFileIfExists(
              cfg,
              repoBase,
              op,
              branchName,
              `chore(workshop): remove obsolete plugin file ${op}`
            );
          }
        }
      }
    }

    let previewRelPath = '';
    if (validated.previewAsset) {
      previewRelPath = `items/previews/${finalId}${validated.previewAsset.ext}`;
      await upsertRepoFile(
        cfg,
        repoBase,
        previewRelPath,
        validated.previewAsset.bytes,
        branchName,
        `chore(workshop): ${isUpdate ? 'update' : 'add'} preview for ${finalId}`
      );
      uploadedPaths.push(previewRelPath);
      if (
        isUpdate &&
        existing &&
        existing.preview &&
        String(existing.preview).startsWith('items/previews/') &&
        existing.preview !== previewRelPath
      ) {
        await deleteRepoFileIfExists(
          cfg,
          repoBase,
          String(existing.preview),
          branchName,
          `chore(workshop): remove replaced preview ${existing.preview}`
        );
      }
    } else if (
      validated.type === 'background' ||
      (validated.type === 'character' && validated.mainExt === '.png')
    ) {
      previewRelPath = mainRelPath;
    } else if (isUpdate && existing && existing.preview) {
      previewRelPath = String(existing.preview);
    }

    // 6. Build and write updated index.json entry
    const entry = {
      id: finalId,
      type: validated.type,
      title: validated.title,
      author: validated.author,
      version: validated.version,
      updatedAt: today,
      description: validated.description,
      tags: validated.tags,
    };
    if (previewRelPath) {
      entry.preview = previewRelPath;
    }
    if (validated.type === 'plugin') {
      entry.files = filesMap;
    } else {
      entry.file = mainRelPath;
    }
    if (validated.type === 'background') {
      entry.fx = validated.fx;
    }
    if (isUpdate && existing && existing.editHash) {
      entry.editHash = String(existing.editHash);
    } else if (validated.editKey) {
      entry.editHash = await computeEditHash(validated.editKey, finalId);
    }

    if (isUpdate && existingIdx >= 0) {
      indexObj.items.splice(existingIdx, 1);
    }
    indexObj.updatedAt = today;
    indexObj.items.unshift(entry);

    const updatedIndexStr = JSON.stringify(indexObj, null, 2) + '\n';
    await ghFetch(cfg, `${repoBase}/contents/index.json`, {
      method: 'PUT',
      body: JSON.stringify({
        message: `chore(workshop): ${isUpdate ? 'update' : 'register'} ${finalId} v${validated.version} in index.json`,
        content: encodeBase64(utf8ToBytes(updatedIndexStr)),
        sha: indexSha,
        branch: branchName,
      }),
    });

    // 7. Open review Pull Request
    const prevVersion = existing ? String(existing.version || '1.0.0') : '';
    const prTitle = isUpdate
      ? `[Workshop Update][${typeLabel}] ${validated.title} v${prevVersion} → v${validated.version} - by ${validated.author}`.slice(0, 180)
      : `[Workshop][${typeLabel}] ${validated.title} - by ${validated.author}`.slice(0, 180);

    const fileLines = uploadedPaths.map((p) => `- \`${p}\``).join('\n');
    const previewBlock =
      previewRelPath && !previewRelPath.toLowerCase().endsWith('.svg')
        ? `\n### 预览图\n\n![preview](https://raw.githubusercontent.com/${cfg.owner}/${cfg.repo}/${encodeGitHubPath(branchName)}/${encodeGitHubPath(previewRelPath)})\n`
        : '';

    const ownerBadge = !isUpdate
      ? (entry.editHash ? '已绑定 SHA-256 编辑密钥' : '未提供编辑密钥')
      : unverifiedLegacyOwner
        ? '⚠️ 原条目未绑定编辑密钥，请维护者人工核验是否为原作者提交'
        : '✓ 编辑密钥 SHA-256 校验通过';

    const updateRows = isUpdate
      ? [
          `| 版本变化 | \`v${escapeMdCell(prevVersion)}\` → \`v${escapeMdCell(validated.version)}\` |`,
          `| 更新说明 | ${escapeMdCell(validated.changelog || '（未填写）')} |`,
          `| 归属校验 | ${ownerBadge} |`,
        ]
      : [`| 归属校验 | ${ownerBadge} |`];

    const prBody = [
      isUpdate ? '## NekoStage 创意工坊版本更新申请' : '## NekoStage 创意工坊自动投稿',
      '',
      '| 字段 | 内容 |',
      '| :--- | :--- |',
      `| 作品 ID | \`${escapeMdCell(finalId)}\` |`,
      `| 分类 | ${escapeMdCell(typeLabel)} (\`${escapeMdCell(validated.type)}\`) |`,
      `| 标题 | ${escapeMdCell(validated.title)} |`,
      `| 作者 | ${escapeMdCell(validated.author)} |`,
      `| 版本 | \`${escapeMdCell(validated.version)}\` |`,
      ...updateRows,
      `| 标签 | ${validated.tags.length ? validated.tags.map((t) => `\`${escapeMdCell(t)}\``).join(' ') : '无'} |`,
      `| 简介 | ${escapeMdCell(validated.description)} |`,
      '',
      isUpdate ? '### 本次写入文件' : '### 新增文件',
      '',
      fileLines,
      previewBlock,
      '---',
      '',
      '- [ ] 确认内容合规、无恶意代码与侵权素材',
      '- 确认无误后直接点击 **Merge pull request** 即可上线，所有客户端刷新广场后可立即下载或更新。',
    ].join('\n');

    const pr = await ghFetch(cfg, `${repoBase}/pulls`, {
      method: 'POST',
      body: JSON.stringify({
        title: prTitle,
        head: branchName,
        base: cfg.branch,
        body: prBody,
      }),
    });

    // 8. Best-effort labels
    if (pr && pr.number) {
      const labels = isUpdate
        ? ['workshop-submission', 'workshop-update', validated.type]
        : ['workshop-submission', validated.type];
      const labelPromise = ghFetch(cfg, `${repoBase}/issues/${pr.number}/labels`, {
        method: 'POST',
        body: JSON.stringify({ labels }),
      }).catch(() => {});
      if (ctx && typeof ctx.waitUntil === 'function') {
        ctx.waitUntil(labelPromise);
      } else {
        await labelPromise;
      }
    }

    return jsonResponse({
      ok: true,
      mode: isUpdate ? 'update' : 'create',
      id: finalId,
      previousVersion: isUpdate ? prevVersion : undefined,
      version: validated.version,
      prNumber: pr?.number || 0,
      prUrl: pr?.html_url || '',
      branch: branchName,
      remainingQuota: rl.remaining,
    });
  } catch (err) {
    const status = err && err.status === 401 ? 502 : err && err.status === 403 ? 502 : 500;
    const msg =
      err && err.status === 401
        ? '网关 GitHub Token 无效或已过期'
        : err && err.status === 403
          ? '网关 GitHub Token 权限不足或触发 GitHub 限流'
          : err && err.status === 409
            ? '索引文件恰好发生并发更新，请稍后重新提交一次'
            : `创建审核 PR 失败：${err?.message || '未知错误'}`;
    return jsonResponse({ ok: false, error: msg }, status);
  }
}

export default {
  async fetch(request, env, ctx) {
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, '') || '/';

    if (request.method === 'GET' && (path === '/' || path === '/health')) {
      const cfg = getConfig(env);
      return jsonResponse({
        ok: true,
        service: 'nekostage-workshop-gateway',
        version: GATEWAY_VERSION,
        capabilities: ['create', 'update'],
        repo: `${cfg.owner}/${cfg.repo}`,
        branch: cfg.branch,
        configured: Boolean(cfg.token),
        maxFileBytes: cfg.maxFileBytes,
        maxTextBytes: cfg.maxTextBytes,
        allowedTypes: ALLOWED_TYPES,
      });
    }

    if (request.method === 'POST' && path === '/api/submit') {
      return handleSubmitRequest(request, env, ctx);
    }

    return jsonResponse({ ok: false, error: 'Not Found' }, 404);
  },
};
