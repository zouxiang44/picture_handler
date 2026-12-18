# 雾散 · Dehaze Studio

基于 `numpy + Pillow` 的图像去雾实验台：四种去雾算法在线对比、四法横评、合成雾天定量测试（PSNR / SSIM），带拖动对比滑杆与质量指标面板。原算法移植自 `数字图像处理_去雾算法源码.py`，本仓库为其完整 Web 项目化版本。

## 功能

- **四种方法**：直方图均衡（HE）· CLAHE · 暗通道先验（DCP）· 改进算法（残雾迭代 + 天空保护，默认推荐）
- **快速 / 精细双引擎**：快速模式在 ≤800px 上估计透射率与大气光，再上采样到全分辨率应用，大图约快 2–4×
- **拖动对比**：原图 vs 去雾结果，分隔线可拖拽、可键盘 ←/→ 调节，支持 1:1 与适应窗口
- **四法横评**：一次请求并行跑四种方法，给出启发式综合分排序，可一键「用此方法」复跑
- **合成雾天测试**：以清晰图为参考按大气散射模型加雾，回算 PSNR / SSIM，得到不依赖主观判断的数值
- **质量指标**：对比度 / 信息熵 / 平均梯度 / 暗通道均值 / 高光截断，前后对比 + 增量着色
- **会话历史**：结果缩略图可点回看；任务结果在服务端内存保留约 30 分钟，不落盘
- **示例图**：内置 3 组程序化生成的雾天样例（晨湖 / 林径 / 城市天际线），支持剪贴板粘贴上传

## 快速开始

```powershell
# 1. 启动后端（默认 http://127.0.0.1:8010，会自动托管 frontend/dist）
cd D:\Projects_directory_sum\personal_projects\dehaze-studio
D:\python312\python.exe -X utf8 backend\run.py

# 2. 浏览器打开
#    http://127.0.0.1:8010
```

依赖：Python ≥3.10，`pip install -r backend/requirements.txt`（numpy、pillow、fastapi、uvicorn、python-multipart）。

### 开发模式（前端热更新）

```powershell
# 终端 1：后端
D:\python312\python.exe -X utf8 backend\run.py
# 终端 2：Vite dev（http://127.0.0.1:5180，/api 代理到 8010）
cd frontend
npm install
npm run dev
```

修改 `src/` 后 Vite 热更新；改动后端需重启。构建生产包：`npm run build` → `frontend/dist`，后端启动时自动挂载。

## 测试

```powershell
# 单元 + 接口测试（离线、无需启动服务）
D:\python312\python.exe -X utf8 -m backend.tests.test_core   # 54 项：算法、滤波、指标、快慢引擎
D:\python312\python.exe -X utf8 -m backend.tests.test_api    # 68 项：全接口、错误码、TTL/LRU、并发
```

已验证双环境均全过：`D:\python312`（numpy 2.3.4 / Pillow 11.3.0）与 `D:\envs\FastAPI`（numpy 2.4.6 / Pillow 13.0.0）。

命令行也能直接跑算法（无需服务）：

```powershell
D:\python312\python.exe -X utf8 -m backend.core.dehaze_core 输入.jpg 输出.jpg ours
# 方法可选 he | clahe | dcp | ours
```

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 版本、方法表、限制、参数范围、运行环境 |
| POST | `/api/dehaze` | 单方法去雾（multipart：`file` + 参数） |
| POST | `/api/compare` | 四法横评 + 启发式排序 |
| POST | `/api/synth-test` | 合成加雾 → 去雾 → PSNR/SSIM（可传 `beta`） |
| GET | `/api/jobs/{jobId}/{kind}` | 取图：`original` / `result` / `hazy` / `reference` / `he` / `clahe` / `dcp` / `ours`；`?download=1` 带下载头 |
| GET | `/api/stats` | 任务仓库统计 |
| GET | `/docs` | 交互式接口文档（Swagger） |

去雾参数（表单字段）：`method`（he/clahe/dcp/ours）、`mode`（fast/fine）、`max_side`（320–4096，默认 1600）、`r`（3–15，默认 7）、`omega`（0.5–1.0）、`t0`（0.05–0.3）、`tiles`（4–16）、`clip`（1–4）、`refine` / `sky_protect`（布尔，仅 ours）、`format`（jpeg/png）、`quality`（0.6–1.0）。

```powershell
curl.exe -F "file=@samples/lake_hazy.jpg" -F method=ours -F mode=fast `
  http://127.0.0.1:8010/api/dehaze
