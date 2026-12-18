# -*- coding: utf-8 -*-
"""算法核心单测（纯 assert，无 pytest 依赖）。

    python backend/tests/test_core.py
"""
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core import dehaze_core as core  # noqa: E402
from backend.core import pipeline  # noqa: E402

PASSED = []


def check(name, cond, detail=""):
    if not cond:
        raise AssertionError(f"FAIL {name} {detail}")
    PASSED.append(name)
    print(f"  ok  {name} {detail}")


def brute_min(a, r):
    h, w = a.shape
    out = np.empty_like(a)
    p = np.pad(a, r, mode="edge")
    for y in range(h):
        for x in range(w):
            out[y, x] = p[y:y + 2 * r + 1, x:x + 2 * r + 1].min()
    return out


def brute_box(a, r):
    h, w = a.shape
    p = np.pad(a, r, mode="edge")
    out = np.empty((h, w), a.dtype)
    k = 2 * r + 1
    for y in range(h):
        for x in range(w):
            out[y, x] = p[y:y + k, x:x + k].mean()
    return out


def scene(h, w, seed=7):
    """结构化测试图：天空渐变 + 两层山脊 + 房屋 + 树 + 细纹理。"""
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
    rng = np.random.default_rng(0)

    # ---- 滤波器 ----
    a = rng.random((11, 13))
    for r in (1, 2, 3):
        check(f"min_filter r={r} 与暴力一致", np.allclose(core.min_filter(a, r), brute_min(a, r), atol=1e-12))
        check(f"box_filter r={r} 与手工窗口均值一致", np.allclose(core.box_filter(a, r), brute_box(a, r), atol=1e-10))
    f32 = a.astype(np.float32)
    check("box_filter 保留 float32 dtype", core.box_filter(f32, 2).dtype == np.float32)

    # ---- 引导滤波 / 指标 ----
    const = np.full((40, 50), 0.37)
    check("guided_filter 常量图返回常量", np.allclose(core.guided_filter(const, const, 4, 1e-3), 0.37, atol=1e-6))
    img0 = rng.random((48, 64, 3))
    check("psnr 自比 ≥ 60dB", core.psnr(img0, img0) >= 60)
    check("ssim 自比 ≈ 1", abs(core.ssim(img0, img0) - 1.0) < 1e-6)
    check("to_gray 权重正确", abs(core.to_gray(np.array([[[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]])).sum() - 1.0) < 1e-9)

    # ---- 雾模型 ----
    img = scene(96, 128)
    hazy0, t0 = core.add_haze(img, beta=0.0)
    check("beta=0 时合成雾图≈原图", np.allclose(hazy0, img, atol=1e-6))
    _, t1 = core.add_haze(img, beta=1.8)
    _, t3 = core.add_haze(img, beta=3.0)
    check("深度越大透射率越低（beta 越大 t 越小）", bool((t3 <= t1 + 1e-12).all()) and bool((t1 < 1).all()))
    check("近处 t 大于远处（地面下沿 > 上沿）", float(t1[5].mean()) < float(t1[-3].mean()))

    # ---- 四法确定性 / 范围 ----
    hazy, _ = core.add_haze(img)
    outs = {}
    for m in pipeline.METHODS:
        r1 = pipeline.run_dehaze(hazy, {"method": m, "mode": "fine"})
        r2 = pipeline.run_dehaze(hazy, {"method": m, "mode": "fine"})
        out = r1["image"]
        outs[m] = out
        check(f"{m}: 输出形状/范围正确", out.shape == hazy.shape and float(out.min()) >= 0 and float(out.max()) <= 1)
        check(f"{m}: 确定性（同输入同输出）", np.array_equal(out, r2["image"]))
        check(f"{m}: 无 NaN/Inf", bool(np.isfinite(out).all()))
    check("he: 输出与原图不同", float(np.abs(outs["he"] - hazy).mean()) > 1e-4)

    # ---- 指标结构 ----
    mt = pipeline.metrics_of(outs["ours"])
    check("metrics 字段齐全", set(mt) == {"contrast", "entropy", "gradient", "dark", "clip_ratio"})
    check("clip_ratio 在 [0,1]", 0.0 <= mt["clip_ratio"] <= 1.0)

    # ---- 论文算法确实提升清晰度（有参考场景） ----
    clean = scene(200, 268)
    hazy2, _ = core.add_haze(clean)
    improved, _, _ = core.dehaze_improved(hazy2)
    gain = core.psnr(clean.astype(np.float64), improved) - core.psnr(clean.astype(np.float64), hazy2)
    check("合成场景 ours 相对雾图 PSNR 提升 ≥ 2dB", gain >= 2.0, f"(+{gain:.2f}dB)")

    # ---- 快速/精细模式一致性 + 速度 ----
    big = scene(900, 1200, seed=11)
    big_hazy, _ = core.add_haze(big)
    t = time.perf_counter(); fine = pipeline.run_dehaze(big_hazy, {"method": "ours", "mode": "fine"}); tf = time.perf_counter() - t
    t = time.perf_counter(); fast = pipeline.run_dehaze(big_hazy, {"method": "ours", "mode": "fast"}); ts = time.perf_counter() - t
    ps = core.psnr(fine["image"].astype(np.float64), fast["image"].astype(np.float64))
    check("fast 引擎启用多尺度", fast["engine"].startswith("multiscale@") or fast["engine"] == "direct<=work", f"({fast['engine']})")
    check("fast vs fine PSNR ≥ 24dB", ps >= 24.0, f"({ps:.2f}dB)")
    check("fast 更快", ts < tf, f"(fast {ts*1000:.0f}ms vs fine {tf*1000:.0f}ms, {tf/ts:.2f}×)")
    check("fast 输出尺寸与 fine 相同", fast["image"].shape == fine["image"].shape)
    # 处理尺寸上限
    r = pipeline.run_dehaze(big_hazy, {"method": "ours", "mode": "fast", "max_side": 600})
    check("max_side 生效（长边 ≤ 600）", max(r["width"], r["height"]) == 600, f"({r['width']}x{r['height']})")

    # ---- 参数校验 ----
    for bad in ({"method": "xx"}, {"r": 100}, {"omega": 2}, {"mode": "turbo"}, {"format": "gif"},
                {"tiles": 1}, {"clip": 9}, {"max_side": 99999}, {"quality": 0.1}, {"t0": 0.9}):
        try:
            pipeline.normalize_params(bad)
        except pipeline.ParamError:
            PASSED.append(f"bad {bad}")
        else:
            raise AssertionError(f"FAIL 参数 {bad} 应被拒绝")
    p = pipeline.normalize_params({})
    check("默认参数正确", p["method"] == "ours" and p["mode"] == "fast" and p["max_side"] == 1600 and p["r"] == 7)
    check("dcp 默认 omega=0.95", pipeline.normalize_params({"method": "dcp"})["omega"] == 0.95)
    # 极小图半径钳制
    tiny = rng.random((20, 24, 3)).astype(np.float32)
    rt = pipeline.run_dehaze(tiny, {"method": "ours", "mode": "fine", "r": 15})
    check("极小图 r 自动钳制不崩", rt["image"].shape == tiny.shape and rt["params"]["r"] <= 5, f"(r→{rt['params']['r']})")

    # ---- 横评排序 ----
    cmp = pipeline.run_compare(scene(240, 320), {"r": 5}, max_side=320)
    check("compare 返回 4 法", len(cmp["results"]) == 4 and len(cmp["ranking"]) == 4)
    check("ranking 按分数降序", all(cmp["ranking"][i]["score"] >= cmp["ranking"][i + 1]["score"] for i in range(3)))
    check("ranking method 覆盖四法", set(x["method"] for x in cmp["ranking"]) == set(pipeline.METHODS))

    # ---- 合成雾天定量测试 ----
    st = pipeline.run_synth_test(clean, {"method": "ours", "mode": "fast"}, beta=1.8)
    check("synth-test: 去雾后 PSNR 提升 > 3dB", st["psnr"] - st["psnr_hazy"] > 3.0,
          f"({st['psnr_hazy']:.2f} → {st['psnr']:.2f}dB)")
    check("synth-test: SSIM 在 [0,1]", 0.0 <= st["ssim"] <= 1.0, f"({st['ssim']:.4f})")
    check("synth-test: 三图同尺寸", st["reference"].shape == st["hazy"].shape == st["image"].shape)

    print(f"\nALL {len(PASSED)} CORE CHECKS PASSED")


if __name__ == "__main__":
    main()
