# -*- coding: utf-8 -*-
"""启动脚本：在 Windows 上切换到 Selector 事件循环（与本地项目约定一致）。

    python backend/run.py
"""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import uvicorn  # noqa: E402

from backend.core.settings import Settings  # noqa: E402
from backend.main import app  # noqa: E402


def main():
    s = Settings.from_env()
    print(f"[雾散] {s.host}:{s.port}  | 并发 {s.concurrency} | 上限 {s.max_upload_mb:g}MB / {s.max_pixels / 1e6:.0f}MP | 任务 {s.job_ttl:.0f}s")
    print(f"[雾散] 打开 http://{s.host}:{s.port}")
    uvicorn.run(app, host=s.host, port=s.port, log_level="info")


if __name__ == "__main__":
    main()
