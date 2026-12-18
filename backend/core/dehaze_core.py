# -*- coding: utf-8 -*-
"""雾天图像复原算法核心（论文配套源码的保真移植）。

方法：he 全局直方图均衡 / clahe 限制对比度自适应均衡 / dcp 暗通道先验 /
ours 本文改进算法（稳健大气光 + 自适应透射率下限 + 残雾迭代修正 + 天空保护）。

仅依赖 numpy + Pillow。命令行用法与原脚本一致：
    python -m backend.core.dehaze_core 输入.jpg 输出.png [he|clahe|dcp|ours]
"""
import numpy as np
from PIL import Image

METHODS = ("he", "clahe", "dcp", "ours")


# ---------------- 基础工具 ----------------
def load(path, size=None):
    im = Image.open(path).convert('RGB')
    if size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im).astype(np.float64) / 255.0


def save(arr, path):
    a = np.clip(arr, 0, 1)
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(path)


def to_gray(img):
    return 0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]


def _minfilt1(a, r):
    """沿 axis=1 的 1 维最小值滤波"""
    p = np.pad(a, ((0, 0), (r, r)), mode='edge')
    out = p[:, :a.shape[1]].copy()
    for k in range(1, 2 * r + 1):
        out = np.minimum(out, p[:, k:k + a.shape[1]])
    return out


def min_filter(x, r):
    """(2r+1)^2 最小值滤波（腐蚀），按轴分离实现"""
    return _minfilt1(_minfilt1(x, r).T, r).T


def box_filter(x, r):
    """(2r+1)^2 均值滤波，积分图实现（保留输入 dtype）"""
    pad = np.pad(x, ((r, r), (r, r)), mode='edge')
    S = pad.cumsum(0).cumsum(1)
    S = np.pad(S, ((1, 0), (1, 0)), mode='constant')
    k = 2 * r + 1
    return (S[k:, k:] - S[:-k, k:] - S[k:, :-k] + S[:-k, :-k]) / (k * k)


def dark_channel(img, r=7):
    return min_filter(img.min(axis=2), r)


def guided_filter(guide, src, r=40, eps=1e-3):
    """灰度引导滤波"""
    mI = box_filter(guide, r); mp = box_filter(src, r)
    corrI = box_filter(guide * guide, r); corrIp = box_filter(guide * src, r)
    varI = corrI - mI * mI; covIp = corrIp - mI * mp
    a = covIp / (varI + eps); b = mp - a * mI
    return box_filter(a, r) * guide + box_filter(b, r)


def entropy(gray, bins=256):
    h, _ = np.histogram(gray, bins=bins, range=(0, 1))
    p = h / max(h.sum(), 1); p = p[p > 0]
    return float(-(p * np.log2(p)).sum())


def avg_gradient(gray):
    gx = np.diff(gray, axis=1); gy = np.diff(gray, axis=0)
    return float((np.abs(gx).mean() + np.abs(gy).mean()) / 2 * 255)


def contrast(gray):
    return float(gray.std() * 255)


def psnr(a, b):
    mse = ((a - b) ** 2).mean()
    return float(10 * np.log10(1.0 / max(mse, 1e-12)))


def ssim(a, b):
    g1, g2 = to_gray(a), to_gray(b)
    C1, C2 = 0.01 ** 2, 0.03 ** 2
    mu1 = box_filter(g1, 5); mu2 = box_filter(g2, 5)
    s11 = box_filter(g1 * g1, 5) - mu1 ** 2
    s22 = box_filter(g2 * g2, 5) - mu2 ** 2
    s12 = box_filter(g1 * g2, 5) - mu1 * mu2
    num = (2 * mu1 * mu2 + C1) * (2 * s12 + C2)
    den = (mu1 ** 2 + mu2 ** 2 + C1) * (s11 + s22 + C2)
    return float((num / den).mean())


# ---------------- 雾图合成 ----------------
def make_depth(H, W, horizon=0.36):
    """平面地面深度模型：近处（画面下方）深度小，远处（地平线）深度大，天空取最大深度"""
    y = np.linspace(0, 1, H)[:, None].repeat(W, 1)
    ground = np.clip((y - horizon) / (1 - horizon), 0, 1)      # 0 底部 → 1 地平线
    d = np.where(y > horizon, 1.0 - ground, 1.0)
    d = np.clip(d, 0.03, 1.0)
    # 轻微水平扰动，模拟两侧景物距离差异
    x = np.linspace(0, 1, W)[None, :].repeat(H, 0)
    d = d * (1 + 0.18 * np.cos(np.pi * (x - 0.5)))
    return np.clip(d, 0.02, 1.0)


