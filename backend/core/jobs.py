# -*- coding: utf-8 -*-
"""内存任务仓库：保存一次处理的图片字节，按 TTL + LRU + 总字节上限回收。"""
import threading
import time
import uuid
from collections import OrderedDict

IMAGE_KINDS = ("original", "result", "hazy", "reference")


class JobStore:
    def __init__(self, ttl=1800.0, limit=24, max_bytes=256 * 1024 * 1024, clock=time.monotonic):
        self.ttl = float(ttl)
        self.limit = int(limit)
        self.max_bytes = int(max_bytes)
        self._clock = clock
        self._jobs = OrderedDict()
        self._bytes = 0
        self._lock = threading.Lock()

    # ---------------- 内部 ----------------
    def _drop(self, job_id):
        job = self._jobs.pop(job_id, None)
        if job:
            self._bytes -= sum(len(b) for b, _, _ in job["images"].values())

    def _purge(self):
        now = self._clock()
        for job_id in [jid for jid, job in self._jobs.items() if now - job["created"] > self.ttl]:
            self._drop(job_id)
        while len(self._jobs) > self.limit:
            self._drop(next(iter(self._jobs)))
        while self._bytes > self.max_bytes and len(self._jobs) > 1:
            self._drop(next(iter(self._jobs)))

    # ---------------- 对外 ----------------
    def create(self, images, meta=None):
        """images: {kind: (bytes, mime, ext)}；返回 jobId。"""
        with self._lock:
            self._purge()
            job_id = uuid.uuid4().hex[:12]
            self._jobs[job_id] = {
                "id": job_id,
                "created": self._clock(),
                "images": dict(images),
                "meta": dict(meta or {}),
            }
            self._bytes += sum(len(b) for b, _, _ in images.values())
            self._purge()
            return job_id

    def get(self, job_id):
        with self._lock:
            self._purge()
            job = self._jobs.get(job_id)
            if job is None:
                return None
            self._jobs.move_to_end(job_id)
            return job

    def get_image(self, job_id, kind):
        job = self.get(job_id)
        if job is None:
            return None
        return job["images"].get(kind)

    def stats(self):
        with self._lock:
            self._purge()
            return {"jobs": len(self._jobs), "bytes": self._bytes,
                    "ttl": self.ttl, "limit": self.limit, "maxBytes": self.max_bytes}

    def clear(self):
        with self._lock:
            self._jobs.clear()
            self._bytes = 0

    def __len__(self):
        with self._lock:
            return len(self._jobs)
