# -*- coding: utf-8 -*-
"""接口契约测试（FastAPI TestClient，离线）。

    python backend/tests/test_api.py
"""
import io
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core.jobs import JobStore  # noqa: E402
from backend.core.settings import Settings  # noqa: E402
from backend.main import create_app  # noqa: E402

PASSED = []


def check(name, cond, detail=""):
    if not cond:
        raise AssertionError(f"FAIL {name} {detail}")
    PASSED.append(name)
    print(f"  ok  {name} {detail}")


def scene(h, w, seed=3):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    yy, xx = y / h, x / w
    img = np.stack([0.45 + 0.25 * (1 - yy), 0.62 + 0.16 * (1 - yy), 0.86 + 0.08 * (1 - yy)], -1)
    img[yy > 0.45 + 0.06 * np.sin(xx * 8)] = [0.22, 0.34, 0.22]
    img[yy > 0.62] = [0.20, 0.28, 0.17]
    img[(np.abs(xx - 0.6) < 0.08) & (yy > 0.65) & (yy < 0.82)] = [0.56, 0.32, 0.20]
    rng = np.random.default_rng(seed)
    img += (rng.random((h, w, 1)).astype(np.float32) - 0.5) * 0.05
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


def png_bytes(h=180, w=240, seed=3):
    buf = io.BytesIO()
    Image.fromarray(scene(h, w, seed)).save(buf, format="PNG")
    return buf.getvalue()


def make_client(**over):
    s = Settings(max_upload_mb=10, max_pixels=4_000_000, job_ttl=1800, job_limit=24,
                 concurrency=2, timeout=60)
    for k, v in over.items():
        setattr(s, k, v)
    app = create_app(s)
    return app, TestClient(app)


