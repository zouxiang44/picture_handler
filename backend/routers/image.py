# -*- coding: utf-8 -*-
"""图像接口：/api/health、/api/dehaze、/api/compare、/api/synth-test、/api/jobs/*。"""
import asyncio
import time

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response

from ..core import media, pipeline
from ..core.settings import APP_NAME, APP_VERSION

router = APIRouter(prefix="/api")

IMAGE_KINDS = ("original", "result", "hazy", "reference")


def _err(status: int, code: str, message: str):
    return JSONResponse({"ok": False, "code": code, "error": message, "status": status}, status_code=status)


class _Timeout(Exception):
    pass


async def _run_in_slot(request: Request, fn, *args, **kwargs):
    """把 CPU 密集工作放进线程池；信号量限并发；超时抛 _Timeout。"""
    state = request.app.state
    settings = state.settings
    loop = asyncio.get_running_loop()

    async def call():
        async with state.semaphore:
            return await loop.run_in_executor(state.executor, lambda: fn(*args, **kwargs))

    try:
        async with asyncio.timeout(settings.timeout):
            return await call()
    except TimeoutError:
        raise _Timeout(f"处理超过 {settings.timeout:.0f} 秒，已放弃。请降低 maxSide、切换快速模式或减少并发。")


async def _read_upload(file: UploadFile, settings) -> bytes:
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise media.MediaError(413, "too-large", f"文件超过上传上限 {settings.max_upload_mb:g}MB")
    return data


def _round_metrics(m, nd=4):
    return {k: round(float(v), nd) for k, v in m.items()}


def _delta(before, after):
    return {k: round(float(after[k] - before[k]), 4)
            for k in ("contrast", "entropy", "gradient", "dark", "clip_ratio")}


def _elapsed(decode_ms, compute_ms, encode_ms):
    return {
        "decodeMs": round(decode_ms, 1),
        "computeMs": round(compute_ms, 1),
        "encodeMs": round(encode_ms, 1),
        "totalMs": round(decode_ms + compute_ms + encode_ms, 1),
    }


# ---------------- 线程内执行的纯 CPU 工作 ----------------
def _work_dehaze(data, raw_params, settings):
    t_dec = time.perf_counter()
    img = media.decode_image(data, settings.max_pixels)
    decode_ms = (time.perf_counter() - t_dec) * 1000.0

    res = pipeline.run_dehaze(img, raw_params)
    p = res["params"]

    t_enc = time.perf_counter()
    before = pipeline.metrics_of(res["input"])
    after = pipeline.metrics_of(res["image"])
    original = media.encode_lossless(res["input"])
    result = media.encode_image(res["image"], p["format"], p["quality"])
    encode_ms = (time.perf_counter() - t_enc) * 1000.0

    meta = {
        "kind": "dehaze",
        "method": p["method"],
        "label": pipeline.LABELS[p["method"]],
        "mode": p["mode"],
        "engine": res["engine"],
        "params": p,
        "width": res["width"],
        "height": res["height"],
        "elapsed": _elapsed(decode_ms, res["computeMs"], encode_ms),
        "metrics": {"before": _round_metrics(before), "after": _round_metrics(after),
                    "delta": _delta(before, after)},
        "analysis": {
            "A": res["A"],
            "tMin": None if res["t"] is None else round(float(res["t"].min()), 4),
            "tMax": None if res["t"] is None else round(float(res["t"].max()), 4),
            "tMean": None if res["t"] is None else round(float(res["t"].mean()), 4),
        },
    }
    return {"original": original, "result": result}, meta


def _work_compare(data, raw_params, settings):
    t_dec = time.perf_counter()
    img = media.decode_image(data, settings.max_pixels)
    decode_ms = (time.perf_counter() - t_dec) * 1000.0

    raw = dict(raw_params or {})
    cmp = pipeline.run_compare(img, raw)
    p = pipeline.normalize_params({**raw, "mode": "fast", "max_side": raw.get("max_side") or 1200})

    t_enc = time.perf_counter()
    images = {"original": media.encode_lossless(cmp["input"])}
    results = []
    for r in cmp["results"]:
        img_tuple = media.encode_image(r["image"], p["format"], p["quality"])
        images[r["method"]] = img_tuple
        results.append({
            "method": r["method"],
            "label": r["label"],
            "elapsedMs": r["elapsedMs"],
            "engine": r["engine"],
            "metrics": _round_metrics(r["metrics"]),
            "image": r["method"],
        })
    encode_ms = (time.perf_counter() - t_enc) * 1000.0

    meta = {
        "kind": "compare",
        "methods": [r["method"] for r in results],
        "params": p,
        "width": cmp["width"],
        "height": cmp["height"],
        "elapsed": _elapsed(decode_ms, cmp["computeMs"], encode_ms),
        "results": results,
        "ranking": cmp["ranking"],
    }
    return images, meta


