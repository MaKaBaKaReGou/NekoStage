// NekoStage 舞台背景动态氛围特效引擎（Canvas 2D 轻量化粒子 + 光影呼吸，0 外部依赖）
// Original Project By ともこ (MaKaBaKaReGou)
// 支持官方 4 张场景背景默认匹配，以及用户导入/AI 生图背景自由选配

export const BG_EFFECT_PRESETS = [
  { id: 'auto', label: '智能匹配', short: '自动', desc: '自动跟随当前背景自带的氛围特效' },
  { id: 'sunbeam', label: '午后光尘', short: '光尘', desc: '暖金丁达尔光束呼吸 + 慢漂浮光尘' },
  { id: 'sunset', label: '晚霞微风', short: '晚霞', desc: '橘紫晚霞柔光流淌 + 晚风花瓣与光点' },
  { id: 'rain', label: '细雨暖光', short: '细雨', desc: '斜落细雨丝 + 暖黄/靛蓝散景光斑呼吸' },
  { id: 'moonlight', label: '静夜星尘', short: '星尘', desc: '柔和月光斜洒 + 缓慢升腾的静谧星尘' },
  { id: 'sakura', label: '樱吹雪', short: '樱花', desc: '双层景深粉色花瓣随风翻转飘落' },
  { id: 'snow', label: '初雪纷飞', short: '飘雪', desc: '柔焦冬雪轻缓摇曳飘落' },
  { id: 'firefly', label: '仲夏萤火', short: '萤火', desc: '暖黄绿萤火虫柔和明灭漫游' },
  { id: 'none', label: '静止无特效', short: '关闭', desc: '纯静态背景显示，不播放粒子与镜头微动' },
];

export const BG_EFFECT_MAP = Object.fromEntries(BG_EFFECT_PRESETS.map((p) => [p.id, p]));

export const BG_EFFECT_CYCLE_IDS = ['sunbeam', 'sunset', 'rain', 'moonlight', 'sakura', 'snow', 'firefly', 'none'];

export function getBgEffectLabel(id, { short = false } = {}) {
  const item = BG_EFFECT_MAP[id] || BG_EFFECT_MAP.none;
  return short ? item.short : item.label;
}