def main():
    app, client = make_client()
    img = png_bytes()

    # ---- health ----
    r = client.get("/api/health")
    j = r.json()
    check("health 200", r.status_code == 200 and j["ok"])
    check("health 字段齐全", set(j["methods"]) == {"he", "clahe", "dcp", "ours"} and
          {"python", "numpy", "pillow"} <= set(j["env"]) and "limits" in j and "params" in j)
    check("health 版本可读", j["version"] == "1.0.0", f"({j['app']} v{j['version']}, py {j['env']['python']})")

    # ---- dehaze 四法 ----
    for m in ("he", "clahe", "dcp", "ours"):
        t = time.perf_counter()
        r = client.post("/api/dehaze", files={"file": ("test.png", img, "image/png")}, data={"method": m})
        dt = (time.perf_counter() - t) * 1000
        check(f"dehaze {m}: 200", r.status_code == 200, f"({dt:.0f}ms)")
        d = r.json()
        check(f"dehaze {m}: 响应结构", d["ok"] and d["method"] == m and d["width"] == 240 and d["height"] == 180
              and {"before", "after", "delta"} <= set(d["metrics"]) and d["jobId"])
        check(f"dehaze {m}: 指标为有限数", all(isinstance(v, (int, float)) and np.isfinite(v)
                                              for v in d["metrics"]["after"].values()))
        check(f"dehaze {m}: 耗时分项", all(k in d["elapsed"] for k in ("decodeMs", "computeMs", "encodeMs", "totalMs")))
        jid = d["jobId"]
        ro = client.get(f"/api/jobs/{jid}/original")
        rr = client.get(f"/api/jobs/{jid}/result")
        check(f"dehaze {m}: 原图 PNG 可读", ro.status_code == 200 and ro.headers["content-type"] == "image/png")
        check(f"dehaze {m}: 结果 JPEG 可读", rr.status_code == 200 and rr.headers["content-type"] == "image/jpeg"
              and rr.content[:2] == b"\xff\xd8")
        rd = client.get(f"/api/jobs/{jid}/result?download=1")
        check(f"dehaze {m}: 下载头", "attachment" in rd.headers.get("content-disposition", "")
              and f"dehaze-{jid}-{m}.jpg" in rd.headers["content-disposition"])

    # ours 默认参数时带引擎与透射率分析
    d = client.post("/api/dehaze", files={"file": ("t.png", img, "image/png")},
                    data={"method": "ours", "format": "png", "mode": "fine"}).json()
    check("dehaze ours: 精细模式回显", d["engine"] in ("direct", "direct<=work", "multiscale@800") and d["params"]["mode"] == "fine")
    check("dehaze ours: 透射率分析", d["analysis"]["A"] and 0.55 <= min(d["analysis"]["A"]) <= max(d["analysis"]["A"]) <= 1.0
          and 0 <= d["analysis"]["tMin"] <= d["analysis"]["tMax"] <= 1)
    rr = client.get(f"/api/jobs/{d['jobId']}/result")
    check("dehaze PNG 输出", rr.headers["content-type"] == "image/png" and rr.content[:4] == b"\x89PNG")

    # ---- 错误处理 ----
    r = client.post("/api/dehaze", files={"file": ("a.txt", b"hello world", "text/plain")})
    check("非图片 → 400 decode-failed", r.status_code == 400 and r.json()["code"] == "decode-failed", r.json().get("error", ""))
    r = client.post("/api/dehaze", files={"file": ("broken.png", b"\x89PNG\r\n\x1a\nxxxx", "image/png")})
    check("损坏 PNG → 400 decode-failed", r.status_code == 400 and r.json()["code"] == "decode-failed")
    r = client.post("/api/dehaze", data={"method": "ours"})
    check("缺文件 → 400 bad-param", r.status_code == 400 and r.json()["code"] == "bad-param", r.json().get("error", ""))
    r = client.post("/api/dehaze", files={"file": ("t.png", img, "image/png")}, data={"r": "999"})
    check("r 越界 → 400 bad-param", r.status_code == 400 and r.json()["code"] == "bad-param")
    r = client.post("/api/dehaze", files={"file": ("t.png", img, "image/png")}, data={"method": "magic"})
    check("未知方法 → 400 bad-param", r.status_code == 400 and r.json()["code"] == "bad-param")
    r = client.post("/api/dehaze", files={"file": ("t.png", img, "image/png")}, data={"refine": "maybe"})
    check("布尔参数非法 → 400", r.status_code == 400 and r.json()["code"] == "bad-param")
    r = client.get("/api/jobs/notexist123/result")
    check("未知任务 → 404 not-found", r.status_code == 404 and r.json()["code"] == "not-found")
    r = client.get("/api/jobs/notexist123/../../etc")
    check("非法 kind → 404", r.status_code in (404, 400))
    r = client.get("/api/nope")
    check("未知接口 → 404 JSON", r.status_code == 404 and r.json()["code"] == "not-found")

    # 上传体积上限
    old = app.state.settings.max_upload_mb
    app.state.settings.max_upload_mb = 0.0002
    r = client.post("/api/dehaze", files={"file": ("t.png", img, "image/png")})
    app.state.settings.max_upload_mb = old
    check("超上传大小 → 413 too-large", r.status_code == 413 and r.json()["code"] == "too-large")
    # 像素上限
    oldp = app.state.settings.max_pixels
    app.state.settings.max_pixels = 1000
    r = client.post("/api/dehaze", files={"file": ("t.png", img, "image/png")})
    app.state.settings.max_pixels = oldp
    check("超像素上限 → 413 too-large", r.status_code == 413 and r.json()["code"] == "too-large")

    # 特殊图片：RGBA、灰度、带 EXIF 方向
    rgba = io.BytesIO()
    arr = np.dstack([scene(60, 80), np.full((60, 80, 1), 128, np.uint8)])
    Image.fromarray(arr, "RGBA").save(rgba, format="PNG")
    r = client.post("/api/dehaze", files={"file": ("a.png", rgba.getvalue(), "image/png")})
    check("RGBA 图可处理", r.status_code == 200 and r.json()["width"] == 80)
    gray = io.BytesIO()
    Image.fromarray(scene(60, 80)[..., 0], "L").save(gray, format="PNG")
    r = client.post("/api/dehaze", files={"file": ("g.png", gray.getvalue(), "image/png")})
    check("灰度图可处理", r.status_code == 200 and r.json()["height"] == 60)
    exif_im = Image.fromarray(scene(80, 40))  # 竖图 + Orientation=6（应旋转成 80x40 → 宽80高40）
    ex = exif_im.getexif(); ex[0x0112] = 6
    ebuf = io.BytesIO(); exif_im.save(ebuf, format="JPEG", exif=ex)
    r = client.post("/api/dehaze", files={"file": ("e.jpg", ebuf.getvalue(), "image/jpeg")})
    check("EXIF 方向已应用（横竖互换）", r.status_code == 200 and r.json()["width"] == 80 and r.json()["height"] == 40,
          f"({r.json().get('width')}x{r.json().get('height')})")

    # ---- compare ----
    r = client.post("/api/compare", files={"file": ("t.png", img, "image/png")})
    check("compare 200", r.status_code == 200)
    c = r.json()
    check("compare 字段", c["ok"] and len(c["results"]) == 4 and len(c["ranking"]) == 4 and c["jobId"])
    check("compare 排序降序", all(c["ranking"][i]["score"] >= c["ranking"][i + 1]["score"] for i in range(3)))
    check("compare 含惩罚说明字段", all("parts" in x and "penalties" in x for x in c["ranking"]))
    for res in c["results"]:
        rr = client.get(f"/api/jobs/{c['jobId']}/{res['method']}")
        check(f"compare 图 {res['method']} 可读", rr.status_code == 200 and rr.headers["content-type"] == "image/jpeg")
    ro = client.get(f"/api/jobs/{c['jobId']}/original")
    check("compare 原图可读", ro.status_code == 200)

    # ---- synth-test ----
    r = client.post("/api/synth-test", files={"file": ("clean.png", img, "image/png")},
                    data={"method": "ours", "beta": "1.8"})
    check("synth-test 200", r.status_code == 200, r.text[:200])
    s = r.json()
    check("synth-test 指标", s["ok"] and s["metrics"]["psnrGain"] > 3.0 and 0 < s["metrics"]["ssim"] <= 1,
          f"(PSNR {s['metrics']['psnrHazy']} → {s['metrics']['psnr']}dB, SSIM {s['metrics']['ssim']})")
    for k in ("reference", "hazy", "result"):
        rr = client.get(f"/api/jobs/{s['jobId']}/{k}")
        check(f"synth-test 图 {k} 可读", rr.status_code == 200 and rr.headers["content-type"].startswith("image/"))
    r = client.post("/api/synth-test", files={"file": ("clean.png", img, "image/png")}, data={"beta": "9"})
    check("synth-test beta 越界 → 400", r.status_code == 400 and r.json()["code"] == "bad-param")

    # ---- TTL 过期 ----
    fake = {"t": 1000.0}
    app.state.jobs = JobStore(ttl=60, limit=24, clock=lambda: fake["t"])
    d = client.post("/api/dehaze", files={"file": ("t.png", img, "image/png")}).json()
    jid = d["jobId"]
    check("TTL: 有效期内可读", client.get(f"/api/jobs/{jid}/result").status_code == 200)
    fake["t"] += 61
    r = client.get(f"/api/jobs/{jid}/result")
    check("TTL: 过期后 404", r.status_code == 404 and r.json()["code"] == "not-found")

    # ---- LRU 淘汰 ----
    app.state.jobs = JobStore(ttl=9999, limit=2)
    ids = [client.post("/api/dehaze", files={"file": ("t.png", img, "image/png")}).json()["jobId"] for _ in range(3)]
    check("LRU: 超上限只留最近 2 个", client.get(f"/api/jobs/{ids[0]}/result").status_code == 404
          and client.get(f"/api/jobs/{ids[1]}/result").status_code == 200
          and client.get(f"/api/jobs/{ids[2]}/result").status_code == 200)
    st = client.get("/api/stats").json()
    check("stats 可读", st["ok"] and st["jobs"] == 2)

    # ---- 并发 2 路 ----
    def post(_):
        return client.post("/api/dehaze", files={"file": ("t.png", img, "image/png")}).status_code
    with ThreadPoolExecutor(max_workers=2) as ex:
        codes = list(ex.map(post, range(2)))
    check("并发 2 路均 200", codes == [200, 200], f"({codes})")

    client.close()
    print(f"\nALL {len(PASSED)} API CHECKS PASSED")


if __name__ == "__main__":
    main()
