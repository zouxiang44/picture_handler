# -*- coding: utf-8 -*-
"""FastAPI 应用入口：挂载 /api 路由，并托管前端构建产物（frontend/dist）。

启动：python backend/run.py
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .core.jobs import JobStore
from .core.settings import APP_NAME, APP_VERSION, PROJECT_ROOT, Settings
from .routers import image as image_router

DIST = PROJECT_ROOT / "frontend" / "dist"

PLACEHOLDER_HTML = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>雾散 Dehaze Studio</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#06090f;color:#e6f4ff;
font:15px/1.9 system-ui,'Microsoft YaHei',sans-serif}main{max-width:540px;padding:32px}
code{background:#111a28;border:1px solid #bae6fd22;border-radius:6px;padding:2px 8px;color:#7dd3fc}
h1{font-size:24px;margin:0 0 8px;letter-spacing:.08em}p{color:#9fc3e0}</style></head>
<body><main><h1>雾散 · Dehaze Studio</h1>
<p>后端已就绪，但还没有找到前端构建产物 <code>frontend/dist</code>。</p>
<p>在项目根目录执行：</p>
<p><code>cd frontend &amp;&amp; npm install &amp;&amp; npm run build</code></p>
<p>然后刷新本页；或开发模式下运行 <code>npm run dev</code> 访问 Vite 端口。</p>
<p>接口文档：<a href="/docs" style="color:#38bdf8">/docs</a> · 健康检查：<a href="/api/health" style="color:#38bdf8">/api/health</a></p>
</main></body></html>"""


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        app.state.executor.shutdown(wait=False, cancel_futures=True)

    app = FastAPI(title=APP_NAME, version=APP_VERSION, lifespan=lifespan)
    app.state.settings = settings
    app.state.jobs = JobStore(ttl=settings.job_ttl, limit=settings.job_limit,
                              max_bytes=settings.job_max_bytes)
    app.state.executor = ThreadPoolExecutor(max_workers=settings.concurrency, thread_name_prefix="dehaze")
    app.state.semaphore = asyncio.Semaphore(settings.concurrency)

    if settings.allow_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.allow_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["*"],
        )

    # ---------------- 统一错误体 ----------------
    @app.exception_handler(RequestValidationError)
    async def _on_validation(request: Request, exc: RequestValidationError):
        errs = exc.errors()
        if errs and errs[0].get("type") == "missing" and "file" in str(errs[0].get("loc")):
            msg = "缺少上传文件字段 file"
        else:
            msg = "请求参数不合法：" + "; ".join(str(e.get("msg", "")) for e in errs[:3])
        return JSONResponse({"ok": False, "code": "bad-param", "error": msg, "status": 400}, status_code=400)

    @app.exception_handler(StarletteHTTPException)
    async def _on_http(request: Request, exc: StarletteHTTPException):
        code = "not-found" if exc.status_code == 404 else ("bad-param" if exc.status_code == 400 else "http-error")
        return JSONResponse({"ok": False, "code": code, "error": str(exc.detail), "status": exc.status_code},
                            status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _on_unhandled(request: Request, exc: Exception):
        return JSONResponse({"ok": False, "code": "internal", "error": "服务内部错误，请查看后端日志",
                             "status": 500}, status_code=500)

    app.include_router(image_router.router)

    # ---------------- 前端托管 ----------------
    assets_dir = DIST / "assets"
    if DIST.is_dir() and assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str):
        if path.startswith("api/") or path == "api":
            return JSONResponse({"ok": False, "code": "not-found", "error": "接口不存在", "status": 404},
                                status_code=404)
        has_dist = (DIST / "index.html").is_file()
        if not has_dist:
            if path in ("", "index.html"):
                return HTMLResponse(PLACEHOLDER_HTML)
            return JSONResponse({"ok": False, "code": "not-found", "error": "前端尚未构建", "status": 404},
                                status_code=404)
        target = (DIST / path).resolve()
        try:
            target.relative_to(DIST.resolve())
        except ValueError:
            return JSONResponse({"ok": False, "code": "not-found", "error": "路径不合法", "status": 404},
                                status_code=404)
        if path and target.is_file():
            return FileResponse(target)
        return FileResponse(DIST / "index.html")

    return app


app = create_app()
