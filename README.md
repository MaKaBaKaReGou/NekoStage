<div align="center">
  <img src="./assets/logo.png" alt="NekoStage Logo" width="280" />
  <h1>NekoStage</h1>
  <p><strong>更轻，更全，开箱即演的桌面 AI 舞台</strong></p>
  <p>轻量级 Windows 原生桌面 AI 视觉小说舞台 &amp; 透明桌宠引擎（打包体积仅 ~29 MB）</p>
  <p>
    <img alt="Version" src="https://img.shields.io/badge/version-v1.0.0-6ea8fe?style=flat-square" />
    <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2010%2F11-8b5cf6?style=flat-square" />
    <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3b82f6?style=flat-square" />
    <img alt="License" src="https://img.shields.io/badge/license-MIT%20(SFX%20CC--BY--NC%204.0)-10b981?style=flat-square" />
  </p>
  <p>
    完全免费开源 · 零配置演示模式开箱即玩 · 支持任意 OpenAI 兼容接口 / 本地反代 / Ollama / SillyTavern 生态
  </p>
</div>

---

## 核心亮点

- **沉浸式 2.5D Galgame 舞台与昼夜星盘主界面**
  - 内置离线 Three.js 3D 星盘主界面、晨/午/黄昏/深夜全时段 Material Design 3 主题联动与动态天气特效、全应用容器级视口等比自适应与 NekoMotion 弹簧动效。
  - 首帧直出、100% GPU 合成的 `2.142s` 倒放钢琴星盘开场动画、界面/演出/语音三轨独立调音与试听（23 组高清交互音效），以及声画同步的「See you next time」退场仪式。
  - 独立全屏 Galgame 事件 CG 演幕层，严格零拉伸（铺满/完整自适应柔焦衬底并避让小窗安全区），支持 AI `[close_cg]` / `[cg_mode:]` 自主控场。
- **22 套全局鲜活角色动作 & 离线 Live2D**
  - 支持立绘情绪差分、多装扮切换、偏头靠近、开心连跳、活泼快跑、缩身、晕倒、远去缩小、左右慢走等 22 套动作（支持点击跳过，主舞台与视频通话同步）。
  - 内置离线 Live2D（Cubism 2/3/4/5）渲染、实时参数捏脸与语音口型同步。
- **视频 / 语音双模沉浸通话 & AI 主动来电**
  - 语音与视频通话无缝互切，支持书桌景深前景、动态背景、AI 切换自动选景或现画背景、实时麦克风/TTS 声波波形、长按 `T` 语音识别与自主选择摄像头/麦克风。
  - 可自由配置 AI 按剧情主动来电、仅指令来电或禁止主动来电。
- **透明置顶桌面宠物模式**
  - 一键切换至桌面悬浮透明桌宠，支持自定义身体部位点击热区检测（含 AI 感知剧情动态更新词库/实时思考）、摄像头感知、长按 `T` 说话与 BA 风格情绪气泡。
- **按「存档 × 角色」严格隔离的好感度与心境系统**
  - 好感度跨度 `-60 ~ +150`（覆盖敌对、冷淡、初识、亲密到执念/病娇），AI 实时感知状态并附带角色内心想法，支持任意节点同步回溯、8 格手动存档、自动存档与上帝导演 1~4 人同台调度。
- **完整 SillyTavern（酒馆）生态与 ComfyUI 全窗口拖放**
  - 支持全窗口直接拖入 SillyTavern V1/V2/V3 角色卡（PNG / JSON）、世界书（World Info / Lorebook，蓝灯常驻、绿灯关键词/正则、次级词与递归扫描）与破甲/对话预设（JSON / TXT），并支持 Windows 原生另存为导出。
  - 本地 ComfyUI 开箱即用，支持直接拖入普通网页工作流 JSON（自动转 API）、`workflow_api.json` 或 ComfyUI 原图 PNG 提取工作流，内置 9 档画幅比例、采样器拓扑回溯注词与 AI 自绘背景记忆闭环。
- **全协议模型自动读取 & 独立省额灵感 AI**
  - 支持一键拉取 OpenAI 兼容/中转站/DeepSeek/Gemini/Claude/Ollama/LM Studio 可用模型列表并本地缓存；支持为「灵感回复」单独配置轻量省额模型。
- **在线创意工坊 · 社区广场、本地插件 & 应用内无损热更新**
  - 对接 GitHub 公共工坊仓库（默认 `MaKaBaKaReGou/NekoStage-Workshop`）并内置 3 条国内加速线路自动容灾，一键下载安装社区角色卡、世界书、破甲预设、背景与插件。
  - 支持 `data/plugins/` 零编译本地 JS 插件热加载，内置多线路应用内一键热更新（全程保留 `data/` 存档、角色卡与设置）。
- **软件内一键扫码登录 QQ Bot & 外部 AI 联动**
  - 内置 Lagrange.OneBot 托管与扫码弹窗，手机 QQ 扫码即可让当前角色在私聊与群聊中陪你互动。
  - 支持 `bridge_agent.py` 外部 AI 实时联动、本地 OpenAI 兼容反代与共享日记双向互通。
