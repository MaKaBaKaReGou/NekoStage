// NekoStage 统一语音识别 (ASR) 引擎：主舞台 · 桌宠 · 视频/语音通话共享
// Original Project By ともこ (MaKaBaKaReGou)
// 支持 Web Speech API（免配置转文字）、Whisper 兼容接口（/api/asr/transcribe）、以及多模态 AI 直听原声（input_audio）

export const DEFAULT_ASR_CONFIG = {
  provider: 'webspeech', // webspeech | whisper | direct_ai
  lang: 'zh-CN', // zh-CN | ja-JP | en-US | auto
  autoSend: true,
  baseUrl: '',
  apiKey: '',
  model: 'whisper-1',
  micDeviceId: '', // '' 表示跟随系统默认麦克风
};

export function normalizeAsrConfig(raw, fallbackApi = {}) {
  const src = raw && typeof raw === 'object' ? raw : {};
  const prov = ['webspeech', 'whisper', 'direct_ai'].includes(src.provider) ? src.provider : 'webspeech';
  return {
    provider: prov,
    lang: String(src.lang || 'zh-CN'),
    autoSend: src.autoSend !== false,
    baseUrl: String(src.baseUrl || '').trim() || String(fallbackApi.baseUrl || '').trim(),
    apiKey: String(src.apiKey || '').trim() || String(fallbackApi.apiKey || '').trim(),
    model: String(src.model || 'whisper-1').trim() || 'whisper-1',
    micDeviceId: String(src.micDeviceId || '').trim(),
  };
}

export async function checkMicHardwareAvailable() {
  if (!navigator.mediaDevices?.enumerateDevices) return null; // 无法探测时不误拦
  try {
    const list = await navigator.mediaDevices.enumerateDevices();
    const mics = (list || []).filter((d) => d && d.kind === 'audioinput');
    return mics.length > 0;
  } catch {
    return null;
  }
}

function buildAudioConstraint(micDeviceId = '') {
  const base = {
    echoCancellation: true,
    noiseSuppression: true,
    autoGainControl: true,
  };
  const id = String(micDeviceId || '').trim();
  if (id) {
    base.deviceId = { ideal: id };
  }
  return base;
}

function formatMicErrorMessage(err) {
  const name = String(err?.name || '');
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
    return '未检测到可用麦克风设备，请先连接麦克风后再试。';
  }
  if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
    return '麦克风权限被拒绝，请在 Windows 隐私设置中允许本应用访问麦克风。';
  }
  if (name === 'NotReadableError' || name === 'TrackStartError') {
    return '麦克风正被其他程序占用，请关闭占用后重试。';
  }
  return `无法打开麦克风：${err?.message || '权限被拒绝或无可用麦克风'}`;
}

export function isWebSpeechSupported() {
  return Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
}

function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => resolve(String(reader.result || ''));
    reader.onerror = () => reject(new Error('读取录音数据失败'));
    reader.readAsDataURL(blob);
  });
}

function pickBestAudioMime() {
  if (typeof MediaRecorder === 'undefined') return 'audio/webm';
  const candidates = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/ogg;codecs=opus',
    'audio/mp4',
  ];
  for (const m of candidates) {
    try {
      if (MediaRecorder.isTypeSupported(m)) return m;
    } catch {
      // ignore
    }
  }
  return '';
}

function arrayBufferToBase64(buf) {
  const bytes = new Uint8Array(buf);
  let bin = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    bin += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(bin);
}

function encodeMonoPcm16Wav(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeStr = (off, str) => {
    for (let i = 0; i < str.length; i += 1) view.setUint8(off + i, str.charCodeAt(i));
  };
  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, 'data');
  view.setUint32(40, samples.length * 2, true);
  let offset = 44;
  for (let i = 0; i < samples.length; i += 1) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    offset += 2;
  }
  return buffer;
}

