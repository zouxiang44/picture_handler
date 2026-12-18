# -*- coding: utf-8 -*-
"""去雾管线：参数校验、fast/fine 两种引擎、四法横评、合成雾天定量测试。"""
import time
import numpy as np
from PIL import Image
from . import dehaze_core as core

METHODS = ("he", "clahe", "dcp", "ours")
LABELS = {"he": "直方图均衡", "clahe": "CLAHE", "dcp": "暗通道先验", "ours": "本文算法"}

# 范围与默认值（接口与前端共用同一份口径）
RANGES = {
    "max_side": (320, 4096, 1600),
    "r": (3, 15, 7),
    "omega": (0.5, 1.0, 1.0),
    "t0": (0.05, 0.3, 0.1),
    "tiles": (4, 16, 8),
    "clip": (1.0, 4.0, 2.0),
    "quality": (0.6, 1.0, 0.92),
}
FAST_WORK_SIDE = 800  # 快速模式下估计透射率/大气光的最大长边（实测 1600 图约提速 2–3×，与精细模式 PSNR≈24–30dB）


class ParamError(ValueError):
    """参数越界或类型不合法，接口层映射为 400 bad-param。"""


def _as_int(raw, name, lo, hi, default):
    if raw is None or raw == "":
        raw = default
    try:
        v = int(float(raw))
    except (TypeError, ValueError):
        raise ParamError(f"参数 {name} 不是整数")
    if v < lo or v > hi:
        raise ParamError(f"参数 {name} 超出范围 [{lo}, {hi}]")
    return v


def _as_float(raw, name, lo, hi, default):
    if raw is None or raw == "":
        raw = default
    try:
        v = float(raw)
    except (TypeError, ValueError):
        raise ParamError(f"参数 {name} 不是数字")
    if not np.isfinite(v) or v < lo or v > hi:
        raise ParamError(f"参数 {name} 超出范围 [{lo}, {hi}]")
    return v


def _as_bool(raw, default=True):
    if raw is None or raw == "":
        return default
    if isinstance(raw, bool):
        return raw
    s = str(raw).strip().lower()
    if s in ("1", "true", "on", "yes"):
        return True
    if s in ("0", "false", "off", "no"):
        return False
    raise ParamError("布尔参数取值不合法")


def normalize_params(raw=None):
    """校验并补全参数；未知键忽略。"""
    raw = dict(raw or {})
    method = raw.get("method") or "ours"
    if method not in METHODS:
        raise ParamError(f"未知方法 {method}，可选 {', '.join(METHODS)}")
    mode = raw.get("mode") or "fast"
    if mode not in ("fast", "fine"):
        raise ParamError("mode 只能是 fast 或 fine")
    p = {"method": method, "mode": mode}
    for k in ("max_side", "r", "tiles"):
        lo, hi, d = RANGES[k]
        p[k] = _as_int(raw.get(k), k, lo, hi, d)
    p["omega"] = _as_float(raw.get("omega"), "omega", 0.5, 1.0, 1.0 if method == "ours" else 0.95)
    p["t0"] = _as_float(raw.get("t0"), "t0", 0.05, 0.3, 0.1)
    p["clip"] = _as_float(raw.get("clip"), "clip", 1.0, 4.0, 2.0)
    p["quality"] = _as_float(raw.get("quality"), "quality", 0.6, 1.0, 0.92)
    p["refine"] = _as_bool(raw.get("refine"), True)
    p["sky_protect"] = _as_bool(raw.get("sky_protect"), True)
    fmt = (raw.get("format") or "jpeg").lower()
    if fmt not in ("jpeg", "png"):
        raise ParamError("format 只能是 jpeg 或 png")
    p["format"] = fmt
    return p


# ---------------- 图像缩放工具 ----------------
def _resize_uint8(img, sw, sh):
    """源图是 8bit 还原度充足：按 uint8 双线性缩放，返回 float32。"""
    out = np.empty((sh, sw, 3), np.float32)
    for c in range(3):
        u8 = (np.clip(img[..., c], 0, 1) * 255.0 + 0.5).astype(np.uint8)
        out[..., c] = np.asarray(
            Image.fromarray(u8).resize((sw, sh), Image.Resampling.BILINEAR)
        ).astype(np.float32) / 255.0
    return out