def _work_synth(data, raw_params, settings):
    t_dec = time.perf_counter()
    img = media.decode_image(data, settings.max_pixels)
    decode_ms = (time.perf_counter() - t_dec) * 1000.0

    raw = dict(raw_params or {})
    beta = raw.pop("beta", 1.8)
    A = raw.pop("A", (0.85, 0.88, 0.92))
    if isinstance(A, str):
        A = tuple(float(x) for x in A.split(","))
    res = pipeline.run_synth_test(img, raw, beta=beta, A=A)
    p = pipeline.normalize_params(raw)

    t_enc = time.perf_counter()
    images = {
        "reference": media.encode_lossless(res["reference"]),
        "hazy": media.encode_preview(res["hazy"]),
        "result": media.encode_image(res["image"], p["format"], p["quality"]),
    }
    encode_ms = (time.perf_counter() - t_enc) * 1000.0

    meta = {
        "kind": "synth-test",
        "method": p["method"],
        "label": pipeline.LABELS[p["method"]],
        "mode": p["mode"],
        "engine": res["engine"],
        "params": p,
        "beta": res["beta"],
        "A": res["A"],
        "width": res["width"],
        "height": res["height"],
        "elapsed": _elapsed(decode_ms, res["computeMs"], encode_ms),
        "metrics": {
            "hazy": res["metricsHazy"],
            "dehazed": res["metrics"],
            "psnrHazy": round(res["psnr_hazy"], 3),
            "psnr": round(res["psnr"], 3),
            "psnrGain": round(res["psnr"] - res["psnr_hazy"], 3),
            "ssim": round(res["ssim"], 4),
        },
    }
    return images, meta


def _finish(request: Request, images, meta):
    job_id = request.app.state.jobs.create(images, meta)
    return {"ok": True, "jobId": job_id, **meta}


# ---------------- 接口 ----------------
@router.get("/health")
def health(request: Request):
    import sys
    import numpy
    import PIL

    s = request.app.state.settings
    return {
        "ok": True,
        "app": APP_NAME,
        "version": APP_VERSION,
        "methods": list(pipeline.METHODS),
        "labels": pipeline.LABELS,
        "limits": {
            "maxUploadMB": s.max_upload_mb,
            "maxPixels": s.max_pixels,
            "jobTTL": s.job_ttl,
            "jobLimit": s.job_limit,
            "concurrency": s.concurrency,
            "timeout": s.timeout,
        },
        "engines": {"fast": True, "fine": True, "fastWorkSide": pipeline.FAST_WORK_SIDE},
        "env": {"python": sys.version.split()[0], "numpy": numpy.__version__, "pillow": PIL.__version__},
        "params": {k: {"min": v[0], "max": v[1], "default": v[2]} for k, v in pipeline.RANGES.items()},
    }


def _params_from_form(
    method="ours", mode="fast", max_side=None, r=None, omega=None, t0=None, tiles=None,
    clip=None, refine=None, sky_protect=None, format="jpeg", quality=None,
):
    return {
        "method": method, "mode": mode, "max_side": max_side, "r": r, "omega": omega, "t0": t0,
        "tiles": tiles, "clip": clip, "refine": refine, "sky_protect": sky_protect,
        "format": format, "quality": quality,
    }