async function encodeBlobToWavPayload(blob, fallbackMime = 'audio/webm') {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (AudioCtx) {
      const ab = await blob.arrayBuffer();
      const ctx = new AudioCtx();
      try {
        const decoded = await ctx.decodeAudioData(ab.slice(0));
        const durationSec = Number(decoded.duration || 0);
        const targetRate = 16000;
        const length = Math.max(1, Math.ceil(durationSec * targetRate));
        let monoData = null;
        if (typeof OfflineAudioContext !== 'undefined') {
          const offline = new OfflineAudioContext(1, length, targetRate);
          const src = offline.createBufferSource();
          src.buffer = decoded;
          src.connect(offline.destination);
          src.start(0);
          const rendered = await offline.startRendering();
          monoData = rendered.getChannelData(0);
        } else {
          monoData = decoded.getChannelData(0);
        }
        const wavBuf = encodeMonoPcm16Wav(monoData, typeof OfflineAudioContext !== 'undefined' ? targetRate : decoded.sampleRate);
        const rawB64 = arrayBufferToBase64(wavBuf);
        return {
          audioBase64: rawB64,
          dataUrl: `data:audio/wav;base64,${rawB64}`,
          audioFormat: 'wav',
          mimeType: 'audio/wav',
          durationSec,
          size: wavBuf.byteLength,
        };
      } finally {
        try { await ctx.close(); } catch {}
      }
    }
  } catch {
    // 浏览器解码失败时退回原始录音封装
  }
  const dataUrl = await blobToBase64(blob);
  const rawB64 = dataUrl.includes(',') ? dataUrl.split(',', 2)[1] : dataUrl;
  const cleanMime = String(fallbackMime || blob.type || 'audio/webm').split(';')[0];
  const ext = cleanMime.includes('mp4') ? 'mp4' : (cleanMime.includes('ogg') ? 'ogg' : (cleanMime.includes('wav') ? 'wav' : 'webm'));
  return {
    audioBase64: rawB64,
    dataUrl,
    audioFormat: ext,
    mimeType: cleanMime,
    durationSec: 0,
    size: blob.size || 0,
  };
}

const ZERO_BANDS_9 = Object.freeze([0, 0, 0, 0, 0, 0, 0, 0, 0]);