def add_haze(clean, beta=1.8, A=(0.85, 0.88, 0.92)):
    H, W = clean.shape[:2]
    d = make_depth(H, W)
    t = np.exp(-beta * d)[..., None]
    A = np.array(A).reshape(1, 1, 3)
    return clean * t + A * (1 - t), t[..., 0]


# ---------------- 方法一：全局直方图均衡化（亮度通道） ----------------
def hist_eq(img):
    y = to_gray(img)
    hist, _ = np.histogram(y, bins=256, range=(0, 1))
    cdf = hist.cumsum(); cdf = cdf / cdf[-1]
    lut = cdf
    idx = np.clip((y * 255).astype(np.int32), 0, 255)
    yn = lut[idx]
    gain = np.where(y > 1e-6, yn / np.maximum(y, 1e-6), 1.0)[..., None]
    return np.clip(img * gain, 0, 1)


# ---------------- 方法二：CLAHE ----------------
def clahe(img, tiles=8, clip=2.0):
    y = to_gray(img)
    H, W = y.shape
    th, tw = H // tiles, W // tiles
    maps = np.zeros((tiles, tiles, 256))
    for i in range(tiles):
        for j in range(tiles):
            blk = y[i * th:(i + 1) * th if i < tiles - 1 else H,
                    j * tw:(j + 1) * tw if j < tiles - 1 else W]
            hist, _ = np.histogram(blk, bins=256, range=(0, 1))
            limit = clip * blk.size / 256
            excess = np.maximum(hist - limit, 0).sum()
            hist = np.minimum(hist, limit) + excess / 256
            cdf = hist.cumsum(); cdf = cdf / cdf[-1]
            maps[i, j] = cdf
    # 双线性插值
    yy = np.clip((y * 255).astype(np.int32), 0, 255)
    fy = np.linspace(0, tiles - 1, H)[:, None]
    fx = np.linspace(0, tiles - 1, W)[None, :]
    i0 = np.floor(fy).astype(int); j0 = np.floor(fx).astype(int)
    i1 = np.minimum(i0 + 1, tiles - 1); j1 = np.minimum(j0 + 1, tiles - 1)
    wy = fy - i0; wx = fx - j0
    v00 = maps[i0, j0, yy]; v01 = maps[i0, j1, yy]
    v10 = maps[i1, j0, yy]; v11 = maps[i1, j1, yy]
    yn = (v00 * (1 - wx) + v01 * wx) * (1 - wy) + (v10 * (1 - wx) + v11 * wx) * wy
    gain = np.where(y > 1e-6, yn / np.maximum(y, 1e-6), 1.0)[..., None]
    return np.clip(img * gain, 0, 1)


# ---------------- 方法三：暗通道先验 ----------------
def estimate_A(img, dark=None, r=7):
    if dark is None:
        dark = dark_channel(img, r)
    flat = dark.ravel()
    n = max(int(flat.size * 0.001), 1)
    idx = np.argsort(flat)[-n:]
    pix = img.reshape(-1, 3)[idx]
    k = np.argmax(pix.sum(1))
    return pix[k]


def dcp_basic(img, r=7, omega=0.95, t0=0.1, A=None):
    if A is None:
        A = estimate_A(img, dark_channel(img, r), r)
    norm = img / np.maximum(A.reshape(1, 1, 3), 1e-6)
    t = 1 - omega * dark_channel(norm, r)
    t = guided_filter(to_gray(img), t, r=40, eps=1e-3)
    t = np.clip(t, t0, 1.0)
    J = (img - A.reshape(1, 1, 3)) / t[..., None] + A.reshape(1, 1, 3)
    return np.clip(J, 0, 1), t, A


# ---------------- 方法四：本文改进算法 ----------------
def estimate_A_robust(img, r=7):
    """分块候选 + 饱和度/亮度约束的稳健大气光估计"""
    dark = dark_channel(img, r)
    thr = np.quantile(dark, 0.999)
    mask = dark >= max(thr, 0.55)
    V = img.max(axis=2)
    S = (img.max(axis=2) - img.min(axis=2)) / np.maximum(img.max(axis=2), 1e-6)
    keep = mask & (S > 0.15) & (V < 0.97)
    if keep.sum() < 10:
        keep = mask
    if keep.sum() < 10:
        return img.reshape(-1, 3)[np.argmax(img.reshape(-1, 3).sum(1))]
    px = img[keep]
    # 取候选像素中亮度较高的 20%，求均值，抑制单一高光点的干扰
    k = max(int(len(px) * 0.2), 1)
    px = px[np.argsort(px.sum(1))[-k:]]
    A = px.mean(axis=0)
    return np.clip(A, 0.55, 1.0)