@router.post("/dehaze")
async def dehaze(
    request: Request,
    file: UploadFile = File(...),
    method: str = Form("ours"),
    mode: str = Form("fast"),
    max_side: str | None = Form(None),
    r: str | None = Form(None),
    omega: str | None = Form(None),
    t0: str | None = Form(None),
    tiles: str | None = Form(None),
    clip: str | None = Form(None),
    refine: str | None = Form(None),
    sky_protect: str | None = Form(None),
    format: str = Form("jpeg"),
    quality: str | None = Form(None),
):
    settings = request.app.state.settings
    try:
        data = await _read_upload(file, settings)
        params = _params_from_form(method, mode, max_side, r, omega, t0, tiles, clip, refine, sky_protect, format, quality)
        pipeline.normalize_params(params)  # 先校验，参数错误不占用计算槽
        images, meta = await _run_in_slot(request, _work_dehaze, data, params, settings)
    except pipeline.ParamError as exc:
        return _err(400, "bad-param", str(exc))
    except media.MediaError as exc:
        return _err(exc.status, exc.code, exc.message)
    except _Timeout as exc:
        return _err(503, "timeout", str(exc))
    return _finish(request, images, meta)


@router.post("/compare")
async def compare(
    request: Request,
    file: UploadFile = File(...),
    method: str = Form("ours"),
    max_side: str | None = Form(None),
    r: str | None = Form(None),
    omega: str | None = Form(None),
    t0: str | None = Form(None),
    tiles: str | None = Form(None),
    clip: str | None = Form(None),
    refine: str | None = Form(None),
    sky_protect: str | None = Form(None),
    format: str = Form("jpeg"),
    quality: str | None = Form(None),
):
    settings = request.app.state.settings
    try:
        data = await _read_upload(file, settings)
        params = _params_from_form(method, "fast", max_side, r, omega, t0, tiles, clip, refine, sky_protect, format, quality)
        pipeline.normalize_params(params)
        images, meta = await _run_in_slot(request, _work_compare, data, params, settings)
    except pipeline.ParamError as exc:
        return _err(400, "bad-param", str(exc))
    except media.MediaError as exc:
        return _err(exc.status, exc.code, exc.message)
    except _Timeout as exc:
        return _err(503, "timeout", str(exc))
    return _finish(request, images, meta)


@router.post("/synth-test")
async def synth_test(
    request: Request,
    file: UploadFile = File(...),
    method: str = Form("ours"),
    mode: str = Form("fast"),
    max_side: str | None = Form(None),
    r: str | None = Form(None),
    omega: str | None = Form(None),
    t0: str | None = Form(None),
    tiles: str | None = Form(None),
    clip: str | None = Form(None),
    refine: str | None = Form(None),
    sky_protect: str | None = Form(None),
    format: str = Form("jpeg"),
    quality: str | None = Form(None),
    beta: str | None = Form(None),
    A: str | None = Form(None),
):
    settings = request.app.state.settings
    try:
        data = await _read_upload(file, settings)
        params = _params_from_form(method, mode, max_side, r, omega, t0, tiles, clip, refine, sky_protect, format, quality)
        pipeline.normalize_params(params)
        if beta is not None:
            params["beta"] = beta
        if A:
            params["A"] = A
        images, meta = await _run_in_slot(request, _work_synth, data, params, settings)
    except pipeline.ParamError as exc:
        return _err(400, "bad-param", str(exc))
    except media.MediaError as exc:
        return _err(exc.status, exc.code, exc.message)
    except _Timeout as exc:
        return _err(503, "timeout", str(exc))
    return _finish(request, images, meta)


@router.get("/jobs/{job_id}/{kind}")
def job_image(request: Request, job_id: str, kind: str, download: int = 0):
    allowed = set(IMAGE_KINDS) | set(pipeline.METHODS)
    if kind not in allowed:
        return _err(404, "not-found", "未知的图片类型")
    found = request.app.state.jobs.get_image(job_id, kind)
    if found is None:
        return _err(404, "not-found", "结果不存在或已过期（内存中默认保留 30 分钟），请重新处理")
    data, mime, ext = found
    headers = {"Cache-Control": "private, max-age=600"}
    if download:
        method = (request.app.state.jobs.get(job_id) or {}).get("meta", {}).get("method", kind)
        headers["Content-Disposition"] = f'attachment; filename="dehaze-{job_id}-{method}.{ext}"'
    return Response(content=data, media_type=mime, headers=headers)


@router.get("/stats")
def stats(request: Request):
    return {"ok": True, **request.app.state.jobs.stats()}
