# -*- coding: utf-8 -*-
"""上传解码 / 结果编码 / 尺寸与格式防护。"""
import io
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

# 防解压炸弹的兜底（业务上限另由 max_pixels 控制）
Image.MAX_IMAGE_PIXELS = 30_000_000


class MediaError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def decode_image(data: bytes, max_pixels: int) -> np.ndarray:
    """把上传字节解码为 HxWx3 float32，取值 [0,1]。

    统一处理：EXIF 方向、透明通道（叠白底）、灰度/16bit/CMYK、动图取首帧。
    """
    if not data:
        raise MediaError(400, "decode-failed", "上传的文件为空")

    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except UnidentifiedImageError:
        raise MediaError(400, "decode-failed", "文件不是可识别的图片格式（支持 JPG/PNG/WebP/BMP）")
    except Image.DecompressionBombError:
        raise MediaError(413, "too-large", "图片像素过大，请先缩小后再上传")
    except MemoryError:
        raise MediaError(413, "too-large", "图片过大，服务器内存不足，请先缩小")
    except Exception as exc:  # 损坏文件等
        raise MediaError(400, "decode-failed", f"图片解码失败：{exc}")

    try:
        frames = int(getattr(im, "n_frames", 1) or 1)
        if frames > 1:
            im.seek(0)
        w, h = im.size
        if w <= 0 or h <= 0:
            raise MediaError(400, "decode-failed", "图片尺寸不合法")
        if w * h > max_pixels:
            raise MediaError(
                413, "too-large",
                f"图片像素 {w}×{h}（{w * h / 1e6:.1f}MP）超过上限 {max_pixels / 1e6:.0f}MP，请先缩小",
            )

        im = ImageOps.exif_transpose(im)

        if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
            rgba = im.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[3])
            rgb = bg
        elif im.mode.startswith("I;16") or im.mode == "I":
            arr = np.asarray(im).astype(np.float32)
            peak = 65535.0 if float(arr.max()) > 255.0 else 255.0
            rgb = Image.fromarray((np.clip(arr / peak, 0, 1) * 255.0 + 0.5).astype(np.uint8)).convert("RGB")
        else:
            rgb = im.convert("RGB")
        rgb.load()
    except MediaError:
        raise
    except Exception as exc:
        raise MediaError(400, "decode-failed", f"图片处理失败：{exc}")

    return np.asarray(rgb).astype(np.float32) / 255.0


def encode_image(arr: np.ndarray, fmt: str = "jpeg", quality: float = 0.92):
    """把 [0,1] 的 HxWx3 编码为字节，返回 (bytes, mime, ext)。"""
    u8 = (np.clip(arr, 0, 1) * 255.0 + 0.5).astype(np.uint8)
    im = Image.fromarray(u8)
    buf = io.BytesIO()
    if fmt == "png":
        im.save(buf, format="PNG", optimize=False)
        return buf.getvalue(), "image/png", "png"
    q = int(round(max(0.6, min(1.0, float(quality))) * 100))
    im.save(buf, format="JPEG", quality=q, subsampling=0)
    return buf.getvalue(), "image/jpeg", "jpg"


def encode_lossless(arr: np.ndarray):
    """对比用的“原图/参考图”用 PNG 保存，避免二次压缩影响观感。"""
    return encode_image(arr, "png", 1.0)


def encode_preview(arr: np.ndarray, quality: float = 0.95):
    """合成测试的中间图（雾图）用高质量 JPEG，节省内存。"""
    return encode_image(arr, "jpeg", quality)
