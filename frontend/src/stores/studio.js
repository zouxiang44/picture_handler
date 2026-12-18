import { defineStore } from 'pinia'

import api, { jobImage } from '@/api/dehaze'
import { validateFile, urlToFile, baseName } from '@/utils/image'

export const DEFAULT_PARAMS = () => ({
  method: 'ours',
  mode: 'fast',
  max_side: 1600,
  r: 7,
  omega: 1.0,
  t0: 0.1,
  tiles: 8,
  clip: 2.0,
  refine: true,
  sky_protect: true,
  format: 'jpeg',
  quality: 0.92,
})

export const SAMPLES = [
  { key: 'lake', title: '晨湖', desc: '远山 + 湖面反光，合成雾 β=1.9', thumb: '/samples/lake_hazy.jpg' },
  { key: 'forest', title: '林径', desc: '层叠林影 + 光束，合成雾 β=1.8', thumb: '/samples/forest_hazy.jpg' },
  { key: 'city', title: '城市天际线', desc: '晚霞 + 楼群 + 水面倒影，β=1.7', thumb: '/samples/city_hazy.jpg' },
]

const HISTORY_MAX = 8

export const useStudioStore = defineStore('studio', {
  state: () => ({
    health: null,
    online: null,
    file: null,
    previewUrl: '',
    params: DEFAULT_PARAMS(),
    omegaTouched: false,
    beta: 1.8,
    busy: '',
    stage: '',
    error: '',
    result: null,
    compareResult: null,
    synthResult: null,
    history: [],
    toast: { msg: '', type: 'info', visible: false },
    _toastTimer: 0,
  }),

  getters: {
    limits: (s) => s.health?.limits ?? { maxUploadMB: 25, maxPixels: 24000000 },
    labels: (s) => s.health?.labels ?? { he: '直方图均衡', clahe: 'CLAHE', dcp: '暗通道先验', ours: '本文算法' },
    methodLabel: (s) => (s.health?.labels ?? {})[s.params.method] ?? s.params.method,
    busyText: (s) => ({ dehaze: '正在去雾…', compare: '四法横评中…', synth: '合成雾天测试中…' }[s.busy] || ''),
    serverOffline: (s) => s.online === false,
  },

  actions: {
    notify(msg, type = 'info') {
      this.toast = { msg, type, visible: true }
      clearTimeout(this._toastTimer)
      this._toastTimer = setTimeout(() => { this.toast.visible = false }, 3200)
    },

    async checkHealth() {
      try {
        this.health = await api.health()
        this.online = true
      } catch {
        this.online = false
      }
    },

    setMethod(method) {
      this.params.method = method
      if (!this.omegaTouched) this.params.omega = method === 'dcp' ? 0.95 : 1.0
    },

    touchOmega() {
      this.omegaTouched = true
    },

    resetParams() {
      const method = this.params.method
      this.params = { ...DEFAULT_PARAMS(), method, omega: method === 'dcp' ? 0.95 : 1.0 }
      this.omegaTouched = false
    },

    // 接收本地文件 / 粘贴图片 / 示例图
    acceptFile(file) {
      const localErr = validateFile(file, this.limits)
      if (localErr) {
        this.notify(localErr, 'error')
        return false
      }
      if (this.previewUrl && this.previewUrl.startsWith('blob:')) URL.revokeObjectURL(this.previewUrl)
      this.file = file
      this.previewUrl = URL.createObjectURL(file)
      this.result = null
      this.compareResult = null
      this.synthResult = null
      this.error = ''
      this.stage = ''
      return true
    },

    async loadSample(sample) {
      if (this.busy) return
      try {
        const file = await urlToFile(sample.thumb, `${sample.key}_hazy.jpg`, 'image/jpeg')
        if (this.acceptFile(file)) this.notify(`已载入示例「${sample.title}」`, 'info')
      } catch (err) {
        this.notify(err.message || '示例加载失败', 'error')
      }
    },

    clearFile() {
      if (this.busy) return
      if (this.previewUrl && this.previewUrl.startsWith('blob:')) URL.revokeObjectURL(this.previewUrl)
      this.file = null
      this.previewUrl = ''
      this.result = null
      this.compareResult = null
      this.synthResult = null
      this.stage = ''
      this.error = ''
    },

    buildForm(extra = {}) {
      const fd = new FormData()
      fd.append('file', this.file, this.file.name || 'image.png')
      const p = this.params
      for (const key of ['method', 'mode', 'max_side', 'r', 'omega', 't0', 'tiles', 'clip', 'refine', 'sky_protect', 'format', 'quality']) {
        fd.append(key, String(p[key]))
      }
      for (const [k, v] of Object.entries(extra)) fd.append(k, String(v))
      return fd
    },

    handleError(err) {
      const msg = err?.message || '处理失败'
      this.error = msg
      this.stage = ''
      const hint = err?.code === 'timeout' ? '（建议：切快速模式或调低处理尺寸）' : ''
      this.notify(`${msg}${hint}`, 'error')
    },

    pushHistory(entry) {
      this.history.unshift({ id: `${entry.jobId}-${entry.kind}-${this.history.length}`, at: new Date(), ...entry })
      if (this.history.length > HISTORY_MAX) this.history.length = HISTORY_MAX
    },

    async runDehaze() {
      if (!this.file || this.busy) return null
      this.busy = 'dehaze'
      this.error = ''
      this.stage = '上传并解码图片…'
      try {
        this.stage = this.params.mode === 'fast' ? '估计大气光与透射率（多尺度快速）…' : '精细计算透射率（全分辨率，较慢）…'
        const res = await api.dehaze(this.buildForm())
        this.result = {
          jobId: res.jobId,
          method: res.method,
          label: res.label,
          mode: res.mode,
          engine: res.engine,
          params: res.params,
          width: res.width,
          height: res.height,
          elapsed: res.elapsed,
          metrics: res.metrics,
          analysis: res.analysis,
          images: {
            original: jobImage(res.jobId, 'original'),
            result: jobImage(res.jobId, 'result'),
          },
        }
        this.pushHistory({
          jobId: res.jobId, kind: 'dehaze', method: res.method, label: res.label,
          thumb: this.result.images.result, ms: res.elapsed.totalMs,
          snapshot: this.result,
        })
        this.stage = '去雾完成'
        this.notify(`去雾完成 · ${res.width}×${res.height} · ${Math.round(res.elapsed.totalMs)}ms`, 'ok')
        return res
      } catch (err) {
        this.handleError(err)
        return null
      } finally {
        this.busy = ''
      }
    },

    async runCompare() {
      if (!this.file || this.busy) return null
      this.busy = 'compare'
      this.error = ''
      this.stage = '正在用四种方法处理同一张图…'
      try {
        const res = await api.compare(this.buildForm())
        this.compareResult = {
          jobId: res.jobId,
          width: res.width,
          height: res.height,
          elapsed: res.elapsed,
          results: res.results.map((r) => ({ ...r, url: jobImage(res.jobId, r.method) })),
          ranking: res.ranking,
          originalUrl: jobImage(res.jobId, 'original'),
        }
        const best = res.ranking[0]
        this.stage = '四法横评完成'
        this.notify(`横评完成 · 推荐：${best?.label ?? ''}`, 'ok')
        return res
      } catch (err) {
        this.handleError(err)
        return null
      } finally {
        this.busy = ''
      }
    },

    async runSynth() {
      if (!this.file || this.busy) return null
      this.busy = 'synth'
      this.error = ''
      this.stage = '给清晰图加雾，再交给算法复原…'
      try {
        const res = await api.synthTest(this.buildForm({ beta: this.beta }))
        this.synthResult = {
          jobId: res.jobId,
          method: res.method,
          label: res.label,
          engine: res.engine,
          beta: res.beta,
          width: res.width,
          height: res.height,
          elapsed: res.elapsed,
          metrics: res.metrics,
          images: {
            reference: jobImage(res.jobId, 'reference'),
            hazy: jobImage(res.jobId, 'hazy'),
            result: jobImage(res.jobId, 'result'),
          },
        }
        this.stage = '合成雾天测试完成'
        const gain = res.metrics.psnrGain
        this.notify(`测试完成 · PSNR 提升 ${gain >= 0 ? '+' : ''}${gain.toFixed(2)}dB`, gain > 0 ? 'ok' : 'warn')
        return res
      } catch (err) {
        this.handleError(err)
        return null
      } finally {
        this.busy = ''
      }
    },

    async useMethodFromCompare(method) {
      if (this.busy) return
      this.setMethod(method)
      await this.runDehaze()
    },

    // 回看历史结果（任务结果在服务端内存保留一段时间）
    openHistory(item) {
      if (this.busy || !item?.snapshot) return
      this.result = item.snapshot
      this.error = ''
      this.stage = '已载入历史结果'
      this.notify(`已载入历史结果 · ${item.label}`, 'info')
    },
  },
})

export { baseName }
