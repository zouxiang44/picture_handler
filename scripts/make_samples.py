# -*- coding: utf-8 -*-
"""生成示例图（清晰 + 合成雾天）到 frontend/public/samples/。

    python scripts/make_samples.py

全部程序化绘制，不依赖任何外部图片素材。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core import dehaze_core as core  # noqa: E402

W, H = 1200, 800
OUT = ROOT / "frontend" / "public" / "samples"
OUT.mkdir(parents=True, exist_ok=True)


def noise1d(n, seed, freq=4, octaves=4, persistence=0.5):
    rng = np.random.default_rng(seed)
    out = np.zeros(n)
    amp, norm, f = 1.0, 0.0, freq
    for _ in range(octaves):
        pts = rng.random(int(f) + 2)
        xs = np.linspace(0, len(pts) - 1, n)
        i = np.floor(xs).astype(int)
        fr = xs - i
        fr = fr * fr * (3 - 2 * fr)
        out += amp * (pts[i] * (1 - fr) + pts[np.minimum(i + 1, len(pts) - 1)] * fr)
        norm += amp
        amp *= persistence
        f *= 2
    return out / norm


def noise2d(h, w, seed, grid=6, octaves=4):
    rng = np.random.default_rng(seed)
    total = np.zeros((h, w), np.float32)
    amp, norm, g = 1.0, 0.0, grid
    for _ in range(octaves):
        small = (rng.random((g + 1, g + 1)) * 255).astype(np.uint8)
        up = Image.fromarray(small).resize((w, h), Image.Resampling.BICUBIC)
        total += amp * (np.asarray(up).astype(np.float32) / 255.0)
        norm += amp
        amp *= 0.5
        g *= 2
    return total / norm


def lerp(a, b, t):
    return a * (1 - t) + b * t


def vgrad(top, bottom, h, w):
    """整幅竖向渐变 HxWx3"""
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    return np.broadcast_to(lerp(np.array(top, np.float32), np.array(bottom, np.float32), t), (h, w, 3)).copy()


def sun_glow(img, cx, cy, radius, color, strength=1.0):
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / radius
    glow = (np.exp(-d * 2.2) * strength)[..., None]
    img += np.array(color, np.float32) * glow
    disk = np.clip(1.0 - d * 7.0, 0, 1)[..., None]
    img[:] = lerp(img, np.array(color, np.float32) * 1.05 + 0.25, disk)


# ---------------- 1. 晨湖 ----------------
def make_lake(seed=11):
    img = vgrad((0.16, 0.30, 0.52), (0.93, 0.72, 0.56), H, W)
    # 高空云带
    cl = noise2d(H, W, seed + 1, grid=4, octaves=4)
    cl = np.clip((cl - 0.52) * 2.4, 0, 1)
    cl *= np.clip((np.linspace(0.55, 0.0, H))[:, None], 0, 1) ** 0.7
    img = lerp(img, np.array((0.98, 0.86, 0.78), np.float32), (cl * 0.65)[..., None])
    hz = int(H * 0.50)
    sun_glow(img, W * 0.68, H * 0.40, 230, (1.0, 0.78, 0.50), 0.55)

    # 远山两层
    xs = np.arange(W)
    r1 = noise1d(W, seed + 2, 3, 5, 0.55)
    r2 = noise1d(W, seed + 3, 5, 5, 0.55)
    ridge1 = (hz - 70 - r1 * 150).astype(int)
    ridge2 = (hz - 20 - r2 * 95).astype(int)
    far = lerp(np.array((0.46, 0.52, 0.62)), np.array((0.86, 0.74, 0.66)), 0.35)
    near = np.array((0.22, 0.29, 0.36), np.float32)
    for x in range(W):
        img[ridge1[x]:hz, x] = far
        img[ridge2[x]:hz, x] = near
        # 山脚到尾部的渐隐
        span = max(1, hz - ridge1[x])
        t = np.linspace(0, 1, span)[:, None] ** 2
        img[ridge1[x]:hz, x] = lerp(img[ridge1[x]:hz, x], np.array((0.90, 0.74, 0.62), np.float32), t * 0.55)

    # 湖面：镜像天空 + 波纹
    water = np.empty_like(img[hz:])
    wh = H - hz
    yy = np.arange(wh)[:, None]
    xx = np.arange(W)[None, :]
    ripple = (2.5 + yy * 0.045) * np.sin(yy * 0.28 + xx * 0.012)
    src_y = np.clip(hz - yy * 1.0 + 0.0, 0, hz - 1)
    sx = np.clip((xx + ripple).astype(int), 0, W - 1)
    sy = src_y.repeat(W, 1).astype(int) if src_y.shape[1] == 1 else src_y.astype(int)
    water[:] = img[sy, sx]
    deep = np.array((0.10, 0.20, 0.28), np.float32)
    depth_t = np.clip(yy / wh, 0, 1)[..., None] ** 0.8
    water = lerp(water, deep, 0.28 + 0.35 * depth_t)
    # 太阳倒影光柱
    sun_x = W * 0.68
    col = np.exp(-((xx - sun_x) ** 2) / (2 * 55 ** 2)) * (0.35 + 0.65 * np.exp(-yy / 120))
    glint = col * (0.55 + 0.45 * np.sin(yy * 0.55 + xx * 0.02))
    water += np.array((1.0, 0.72, 0.42), np.float32) * (glint[..., None] * 0.55)
    img[hz:] = water

    # 近岸两侧树影
    for side, cnt in ((0, 26), (1, 22)):
        x0 = 0 if side == 0 else W
        rng = np.random.default_rng(seed + 10 + side)
        for i in range(cnt):
            tx = rng.uniform(0, W * 0.30) if side == 0 else rng.uniform(W * 0.74, W)
            tx = int(tx)
            base = hz - int(rng.uniform(-6, 22))
            th = int(rng.uniform(70, 190))
            tw = int(rng.uniform(10, 26))
            col = np.array((0.07, 0.12, 0.10), np.float32) * rng.uniform(0.8, 1.25)
            top = base - th
            for y in range(max(0, top), min(H, base + 4)):
                f = (y - top) / max(1, th)
                half = max(1, int(tw * (0.25 + 0.75 * f)))
                img[y, max(0, tx - half):min(W, tx + half)] = col
    # 细颗粒
    rng = np.random.default_rng(seed + 99)
    img += (rng.random((H, W, 1)).astype(np.float32) - 0.5) * 0.028
    return np.clip(img, 0, 1)


# ---------------- 2. 林径 ----------------
def make_forest(seed=21):
    img = vgrad((0.72, 0.78, 0.82), (0.96, 0.90, 0.74), H, W)
    sun_glow(img, W * 0.80, H * 0.14, 300, (1.0, 0.92, 0.72), 0.65)
    # 斜向光柱
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    shafts = np.zeros((H, W), np.float32)
    for k in range(5):
        offset = 140 * k - 120
        line = np.exp(-(((xx - W * 0.80) - (yy * 0.62) * 1.0 - offset) ** 2) / (2 * 46 ** 2))
        shafts += line * (0.5 + 0.5 * np.sin(yy * 0.006 + k))
    shafts *= np.clip(1 - yy / H, 0, 1) ** 0.6
    img += np.array((1.0, 0.95, 0.80), np.float32) * (shafts * 0.16)[..., None]

    rng = np.random.default_rng(seed)
    # 四层树：越近越深，越高
    layers = [
        # (地平线比例, 树高范围, 颜色, 密度)
        (0.66, (90, 190), np.array((0.60, 0.66, 0.65), np.float32), 46),
        (0.72, (130, 250), np.array((0.36, 0.45, 0.43), np.float32), 38),
        (0.80, (180, 320), np.array((0.18, 0.28, 0.24), np.float32), 26),
        (0.90, (230, 400), np.array((0.08, 0.14, 0.11), np.float32), 16),
    ]
    for li, (gy, (hmin, hmax), col, n) in enumerate(layers):
        base_y = int(H * gy)
        col = col * rng.uniform(0.9, 1.1)
        # 地面
        img[base_y:] = lerp(img[base_y:], col * 0.82, 0.55 + 0.12 * li)
        for _ in range(n):
            tx = int(rng.uniform(-20, W + 20))
            th = int(rng.uniform(hmin, hmax))
            tw = th * rng.uniform(0.16, 0.24)
            top = base_y - th
            for y in range(max(0, top), min(H, base_y + 2)):
                f = (y - top) / max(1, th)
                half = max(1, int(tw * (f ** 0.85)))
                x0, x1 = max(0, int(tx - half)), min(W, int(tx + half))
                # 枝叶锯齿
                if (int((y - top) / 9) + (tx // 11)) % 2 == 0:
                    half = max(1, int(half * 0.72))
                    x0, x1 = max(0, int(tx - half)), min(W, int(tx + half))
                img[y, x0:x1] = lerp(img[y, x0:x1], col, 0.92)
    # 小路：从底边中央向远处收窄
    path = np.zeros((H, W), np.float32)
    for y in range(int(H * 0.70), H):
        f = (y - H * 0.70) / (H * 0.30)
        cx = W * (0.50 + 0.10 * np.sin(f * 2.2))
        half = 14 + 190 * f ** 1.5
        d = np.abs(xx[y] - cx) / half
        path[y] = np.clip(1.2 - d * 1.2, 0, 1)
    path = np.clip(path, 0, 1) * (0.75 + 0.25 * noise2d(H, W, seed + 5, grid=16, octaves=3))
    img = lerp(img, np.array((0.66, 0.56, 0.42), np.float32), (path * 0.88)[..., None])
    # 光斑
    specks = (rng.random((H, W)) > 0.9985).astype(np.float32)
    img += np.array((1.0, 0.95, 0.75), np.float32) * (specks * 0.5)[..., None]
    img += (rng.random((H, W, 1)).astype(np.float32) - 0.5) * 0.03
    return np.clip(img, 0, 1)


# ---------------- 3. 城市天际线 ----------------
def make_city(seed=31):
    img = vgrad((0.10, 0.15, 0.34), (0.88, 0.50, 0.36), H, W)
    hz = int(H * 0.72)
    sun_glow(img, W * 0.30, hz - 26, 210, (1.0, 0.62, 0.34), 0.6)
    # 晚霞云
    cl = noise2d(H, W, seed + 1, grid=5, octaves=4)
    cl = np.clip((cl - 0.5) * 2.6, 0, 1)[..., None]
    img = lerp(img, np.array((0.98, 0.56, 0.40), np.float32), cl * np.linspace(0.62, 0.08, H)[:, None, None])

    rng = np.random.default_rng(seed + 7)
    skyline = np.zeros((H, W, 3), np.float32)
    # 两排楼：后排更浅更高
    for layer, (col, hmin, hmax, nmax) in enumerate([
        (np.array((0.30, 0.26, 0.36), np.float32), 70, 210, 46),
        (np.array((0.09, 0.10, 0.17), np.float32), 100, 300, 38),
    ]):
        x = -20
        while x < W + 20:
            bw = int(rng.uniform(34, 92))
            bh = int(rng.uniform(hmin, hmax) * (1.0 if layer == 0 else 0.9))
            top = hz - bh
            c = col * rng.uniform(0.85, 1.2)
            x0, x1 = max(0, x), min(W, x + bw)
            if x1 > x0:
                skyline[top:hz, x0:x1] = c
                # 楼顶小结构
                if layer == 1 and rng.random() < 0.3:
                    ax = (x0 + x1) // 2
                    skyline[top - 22:top, ax:ax + 3] = c * 0.8
                # 窗灯
                dens = 0.6 if layer == 1 else 0.35
                for wy in range(top + 8, hz - 6, 12):
                    for wx in range(x0 + 6, x1 - 4, 10):
                        if rng.random() < dens:
                            warm = rng.random() < 0.75
                            col_w = (1.0, 0.82, 0.42) if warm else (0.72, 0.86, 1.0)
                            skyline[wy:wy + 5, wx:wx + 4] = np.array(col_w, np.float32) * rng.uniform(0.55, 1.0)
            x += bw + int(rng.uniform(2, 12))
    # 只在地平线以上合成天际线
    img[:hz] = np.where(skyline[:hz].sum(axis=2, keepdims=True) > 0.02, skyline[:hz], img[:hz])

    # 水面倒影
    wh = H - hz
    yy, xx = np.mgrid[0:wh, 0:W].astype(np.float32)
    ripple = (3.0 + yy * 0.05) * np.sin(yy * 0.33 + xx * 0.014)
    src_y = np.clip(hz - yy, 0, hz - 1).astype(int)
    sx = np.clip((xx + ripple).astype(int), 0, W - 1)
    water = img[src_y, sx].copy()
    water = lerp(water, np.array((0.07, 0.10, 0.18), np.float32), 0.35)
    img[hz:] = water * 0.86
    # 岸边光带
    img[hz - 2:hz + 2] = lerp(img[hz - 2:hz + 2], np.array((1.0, 0.62, 0.38), np.float32), 0.45)
    img += (rng.random((H, W, 1)).astype(np.float32) - 0.5) * 0.03
    return np.clip(img, 0, 1)


def main():
    jobs = [
        ("lake", "晨湖", make_lake, 1.9),
        ("forest", "林径", make_forest, 1.8),
        ("city", "城市天际线", make_city, 1.7),
    ]
    for name, title, fn, beta in jobs:
        clean = fn().astype(np.float64)
        hazy, _ = core.add_haze(clean, beta=beta)
        for suffix, arr in (("clear", clean), ("hazy", hazy)):
            path = OUT / f"{name}_{suffix}.jpg"
            Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, quality=92)
            print(f"{title:6s} {suffix:5s} → {path.name}  PSNR(hazy vs clear)={core.psnr(clean, hazy):.2f}dB")
    print("samples written to", OUT)


if __name__ == "__main__":
    main()