def _fit_max_side(img, max_side):
    H, W = img.shape[:2]
    m = max(H, W)
    if m <= max_side:
        return img.astype(np.float32, copy=False)
    scale = max_side / m
    return _resize_uint8(img, max(1, int(round(W * scale))), max(1, int(round(H * scale))))


def _upsample_t(t, W, H):
    """float32 单通道双线性上采样（细节保留优于 8bit 量化）。"""
    im = Image.fromarray(np.clip(t, 0, 1).astype(np.float32))  # Pillow 由 dtype 推断为 F 模式
    return np.asarray(im.resize((W, H), Image.Resampling.BILINEAR)).astype(np.float32)


# ---------------- 单方法执行 ----------------
def _apply(img, method, p):
    """在给定分辨率上执行指定方法。返回 (J, t, A)；he/clahe 的 t、A 为 None。"""
    if method == "he":
        return core.hist_eq(img), None, None
    if method == "clahe":
        return core.clahe(img, tiles=p["tiles"], clip=p["clip"]), None, None
    if method == "dcp":
        J, t, A = core.dcp_basic(img, r=p["r"], omega=p["omega"], t0=p["t0"])
        return J, t, A
    J, t, A = core.dehaze_improved(img, r=p["r"], omega=p["omega"],
                                   refine=p["refine"], sky_protect=p["sky_protect"])
    return J, t, A