export function createStageBgFxEngine(canvas) {
  if (!canvas) {
    return {
      setEffect() {},
      setActive() {},
      setPointer() {},
      setLowPower() {},
      destroy() {},
    };
  }
  const ctx = canvas.getContext('2d');
  let rafId = 0;
  let active = false;
  let lowPower = false;
  let effect = 'none';
  let width = 1280;
  let height = 720;
  let dpr = 1;
  let lastTs = 0;
  let elapsed = 0;
  let ptrX = 0.5;
  let ptrY = 0.5;
  let smoothPtrX = 0.5;
  let smoothPtrY = 0.5;
  let particles = [];
  let bokehs = [];

  const rand = (min, max) => min + Math.random() * (max - min);

  function resize() {
    const rect = canvas.getBoundingClientRect();
    width = Math.max(320, Math.round(rect.width || window.innerWidth || 1280));
    height = Math.max(200, Math.round(rect.height || window.innerHeight || 720));
    dpr = Math.min(window.devicePixelRatio || 1, lowPower ? 1 : 1.5);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function seedParticles() {
    particles = [];
    bokehs = [];
    const scale = lowPower ? 0.52 : 1;

    if (effect === 'sunbeam') {
      const count = Math.round(44 * scale);
      for (let i = 0; i < count; i++) {
        particles.push({
          x: rand(0, width),
          y: rand(0, height),
          r: rand(1.1, 3.6),
          vx: rand(-6, 12),
          vy: rand(-10, -2.5),
          alpha: rand(0.18, 0.65),
          phase: rand(0, Math.PI * 2),
          twinkle: rand(0.7, 1.9),
          warm: Math.random() > 0.25,
        });
      }
    } else if (effect === 'sunset') {
      const dustCount = Math.round(32 * scale);
      for (let i = 0; i < dustCount; i++) {
        particles.push({
          kind: 'mote',
          x: rand(0, width),
          y: rand(0, height),
          r: rand(1.2, 3.2),
          vx: rand(10, 26),
          vy: rand(-6, 4),
          alpha: rand(0.22, 0.62),
          phase: rand(0, Math.PI * 2),
          twinkle: rand(0.8, 1.8),
        });
      }
      const petalCount = Math.round(14 * scale);
      for (let i = 0; i < petalCount; i++) {
        particles.push({
          kind: 'petal',
          x: rand(-60, width),
          y: rand(0, height),
          size: rand(5, 10),
          vx: rand(26, 56),
          vy: rand(10, 28),
          rot: rand(0, Math.PI * 2),
          vrot: rand(-1.6, 1.6),
          flip: rand(0, Math.PI * 2),
          vflip: rand(1.2, 2.8),
          alpha: rand(0.35, 0.72),
          hue: rand(345, 378) % 360,
        });
      }
    } else if (effect === 'rain') {
      const dropCount = Math.round(84 * scale);
      for (let i = 0; i < dropCount; i++) {
        const depth = rand(0.45, 1.2);
        particles.push({
          x: rand(-120, width + 120),
          y: rand(0, height),
          len: rand(18, 42) * depth,
          speed: rand(340, 560) * depth,
          wind: rand(-75, -52),
          alpha: rand(0.1, 0.28) * depth,
          w: rand(0.7, 1.35) * depth,
        });
      }
      const bCount = Math.round(18 * scale);
      for (let i = 0; i < bCount; i++) {
        bokehs.push({
          x: rand(0, width),
          y: rand(0, height * 0.82),
          r: rand(16, 54),
          alpha: rand(0.05, 0.14),
          phase: rand(0, Math.PI * 2),
          speed: rand(0.4, 1.1),
          warm: Math.random() > 0.36,
        });
      }
    } else if (effect === 'moonlight') {
      const count = Math.round(48 * scale);
      for (let i = 0; i < count; i++) {
        particles.push({
          x: rand(0, width),
          y: rand(0, height),
          r: rand(0.9, 2.8),
          vx: rand(-5, 5),
          vy: rand(-14, -4),
          alpha: rand(0.2, 0.72),
          phase: rand(0, Math.PI * 2),
          twinkle: rand(0.8, 2.2),
          tint: Math.random() > 0.3 ? 'moon' : 'lamp',
        });
      }
    } else if (effect === 'sakura') {
      const count = Math.round(34 * scale);
      for (let i = 0; i < count; i++) {
        const depth = rand(0.55, 1.25);
        particles.push({
          x: rand(-80, width + 80),
          y: rand(-40, height),
          size: rand(6.5, 13.5) * depth,
          vx: rand(18, 44) * depth,
          vy: rand(26, 58) * depth,
          swayAmp: rand(10, 26),
          swayFreq: rand(0.7, 1.6),
          rot: rand(0, Math.PI * 2),
          vrot: rand(-1.4, 1.4),
          flip: rand(0, Math.PI * 2),
          vflip: rand(1.1, 2.6),
          alpha: rand(0.42, 0.85),
          phase: rand(0, Math.PI * 2),
        });
      }
    } else if (effect === 'snow') {
      const count = Math.round(68 * scale);
      for (let i = 0; i < count; i++) {
        const depth = rand(0.4, 1.25);
        particles.push({
          x: rand(0, width),
          y: rand(0, height),
          r: rand(1.3, 4.4) * depth,
          vx: rand(-14, 18) * depth,
          vy: rand(24, 62) * depth,
          sway: rand(8, 22),
          phase: rand(0, Math.PI * 2),
          alpha: rand(0.28, 0.82),
        });
      }
    } else if (effect === 'firefly') {
      const count = Math.round(28 * scale);
      for (let i = 0; i < count; i++) {
        particles.push({
          x: rand(0, width),
          y: rand(height * 0.14, height * 0.92),
          r: rand(2.0, 4.5),
          vx: rand(-16, 16),
          vy: rand(-14, 12),
          phase: rand(0, Math.PI * 2),
          pulse: rand(1.0, 2.4),
          turnPhase: rand(0, Math.PI * 2),
          alpha: rand(0.45, 0.92),
        });
      }
    }
  }

  function drawSunbeam(dt, ox, oy) {
    const breathe = 0.84 + 0.16 * Math.sin(elapsed * 0.55);
    ctx.save();
    ctx.globalCompositeOperation = 'screen';
    const rays = [
      { x: width * 0.14 + ox * 14, w: width * 0.17, a: 0.085 * breathe },
      { x: width * 0.34 + ox * 18, w: width * 0.22, a: 0.068 * breathe },
      { x: width * 0.62 + ox * 12, w: width * 0.16, a: 0.052 * (1.7 - breathe) },
    ];
    rays.forEach((ray) => {
      const g = ctx.createLinearGradient(ray.x, 0, ray.x + width * 0.28, height * 0.92);
      g.addColorStop(0, `rgba(255, 240, 200, ${ray.a})`);
      g.addColorStop(0.55, `rgba(255, 226, 168, ${ray.a * 0.45})`);
      g.addColorStop(1, 'rgba(255, 226, 168, 0)');
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.moveTo(ray.x, -20);
      ctx.lineTo(ray.x + ray.w, -20);
      ctx.lineTo(ray.x + ray.w + width * 0.32, height + 20);
      ctx.lineTo(ray.x + width * 0.18, height + 20);
      ctx.closePath();
      ctx.fill();
    });

    for (const p of particles) {
      p.x += (p.vx + Math.sin(elapsed * 0.7 + p.phase) * 5) * dt;
      p.y += p.vy * dt;
      if (p.y < -12) { p.y = height + 10; p.x = rand(0, width); }
      if (p.x > width + 12) p.x = -10;
      if (p.x < -12) p.x = width + 10;
      const a = p.alpha * (0.45 + 0.55 * Math.sin(elapsed * p.twinkle + p.phase));
      const px = p.x + ox * 18;
      const py = p.y + oy * 12;
      const rad = ctx.createRadialGradient(px, py, 0, px, py, p.r * 3.2);
      rad.addColorStop(0, p.warm ? `rgba(255, 244, 210, ${a})` : `rgba(255, 255, 255, ${a})`);
      rad.addColorStop(1, 'rgba(255, 232, 180, 0)');
      ctx.fillStyle = rad;
      ctx.beginPath();
      ctx.arc(px, py, p.r * 3.2, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function drawSunset(dt, ox, oy) {
    const breathe = 0.8 + 0.2 * Math.sin(elapsed * 0.45);
    ctx.save();
    ctx.globalCompositeOperation = 'screen';
    const glow = ctx.createRadialGradient(
      width * 0.74 + ox * 24,
      height * 0.28 + oy * 14,
      10,
      width * 0.74 + ox * 24,
      height * 0.28 + oy * 14,
      width * 0.58,
    );
    glow.addColorStop(0, `rgba(255, 168, 110, ${0.14 * breathe})`);
    glow.addColorStop(0.45, `rgba(248, 122, 148, ${0.07 * breathe})`);
    glow.addColorStop(1, 'rgba(120, 60, 140, 0)');
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, width, height);

    for (const p of particles) {
      if (p.kind === 'mote') {
        p.x += p.vx * dt;
        p.y += (p.vy + Math.sin(elapsed * 0.9 + p.phase) * 4) * dt;
        if (p.x > width + 16) { p.x = -12; p.y = rand(0, height); }
        if (p.y < -12) p.y = height + 10;
        if (p.y > height + 12) p.y = -10;
        const a = p.alpha * (0.45 + 0.55 * Math.sin(elapsed * p.twinkle + p.phase));
        const px = p.x + ox * 16;
        const py = p.y + oy * 10;
        const rad = ctx.createRadialGradient(px, py, 0, px, py, p.r * 3.4);
        rad.addColorStop(0, `rgba(255, 214, 165, ${a})`);
        rad.addColorStop(1, 'rgba(255, 160, 110, 0)');
        ctx.fillStyle = rad;
        ctx.beginPath();
        ctx.arc(px, py, p.r * 3.4, 0, Math.PI * 2);
        ctx.fill();
      } else {
        p.x += p.vx * dt;
        p.y += (p.vy + Math.sin(elapsed * 1.4 + p.flip) * 10) * dt;
        p.rot += p.vrot * dt;
        p.flip += p.vflip * dt;
        if (p.x > width + 30 || p.y > height + 30) {
          p.x = rand(-60, width * 0.45);
          p.y = rand(-30, height * 0.45);
        }
        ctx.save();
        ctx.translate(p.x + ox * 24, p.y + oy * 14);
        ctx.rotate(p.rot);
        ctx.scale(1, 0.35 + 0.65 * Math.abs(Math.cos(p.flip)));
        ctx.fillStyle = `hsla(${p.hue}, 88%, 82%, ${p.alpha})`;
        ctx.beginPath();
        ctx.moveTo(0, -p.size * 0.5);
        ctx.bezierCurveTo(p.size * 0.65, -p.size * 0.3, p.size * 0.65, p.size * 0.55, 0, p.size * 0.72);
        ctx.bezierCurveTo(-p.size * 0.65, p.size * 0.55, -p.size * 0.65, -p.size * 0.3, 0, -p.size * 0.5);
        ctx.fill();
        ctx.restore();
      }
    }
    ctx.restore();
  }

  function drawRain(dt, ox, oy) {
    ctx.save();
    ctx.globalCompositeOperation = 'screen';
    for (const b of bokehs) {
      const a = b.alpha * (0.65 + 0.35 * Math.sin(elapsed * b.speed + b.phase));
      const bx = b.x + ox * 20;
      const by = b.y + oy * 12;
      const rad = ctx.createRadialGradient(bx, by, b.r * 0.1, bx, by, b.r);
      if (b.warm) {
        rad.addColorStop(0, `rgba(255, 206, 132, ${a})`);
        rad.addColorStop(0.7, `rgba(255, 178, 96, ${a * 0.35})`);
        rad.addColorStop(1, 'rgba(255, 178, 96, 0)');
      } else {
        rad.addColorStop(0, `rgba(148, 198, 255, ${a})`);
        rad.addColorStop(0.7, `rgba(116, 168, 245, ${a * 0.35})`);
        rad.addColorStop(1, 'rgba(116, 168, 245, 0)');
      }
      ctx.fillStyle = rad;
      ctx.beginPath();
      ctx.arc(bx, by, b.r, 0, Math.PI * 2);
      ctx.fill();
    }

    ctx.lineCap = 'round';
    for (const p of particles) {
      p.x += p.wind * dt;
      p.y += p.speed * dt;
      if (p.y > height + 50 || p.x < -140) {
        p.x = rand(-40, width + 140);
        p.y = rand(-80, -10);
      }
      ctx.strokeStyle = `rgba(198, 224, 255, ${p.alpha})`;
      ctx.lineWidth = p.w;
      ctx.beginPath();
      ctx.moveTo(p.x + ox * 10, p.y);
      ctx.lineTo(p.x + ox * 10 + p.wind * 0.055, p.y + p.len);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawMoonlight(dt, ox, oy) {
    const breathe = 0.82 + 0.18 * Math.sin(elapsed * 0.42);
    ctx.save();
    ctx.globalCompositeOperation = 'screen';
    const moon = ctx.createRadialGradient(
      width * 0.24 + ox * 18,
      height * 0.16 + oy * 10,
      10,
      width * 0.24 + ox * 18,
      height * 0.16 + oy * 10,
      width * 0.48,
    );
    moon.addColorStop(0, `rgba(164, 202, 255, ${0.11 * breathe})`);
    moon.addColorStop(0.55, `rgba(112, 152, 232, ${0.045 * breathe})`);
    moon.addColorStop(1, 'rgba(80, 110, 190, 0)');
    ctx.fillStyle = moon;
    ctx.fillRect(0, 0, width, height);

    const lamp = ctx.createRadialGradient(
      width * 0.78 - ox * 14,
      height * 0.66 - oy * 10,
      8,
      width * 0.78 - ox * 14,
      height * 0.66 - oy * 10,
      width * 0.3,
    );
    lamp.addColorStop(0, `rgba(255, 204, 138, ${0.08 * (1.7 - breathe)})`);
    lamp.addColorStop(1, 'rgba(255, 190, 120, 0)');
    ctx.fillStyle = lamp;
    ctx.fillRect(0, 0, width, height);

    for (const p of particles) {
      p.x += (p.vx + Math.sin(elapsed * 0.6 + p.phase) * 4) * dt;
      p.y += p.vy * dt;
      if (p.y < -10) { p.y = height + 10; p.x = rand(0, width); }
      if (p.x < -10) p.x = width + 10;
      if (p.x > width + 10) p.x = -10;
      const a = p.alpha * (0.35 + 0.65 * Math.sin(elapsed * p.twinkle + p.phase));
      const px = p.x + ox * 16;
      const py = p.y + oy * 10;
      const rad = ctx.createRadialGradient(px, py, 0, px, py, p.r * 3.4);
      rad.addColorStop(
        0,
        p.tint === 'moon' ? `rgba(196, 224, 255, ${a})` : `rgba(255, 224, 178, ${a})`,
      );
      rad.addColorStop(1, 'rgba(160, 200, 255, 0)');
      ctx.fillStyle = rad;
      ctx.beginPath();
      ctx.arc(px, py, p.r * 3.4, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function drawSakura(dt, ox, oy) {
    ctx.save();
    for (const p of particles) {
      p.x += (p.vx + Math.sin(elapsed * p.swayFreq + p.phase) * p.swayAmp) * dt;
      p.y += p.vy * dt;
      p.rot += p.vrot * dt;
      p.flip += p.vflip * dt;
      if (p.y > height + 30 || p.x > width + 60) {
        p.x = rand(-90, width * 0.85);
        p.y = rand(-40, -10);
      }
      ctx.save();
      ctx.translate(p.x + ox * 24, p.y + oy * 14);
      ctx.rotate(p.rot);
      ctx.scale(1, 0.32 + 0.68 * Math.abs(Math.cos(p.flip)));
      const g = ctx.createLinearGradient(0, -p.size * 0.5, 0, p.size * 0.65);
      g.addColorStop(0, `rgba(255, 232, 240, ${p.alpha})`);
      g.addColorStop(1, `rgba(255, 172, 202, ${p.alpha * 0.88})`);
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.moveTo(0, -p.size * 0.45);
      ctx.bezierCurveTo(p.size * 0.62, -p.size * 0.68, p.size * 0.72, p.size * 0.35, 0, p.size * 0.68);
      ctx.bezierCurveTo(-p.size * 0.72, p.size * 0.35, -p.size * 0.62, -p.size * 0.68, 0, -p.size * 0.45);
      ctx.fill();
      ctx.restore();
    }
    ctx.restore();
  }

  function drawSnow(dt, ox, oy) {
    ctx.save();
    for (const p of particles) {
      p.x += (p.vx + Math.sin(elapsed * 0.9 + p.phase) * p.sway) * dt;
      p.y += p.vy * dt;
      if (p.y > height + 16) { p.y = -12; p.x = rand(0, width); }
      if (p.x > width + 16) p.x = -12;
      if (p.x < -16) p.x = width + 12;
      const px = p.x + ox * 18;
      const py = p.y + oy * 10;
      const rad = ctx.createRadialGradient(px, py, 0, px, py, p.r * 2.1);
      rad.addColorStop(0, `rgba(244, 249, 255, ${p.alpha})`);
      rad.addColorStop(0.55, `rgba(220, 236, 255, ${p.alpha * 0.55})`);
      rad.addColorStop(1, 'rgba(220, 236, 255, 0)');
      ctx.fillStyle = rad;
      ctx.beginPath();
      ctx.arc(px, py, p.r * 2.1, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function drawFirefly(dt, ox, oy) {
    ctx.save();
    ctx.globalCompositeOperation = 'screen';
    for (const p of particles) {
      p.turnPhase += dt * 0.65;
      p.x += (p.vx + Math.cos(p.turnPhase) * 14) * dt;
      p.y += (p.vy + Math.sin(p.turnPhase * 1.3) * 10) * dt;
      if (p.x < -20) p.x = width + 18;
      if (p.x > width + 20) p.x = -18;
      if (p.y < height * 0.08) p.y = height * 0.92;
      if (p.y > height * 0.96) p.y = height * 0.14;
      const pulse = 0.2 + 0.8 * Math.pow(0.5 + 0.5 * Math.sin(elapsed * p.pulse + p.phase), 1.6);
      const a = p.alpha * pulse;
      const px = p.x + ox * 20;
      const py = p.y + oy * 12;
      const rad = ctx.createRadialGradient(px, py, 0, px, py, p.r * 5.2);
      rad.addColorStop(0, `rgba(255, 252, 200, ${a})`);
      rad.addColorStop(0.32, `rgba(216, 255, 134, ${a * 0.58})`);
      rad.addColorStop(1, 'rgba(160, 235, 90, 0)');
      ctx.fillStyle = rad;
      ctx.beginPath();
      ctx.arc(px, py, p.r * 5.2, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function tick(ts) {
    if (!active || effect === 'none') {
      rafId = 0;
      return;
    }
    if (!lastTs) lastTs = ts;
    const dt = Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000));
    lastTs = ts;
    elapsed += dt;

    smoothPtrX += (ptrX - smoothPtrX) * Math.min(1, dt * 3.5);
    smoothPtrY += (ptrY - smoothPtrY) * Math.min(1, dt * 3.5);
    const ox = smoothPtrX - 0.5;
    const oy = smoothPtrY - 0.5;

    ctx.clearRect(0, 0, width, height);
    if (effect === 'sunbeam') drawSunbeam(dt, ox, oy);
    else if (effect === 'sunset') drawSunset(dt, ox, oy);
    else if (effect === 'rain') drawRain(dt, ox, oy);
    else if (effect === 'moonlight') drawMoonlight(dt, ox, oy);
    else if (effect === 'sakura') drawSakura(dt, ox, oy);
    else if (effect === 'snow') drawSnow(dt, ox, oy);
    else if (effect === 'firefly') drawFirefly(dt, ox, oy);

    rafId = requestAnimationFrame(tick);
  }

  function startLoop() {
    if (rafId || !active || effect === 'none') return;
    lastTs = 0;
    rafId = requestAnimationFrame(tick);
  }

  function stopLoop() {
    if (rafId) {
      cancelAnimationFrame(rafId);
      rafId = 0;
    }
    ctx.clearRect(0, 0, width, height);
  }

  const onResize = () => {
    resize();
    if (effect !== 'none') seedParticles();
  };
  const onVis = () => {
    if (document.hidden) {
      if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = 0;
      }
    } else if (active && effect !== 'none') {
      startLoop();
    }
  };
  window.addEventListener('resize', onResize);
  document.addEventListener('visibilitychange', onVis);
  resize();

  return {
    setEffect(nextEffect) {
      const safe = BG_EFFECT_MAP[nextEffect] && nextEffect !== 'auto' ? nextEffect : 'none';
      if (safe === effect && (safe === 'none' || particles.length > 0)) {
        if (active && safe !== 'none') startLoop();
        return;
      }
      effect = safe;
      if (effect === 'none') {
        stopLoop();
        return;
      }
      resize();
      seedParticles();
      if (active) startLoop();
    },
    setActive(isOn) {
      active = Boolean(isOn);
      if (active && effect !== 'none') {
        resize();
        if (!particles.length) seedParticles();
        startLoop();
      } else {
        stopLoop();
      }
    },
    setPointer(nx, ny) {
      ptrX = Math.max(0, Math.min(1, Number(nx) || 0.5));
      ptrY = Math.max(0, Math.min(1, Number(ny) || 0.5));
    },
    setLowPower(flag) {
      const next = Boolean(flag);
      if (next !== lowPower) {
        lowPower = next;
        resize();
        if (effect !== 'none') seedParticles();
      }
    },
    destroy() {
      stopLoop();
      window.removeEventListener('resize', onResize);
      document.removeEventListener('visibilitychange', onVis);
    },
  };
}
