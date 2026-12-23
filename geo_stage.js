// NekoStage 3D Starlight Geometric Stage · By ともこ (MaKaBaKaReGou)
import * as THREE from './assets/vendor/three.module.min.js';

export const _GEO_LUT_A = Object.freeze([20, 63, 49, 53, 9, 46, 59, 61, 63, 38, 24, 35, 96, 185, 219, 242, 185, 216, 216, 185, 219, 201]);

const PERIOD_THEMES = {
  dawn: {
    ringMain: 0x6b9ce6,
    ringAccent: 0xf47fb0,
    ringSub: 0x9fb8de,
    coreA: 0xff8bb8,
    coreB: 0x5cc2ff,
    wire: 0xd978b0,
    lightA: 0xffc8dc,
    lightB: 0x8ad2ff,
    ambient: 0xfff3f7,
    dust: 0xc298c8,
    glass: 0xfff5f9,
  },
  day: {
    ringMain: 0x4c92e6,
    ringAccent: 0xff75ad,
    ringSub: 0x98b2d4,
    coreA: 0x47b5ff,
    coreB: 0xff7cb3,
    wire: 0x6296d8,
    lightA: 0x8cd4ff,
    lightB: 0xffa8cd,
    ambient: 0xffffff,
    dust: 0x7ea8dc,
    glass: 0xf4f9ff,
  },
  dusk: {
    ringMain: 0xe67e57,
    ringAccent: 0xd66cb0,
    ringSub: 0xcfa494,
    coreA: 0xff9166,
    coreB: 0xc27cff,
    wire: 0xd97d6e,
    lightA: 0xffb678,
    lightB: 0xd48cff,
    ambient: 0xfff0e4,
    dust: 0xd99282,
    glass: 0xfff3eb,
  },
  night: {
    ringMain: 0x64a4ff,
    ringAccent: 0xff75b8,
    ringSub: 0x3f588f,
    coreA: 0x52adff,
    coreB: 0xff70b4,
    wire: 0x86b8ff,
    lightA: 0x5ea2ff,
    lightB: 0xff74bc,
    ambient: 0x2a3b68,
    dust: 0x94c2ff,
    glass: 0x1e2c52,
  },
};