# → {"ok":true,"jobId":"...","elapsed":{...},"metrics":{...}, ...}
curl.exe -o out.jpg "http://127.0.0.1:8010/api/jobs/<jobId>/result?download=1"
```

## 算法说明

基于大气散射模型 `I = J·t + A·(1−t)`：估计大气光 A 与透射率 t → 导向滤波细化 → 天空保护 / 残雾修正 → 反解 `J = (I − A)/max(t, t₀) + A`。改进算法在暗通道先验之上增加输出暗通道残雾迭代与天空区域亮度保护。

### 快速 vs 精细（本机实测，bench 表）

| 分辨率 | HE | CLAHE | DCP | ours(fine) | ours(fast) |
|---|---|---|---|---|---|
| 800×600 | 39ms | 59ms | 186ms | 692ms | 685ms |
| 1200×900 | 143ms | 220ms | 1002ms | 2312ms | 1143ms |
| 1600×1200 | 266ms | 455ms | 1810ms | 4073ms | 941ms |
| 2400×1800 | 402ms | 724ms | 2909ms | 6239ms | 794ms |

fast 与 fine 输出的 PSNR 差异：1200×900 为 26.87dB（555ms vs 1136ms）、1600×1200 为 27.54dB（851ms vs 3382ms）——快速模式在 800px 工作分辨率上估计参数，与全分辨率结果有可测差异，但主观观感接近，速度最高约 4×。

### 内置样例实测（ours · fast）

| 样例 | PSNR | SSIM |
|---|---|---|
| 晨湖 | 8.97 → 16.46 dB | 0.713 → 0.786 |
| 林径 | 11.40 → 15.00 dB | 0.714 → 0.796 |
| 城市天际线 | 7.64 → 13.16 dB | 0.571 → 0.777 |

（加雾参数 β=1.8~1.9，数值越大提升越明显。）

## 限制与安全

- **默认只监听 `127.0.0.1`**，不对外网开放；如需局域网访问改 `.env` 的 `DEHAZE_HOST`
- 单张上限 **25MB / 约 2400 万像素**（`DEHAZE_MAX_UPLOAD_MB` / `DEHAZE_MAX_PIXELS` 可调）
- 任务结果只存服务端内存，**TTL 30 分钟**、最多 24 个 / 总 256MB，过期 404；**不写磁盘、无账号系统**
- 并发 2、单任务超时 90s（`DEHAZE_CONCURRENCY` / `DEHAZE_TIMEOUT`）
- 综合分为启发式加权（熵 / 梯度 / 对比度 / 暗通道），仅供选参参考，不等于感知质量

### 环境变量（`.env`，参考 `.env.example`）

`DEHAZE_HOST` `DEHAZE_PORT` `DEHAZE_MAX_UPLOAD_MB` `DEHAZE_MAX_PIXELS` `DEHAZE_JOB_TTL` `DEHAZE_JOB_LIMIT` `DEHAZE_JOB_MAX_BYTES` `DEHAZE_CONCURRENCY` `DEHAZE_TIMEOUT` `DEHAZE_ALLOW_ORIGINS`

## 项目结构

```
dehaze-studio/
├── backend/
│   ├── run.py                # 启动入口（Windows Selector 事件循环）
│   ├── main.py               # 应用工厂、静态托管 / SPA 回退
│   ├── requirements.txt
│   ├── core/
│   │   ├── dehaze_core.py    # 算法本体（可 CLI 独立运行）
│   │   ├── pipeline.py       # 参数归一、快慢引擎、指标、横评、合成测试
│   │   ├── media.py          # 解码（EXIF/透明/16bit）、编码、像素上限
│   │   ├── jobs.py           # 内存任务仓库（TTL + LRU + 字节上限）
│   │   └── settings.py       # 配置与 .env 加载
│   ├── routers/image.py      # /api/* 接口
│   └── tests/                # test_core（54）+ test_api（68）
├── frontend/                 # Vue 3 + Vite + Pinia
│   └── src/
│       ├── App.vue           # 布局、预览工具栏、demo 自测入口
│       ├── stores/studio.js  # 全局状态与三个 action
│       ├── api/dehaze.js     # 接口封装
│       └── components/       # 上传、方法、参数、对比滑杆、指标、横评…
├── scripts/
│   ├── make_samples.py       # 生成 3 组示例图（frontend/public/samples）
│   └── bench.py              # 四法 × 四分辨率性能基准
└── frontend/public/samples/  # 示例图（构建后随 dist 分发）
```

## 自测入口

`http://127.0.0.1:8010/?demo=1` 会自动载入「晨湖」示例并跑一次去雾（`?demo=forest` / `?demo=city` / `?demo=compare` 可换样例或改跑横评），用于无头端到端验证。