def run_dehaze(img, raw_params=None, _normalized=False):
    """执行去雾。

    img: HxWx3，[0,1]，float32/float64（来源为 8bit，float32 足够）。
    返回 dict: image/t/A/params/engine/width/height/computeMs。
    """
    p = raw_params if _normalized else normalize_params(raw_params)
    t0 = time.perf_counter()

    proc = _fit_max_side(img, p["max_side"])
    H, W = proc.shape[:2]
    method = p["method"]

    # 半径不得超过短边的 1/4，避免极小图上滤波窗口退化
    p = dict(p)
    p["r"] = max(1, min(p["r"], max(1, min(H, W) // 4)))

    engine = "direct"
    t = A = None
    if p["mode"] == "fast" and method in ("dcp", "ours") and max(H, W) > FAST_WORK_SIDE:
        scale = FAST_WORK_SIDE / max(H, W)
        sw, sh = max(1, int(round(W * scale))), max(1, int(round(H * scale)))
        small = _resize_uint8(proc, sw, sh)
        _, t_small, A = _apply(small, method, p)
        t = np.clip(_upsample_t(t_small, W, H), 0.0, 1.0)
        if method == "dcp":
            t = np.maximum(t, p["t0"])
        else:
            t = np.maximum(t, 0.08)
        A3 = A.reshape(1, 1, 3)
        J = (proc - A3) / t[..., None] + A3
        out = np.clip(J, 0, 1)
        engine = f"multiscale@{FAST_WORK_SIDE}"
    else:
        out, t, A = _apply(proc, method, p)
        if p["mode"] == "fast" and method in ("dcp", "ours"):
            engine = "direct<=work"  # 图本身不超过 WORK_SIDE，无需多尺度

    compute_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "image": out,
        "input": proc,
        "t": t,
        "A": None if A is None else np.asarray(A, dtype=np.float64).tolist(),
        "params": p,
        "engine": engine,
        "width": W,
        "height": H,
        "computeMs": compute_ms,
    }


# ---------------- 指标 ----------------
def metrics_of(img):
    """无参考指标：对比度 / 信息熵 / 平均梯度 / 暗通道均值，外加过曝欠曝比例。"""
    m = core.no_ref(img)
    V = img.max(axis=2)
    clip_ratio = float(((V > 0.995) | (img.min(axis=2) < 0.005)).mean())
    return {
        "contrast": float(m["contrast"]),
        "entropy": float(m["entropy"]),
        "gradient": float(m["grad"]),
        "dark": float(m["dark"]),
        "clip_ratio": clip_ratio,
    }


def _round_metrics(m, nd=4):
    return {k: round(float(v), nd) for k, v in m.items()}


def _delta(before, after):
    return {k: round(float(after[k] - before[k]), 4) for k in ("contrast", "entropy", "gradient", "dark")}


# ---------------- 四法横评 ----------------
def attach_ranking(results):
    """启发式综合评分（非感知指标，仅作参考）。

    score = 0.35·信息熵_n + 0.30·平均梯度_n + 0.20·对比度_n + 0.15·(1-暗通道_n)
    各指标按方法间最大值归一；过曝比例 >10% 乘 0.8，暗通道残留 >0.25 乘 0.85。
    """
    keys = ("entropy", "gradient", "contrast", "dark")
    maxima = {k: max((r["metrics"][k] for r in results), default=0.0) or 1e-6 for k in keys}
    ranking = []
    for r in results:
        m = r["metrics"]
        parts = {
            "entropy": m["entropy"] / maxima["entropy"],
            "gradient": m["gradient"] / maxima["gradient"],
            "contrast": m["contrast"] / maxima["contrast"],
            "dark": 1.0 - m["dark"] / maxima["dark"],
        }
        score = 0.35 * parts["entropy"] + 0.30 * parts["gradient"] + 0.20 * parts["contrast"] + 0.15 * parts["dark"]
        penalties = []
        if m["clip_ratio"] > 0.10:
            score *= 0.8
            penalties.append("过曝/欠曝像素 >10%")
        if m["dark"] > 0.25:
            score *= 0.85
            penalties.append("暗通道残留 >0.25")
        ranking.append({
            "method": r["method"],
            "label": r["label"],
            "score": round(float(score), 4),
            "parts": {k: round(float(v), 4) for k, v in parts.items()},
            "penalties": penalties,
        })
    ranking.sort(key=lambda x: x["score"], reverse=True)
    return ranking


def run_compare(img, raw_params=None, methods=None, max_side=1200):
    """同一张图跑全部方法（默认快速模式），返回各法结果与推荐排序。"""
    base = normalize_params({**(raw_params or {}), "mode": "fast", "max_side": max_side})
    methods = [m for m in (methods or METHODS) if m in METHODS] or list(METHODS)
    t0 = time.perf_counter()
    proc = _fit_max_side(img, base["max_side"])
    H, W = proc.shape[:2]
    results = []
    for m in methods:
        r = run_dehaze(proc, {**base, "method": m, "max_side": base["max_side"]}, _normalized=True)
        results.append({
            "method": m,
            "label": LABELS[m],
            "elapsedMs": round(r["computeMs"], 1),
            "engine": r["engine"],
            "metrics": _round_metrics(metrics_of(r["image"])),
            "image": r["image"],
        })
    ranking = attach_ranking(results)
    return {
        "results": results,
        "ranking": ranking,
        "input": proc,
        "width": W,
        "height": H,
        "computeMs": (time.perf_counter() - t0) * 1000.0,
    }


# ---------------- 合成雾天定量测试 ----------------
def run_synth_test(clean, raw_params=None, beta=1.8, A=(0.85, 0.88, 0.92)):
    """清晰图 → 合成雾图 → 去雾 → 与清晰参考计算 PSNR/SSIM。"""
    p = normalize_params(raw_params)
    try:
        beta = float(beta)
    except (TypeError, ValueError):
        raise ParamError("beta 不是数字")
    if not np.isfinite(beta) or beta < 0.8 or beta > 3.0:
        raise ParamError("beta 超出范围 [0.8, 3.0]")
    try:
        A = tuple(float(v) for v in A)
        if len(A) != 3 or any(v < 0.5 or v > 1.0 for v in A):
            raise ValueError
    except (TypeError, ValueError):
        raise ParamError("大气光 A 需为 0.5–1.0 之间的 3 个数")

    t0 = time.perf_counter()
    ref = _fit_max_side(clean, p["max_side"])
    hazy, _ = core.add_haze(ref.astype(np.float64), beta, A)
    hazy = np.clip(hazy, 0, 1).astype(np.float32)
    r = run_dehaze(hazy, {**p, "max_side": 4096}, _normalized=True)
    out = r["image"]
    ref64 = ref.astype(np.float64)
    psnr = core.psnr(ref64, out.astype(np.float64))
    ssim = core.ssim(ref64, out.astype(np.float64))
    psnr_hazy = core.psnr(ref64, hazy.astype(np.float64))
    return {
        "reference": ref,
        "hazy": hazy,
        "image": out,
        "width": r["width"],
        "height": r["height"],
        "engine": r["engine"],
        "beta": beta,
        "A": list(A),
        "psnr": float(psnr),
        "psnr_hazy": float(psnr_hazy),
        "ssim": float(ssim),
        "metricsHazy": _round_metrics(metrics_of(hazy)),
        "metrics": _round_metrics(metrics_of(out)),
        "computeMs": (time.perf_counter() - t0) * 1000.0,
    }
