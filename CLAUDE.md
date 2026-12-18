# CLAUDE.md

雾散 Dehaze Studio —— 图像去雾 Web 项目：FastAPI 后端（numpy/Pillow 算法）+ Vue 3 前端（Vite/Pinia）。无数据库、无账号；任务结果存内存。

## 命令

### 后端
```sh
# 启动（默认 http://127.0.0.1:8010，自动托管 frontend/dist）
D:\python312\python.exe -X utf8 backend\run.py

# 测试（离线，无需起服务；中文输出需 -X utf8）
D:\python312\python.exe -X utf8 -m backend.tests.test_core   # 54 项
D:\python312\python.exe -X utf8 -m backend.tests.test_api    # 68 项

# CLI 直接跑算法
D:\python312\python.exe -X utf8 -m backend.core.dehaze_core in.jpg out.jpg ours
# 方法：he | clahe | dcp | ours
```

### 前端
```sh
cd frontend
npm install
npm run dev      # Vite dev http://127.0.0.1:5180，/api 代理 → 127.0.0.1:8010
npm run build    # → frontend/dist（后端启动时自动挂载）
```

### 脚本
```sh
D:\python312\python.exe -X utf8 scripts\make_samples.py   # 生成示例图 → frontend/public/samples
D:\python312\python.exe -X utf8 scripts\bench.py          # 性能基准（4 分辨率 × 4 方法）
```

## 架构

### 后端（`backend/`，包内相对导入，必须从项目根以 `-m` 运行）
- **入口** `run.py`：`WindowsSelectorEventLoopPolicy` → uvicorn。**`main.py` 是 `create_app()` 工厂**（测试用它建 app），模块级 `app = create_app()`。
- **算法** `core/dehaze_core.py`：纯 numpy 函数（`dehaze_improved(img, r, omega, refine, sky_protect)` 等），不依赖 FastAPI，可独立 CLI 运行。
- **流水线** `core/pipeline.py`：`METHODS/LABELS/RANGES`、`normalize_params()`（参数钳制）、`run_dehaze()`（`FAST_WORK_SIDE=800` 快慢双引擎：fast 在 ≤800px 估计 t/A 再上采样，`engine="multiscale@800"`）、`metrics_of()`、`attach_ranking()`（启发式评分）、`run_compare()`、`run_synth_test()`（加雾→去雾→PSNR/SSIM）。
- **媒体** `core/media.py`：`decode_image`（EXIF 方向、透明叠白底、I;16/灰度/CMYK、动图取首帧、像素上限 413）、`encode_image/encode_lossless/encode_preview`。`MediaError(status, code, message)`。
- **内存仓库** `core/jobs.py`：`JobStore` OrderedDict + TTL（默认 1800s）+ LRU（24 个）+ 总字节上限 256MB；`create()` 返回 12 位 jobId。
- **配置** `core/settings.py`：`Settings.from_env()` 读 `.env`（极简解析），默认仅 `127.0.0.1:8010`。
- **接口** `routers/image.py`：`/api/health`、`/api/dehaze`、`/api/compare`、`/api/synth-test`（multipart，线程池 + 信号量并发 2 + `asyncio.timeout`）、`/api/jobs/{id}/{kind}`（`?download=1` 下载头）、`/api/stats`。错误统一 JSON：`bad-param` 400 / `not-found` 404 / `too-large` 413 / `timeout` 503 / `internal` 500，消息为中文。
- **静态** `main.py` catch-all：`frontend/dist` 存在则托管 + SPA 回退（含路径穿越校验），不存在则返回引导构建的占位页。

### 前端（`frontend/`，Vue 3 `<script setup>` + Vite + Pinia，`@/` → `src/`）
- **入口** `src/main.js` → `App.vue`（无路由，单页）。
- **状态** `stores/studio.js`（唯一 store）：文件/参数/结果/横评/合成测试/历史/Toast；导出 `DEFAULT_PARAMS`、`SAMPLES`。三个主动作 `runDehaze/runCompare/runSynth`，`buildForm()` 组 multipart。
- **API** `api/dehaze.js`：命名导出 + default 对象（`import api, { jobImage } from '@/api/dehaze'` 两种用法都存在，勿删 default）。`utils/http.js` axios baseURL `/api`，错误归一化 `{code,status,message}`。
- **设计令牌** `assets/tokens.css`：晴空浅蓝深色主题（`--aurora-*` 天蓝系、`--bg-*` 深蓝黑）；`assets/base.css` 为 reset + 工具类（`.card/.btn/.chip/.control/.spinner` 等）。颜色一律走 CSS 变量。
- **组件**（`src/components/`）：`UploadDropzone`（拖拽/粘贴/示例）、`MethodPicker`、`ParamPanel`（含高级参数 details）、`CompareSlider`（拖动分隔线 + 键盘 slider）、`MetricsPanel`、`CompareGrid`、`SynthTestPanel`/`SynthResult`、`HistoryStrip`、`StatusToast`、`HelpDialog`、`AppHeader`。
- **自测入口** `?demo=1`：自动载入示例跑一次去雾，结束写 `document.documentElement.dataset.demo='done'|'failed'`，供无头 Edge `--dump-dom` 断言「去雾完成」。`?demo=compare` 改跑横评。

## 约定

- **中文注释**保留；错误消息面向用户的文案用中文。
- 后端算法**保真移植**原脚本 `数字图像处理_去雾算法源码.py`，改动算法本体前先对照原文件。
- 测试为无依赖的自研断言脚本（`check(...)` 计数），**exit 0 即全过**；PowerShell 下用 `*> file` 重定向再看 `$LASTEXITCODE`，别用 `2>&1 | Select-Object`（会吞退出码）。
- 前端无 lint 配置，验证方式是 `npm run build` 必须 exit 0。
- 不引入数据库、不写磁盘、不做账号；新增接口错误仍走统一 JSON 结构。
- 端口：后端 8010、Vite 5180（改端口需同步 `frontend/vite.config.js` 代理与 README）。