def sky_mask(img):
    V = img.max(axis=2)
    S = (img.max(axis=2) - img.min(axis=2)) / np.maximum(V, 1e-6)
    return (V > 0.78) & (S < 0.22)


def _dehaze_once(img, r=7, omega=1.0):
    """单次暗通道复原：稳健大气光 + 引导滤波细化 + 自适应透射率下限"""
    A = estimate_A_robust(img, r)
    norm = img / np.maximum(A.reshape(1, 1, 3), 1e-6)
    t = 1 - omega * dark_channel(norm, r)
    t = guided_filter(to_gray(img), t, r=40, eps=1e-3)
    t0 = float(np.clip(np.quantile(t, 0.02) * 0.9, 0.08, 0.12))
    t = np.clip(t, t0, 1.0)
    J = np.clip((img - A.reshape(1, 1, 3)) / t[..., None] + A.reshape(1, 1, 3), 0, 1)
    return J, t, A


def dehaze_improved(img, r=7, omega=1.0, refine=True, sky_protect=True):
    """本文算法：稳健大气光 + 自适应透射率下限 + 残雾迭代修正 + 天空保护。

    refine / sky_protect 默认为 True，保持论文口径；网站可让用户关闭以换取速度。
    """
    J, t, A = _dehaze_once(img, r, omega)

    # 残雾检测与迭代修正：输出暗通道均值仍偏高说明存在残余雾
    if refine:
        dk = float(dark_channel(J, r).mean())
        if dk > 0.12:
            J2, _, _ = _dehaze_once(J, r, 0.5)
            w = float(np.clip((dk - 0.12) / 0.25, 0.0, 1.0))
            J = np.clip(J * (1 - w) + J2 * w, 0, 1)

    # 条件触发的天空区域保护：仅在天空被显著压暗（过增强/光晕）时抬升其亮度
    if sky_protect:
        V = img.max(axis=2)
        S = (V - img.min(axis=2)) / np.maximum(V, 1e-6)
        H, W = V.shape
        up = np.zeros((H, W), bool); up[:int(H * 0.45)] = True
        gxy = np.abs(np.diff(to_gray(img), axis=1, prepend=0)) + np.abs(np.diff(to_gray(img), axis=0, prepend=0))
        smooth = box_filter(gxy, 9) < 0.025
        sky = (V > 0.82) & (S < 0.16) & up & smooth
        sky = box_filter(sky.astype(np.float64), 10) > 0.55
        Vj = J.max(axis=2)
        dark_sky = sky & (Vj < 0.55 * A.max())
        if dark_sky.sum() > 0.02 * V.size:
            Vj2 = np.where(dark_sky, np.maximum(Vj, 0.8 * A.max()), Vj)
            gain = np.clip(np.where(Vj > 1e-6, Vj2 / np.maximum(Vj, 1e-6), 1.0), 1.0, 1.2)
            gain = box_filter(gain, 6)
            J = np.clip(J * gain[..., None], 0, 1)
    return J, t, A


# ---------------- 无参考指标 ----------------
def no_ref(img):
    g = to_gray(img)
    return dict(contrast=contrast(g), entropy=entropy(g), grad=avg_gradient(g),
                dark=float(dark_channel(img, 7).mean()))


if __name__ == '__main__':
    import sys
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(0)
    img = load(sys.argv[1])
    method = sys.argv[3] if len(sys.argv) > 3 else 'ours'
    fn = {'he': hist_eq, 'clahe': clahe, 'dcp': lambda x: dcp_basic(x)[0],
          'ours': lambda x: dehaze_improved(x)[0]}[method]
    out = fn(img)
    save(out, sys.argv[2])
    g = to_gray(out)
    print('saved:', sys.argv[2], '| 对比度 %.1f 信息熵 %.3f 平均梯度 %.2f 暗通道 %.3f'
          % (contrast(g), entropy(g), avg_gradient(g), dark_channel(out, 7).mean()))
