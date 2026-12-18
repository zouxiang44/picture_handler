# -*- coding: utf-8 -*-
"""耗时基准：输出 Markdown 表（README 的实测表来源）。

    python scripts/bench.py [--quick]
"""
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core import dehaze_core as core  # noqa: E402
from backend.core import pipeline  # noqa: E402


def scene(h, w, seed=7):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    yy, xx = y / h, x / w
    img = np.stack([0.42 + 0.25 * (1 - yy), 0.60 + 0.18 * (1 - yy), 0.85 + 0.10 * (1 - yy)], -1).astype(np.float32)

    def fill(mask, color):
        img[mask] = np.array(color, np.float32)

    fill(yy > 0.42 + 0.05 * np.sin(xx * 9) + 0.03 * np.sin(xx * 23), [0.24, 0.32, 0.22])
    fill(yy > 0.58 + 0.04 * np.sin(xx * 13 + 1), [0.18, 0.26, 0.16])
    fill((np.abs(xx - 0.62) < 0.06) & (yy > 0.62) & (yy < 0.80), [0.55, 0.30, 0.20])
    fill((np.abs(xx - 0.62) < 0.075) & (yy > 0.56) & (yy < 0.63), [0.30, 0.16, 0.12])
    for cx in (0.18, 0.30, 0.85):
        fill((np.abs(xx - cx) < 0.008) & (yy > 0.62) & (yy < 0.80), [0.25, 0.17, 0.10])
        fill(((xx - cx) ** 2 + ((yy - 0.60) * 1.4) ** 2) < 0.0035, [0.16, 0.34, 0.18])
    rng = np.random.default_rng(seed)
    img += (rng.random((h, w, 1)).astype(np.float32) - 0.5) * 0.06
    return np.clip(img, 0, 1)


def main():
    quick = "--quick" in sys.argv
    sizes = [(800, 600)] if quick else [(800, 600), (1200, 900), (1600, 1200), (2400, 1800)]
    print("| 分辨率 | he | clahe | dcp | ours(fine) | ours(fast) |")
    print("|---|---|---|---|---|---|")
    for h, w in sizes:
        hazy, _ = core.add_haze(scene(h, w))
        cells = []
        for method, mode in (("he", "fine"), ("clahe", "fine"), ("dcp", "fine"), ("ours", "fine"), ("ours", "fast")):
            t = time.perf_counter()
            pipeline.run_dehaze(hazy, {"method": method, "mode": mode, "max_side": 4096})
            cells.append(f"{(time.perf_counter() - t) * 1000:.0f}ms")
        print(f"| {w}×{h} | " + " | ".join(cells) + " |")

    # 快速 vs 精细保真度
    for h, w in [(900, 1200), (1200, 1600)]:
        hazy, _ = core.add_haze(scene(h, w))
        fine = pipeline.run_dehaze(hazy, {"method": "ours", "mode": "fine", "max_side": 4096})
        fast = pipeline.run_dehaze(hazy, {"method": "ours", "mode": "fast", "max_side": 4096})
        ps = core.psnr(fine["image"].astype(np.float64), fast["image"].astype(np.float64))
        print(f"\n{w}×{h}: fast vs fine PSNR = {ps:.2f}dB，fast {fast['computeMs']:.0f}ms / fine {fine['computeMs']:.0f}ms，engine={fast['engine']}")


if __name__ == "__main__":
    main()