function extractVoiceBands9(analyser, freqBuf) {
  analyser.getByteFrequencyData(freqBuf);
  const len = freqBuf.length;
  if (!len) return ZERO_BANDS_9.slice();
  // 人声核心频段采样（覆盖基频到清晰泛音），再对称映射到 9 根美观柱条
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
    // 轻微底噪门控，安静时乖乖归零
    return avg < 0.045 ? 0 : Math.min(1, (avg - 0.04) * 1.65);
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

export function createAsrController({
  getConfig,
  onStateChange = () => {},
  onInterim = () => {},
  onResult = () => {},
  onAudioReady = null,
  onError = () => {},
  onVolume = null,
} = {}) {
  let state = 'idle'; // idle | starting | listening | processing
  let activeRecognition = null;
  let mediaStream = null;
  let mediaRecorder = null;
  let recordedChunks = [];
  let vadAudioCtx = null;
  let vadRaf = 0;
  let monitorStream = null;
  let monitorAudioCtx = null;
  let monitorRaf = 0;
  let webSpeechStopTimer = null;
  let recorderStopTimer = null;
  let finalizeWebSpeechNow = null;
  let cancelFlag = false;
  let stopRequested = false;
  let sessionSeq = 0;
  let activeMode = '';

  function setState(next, detail = '') {
    state = next;
    try {
      onStateChange(next, detail);
    } catch {
      // ignore
    }
  }

  function emitSilenceVolume() {
    if (typeof onVolume === 'function') {
      try {
        onVolume(0, ZERO_BANDS_9.slice());
      } catch {
        // ignore
      }
    }
  }

  function stopMicMonitor() {
    if (monitorRaf) {
      cancelAnimationFrame(monitorRaf);
      monitorRaf = 0;
    }
    if (monitorAudioCtx) {
      try {
        monitorAudioCtx.close();
      } catch {
        // ignore
      }
      monitorAudioCtx = null;
    }
    if (monitorStream) {
      try {
        monitorStream.getTracks().forEach((t) => t.stop());
      } catch {
        // ignore
      }
      monitorStream = null;
    }
    emitSilenceVolume();
  }

  async function startMicMonitor(mySeq, micDeviceId = '') {
    if (typeof onVolume !== 'function' || !navigator.mediaDevices?.getUserMedia) return;
    stopMicMonitor();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: buildAudioConstraint(micDeviceId),
      });
      if (mySeq !== sessionSeq || cancelFlag || stopRequested || (state !== 'listening' && state !== 'starting')) {
        try { stream.getTracks().forEach((t) => t.stop()); } catch {}
        return;
      }
      monitorStream = stream;
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      monitorAudioCtx = new AudioCtx();
      if (monitorAudioCtx.state === 'suspended') monitorAudioCtx.resume().catch(() => {});
      const src = monitorAudioCtx.createMediaStreamSource(stream);
      const analyser = monitorAudioCtx.createAnalyser();
      analyser.fftSize = 256;
      analyser.smoothingTimeConstant = 0.58;
      src.connect(analyser);
      const timeArr = new Uint8Array(analyser.fftSize);
      const freqArr = new Uint8Array(analyser.frequencyBinCount);

      const tick = () => {
        if (mySeq !== sessionSeq || !monitorStream || state !== 'listening') {
          emitSilenceVolume();
          monitorRaf = 0;
          return;
        }
        analyser.getByteTimeDomainData(timeArr);
        let sum = 0;
        for (let i = 0; i < timeArr.length; i += 1) {
          const v = (timeArr[i] - 128) / 128;
          sum += v * v;
        }
        const rms = Math.sqrt(sum / timeArr.length);
        const level = rms < 0.012 ? 0 : Math.min(1, (rms - 0.01) * 6.5);
        const bands = level > 0 ? extractVoiceBands9(analyser, freqArr) : ZERO_BANDS_9.slice();
        try {
          onVolume(level, bands);
        } catch {
          // ignore
        }
        monitorRaf = requestAnimationFrame(tick);
      };
      monitorRaf = requestAnimationFrame(tick);
    } catch {
      // 仅用于声波可视化，若麦克风被独占或无权限则静默跳过，不影响识别
    }
  }

  function clearStopTimers() {
    if (webSpeechStopTimer) {
      clearTimeout(webSpeechStopTimer);
      webSpeechStopTimer = null;
    }
    if (recorderStopTimer) {
      clearTimeout(recorderStopTimer);
      recorderStopTimer = null;
    }
  }

  function cleanupAudioHardware() {
    clearStopTimers();
    stopMicMonitor();
    if (vadRaf) {
      cancelAnimationFrame(vadRaf);
      vadRaf = 0;
    }
    if (vadAudioCtx) {
      try {
        vadAudioCtx.close();
      } catch {
        // ignore
      }
      vadAudioCtx = null;
    }
    if (mediaStream) {
      try {
        mediaStream.getTracks().forEach((t) => t.stop());
      } catch {
        // ignore
      }
      mediaStream = null;
    }
    mediaRecorder = null;
    recordedChunks = [];
  }

  function startWebSpeech(cfg, opts = {}, mySeq = sessionSeq) {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      onError('当前环境不支持浏览器内置语音识别，请在「系统设置 → 语音合成与识别」切换为 Whisper 兼容 API。');
      setState('idle');
      return false;
    }

    cancelFlag = false;
    stopRequested = false;
    activeMode = 'webspeech';
    const rec = new SpeechRec();
    activeRecognition = rec;
    rec.lang = cfg.lang && cfg.lang !== 'auto' ? cfg.lang : (navigator.language || 'zh-CN');
    rec.interimResults = true;
    rec.continuous = Boolean(opts.pushToTalk);
    rec.maxAlternatives = 1;

    let finalBuffer = '';
    let lastInterim = '';
    let delivered = false;
    let settled = false;

    const finalize = (forceAbort = false) => {
      if (settled) return;
      settled = true;
      clearStopTimers();
      stopMicMonitor();
      if (finalizeWebSpeechNow === finalize) finalizeWebSpeechNow = null;
      if (activeRecognition === rec) activeRecognition = null;
      if (activeMode === 'webspeech') activeMode = '';
      if (forceAbort) {
        try { rec.abort(); } catch {}
      }
      const text = (finalBuffer || lastInterim).trim();
      setState('idle');
      if (!cancelFlag && !delivered && text) {
        delivered = true;
        onResult(text);
      } else if (!cancelFlag && !text && typeof opts.onEmpty === 'function') {
        opts.onEmpty();
      }
    };
    finalizeWebSpeechNow = finalize;

    rec.onstart = () => {
      if (mySeq !== sessionSeq || cancelFlag) {
        try { rec.abort(); } catch {}
        return;
      }
      if (stopRequested) {
        setState('processing', '正在整理语音…');
        try { rec.stop(); } catch {}
        webSpeechStopTimer = setTimeout(() => finalize(true), 450);
        return;
      }
      setState('listening', opts.pushToTalk ? '按住 T 说话中（松开结束）…' : '正在聆听…');
      if (typeof onVolume === 'function') {
        startMicMonitor(mySeq, cfg.micDeviceId);
      }
    };

    rec.onresult = (event) => {
      if (settled || mySeq !== sessionSeq) return;
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const res = event.results[i];
        const txt = String(res?.[0]?.transcript || '');
        if (res.isFinal) {
          finalBuffer += txt;
        } else {
          interim += txt;
        }
      }
      lastInterim = interim;
      const preview = (finalBuffer + interim).trim();
      if (preview) {
        onInterim(preview);
      }
      // 如果用户已经松开 T 且收到了最终片段，立即收口不再干等
      if (stopRequested && finalBuffer.trim()) {
        finalize(true);
      }
    };

    rec.onerror = (event) => {
      const code = String(event?.error || 'unknown');
      if (cancelFlag || code === 'aborted' || settled) return;
      if (code === 'no-speech') {
        if (!opts.silentNoSpeech && !stopRequested) {
          onError('未听到清晰人声，请靠近麦克风再试一次。');
        }
        return;
      }
      const errMap = {
        'not-allowed': '麦克风权限被拒绝，请检查 Windows 隐私设置是否允许本应用访问麦克风。',
        'service-not-allowed': '语音识别服务被系统拦截，可改用 Whisper 兼容接口。',
        'audio-capture': '未检测到可用的麦克风设备。',
        network: '浏览器内置语音识别需要联网连接语音服务，离线环境请改用本地 Whisper 接口。',
      };
      onError(errMap[code] || `语音识别出错：${code}`);
    };

    rec.onend = () => {
      finalize(false);
    };

    try {
      setState('starting', opts.pushToTalk ? '按住 T 说话中（松开结束）…' : '正在启动麦克风…');
      rec.start();
      return true;
    } catch (err) {
      finalizeWebSpeechNow = null;
      activeRecognition = null;
      activeMode = '';
      stopMicMonitor();
      setState('idle');
      onError(`无法启动语音识别：${err.message || err}`);
      return false;
    }
  }

  async function startWhisperRecording(cfg, opts = {}, mode = 'whisper', mySeq = sessionSeq) {
    const isDirectAi = mode === 'direct_ai';
    if (!navigator.mediaDevices?.getUserMedia) {
      onError('当前环境不支持麦克风录音（getUserMedia 不可用）。');
      setState('idle');
      return false;
    }
    if (!isDirectAi && !cfg.baseUrl) {
      onError('请先在「系统设置 → 语音合成与识别」填写 Whisper 接口地址（或配置大模型 Base URL）。');
      setState('idle');
      return false;
    }

    cancelFlag = false;
    stopRequested = false;
    activeMode = isDirectAi ? 'direct_ai' : 'whisper';
    setState('starting', opts.pushToTalk ? '按住 T 准备录音…' : '正在打开麦克风…');
    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({
        audio: buildAudioConstraint(cfg.micDeviceId),
      });
    } catch (err) {
      if (cfg.micDeviceId && (err?.name === 'OverconstrainedError' || err?.name === 'ConstraintNotSatisfiedError')) {
        try {
          mediaStream = await navigator.mediaDevices.getUserMedia({
            audio: buildAudioConstraint(''),
          });
        } catch (fallbackErr) {
          cleanupAudioHardware();
          activeMode = '';
          setState('idle');
          onError(formatMicErrorMessage(fallbackErr));
          return false;
        }
      } else {
        cleanupAudioHardware();
        activeMode = '';
        setState('idle');
        onError(formatMicErrorMessage(err));
        return false;
      }
    }

    // 关键竞态防护：如果在等待麦克风权限/初始化期间用户已经松开 T 或取消了，立刻释放不遗留后台录音
    if (mySeq !== sessionSeq || cancelFlag || stopRequested) {
      cleanupAudioHardware();
      activeMode = '';
      setState('idle');
      if (!cancelFlag && typeof opts.onEmpty === 'function') opts.onEmpty();
      return false;
    }

    const mime = pickBestAudioMime();
    recordedChunks = [];
    try {
      mediaRecorder = mime
        ? new MediaRecorder(mediaStream, { mimeType: mime })
        : new MediaRecorder(mediaStream);
    } catch (err) {
      cleanupAudioHardware();
      activeMode = '';
      setState('idle');
      onError(`录音器初始化失败：${err?.message || err}`);
      return false;
    }

    const startedAt = Date.now();
    const isPtt = Boolean(opts.pushToTalk);
    const autoStopOnSilence = !isPtt && Boolean(opts.autoStopOnSilence);
    const silenceMs = Number(opts.silenceMs) || 1450;
    const maxRecordMs = Number(opts.maxRecordMs) || 45000;

    // 启用实时音量/频谱监测与可选静音自动截停
    if (autoStopOnSilence || typeof onVolume === 'function') {
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (AudioCtx) {
          vadAudioCtx = new AudioCtx();
          if (vadAudioCtx.state === 'suspended') vadAudioCtx.resume().catch(() => {});
          const srcNode = vadAudioCtx.createMediaStreamSource(mediaStream);
          const analyser = vadAudioCtx.createAnalyser();
          analyser.fftSize = 256;
          analyser.smoothingTimeConstant = 0.58;
          srcNode.connect(analyser);
          const dataArr = new Uint8Array(analyser.fftSize);
          const freqArr = new Uint8Array(analyser.frequencyBinCount);
          let hasSpoken = false;
          let silentSince = 0;

          const tickVad = () => {
            if (mySeq !== sessionSeq || state !== 'listening' || !mediaRecorder || mediaRecorder.state !== 'recording') {
              emitSilenceVolume();
              vadRaf = 0;
              return;
            }
            analyser.getByteTimeDomainData(dataArr);
            let sum = 0;
            for (let i = 0; i < dataArr.length; i += 1) {
              const v = (dataArr[i] - 128) / 128;
              sum += v * v;
            }
            const rms = Math.sqrt(sum / dataArr.length);
            if (typeof onVolume === 'function') {
              const level = rms < 0.012 ? 0 : Math.min(1, (rms - 0.01) * 6.5);
              const bands = level > 0 ? extractVoiceBands9(analyser, freqArr) : ZERO_BANDS_9.slice();
              onVolume(level, bands);
            }
            const now = Date.now();
            if (autoStopOnSilence) {
              if (rms > 0.022) {
                hasSpoken = true;
                silentSince = 0;
              } else if (hasSpoken) {
                if (!silentSince) silentSince = now;
                if (now - silentSince >= silenceMs) {
                  stop();
                  return;
                }
              }
            }
            if (now - startedAt >= maxRecordMs) {
              stop();
              return;
            }
            vadRaf = requestAnimationFrame(tickVad);
          };
          vadRaf = requestAnimationFrame(tickVad);
        }
      } catch {
        // 音量分析不可用时仍保留手动停止录音
      }
    }

    mediaRecorder.ondataavailable = (ev) => {
      if (ev.data && ev.data.size > 0) {
        recordedChunks.push(ev.data);
      }
    };

    mediaRecorder.onstop = async () => {
      clearStopTimers();
      const recMime = (mediaRecorder?.mimeType || mime || 'audio/webm').split(';')[0];
      const chunks = recordedChunks.slice();
      cleanupAudioHardware();
      activeMode = '';

      if (cancelFlag || mySeq !== sessionSeq) {
        setState('idle');
        return;
      }
      if (!chunks.length) {
        setState('idle');
        if (typeof opts.onEmpty === 'function') opts.onEmpty();
        return;
      }

      const blob = new Blob(chunks, { type: recMime });
      if (blob.size < 400) {
        setState('idle');
        if (!opts.silentNoSpeech) onError('录音时间太短，未能识别出语音。');
        if (typeof opts.onEmpty === 'function') opts.onEmpty();
        return;
      }

      if (isDirectAi) {
        setState('processing', '正在打包原声发给 AI…');
        try {
          const payload = await encodeBlobToWavPayload(blob, recMime);
          if (!payload.durationSec) {
            payload.durationSec = Math.max(0.4, (Date.now() - startedAt) / 1000);
          }
          setState('idle');
          if (cancelFlag || mySeq !== sessionSeq) return;
          if (typeof onAudioReady === 'function') {
            onAudioReady(payload);
          } else {
            onError('当前入口暂不支持直接发送原声，请改用 Web Speech 或 Whisper 识别。');
          }
        } catch (err) {
          setState('idle');
          if (!cancelFlag) onError(`语音打包失败：${err.message || err}`);
        }
        return;
      }

      setState('processing', '正在转写语音…');
      try {
        const audioBase64 = await blobToBase64(blob);
        const res = await fetch('/api/asr/transcribe', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            audioBase64,
            mimeType: recMime,
            baseUrl: cfg.baseUrl,
            apiKey: cfg.apiKey,
            model: cfg.model,
            language: cfg.lang,
          }),
        });
        const data = await res.json();
        setState('idle');
        if (cancelFlag || mySeq !== sessionSeq) return;
        if (!data?.ok) {
          onError(data?.error || 'Whisper 语音识别失败');
          return;
        }
        const text = String(data.text || '').trim();
        if (text) {
          onResult(text);
        } else if (typeof opts.onEmpty === 'function') {
          opts.onEmpty();
        } else if (!opts.silentNoSpeech) {
          onError('未识别到清晰话语，请再试一次。');
        }
      } catch (err) {
        setState('idle');
        if (!cancelFlag) {
          onError(`语音转写请求失败：${err.message || err}`);
        }
      }
    };

    mediaRecorder.start(160);
    const listenHint = isPtt
      ? (isDirectAi ? '按住 T 录制原声中（松开送给 AI）…' : '按住 T 说话中（松开结束）…')
      : (autoStopOnSilence
        ? (isDirectAi ? '正在聆听原声（说完自动发给 AI）…' : '正在聆听（说完自动识别）…')
        : '正在录音（再点一次完成识别）…');
    setState('listening', listenHint);
    return true;
  }

  async function start(opts = {}) {
    if (state !== 'idle') return false;
    const hasMic = await checkMicHardwareAvailable();
    if (hasMic === false) {
      onError('未检测到可用麦克风设备，无法开启语音输入（请连接麦克风后刷新设备）。');
      setState('idle');
      return false;
    }
    sessionSeq += 1;
    const mySeq = sessionSeq;
    const rawCfg = typeof getConfig === 'function' ? getConfig() : DEFAULT_ASR_CONFIG;
    const cfg = normalizeAsrConfig(rawCfg, rawCfg);
    if (cfg.provider === 'direct_ai' && typeof onAudioReady === 'function') {
      return startWhisperRecording(cfg, opts, 'direct_ai', mySeq);
    }
    if (cfg.provider === 'whisper') {
      return startWhisperRecording(cfg, opts, 'whisper', mySeq);
    }
    // Web Speech 优先；如果当前 WebView 不支持 Web Speech 且用户已经填了 Whisper/API 地址，自动回退 Whisper 录音
    if (!isWebSpeechSupported() && cfg.baseUrl) {
      return startWhisperRecording(cfg, opts, 'whisper', mySeq);
    }
    return startWebSpeech(cfg, opts, mySeq);
  }

  function stop() {
    if (state !== 'listening' && state !== 'starting') return;
    stopRequested = true;
    // 零延迟灭掉聆听灯与用户声波，彻底消除松开 T 后的手感拖滞
    stopMicMonitor();
    if (vadRaf) {
      cancelAnimationFrame(vadRaf);
      vadRaf = 0;
    }
    emitSilenceVolume();

    if (activeMode === 'webspeech' && activeRecognition) {
      setState('processing', '正在整理语音…');
      try {
        activeRecognition.stop();
      } catch {
        if (typeof finalizeWebSpeechNow === 'function') finalizeWebSpeechNow(true);
        return;
      }
      // 650ms 强制收敛兜底：彻底解决 EdgeChromium continuous=true 时 stop() 卡 3~6 秒不发 onend 的顽疾
      clearStopTimers();
      webSpeechStopTimer = setTimeout(() => {
        if (typeof finalizeWebSpeechNow === 'function') finalizeWebSpeechNow(true);
      }, 650);
    } else if ((activeMode === 'whisper' || activeMode === 'direct_ai') && mediaRecorder && mediaRecorder.state === 'recording') {
      setState('processing', activeMode === 'direct_ai' ? '正在打包原声…' : '正在转写语音…');
      try {
        mediaRecorder.stop();
      } catch {
        cleanupAudioHardware();
        activeMode = '';
        setState('idle');
        return;
      }
      clearStopTimers();
      recorderStopTimer = setTimeout(() => {
        if (state === 'processing' && mediaRecorder) {
          cleanupAudioHardware();
          activeMode = '';
          setState('idle');
        }
      }, 1500);
    } else if (state === 'starting') {
      // 仍在异步 getUserMedia 中，标记 stopRequested 后会在 resolve 瞬间自动释放，同时先把 UI 切回 idle
      setState('idle');
    }
  }

  function cancel() {
    sessionSeq += 1;
    cancelFlag = true;
    stopRequested = true;
    clearStopTimers();
    finalizeWebSpeechNow = null;
    if (activeRecognition) {
      try {
        activeRecognition.abort();
      } catch {
        // ignore
      }
      activeRecognition = null;
    }
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
      try {
        mediaRecorder.stop();
      } catch {
        // ignore
      }
    }
    cleanupAudioHardware();
    activeMode = '';
    setState('idle');
  }

  async function toggle(opts = {}) {
    if (state === 'listening' || state === 'starting') {
      stop();
      return false;
    }
    if (state === 'processing') {
      cancel();
      return false;
    }
    return start(opts);
  }

  return {
    start,
    stop,
    cancel,
    toggle,
    getState: () => state,
    isActive: () => state !== 'idle',
  };
}
