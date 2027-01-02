<div align="center">
  <img src="./assets/logo.png" alt="NekoStage Logo" width="240" />
  <h1>NekoStage</h1>
  <p><strong>更轻，更全，开箱即演的桌面 AI 舞台</strong></p>
  <p>Windows 原生桌面 AI 视觉小说舞台 &amp; 透明桌宠引擎（独立绿色包约 29 MB）</p>
  <p>
    <img alt="Version" src="https://img.shields.io/badge/release-v1.1.1-5b8ef4?style=flat-square" />
    <img alt="Platform" src="https://img.shields.io/badge/Windows-10%20%2F%2011-7c6ee6?style=flat-square" />
    <img alt="Size" src="https://img.shields.io/badge/portable-~29%20MB-3b82f6?style=flat-square" />
    <img alt="Workshop" src="https://img.shields.io/badge/workshop-online%20%C2%B7%20zero--login-10b981?style=flat-square" />
    <img alt="License" src="https://img.shields.io/badge/license-MIT%20%2F%20CC--BY--NC%204.0-64748b?style=flat-square" />
  </p>
  <p>
    <a href="https://github.com/MaKaBaKaReGou/NekoStage/releases/latest">
      <img alt="Download Windows Release" src="https://img.shields.io/badge/%E4%B8%8B%E8%BD%BD%20Windows%20%E7%BB%BF%E8%89%B2%E7%89%88-Releases-2563eb?style=for-the-badge" />
    </a>
    &nbsp;
    <a href="https://github.com/MaKaBaKaReGou/NekoStage-Workshop">
      <img alt="Browse Workshop" src="https://img.shields.io/badge/%E6%B5%8F%E8%A7%88%E5%88%9B%E6%84%8F%E5%B7%A5%E5%9D%8A-NekoStage--Workshop-0f766e?style=for-the-badge" />
    </a>
  </p>
  <p>
    <a href="#核心体验">核心体验</a> &nbsp;·&nbsp;
    <a href="#在线创意工坊">创意工坊</a> &nbsp;·&nbsp;
    <a href="#功能与生态一览">功能一览</a> &nbsp;·&nbsp;
    <a href="#30-秒快速开始">快速开始</a> &nbsp;·&nbsp;
    <a href="#创作者与社区交流">社区交流</a>
  </p>
</div>

---

## 核心体验

| 视觉舞台与演出 | 透明桌宠与实时交互 |
| :--- | :--- |
| **2.5D 昼夜星盘舞台 &amp; 全屏事件 CG**<br />离线 Three.js 3D 星盘主界面，晨 / 午 / 黄昏 / 深夜四时段 M3 主题联动与天气粒子；支持 `2.142s` 钢琴开场、独立零拉伸全屏 CG 演幕层与 AI 控场指令 `[close_cg]` / `[cg_mode:]`。 | **亮暗自适应桌面宠物 &amp; 热区反馈**<br />一键切换透明置顶桌宠，随主界面昼夜自动切换云白/暗夜微透卡；支持自定义身体部位点击热区、AI 感知剧情动态更新反应词库、摄像头感知与长按 `T` 语音互动。 |
| **音视频双模通话 &amp; 23 套动作 / Live2D**<br />语音与视频通话无缝互切，含书桌前景、实时声波波形与 AI 主动来电策略；内置 23 套全局鲜活立绘动作（含左右张望与剧情自动转向）及离线 Live2D（Cubism 2/3/4/5）参数捏脸与口型同步。 | **酒馆 &amp; ComfyUI 全窗口拖放即用**<br />任意界面拖入 SillyTavern V1/V2/V3 角色卡（PNG / JSON）、世界书与预设松手即用；拖入 ComfyUI 网页工作流 JSON / API JSON / 原图 PNG 自动解析注词并记忆自绘背景描述。 |

---

## 在线创意工坊

内置 **免 GitHub 账号、免代理直传投稿** 与 **创作者 / 玩家双向版本更新闭环**，所有提交经由审核 PR 合并后，客户端通过 3 条国内加速线路（`jsDelivr` → `GHFast` → `GitHub Raw`）自动同步。

```mermaid
flowchart LR
    A["创作者客户端投稿<br/>(本机生成编辑密钥)"] --> B["Cloudflare Worker<br/>(校验魔数 + 限流 + SHA-256)"]
    B --> C["GitHub 自动建 PR<br/>(NekoStage-Workshop)"]
    C --> D["维护者一键 Merge"]
    D --> E["3 线路国内镜像同步"]
    E --> F["玩家自动发现新版本<br/>一键更新 / 干净删除"]
    F -. "我的投稿 · 发布新版本" .-> B
```

| 分类 | 目录 | 支持格式 | 客户端行为 |
| :--- | :--- | :--- | :--- |
| 角色卡 `character` | `items/characters/` | SillyTavern V2/V3 JSON、PNG 角色卡 | 一键导入角色库，重装自动替换旧副本，支持干净删除 |
| 酒馆世界书 `worldbook` | `items/worldbooks/` | 世界书 JSON、含内嵌书 PNG | 自动接入蓝灯常驻 / 绿灯关键词 / 次级词 / 递归引擎 |
| 破甲预设 `jailbreak` | `items/jailbreaks/` | NekoStage / SillyTavern JSON、TXT | 一键加入预设库并支持即时启用与回滚 |
| 场景背景 `background` | `items/backgrounds/` | PNG / JPG / WebP / SVG | 收入图片鉴赏并自动匹配动态天气特效 `fx` |
| 扩展插件 `plugin` | `items/plugins/<id>/` | `plugin.json` + JS / CSS / TXT | 安全安装至 `data/plugins/<id>/` 热加载，支持一键卸载 |