- **开箱即用的体验细节**
  - 首次进入演示模式由「猫猫」带队走完 4 阶段可回看柔和聚焦新手引导（舞台 → 主界面 → 桌宠 → 系统设置 8 页签）。
  - 边狱巴士式双态 `AUTO / TEXT` 自动推进、14 类软件故障智能报错诊断与实时运行日志中心、语音与临时缓存一键清理。

---

## 快速开始

### 方式一：下载绿色版直接运行（推荐）

> 适用环境：Windows 10 / 11（内置 Edge WebView2），**无需安装 Python 或任何运行库**。

1. 前往本仓库 [Releases 页面](https://github.com/MaKaBaKaReGou/NekoStage/releases/latest) 下载 `NekoStage-v1.0.0-win64.zip`。
2. 解压至任意非系统保护目录（如 `D:\NekoStage\`）。
3. 双击 `NekoStage.exe` 即可启动，后续可在「更新公告」弹窗内一键无损更新（自动保留 `data/` 个人存档与配置）。

### 方式二：源码运行

> 环境要求：Windows 10 / 11（内置 Edge WebView2）、Python 3.10 ~ 3.12。

```powershell
# 1. 克隆仓库
git clone https://github.com/MaKaBaKaReGou/NekoStage.git
cd NekoStage

# 2. 创建并激活虚拟环境
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. 安装依赖（Edge-TTS 为可选免费语音合成）
pip install -r requirements.txt
pip install edge-tts

# 4. 启动 NekoStage（或直接双击 启动NekoStage.cmd）
python desktop.py
```

首次启动默认处于零配置 **本地演示模式**，可以直接体验全套舞台、猫猫新手引导、语音/视频通话、桌宠与工坊；接入真实大模型时，只需打开「系统设置 → AI 大模型」，切换为 **OpenAI 兼容 API** 并填入任意兼容接口（支持 OpenAI、DeepSeek、One-API/New-API、Ollama、LM Studio 等）。

---

## 项目结构

```text
NekoStage/
├── desktop.py               # Python 桌面壳、本地 HTTP API、WebView2/桌宠/QQ Bot/缓存与原生文件弹窗
├── index.html / styles.css  # 主舞台、主界面、系统设置、工坊、世界书与通话 UI
├── app.js                   # 核心状态机、对话/通话/动作/好感度/引导/音效/工坊前端引擎
├── worldbook.js             # SillyTavern 世界书（Lorebook）解析与触发引擎
├── live2d_engine.js         # 离线 Live2D 渲染与口型驱动
├── geo_stage.js / bg_fx.js / ba_fx.js  # Three.js 3D 星盘、昼夜天气背景与情绪气泡特效
├── asr_client.js            # 浏览器/本地语音识别（长按 T）客户端
├── touch_zones.js           # 透明桌宠身体部位点击热区与反应引擎
├── pet.html / pet.css / pet.js         # 透明置顶桌面宠物子窗口
├── bridge_agent.py          # 外部 AI / Agent 实时联动桥接脚本
├── build_exe.py / version.json         # Windows 独立绿色版打包脚本与热更新清单
├── assets/                  # 离线字体、立绘、背景、Live2D/Three.js 离线库与交互音效
├── data/plugins/hello-nekostage/       # 本地插件最小开发模板
└── workshop_repo_template/  # 创意工坊 GitHub 仓库标准目录模板
```

---

## 创作者与社区交流

- **创作者**：ともこ（[@MaKaBaKaReGou](https://github.com/MaKaBaKaReGou)）
- **开发者 QQ**：`3170586513`
- **玩家与创作者交流 QQ 群**：`790619623`（欢迎分享自制角色卡、世界书、Live2D、插件与反馈建议）
- **创意工坊公共仓库**：`MaKaBaKaReGou/NekoStage-Workshop`（可直接使用 `workshop_repo_template/` 快速部署与投稿）

<details>
<summary>🐟 请ともこ吃小鱼干（完全免费开源 · 纯自愿支持）</summary>
<br />
<div align="center">
  <img src="./assets/sponsor_qr.jpg" alt="ともこ 的微信赞赏码" width="240" />
  <p>微信扫一扫 · “感谢每一份小鱼干~”</p>
  <p><sub>NekoStage 完全免费开源。赞赏纯属自愿个人鼓励，不换取任何隐藏功能、会员特权或第三方素材授权。</sub></p>
</div>
</details>

---

## 开源协议与第三方致谢

- 本项目源代码基于 **MIT License** 开源，详见 [`LICENSE`](./LICENSE)。
- **Audio SFX**: 界面与转场交互音效来自 **osu!** (ppy Pty Ltd)，采用 **CC-BY-NC 4.0（署名-非商业性使用）** 协议。如需将本项目用于商业用途，请自行替换 `assets/sfx/` 下的音效资源。
- 感谢 Three.js、PixiJS、Live2D Cubism、PyWebView、Edge-TTS、Lagrange.OneBot 与 SillyTavern 社区生态。
