# NekoStage 创意工坊投稿网关（Cloudflare Worker）

让普通玩家在 **NekoStage 客户端内免 GitHub 账号、免代理直传投稿**，网关在服务端完成格式校验、限流与防刷保护后，自动向 `MaKaBaKaReGou/NekoStage-Workshop` 提交一条带预览图与信息表的 Pull Request。审核人只需在 GitHub 上点一下 **Merge pull request** 即可全网上线。

## 3 分钟部署步骤

### 1. 创建单仓库最小权限 Token（Fine-grained PAT）

1. 打开 GitHub → `Settings` → `Developer settings` → `Personal access tokens` → `Fine-grained tokens` → `Generate new token`
2. **Repository access** 选 `Only select repositories`，只勾选 `NekoStage-Workshop`
3. **Permissions → Repository permissions** 只开启两项：
   - `Contents`: **Read and write**
   - `Pull requests`: **Read and write**
4. 复制生成的 Token（切勿提交到仓库或写进客户端）

### 2. 部署 Worker（两种方式任选）

- **方式 A · Cloudflare 网页粘贴（最简单）**
  1. 登录 Cloudflare Dashboard → `Workers & Pages` → `Create` → `Create Worker`
  2. 随便起名（如 `nekostage-workshop-gateway`），点 `Deploy`
  3. 点 `Edit code`，把本目录 `worker.js` 全文粘贴覆盖保存并 `Deploy`
  4. 回到 Worker 设置页 → `Variables and Secrets` → 新增 Secret：
     - 变量名：`GITHUB_TOKEN`，值：刚才创建的 PAT（务必勾选 Encrypt / Secret）

- **方式 B · Wrangler CLI**
  ```bash
  cd workshop_worker
  wrangler secret put GITHUB_TOKEN
  wrangler deploy
  ```

### 3. 绑定自定义域名（国内免代理直连关键）

Cloudflare 默认的 `*.workers.dev` 在国内大多无法直连，把买好的域名接入 Cloudflare（改 Nameservers 即可）后：

1. 进入该 Worker → `Settings` → `Domains & Routes` → `Add` → `Custom Domain`
2. 填入子域名，例如 `workshop.你的域名`（Cloudflare 会自动签发免费 HTTPS 证书）
3. 浏览器打开 `https://workshop.你的域名/health`，看到 `"ok": true, "configured": true` 即部署完成

### 4. 一键解锁全部客户端直传（无需重打包 EXE）

编辑 `MaKaBaKaReGou/NekoStage-Workshop` 仓库根目录的 `index.json`，填入：

```json
"submitApiUrl": "https://workshop.你的域名/api/submit"
```

提交后，所有已发布的 NekoStage 客户端刷新一次创意工坊，即可自动识别并开启一键免登投稿。

## 安全与防刷说明

- 单 IP 默认每小时最多提交 `5` 次（可选绑定 `RATE_KV` 实现多节点持久化计数）
- 仓库待审核 `[Workshop]` PR 数量达到 `30` 个时自动熔断暂停接单
- 全类型严格校验后缀、体积上限与文件头魔数（PNG / JPEG / WebP），SVG 拒绝 `<script>`、`javascript:` 与 `on*=` 事件属性
- 所有投稿只写入独立分支 `submit/<type>-<id>-<ts>` 并创建 PR，绝不直接修改 `main` 分支

## 接口说明

- `GET /health`：返回服务状态、仓库名、体积限制与 `configured` 标记
- `POST /api/submit`：接收 JSON 投稿包并返回 `{ ok: true, id, prNumber, prUrl, branch }`