---

## 功能与生态一览

| 模块 | 能力摘要 |
| :--- | :--- |
| **大模型与灵感 AI** | 支持 OpenAI 兼容 API、DeepSeek、Gemini、Claude、One-API / New-API、Ollama、LM Studio；一键拉取模型列表并缓存；「灵感回复」支持独立配置轻量省额模型 |
| **角色工坊与体验** | 交互式拖拽 / 缩放头像取景裁剪器（默认 100% 全图起手）、双段宽卡角色库、情绪差分 `contain` 防截断、删除角色二次确认弹窗、4 阶段可回看演示引导 |
| **存档与叙事隔离** | 按「存档 × 角色」严格隔离好感度（`-60 ~ +150`）与心境想法；支持任意节点同步回溯、8 格手动存档、上帝导演 1–4 人同台调度 |
| **声音与图像** | 界面 / 演出 / 语音三轨独立调音与试听（23 组交互音效 + 可选 Edge-TTS）；ComfyUI 9 档画幅比例与采样器拓扑回溯注词，背景池与通话场景双向互通 |
| **联动与热更新** | 支持原生 QQ 账号直连（LuckyLillia 原生 QQ 内核 / 自动探测本机免托管 / Lagrange 轻量免装）；支持 `bridge_agent.py` 外部 AI 联动与共享日记；14 类故障自检日志中心；保留 `data/` 的应用内无损热更新 |

---

## 30 秒快速开始

> 适用环境：Windows 10 / 11（系统自带 Edge WebView2），**无需安装 Python 或任何运行库**。

1. 前往 [Releases 页面](https://github.com/MaKaBaKaReGou/NekoStage/releases/latest) 下载 `NekoStage-v1.1.1-win64.zip`
2. 解压到非系统保护目录（例如 `D:\NekoStage\`）
3. 双击 `NekoStage.exe` 启动，默认即可在零配置演示模式体验舞台、引导、桌宠与创意工坊；接入真实模型时前往「系统设置 → AI 大模型」填入兼容接口即可

<details>
<summary><strong>源码运行（开发者）</strong></summary>

```powershell
git clone https://github.com/MaKaBaKaReGou/NekoStage.git
cd NekoStage

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
pip install edge-tts

python desktop.py
```

也可在配置好虚拟环境后直接双击 `启动NekoStage.cmd`。

</details>

<details>
<summary><strong>项目目录结构</strong></summary>

```text
NekoStage/
├── desktop.py               # Python 桌面壳、本地 HTTP API、WebView2/桌宠/QQ Bot/工坊后端
├── index.html / styles.css  # 主舞台、主界面、系统设置、工坊、世界书与通话 UI（浅暗双主题）
├── app.js                   # 核心状态机、对话/通话/动作/好感度/引导/音效/工坊前端引擎
├── worldbook.js             # SillyTavern 世界书（Lorebook）解析与递归触发引擎
├── live2d_engine.js         # 离线 Live2D 渲染、快拍取景与口型驱动
├── geo_stage.js / bg_fx.js / ba_fx.js  # Three.js 3D 星盘、昼夜天气背景与情绪气泡特效
├── asr_client.js            # 长按 T 语音识别客户端
├── touch_zones.js           # 透明桌宠身体部位点击热区引擎
├── pet.html / pet.css / pet.js         # 透明置顶自适应桌面宠物子窗口
├── bridge_agent.py          # 外部 AI / Agent 实时联动桥接脚本
├── workshop_worker/         # 创意工坊免登投稿与版本更新 Cloudflare Worker 网关源码
├── workshop_repo_template/  # 创意工坊 GitHub 仓库标准目录模板（含 v1.1.0 官方示例）
├── build_exe.py / version.json         # Windows 绿色版打包脚本与热更新清单
├── assets/                  # 离线字体、立绘、场景、Live2D/Three.js 离线库与交互音效
└── data/plugins/hello-nekostage/       # 本地插件最小开发模板
```

</details>

---

## 创作者与社区交流

- **创作者**：ともこ（[@MaKaBaKaReGou](https://github.com/MaKaBaKaReGou)）
- **开发者 QQ**：`3170586513`
- **玩家与创作者交流 QQ 群**：`790619623`
- **创意工坊仓库**：[MaKaBaKaReGou/NekoStage-Workshop](https://github.com/MaKaBaKaReGou/NekoStage-Workshop)

<details>
<summary><strong>请ともこ吃小鱼干（完全免费开源 · 纯自愿支持）</strong></summary>
<br />
<div align="center">
  <img src="./assets/sponsor_qr.jpg" alt="ともこ 的微信赞赏码" width="220" />
  <p>微信扫一扫 · “感谢每一份小鱼干”</p>
  <p><sub>NekoStage 完全免费开源。赞赏纯属个人鼓励，不换取任何隐藏功能、会员特权或第三方素材授权。</sub></p>
</div>
</details>

---

## 开源协议与第三方致谢

- 本项目源代码基于 **MIT License** 开源，详见 [`LICENSE`](./LICENSE)。
- **Audio SFX**：界面与转场交互音效来自 **osu!** (ppy Pty Ltd)，采用 **CC-BY-NC 4.0（署名-非商业性使用）** 协议。如需商用，请自行替换 `assets/sfx/` 目录下的音效文件。
- 感谢 Three.js、PixiJS、Live2D Cubism、PyWebView、Edge-TTS、Lagrange.OneBot 与 SillyTavern 社区生态。