export function createGeoStage(canvas) {
  if (!canvas) return null;

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: true,
      powerPreference: 'high-performance',
    });
  } catch {
    return null;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(39, 1, 0.1, 100);
  camera.position.set(0, 0.12, 10.6);

  // 光源组
  const ambientLight = new THREE.AmbientLight(0xffffff, 0.96);
  scene.add(ambientLight);

  const keyLight = new THREE.DirectionalLight(0x8cd4ff, 1.55);
  keyLight.position.set(6, 7, 8);
  scene.add(keyLight);

  const rimLight = new THREE.DirectionalLight(0xffa8cd, 1.3);
  rimLight.position.set(-7, -4, 5);
  scene.add(rimLight);

  const coreLight = new THREE.PointLight(0x6ec4ff, 2.1, 16);
  coreLight.position.set(1.45, 0.05, 1.5);
  scene.add(coreLight);

  // 根舞台组：偏右构图，与左侧主菜单黄金平衡
  const root = new THREE.Group();
  root.position.set(1.48, 0.02, 0);
  scene.add(root);

  // 旋转载体组（响应拖拽角速度与点击冲量）
  const rig = new THREE.Group();
  root.add(rig);

  // ==================== 材质系统 ====================
  const matRingMain = new THREE.MeshStandardMaterial({
    color: 0x4c92e6,
    metalness: 0.62,
    roughness: 0.2,
    transparent: true,
    opacity: 0.92,
  });
  const matRingAccent = new THREE.MeshStandardMaterial({
    color: 0xff75ad,
    metalness: 0.52,
    roughness: 0.2,
    transparent: true,
    opacity: 0.92,
  });
  const matRingSub = new THREE.MeshStandardMaterial({
    color: 0x98b2d4,
    metalness: 0.42,
    roughness: 0.34,
    transparent: true,
    opacity: 0.62,
  });
  const matCoreA = new THREE.MeshPhysicalMaterial({
    color: 0x47b5ff,
    emissive: 0x1d54a6,
    emissiveIntensity: 0.34,
    metalness: 0.24,
    roughness: 0.1,
    clearcoat: 0.9,
    clearcoatRoughness: 0.12,
    transparent: true,
    opacity: 0.84,
    flatShading: true,
  });
  const matCoreB = new THREE.MeshPhysicalMaterial({
    color: 0xff7cb3,
    emissive: 0xa22462,
    emissiveIntensity: 0.34,
    metalness: 0.24,
    roughness: 0.12,
    clearcoat: 0.88,
    clearcoatRoughness: 0.14,
    transparent: true,
    opacity: 0.82,
    flatShading: true,
  });
  const matGlassPanel = new THREE.MeshPhysicalMaterial({
    color: 0xf4f9ff,
    metalness: 0.12,
    roughness: 0.14,
    clearcoat: 0.85,
    transparent: true,
    opacity: 0.38,
    side: THREE.DoubleSide,
  });
  const matWire = new THREE.LineBasicMaterial({
    color: 0x6296d8,
    transparent: true,
    opacity: 0.58,
  });
  const matWireAccent = new THREE.LineBasicMaterial({
    color: 0xff75ad,
    transparent: true,
    opacity: 0.68,
  });

  // ==================== 1. 中心多层次共振晶核 + 8 片悬浮光翼 ====================
  const coreGroup = new THREE.Group();
  rig.add(coreGroup);

  const icoGeo = new THREE.IcosahedronGeometry(0.52, 0);
  const icoMesh = new THREE.Mesh(icoGeo, matCoreA);
  coreGroup.add(icoMesh);
  coreGroup.add(new THREE.LineSegments(new THREE.EdgesGeometry(icoGeo), matWire));

  const octGeoV = new THREE.OctahedronGeometry(0.92, 0);
  octGeoV.scale(0.45, 1.54, 0.45);
  coreGroup.add(new THREE.Mesh(octGeoV, matCoreA));
  coreGroup.add(new THREE.LineSegments(new THREE.EdgesGeometry(octGeoV), matWire));

  const octGeoH = new THREE.OctahedronGeometry(0.92, 0);
  octGeoH.scale(1.44, 0.42, 0.42);
  coreGroup.add(new THREE.Mesh(octGeoH, matCoreB));
  coreGroup.add(new THREE.LineSegments(new THREE.EdgesGeometry(octGeoH), matWireAccent));

  // 上下磁悬浮法阵轴针
  const spireGeo = new THREE.ConeGeometry(0.1, 0.64, 4);
  const spireTop = new THREE.Mesh(spireGeo, matRingMain);
  spireTop.position.y = 1.6;
  const spireBot = new THREE.Mesh(spireGeo, matRingMain);
  spireBot.position.y = -1.6;
  spireBot.rotation.z = Math.PI;
  coreGroup.add(spireTop, spireBot);

  // 8 片动态开合悬浮菱形光翼
  const petalGroup = new THREE.Group();
  rig.add(petalGroup);
  const petals = [];
  const petalGeo = new THREE.OctahedronGeometry(0.3, 0);
  petalGeo.scale(0.4, 1.32, 0.15);
  const petalEdges = new THREE.EdgesGeometry(petalGeo);
  for (let i = 0; i < 8; i += 1) {
    const ang = (i / 8) * Math.PI * 2;
    const holder = new THREE.Group();
    holder.rotation.z = ang;
    const wing = new THREE.Group();
    wing.add(
      new THREE.Mesh(petalGeo, i % 2 === 0 ? matCoreA : matCoreB),
      new THREE.LineSegments(petalEdges, i % 2 === 0 ? matWire : matWireAccent)
    );
    wing.position.set(0, 1.16, 0);
    wing.rotation.x = 0.28;
    holder.add(wing);
    petalGroup.add(holder);
    petals.push({ wing, baseR: 1.16, phase: i * 0.78 });
  }

  // ==================== 2. 建筑级 L 型悬浮锚架（方圆刚柔对比，打破纯圆环单调） ====================
  const bracketGroup = new THREE.Group();
  rig.add(bracketGroup);

  function buildArchitecturalBracket(angle) {
    const g = new THREE.Group();
    g.rotation.z = angle;
    const armMat = matRingMain;
    const accentMat = matRingAccent;

    // 外置双L型折线锚臂
    const beamH = new THREE.Mesh(new THREE.BoxGeometry(0.82, 0.042, 0.042), armMat);
    beamH.position.set(2.35, 0.46, 0);
    const beamV = new THREE.Mesh(new THREE.BoxGeometry(0.042, 0.96, 0.042), armMat);
    beamV.position.set(2.74, 0, 0);
    const beamH2 = new THREE.Mesh(new THREE.BoxGeometry(0.82, 0.042, 0.042), armMat);
    beamH2.position.set(2.35, -0.46, 0);

    // 锚臂发光装饰细条与端头小方栓
    const pin = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.075, 0.075), accentMat);
    pin.position.set(2.86, 0, 0);
    const frameGeo = new THREE.BoxGeometry(0.32, 0.62, 0.08);
    const frameWire = new THREE.LineSegments(new THREE.EdgesGeometry(frameGeo), matWireAccent);
    frameWire.position.set(2.58, 0, 0);

    g.add(beamH, beamV, beamH2, pin, frameWire);
    return g;
  }

  for (let i = 0; i < 3; i += 1) {
    const br = buildArchitecturalBracket((i * Math.PI * 2) / 3 + Math.PI / 6);
    br.rotation.y = (i - 1) * 0.22;
    bracketGroup.add(br);
  }

  // ==================== 3. 3D 空间双螺旋流光丝带（有机曲线穿插） ====================
  const helixGroup = new THREE.Group();
  rig.add(helixGroup);

  function buildHelixRibbon(phaseOffset, radiusBase, mat) {
    const pts = [];
    const segs = 96;
    for (let i = 0; i <= segs; i += 1) {
      const u = (i / segs) * Math.PI * 2;
      const r = radiusBase + Math.sin(u * 3 + phaseOffset) * 0.34;
      const x = Math.cos(u) * r;
      const y = Math.sin(u * 2 + phaseOffset) * 0.92;
      const z = Math.sin(u) * r;
      pts.push(new THREE.Vector3(x, y, z));
    }
    const curve = new THREE.CatmullRomCurve3(pts, true);
    const tubeGeo = new THREE.TubeGeometry(curve, 128, 0.018, 8, true);
    return new THREE.Mesh(tubeGeo, mat);
  }

  helixGroup.add(buildHelixRibbon(0, 2.38, matCoreA));
  helixGroup.add(buildHelixRibbon(Math.PI, 2.48, matCoreB));

  // ==================== 4. 悬浮磨砂玻璃「分镜舞台卡片」（紧扣 Visual Novel 主题） ====================
  const panelGroup = new THREE.Group();
  rig.add(panelGroup);
  const stagePanels = [];

  function buildStagePanel(isAccent) {
    const card = new THREE.Group();
    const w = 0.86;
    const h = 0.56;
    const boxGeo = new THREE.BoxGeometry(w, h, 0.018);
    const glass = new THREE.Mesh(boxGeo, matGlassPanel);
    const border = new THREE.LineSegments(
      new THREE.EdgesGeometry(boxGeo),
      isAccent ? matWireAccent : matWire
    );
    // 卡片内部极简排版标线（隐喻对话栏与分镜框）
    const barTop = new THREE.Mesh(new THREE.BoxGeometry(w * 0.42, 0.022, 0.026), isAccent ? matRingAccent : matRingMain);
    barTop.position.set(-w * 0.2, h * 0.26, 0.01);
    const barBot = new THREE.Mesh(new THREE.BoxGeometry(w * 0.72, 0.016, 0.024), matRingSub);
    barBot.position.set(-w * 0.05, -h * 0.24, 0.01);
    const cornerDot = new THREE.Mesh(new THREE.OctahedronGeometry(0.036, 0), isAccent ? matCoreB : matCoreA);
    cornerDot.position.set(w * 0.38, h * 0.26, 0.02);

    card.add(glass, border, barTop, barBot, cornerDot);
    return card;
  }

  for (let i = 0; i < 3; i += 1) {
    const card = buildStagePanel(i % 2 === 0);
    panelGroup.add(card);
    stagePanels.push({
      card,
      angle: (i / 3) * Math.PI * 2 + 0.4,
      radius: 3.16 + (i % 2) * 0.2,
      yOffset: (i - 1) * 0.56,
      speed: 0.12,
      bobPhase: i * 1.8,
    });
  }

  // ==================== 5. 三层疏密有致的机械星环系统（拉开留白，繁而不乱） ====================
  // L1：内微调表盘环（24 刻度 + 4 枚宝石锚点）
  const ringL1 = new THREE.Group();
  ringL1.rotation.set(0.42, 0.22, 0.25);
  rig.add(ringL1);
  ringL1.add(new THREE.Mesh(new THREE.TorusGeometry(1.56, 0.022, 14, 108), matRingMain));

  const tickGeo = new THREE.BoxGeometry(0.015, 0.1, 0.015);
  const gemGeo = new THREE.OctahedronGeometry(0.056, 0);
  for (let i = 0; i < 24; i += 1) {
    const ang = (i / 24) * Math.PI * 2;
    const isMajor = i % 6 === 0;
    const tick = new THREE.Mesh(tickGeo, isMajor ? matRingAccent : matRingSub);
    tick.position.set(Math.cos(ang) * 1.62, Math.sin(ang) * 1.62, 0);
    tick.rotation.z = ang + Math.PI / 2;
    if (isMajor) {
      tick.scale.set(1.4, 1.75, 1.4);
      const gem = new THREE.Mesh(gemGeo, matCoreB);
      gem.position.set(Math.cos(ang) * 1.44, Math.sin(ang) * 1.44, 0);
      ringL1.add(gem);
    }
    ringL1.add(tick);
  }

  // L3：中层倾角护甲分度环
  const ringL3 = new THREE.Group();
  ringL3.rotation.set(-0.58, 0.48, -0.22);
  rig.add(ringL3);
  ringL3.add(new THREE.Mesh(new THREE.TorusGeometry(2.58, 0.016, 14, 120), matRingAccent));
  for (let i = 0; i < 4; i += 1) {
    const arc = new THREE.Mesh(new THREE.TorusGeometry(2.7, 0.03, 12, 36, Math.PI * 0.2), matRingMain);
    arc.rotation.z = (i * Math.PI) / 2 + 0.2;
    ringL3.add(arc);
  }

  // L4：外界星图虚线大环 + 8 枚方位三角指针
  const ringL4 = new THREE.Group();
  ringL4.rotation.set(0.24, 0.3, -0.1);
  rig.add(ringL4);
  ringL4.add(new THREE.Mesh(new THREE.TorusGeometry(3.64, 0.01, 10, 144), matRingSub));
  const dashPts = [];
  const dashCount = 80;
  for (let i = 0; i < dashCount; i += 2) {
    const a1 = (i / dashCount) * Math.PI * 2;
    const a2 = ((i + 0.78) / dashCount) * Math.PI * 2;
    dashPts.push(new THREE.Vector3(Math.cos(a1) * 3.84, Math.sin(a1) * 3.84, 0));
    dashPts.push(new THREE.Vector3(Math.cos(a2) * 3.84, Math.sin(a2) * 3.84, 0));
  }
  ringL4.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(dashPts), matWire));

  const ptrGeo = new THREE.ConeGeometry(0.05, 0.14, 3);
  for (let i = 0; i < 8; i += 1) {
    const ang = (i / 8) * Math.PI * 2;
    const ptr = new THREE.Mesh(ptrGeo, i % 2 === 0 ? matRingAccent : matRingMain);
    ptr.position.set(Math.cos(ang) * 3.74, Math.sin(ang) * 3.74, 0);
    ptr.rotation.z = ang + Math.PI / 2;
    ringL4.add(ptr);
  }

  // ==================== 6. 单经线精密游标弧（纵向轮廓点缀，不遮挡中心） ====================
  const meridianGroup = new THREE.Group();
  meridianGroup.rotation.y = 0.42;
  rig.add(meridianGroup);
  const meridianRadius = 2.98;
  const meridianArc = new THREE.Mesh(
    new THREE.TorusGeometry(meridianRadius, 0.011, 10, 72, Math.PI * 0.64),
    matRingSub
  );
  meridianArc.rotation.z = -Math.PI * 0.32;
  meridianGroup.add(meridianArc);

  const caliperSlider = new THREE.Group();
  const sBody = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.055, 0.055), matRingAccent);
  const sGem = new THREE.Mesh(new THREE.OctahedronGeometry(0.05, 0), matCoreB);
  sGem.position.x = -0.095;
  caliperSlider.add(sBody, sGem);
  meridianGroup.add(caliperSlider);

  // ==================== 7. 双对称轨道浮游卫星（无杂乱连线，干净通透） ====================
  const satelliteGroup = new THREE.Group();
  rig.add(satelliteGroup);
  const satellites = [];
  const satCoreGeo = new THREE.OctahedronGeometry(0.105, 0);
  const satRingGeo = new THREE.TorusGeometry(0.19, 0.01, 8, 32);

  for (let i = 0; i < 2; i += 1) {
    const sat = new THREE.Group();
    const core = new THREE.Mesh(satCoreGeo, i === 0 ? matCoreB : matCoreA);
    const r1 = new THREE.Mesh(satRingGeo, i === 0 ? matRingAccent : matRingMain);
    const r2 = new THREE.Mesh(satRingGeo, matRingSub);
    r2.rotation.x = Math.PI / 2;
    sat.add(core, r1, r2);
    satelliteGroup.add(sat);
    satellites.push({
      sat,
      r1,
      r2,
      rx: 3.62,
      rz: 3.12,
      tiltY: i === 0 ? 0.52 : -0.52,
      angle: i * Math.PI + 0.6,
      speed: 0.22,
    });
  }

  // ==================== 10. 柔光径向双层星尘（彻底告别方块像素点） ====================
  function createGlowTexture() {
    const c = document.createElement('canvas');
    c.width = 64;
    c.height = 64;
    const gctx = c.getContext('2d');
    const grad = gctx.createRadialGradient(32, 32, 0, 32, 32, 32);
    grad.addColorStop(0, 'rgba(255,255,255,1)');
    grad.addColorStop(0.28, 'rgba(255,255,255,0.72)');
    grad.addColorStop(0.62, 'rgba(255,255,255,0.18)');
    grad.addColorStop(1, 'rgba(255,255,255,0)');
    gctx.fillStyle = grad;
    gctx.fillRect(0, 0, 64, 64);
    const tex = new THREE.CanvasTexture(c);
    tex.needsUpdate = true;
    return tex;
  }
  const glowTex = createGlowTexture();

  function buildSoftDustLayer(count, rMin, rMax, size, opacity) {
    const pos = new Float32Array(count * 3);
    for (let i = 0; i < count; i += 1) {
      const r = rMin + Math.random() * (rMax - rMin);
      const u = Math.random() * Math.PI * 2;
      const v = Math.acos(2 * Math.random() - 1);
      pos[i * 3] = r * Math.sin(v) * Math.cos(u);
      pos[i * 3 + 1] = r * Math.cos(v) * 0.72;
      pos[i * 3 + 2] = r * Math.sin(v) * Math.sin(u);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const mat = new THREE.PointsMaterial({
      color: 0x7ea8dc,
      map: glowTex,
      size,
      transparent: true,
      opacity,
      depthWrite: false,
      sizeAttenuation: true,
    });
    const pts = new THREE.Points(geo, mat);
    rig.add(pts);
    return { pts, mat };
  }

  const dustFar = buildSoftDustLayer(110, 2.5, 6.6, 0.14, 0.42);
  const dustNear = buildSoftDustLayer(34, 1.8, 4.4, 0.28, 0.26);

  // ==================== 7. 3D 空间能量冲击环池 ====================
  const shockwaves = [];
  const shockGeo = new THREE.TorusGeometry(1.0, 0.02, 10, 72);

  function spawn3DShockwave(heavy = false) {
    const th = PERIOD_THEMES[phys.period] || PERIOD_THEMES.day;
    const mat = new THREE.MeshBasicMaterial({
      color: heavy ? th.ringAccent : th.coreA,
      transparent: true,
      opacity: heavy ? 0.85 : 0.68,
    });
    const mesh = new THREE.Mesh(shockGeo, mat);
    mesh.rotation.set(
      (Math.random() - 0.5) * 0.9,
      (Math.random() - 0.5) * 0.9,
      Math.random() * Math.PI
    );
    mesh.scale.setScalar(0.75);
    root.add(mesh);
    shockwaves.push({ mesh, mat, life: 1, maxScale: heavy ? 4.6 : 3.5 });
  }

  // ==================== 物理弹簧、惯性与滚轮缩放状态 ====================
  const phys = {
    mouseX: 0,
    mouseY: 0,
    smoothX: 0,
    smoothY: 0,
    velX: 0,
    velY: 0,
    spinBoost: 0,
    scale: 1,
    scaleVel: 0,
    zoom: 1,
    targetZoom: 1,
    recoilZ: 0,
    recoilVel: 0,
    petalOpen: 0,
    petalVel: 0,
    flash: 0,
    enabled: true,
    period: 'day',
  };

  function setPeriod(period) {
    const p = PERIOD_THEMES[period] ? period : 'day';
    phys.period = p;
    const th = PERIOD_THEMES[p];
    matRingMain.color.setHex(th.ringMain);
    matRingAccent.color.setHex(th.ringAccent);
    matRingSub.color.setHex(th.ringSub);
    matCoreA.color.setHex(th.coreA);
    matCoreB.color.setHex(th.coreB);
    matWire.color.setHex(th.wire);
    matWireAccent.color.setHex(th.ringAccent);
    dustFar.mat.color.setHex(th.dust);
    dustNear.mat.color.setHex(th.ringAccent);
    matGlassPanel.color.setHex(th.glass);
    keyLight.color.setHex(th.lightA);
    rimLight.color.setHex(th.lightB);
    coreLight.color.setHex(th.coreA);
    ambientLight.color.setHex(th.ambient);

    const isNight = p === 'night';
    matCoreA.emissiveIntensity = isNight ? 0.72 : 0.28;
    matCoreB.emissiveIntensity = isNight ? 0.7 : 0.28;
    matWire.opacity = isNight ? 0.74 : 0.52;
    matRingSub.opacity = isNight ? 0.68 : 0.58;
    dustFar.mat.opacity = isNight ? 0.72 : 0.44;
    dustNear.mat.opacity = isNight ? 0.46 : 0.26;
    dustFar.mat.blending = isNight ? THREE.AdditiveBlending : THREE.NormalBlending;
    dustNear.mat.blending = isNight ? THREE.AdditiveBlending : THREE.NormalBlending;
    dustFar.mat.needsUpdate = true;
    dustNear.mat.needsUpdate = true;
    matGlassPanel.opacity = isNight ? 0.34 : 0.46;
    ambientLight.intensity = isNight ? 0.75 : 1.02;
    keyLight.intensity = isNight ? 1.85 : 1.48;
  }

  function resize() {
    const w = window.innerWidth;
    const h = window.innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / Math.max(1, h);
    const aspectRatio = w / Math.max(1, h);
    root.position.x = aspectRatio < 1.35 ? 1.02 : 1.52;
    camera.updateProjectionMatrix();
  }

  function setPointer(nx, ny) {
    phys.mouseX = (nx - 0.5) * 2;
    phys.mouseY = (ny - 0.5) * 2;
  }

  function zoom(deltaY) {
    // 滚轮向上放大、向下缩小，克制在 0.68x ~ 1.58x
    const step = deltaY > 0 ? -0.085 : 0.085;
    phys.targetZoom = Math.min(1.58, Math.max(0.68, phys.targetZoom + step));
    phys.spinBoost = Math.min(2.4, phys.spinBoost + 0.16);
  }

  function drag(dx, dy) {
    phys.velY += dx * 0.0056;
    phys.velX += dy * 0.0046;
    const speed = Math.hypot(dx, dy);
    phys.spinBoost = Math.min(3.4, phys.spinBoost + speed * 0.015);
    phys.petalVel += Math.min(0.045, speed * 0.0012);
  }

  function impulse(nx = 0.5, ny = 0.5, heavy = false) {
    const power = heavy ? 1.45 : 0.95;
    phys.scaleVel += 0.068 * power;
    phys.recoilVel -= 0.18 * power;
    phys.petalVel += 0.2 * power;
    phys.spinBoost = Math.min(3.2, phys.spinBoost + 0.95 * power);
    phys.velY += ((nx - 0.55) >= 0 ? 1 : -1) * 0.064 * power;
    phys.velX += ((ny - 0.5) >= 0 ? -1 : 1) * 0.04 * power;
    phys.flash = Math.min(1.4, phys.flash + 0.95 * power);
    spawn3DShockwave(heavy);
  }

  function setVisible(visible) {
    phys.enabled = Boolean(visible);
    canvas.classList.toggle('hidden', !phys.enabled);
  }

  function update(t) {
    if (!phys.enabled) return;

    phys.smoothX += (phys.mouseX - phys.smoothX) * 0.18;
    phys.smoothY += (phys.mouseY - phys.smoothY) * 0.18;

    // 滚轮缩放平滑阻尼
    phys.zoom += (phys.targetZoom - phys.zoom) * 0.14;

    // 弹簧动力学
    phys.scaleVel = (phys.scaleVel + (1 - phys.scale) * 0.17) * 0.77;
    phys.scale += phys.scaleVel;

    phys.recoilVel = (phys.recoilVel + (0 - phys.recoilZ) * 0.15) * 0.79;
    phys.recoilZ += phys.recoilVel;

    phys.petalVel = (phys.petalVel + (0 - phys.petalOpen) * 0.14) * 0.8;
    phys.petalOpen += phys.petalVel;

    phys.velX *= 0.94;
    phys.velY *= 0.94;
    phys.spinBoost *= 0.955;
    phys.flash *= 0.86;

    root.position.y = Math.sin(t * 1.15) * 0.12 - phys.smoothY * 0.24;
    root.position.z = phys.recoilZ;
    root.scale.setScalar(Math.max(0.55, phys.scale * phys.zoom));

    rig.rotation.y += 0.0034 + phys.velY;
    rig.rotation.x += phys.velX;
    rig.rotation.x += (phys.smoothY * 0.28 - rig.rotation.x) * 0.045;

    const boost = 1 + phys.spinBoost * 2.6;

    // 核心与光翼
    coreGroup.rotation.y += 0.012 * boost;
    coreGroup.rotation.x = Math.sin(t * 0.9) * 0.22;
    coreGroup.rotation.z = Math.cos(t * 0.7) * 0.14;
    icoMesh.rotation.y -= 0.024 * boost;

    petalGroup.rotation.z -= 0.007 * boost;
    petalGroup.rotation.y += 0.005 * boost;
    for (let i = 0; i < petals.length; i += 1) {
      const p = petals[i];
      const breath = Math.sin(t * 2.1 + p.phase) * 0.06;
      p.wing.position.y = p.baseR + breath + phys.petalOpen * 0.42;
      p.wing.rotation.x = 0.28 + phys.petalOpen * 0.5;
    }

    // 建筑锚架反向慢转（方圆错位）
    bracketGroup.rotation.z -= 0.0028 * boost;
    bracketGroup.rotation.y += 0.0018 * boost;

    // 双螺旋流光丝带优雅流动
    helixGroup.rotation.y += 0.0068 * boost;
    helixGroup.rotation.x = Math.sin(t * 0.5) * 0.18;

    // 悬浮磨砂玻璃分镜卡片绕轨公转并始终优雅朝向外侧
    for (let i = 0; i < stagePanels.length; i += 1) {
      const sp = stagePanels[i];
      const ang = sp.angle + t * sp.speed + phys.spinBoost * 0.18;
      const r = sp.radius + phys.petalOpen * 0.2;
      sp.card.position.set(
        Math.cos(ang) * r,
        sp.yOffset + Math.sin(t * 1.4 + sp.bobPhase) * 0.14,
        Math.sin(ang) * r
      );
      sp.card.lookAt(0, sp.yOffset * 0.3, 0);
      sp.card.rotateY(Math.PI);
    }

    const baseEmissive = phys.period === 'night' ? 0.72 : 0.28;
    matCoreA.emissiveIntensity = baseEmissive + phys.flash * 1.05;
    matCoreB.emissiveIntensity = baseEmissive + phys.flash * 1.05;
    coreLight.intensity = (phys.period === 'night' ? 2.6 : 1.8) + phys.flash * 2.8;

    // 三层机械环错速咬合
    ringL1.rotation.z += 0.0085 * boost;
    ringL1.rotation.x += 0.0032 * boost;

    ringL3.rotation.z += 0.0048 * boost;
    ringL3.rotation.y -= 0.0034 * boost;

    ringL4.rotation.z -= 0.002 * boost;
    ringL4.rotation.y += 0.0014 * boost;

    // 单经线游标滑块优雅往复扫描
    const calAng = Math.sin(t * 0.72) * Math.PI * 0.28;
    caliperSlider.position.set(Math.cos(calAng) * meridianRadius, Math.sin(calAng) * meridianRadius, 0);
    caliperSlider.rotation.z = calAng;

    // 双对称轨道浮游卫星滑行
    for (let i = 0; i < satellites.length; i += 1) {
      const s = satellites[i];
      const a = s.angle + t * s.speed + phys.spinBoost * 0.14;
      const sx = Math.cos(a) * s.rx;
      const sz = Math.sin(a) * s.rz;
      const sy = Math.sin(a + s.tiltY) * 1.05;
      s.sat.position.set(sx, sy, sz);
      s.r1.rotation.z += 0.022 * boost;
      s.r2.rotation.y -= 0.018 * boost;
    }

    dustFar.pts.rotation.y -= 0.0014 * boost;
    dustFar.pts.rotation.x += 0.0005 * boost;
    dustNear.pts.rotation.y += 0.0022 * boost;
    dustNear.pts.rotation.z -= 0.0007 * boost;

    // 3D 冲击环扩张淡出
    for (let i = shockwaves.length - 1; i >= 0; i -= 1) {
      const sw = shockwaves[i];
      sw.life -= 0.045;
      if (sw.life <= 0) {
        root.remove(sw.mesh);
        sw.mat.dispose();
        shockwaves.splice(i, 1);
        continue;
      }
      const ease = 1 - Math.pow(sw.life, 3);
      sw.mesh.scale.setScalar(0.75 + ease * sw.maxScale);
      sw.mat.opacity = sw.life * 0.8;
    }

    camera.position.x = phys.smoothX * 0.62;
    camera.position.y = 0.12 - phys.smoothY * 0.38;
    camera.lookAt(0.58, 0, 0);

    renderer.render(scene, camera);
  }

  resize();
  setPeriod('day');

  return {
    resize,
    setPeriod,
    setPointer,
    zoom,
    drag,
    impulse,
    setVisible,
    update,
  };
}
