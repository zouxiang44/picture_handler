<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { jobDownload } from '@/api/dehaze'
import AppHeader from '@/components/AppHeader.vue'
import CompareGrid from '@/components/CompareGrid.vue'
import CompareSlider from '@/components/CompareSlider.vue'
import HelpDialog from '@/components/HelpDialog.vue'
import HistoryStrip from '@/components/HistoryStrip.vue'
import MetricsPanel from '@/components/MetricsPanel.vue'
import MethodPicker from '@/components/MethodPicker.vue'
import ParamPanel from '@/components/ParamPanel.vue'
import StatusToast from '@/components/StatusToast.vue'
import SynthResult from '@/components/SynthResult.vue'
import SynthTestPanel from '@/components/SynthTestPanel.vue'
import UploadDropzone from '@/components/UploadDropzone.vue'
import { SAMPLES, useStudioStore } from '@/stores/studio'
import { fmtMs } from '@/utils/format'
import { urlToFile } from '@/utils/image'

const store = useStudioStore()

const helpOpen = ref(false)
const view = ref('split')
const zoom = ref('fit')
const imgError = ref(false)

const VIEWS = [
  { key: 'split', name: '对比', title: '左右拖动分隔线' },
  { key: 'before', name: '原图', title: '只看原图' },
  { key: 'after', name: '结果', title: '只看去雾结果' },
  { key: 'side', name: '并排', title: '上下并排查看' },
]

const r = computed(() => store.result)
const canRun = computed(() => Boolean(store.file) && !store.busy)
const downloadHref = computed(() => (r.value ? jobDownload(r.value.jobId, 'result') : ''))
const sliderView = computed(() => (view.value === 'before' || view.value === 'after' ? view.value : 'split'))
const originalSize = computed(() => {
  const res = r.value
  if (res) return { width: res.width, height: res.height }
  return { width: 0, height: 0 }
})

watch(
  () => store.result?.jobId,
  () => {
    imgError.value = false
  },
)

function onImgError() {
  imgError.value = true
}

async function onPaste(event) {
  if (store.busy) return
  const items = event.clipboardData?.items || []
  for (const item of items) {
    if (item.kind === 'file' && item.type?.startsWith('image/')) {
      const file = item.getAsFile()
      if (file) {
        event.preventDefault()
        const type = file.type || 'image/png'
        const ext = type.split('/')[1] || 'png'
        const named = new File([file], `paste-${Date.now()}.${ext}`, { type })
        if (store.acceptFile(named)) {
          store.notify('已粘贴剪贴板图片', 'info')
        }
        return
      }
    }
  }
}

onMounted(async () => {
  window.addEventListener('paste', onPaste)
  window.__studio = store
  store.checkHealth()

  const query = new URLSearchParams(window.location.search)
  if (query.has('demo')) {
    const key = query.get('demo') || 'lake'
    const sample = SAMPLES.find((s) => s.key === key) || SAMPLES[0]
    try {
      const file = await urlToFile(sample.thumb, `${sample.key}_hazy.jpg`, 'image/jpeg')
      store.acceptFile(file)
      if (query.get('demo') === 'compare') await store.runCompare()
      else await store.runDehaze()
    } catch (err) {
      store.notify(err?.message || '示例加载失败', 'error')
    }
    document.documentElement.dataset.demo = store.result ? 'done' : 'failed'
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('paste', onPaste)
})
</script>

<template>
  <div class="app">
    <div class="bg-aurora" aria-hidden="true">
      <span class="blob b1"></span>
      <span class="blob b2"></span>
      <span class="blob b3"></span>
    </div>

    <AppHeader :health="store.health" :online="store.online" @help="helpOpen = true" />

    <div v-if="store.serverOffline" class="offline-bar" role="alert">
      后端服务未连接（默认 http://127.0.0.1:8010）。请先运行 <code>python backend/run.py</code>，页面会自动恢复使用。
      <button class="btn btn-sm btn-ghost" type="button" @click="store.checkHealth()">重试</button>
    </div>

    <main class="layout">
      <!-- 左栏：控制区 -->
      <aside class="controls">
        <UploadDropzone
          :file="store.file"
          :preview-url="store.previewUrl"
          :busy="Boolean(store.busy)"
          :maxMB="store.limits.maxUploadMB"
          @file="store.acceptFile"
          @sample="store.loadSample"
          @clear="store.clearFile"
        />

        <MethodPicker />

        <ParamPanel />

        <section class="card actions">
          <div class="btns">
            <button class="btn btn-primary btn-block" type="button" :disabled="!canRun" @click="store.runDehaze()">
              <span v-if="store.busy === 'dehaze'" class="spinner" aria-hidden="true"></span>
              <svg v-else viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M12 3v3M12 18v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M3 12h3M18 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1" />
                <circle cx="12" cy="12" r="3.2" />
              </svg>
              {{ store.busy === 'dehaze' ? '去雾中…' : '开始去雾' }}
            </button>
            <button class="btn btn-block" type="button" :disabled="!canRun" @click="store.runCompare()">
              <span v-if="store.busy === 'compare'" class="spinner" aria-hidden="true"></span>
              <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <rect x="3" y="3" width="7.5" height="7.5" rx="1.6" />
                <rect x="13.5" y="3" width="7.5" height="7.5" rx="1.6" />
                <rect x="3" y="13.5" width="7.5" height="7.5" rx="1.6" />
                <rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.6" />
              </svg>
              四法对比
            </button>
          </div>

          <div v-if="store.busy" class="busy" role="status">
            <span class="spinner" aria-hidden="true"></span>
            <div class="busy-text">
              <b>{{ store.busyText }}</b>
              <span>{{ store.stage }}</span>
            </div>
          </div>

          <div v-if="store.error" class="err" role="alert">
            <b>处理失败</b>
            <span>{{ store.error }}</span>
            <span class="err-tip">可尝试降低处理尺寸、切换快速模式，或确认后端仍在运行。</span>
          </div>

          <p class="note">结果保存在服务端内存约 30 分钟，不落盘。默认快速模式在 ≤800px 上估计参数再上采样。</p>
        </section>

        <SynthTestPanel />

        <HistoryStrip />
      </aside>

      <!-- 右栏：预览与结果 -->
      <section class="stage-col">
        <section class="card preview">
          <div class="card-head preview-head">
            <span class="card-title">预览
              <span v-if="r" class="chip mono">{{ r.label }} · {{ r.mode === 'fast' ? '快速' : '精细' }}</span>
            </span>

            <div v-if="r" class="tools">
              <div class="seg" role="group" aria-label="预览方式">
                <button
                  v-for="v in VIEWS"
                  :key="v.key"
                  type="button"
                  :title="v.title"
                  :aria-pressed="view === v.key"
                  :class="{ on: view === v.key }"
                  @click="view = v.key"
                >{{ v.name }}</button>
              </div>
              <div class="seg" role="group" aria-label="缩放">
                <button type="button" :aria-pressed="zoom === 'fit'" :class="{ on: zoom === 'fit' }" title="适应窗口" @click="zoom = 'fit'">适应</button>
                <button type="button" :aria-pressed="zoom === 'actual'" :class="{ on: zoom === 'actual' }" title="实际像素（可滚动）" @click="zoom = 'actual'">1:1</button>
              </div>
              <a class="btn btn-sm btn-primary dl" :href="downloadHref" download>
                <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="M12 4v11M7.5 11.5 12 16l4.5-4.5M5 20h14" />
                </svg>
                下载
              </a>
            </div>
          </div>

          <div v-if="!store.file" class="empty">
            <svg viewBox="0 0 64 64" width="58" height="58" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <rect x="6" y="10" width="52" height="44" rx="7" />
              <circle cx="21" cy="24" r="4" />
              <path d="M8 46l14-12 10 9 9-8 15 13" />
              <path d="M14 18c6-4 12-4 18 0s12 4 18 0" opacity=".55" />
            </svg>
            <p class="empty-title">还没有图片</p>
            <p class="empty-sub">从左侧上传一张雾天照片，或点一下示例立即体验。<br />也可以直接 <kbd>Ctrl</kbd>+<kbd>V</kbd> 粘贴剪贴板里的图片。</p>
          </div>

          <div v-else-if="!r" class="single">
            <div class="single-frame">
              <img :src="store.previewUrl" alt="待处理的原图" draggable="false" />
              <span class="tag">原图 · 待处理</span>
            </div>
            <p class="single-hint">已就绪，点击左侧 <b>开始去雾</b> 查看结果。</p>
          </div>

          <template v-else>
            <div v-if="imgError" class="expired" role="alert">
              <b>结果图已加载失败</b>
              <span>任务结果可能在服务端已过期（默认约 30 分钟）或后端已重启，请重新运行一次去雾。</span>
            </div>

            <template v-else-if="view === 'side'">
              <div class="side-by-side">
                <figure class="side-item">
                  <figcaption>原图</figcaption>
                  <div class="side-frame" :class="zoom">
                    <img :src="r.images.original" alt="原图" @error="onImgError" />
                  </div>
                </figure>
                <figure class="side-item">
                  <figcaption class="accent">去雾后 · {{ r.label }}</figcaption>
                  <div class="side-frame" :class="zoom">
                    <img :src="r.images.result" alt="去雾结果" @error="onImgError" />
                  </div>
                </figure>
              </div>
            </template>

            <template v-else>
              <CompareSlider
                :before="r.images.original"
                :after="r.images.result"
                :view="sliderView"
                :zoom="zoom"
                :width="originalSize.width"
                :height="originalSize.height"
                before-label="原图"
                :after-label="`去雾后 · ${r.label}`"
                @image-error="onImgError"
              />
            </template>

            <div class="preview-foot">
              <span class="mono">{{ r.width }} × {{ r.height }}</span>
              <span class="dot-sep">·</span>
              <span class="mono">{{ fmtMs(r.elapsed?.totalMs) }}</span>
              <span class="dot-sep">·</span>
              <span class="mono">{{ r.engine }}</span>
              <span class="grow"></span>
              <span v-if="view === 'split'" class="hint">拖动中间圆点，或聚焦后按 ← → 移动分隔线</span>
            </div>
          </template>
        </section>

        <MetricsPanel
          v-if="r"
          :metrics="r.metrics"
          :elapsed="r.elapsed"
          :engine="r.engine"
          :width="r.width"
          :height="r.height"
          :analysis="r.analysis"
        />

        <CompareGrid :compare="store.compareResult" :busy="Boolean(store.busy)" @use="store.useMethodFromCompare" />

        <SynthResult />
      </section>
    </main>

    <footer class="foot">
      <span>雾散 Dehaze Studio · 本地运行的图像去雾实验台</span>
      <span class="dot-sep">·</span>
      <span>暗通道先验 + 导向滤波 · numpy / Pillow 实现</span>
      <span class="dot-sep">·</span>
      <a href="/docs" target="_blank" rel="noopener">API 文档</a>
    </footer>

    <HelpDialog :open="helpOpen" @close="helpOpen = false" />
    <StatusToast />
  </div>
</template>

<style scoped>
.app {
  position: relative;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  isolation: isolate;
}
.bg-aurora {
  position: fixed;
  inset: 0;
  z-index: -1;
  overflow: hidden;
  pointer-events: none;
}
.blob {
  position: absolute;
  border-radius: 50%;
  filter: blur(90px);
  opacity: 0.35;
}
.b1 {
  width: 520px;
  height: 520px;
  left: -140px;
  top: -180px;
  background: radial-gradient(circle, #0ea5e9, transparent 68%);
}
.b2 {
  width: 620px;
  height: 620px;
  right: -180px;
  top: 8%;
  background: radial-gradient(circle, #0369a1, transparent 70%);
  opacity: 0.28;
}
.b3 {
  width: 520px;
  height: 420px;
  left: 32%;
  bottom: -240px;
  background: radial-gradient(circle, #38bdf8, transparent 70%);
  opacity: 0.16;
}
.offline-bar {
  margin: 0 auto 4px;
  width: min(1480px, 100% - 32px);
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 8px 12px;
  border-radius: var(--r-md);
  border: 1px solid rgba(248, 113, 113, 0.4);
  background: rgba(248, 113, 113, 0.08);
  color: #fecaca;
  font-size: 12px;
}
.offline-bar code {
  font-family: var(--font-mono);
  padding: 1px 5px;
  border-radius: 4px;
  background: rgba(0, 0, 0, 0.3);
}
.layout {
  flex: 1;
  width: min(1480px, 100% - 32px);
  margin: 0 auto;
  padding: 16px 0 26px;
  display: grid;
  grid-template-columns: 356px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.controls {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}
.stage-col {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}
.preview {
  padding: 14px;
}
.preview-head {
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}
.preview-head .card-title {
  display: flex;
  align-items: center;
  gap: 8px;
}
.tools {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.seg {
  display: inline-flex;
  gap: 2px;
  padding: 2px;
  border-radius: var(--r-sm);
  border: 1px solid var(--border);
  background: rgba(6, 10, 17, 0.45);
}
.seg button {
  border: 0;
  background: transparent;
  padding: 4px 8px;
  border-radius: 5px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-2);
  transition: background var(--t-fast), color var(--t-fast);
}
.seg button:hover {
  color: var(--text-1);
}
.seg button.on {
  background: var(--grad-aurora);
  color: #04121d;
}
.dl {
  margin-left: 2px;
  text-decoration: none;
}
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 340px;
  padding: 30px 18px;
  border-radius: var(--r-md);
  border: 1px dashed var(--border-strong);
  background: radial-gradient(ellipse at 50% 0%, rgba(56, 189, 248, 0.08), transparent 62%);
  color: var(--text-3);
  text-align: center;
}
.empty svg {
  color: rgba(125, 211, 252, 0.5);
  margin-bottom: 6px;
}
.empty-title {
  margin: 0;
  font-size: 14px;
  color: var(--text-2);
}
.empty-sub {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.8;
  max-width: 380px;
}
kbd {
  padding: 1px 5px;
  border-radius: 4px;
  border: 1px solid var(--border-strong);
  background: rgba(255, 255, 255, 0.05);
  font-family: var(--font-mono);
  font-size: 10.5px;
}
.single {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.single-frame {
  position: relative;
  display: inline-block;
  max-width: 100%;
  border-radius: var(--r-md);
  overflow: hidden;
  border: 1px solid var(--border);
  background: #04070c;
}
.single-frame img {
  display: block;
  max-width: 100%;
  max-height: 58vh;
  object-fit: contain;
}
.tag {
  position: absolute;
  top: 8px;
  left: 8px;
  padding: 3px 9px;
  border-radius: var(--r-pill);
  font-size: 11px;
  color: var(--text-1);
  background: rgba(4, 8, 14, 0.62);
  border: 1px solid var(--border);
  backdrop-filter: blur(8px);
}
.single-hint {
  margin: 0;
  font-size: 11.5px;
  color: var(--text-3);
}
.single-hint b {
  color: var(--aurora-3);
  font-weight: 600;
}
.expired {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 26px 18px;
  border-radius: var(--r-md);
  border: 1px solid rgba(248, 113, 113, 0.4);
  background: rgba(248, 113, 113, 0.06);
  text-align: center;
  color: #fecaca;
  font-size: 12.5px;
}
.expired b {
  color: var(--danger);
}
.side-by-side {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.side-item {
  margin: 0;
  min-width: 0;
}
.side-item figcaption {
  font-size: 11px;
  color: var(--text-3);
  margin-bottom: 5px;
  letter-spacing: 0.04em;
}
.side-item figcaption.accent {
  color: var(--aurora-3);
}
.side-frame {
  border-radius: var(--r-md);
  overflow: hidden;
  border: 1px solid var(--border);
  background: #04070c;
}
.side-frame img {
  display: block;
  width: 100%;
  object-fit: contain;
}
.side-frame.fit img {
  max-height: 54vh;
}
.side-frame.actual {
  overflow: auto;
  max-height: 54vh;
}
.side-frame.actual img {
  width: auto;
  max-width: none;
}
.preview-foot {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 9px;
  font-size: 10.5px;
  color: var(--text-3);
}
.dot-sep {
  opacity: 0.55;
}
.grow {
  flex: 1;
}
.hint {
  color: var(--text-3);
}
.actions {
  padding: 14px;
}
.btns {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.busy {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin-top: 10px;
  padding: 9px 10px;
  border-radius: var(--r-sm);
  border: 1px solid rgba(56, 189, 248, 0.3);
  background: rgba(56, 189, 248, 0.07);
  font-size: 11.5px;
  color: var(--text-2);
}
.busy .spinner {
  margin-top: 2px;
  flex: 0 0 auto;
}
.busy-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.busy-text b {
  color: var(--aurora-3);
  font-weight: 600;
}
.busy-text span {
  color: var(--text-3);
  line-height: 1.5;
}
.err {
  display: flex;
  flex-direction: column;
  gap: 3px;
  margin-top: 10px;
  padding: 9px 10px;
  border-radius: var(--r-sm);
  border: 1px solid rgba(248, 113, 113, 0.4);
  background: rgba(248, 113, 113, 0.07);
  font-size: 11.5px;
  color: #fecaca;
  line-height: 1.55;
}
.err b {
  color: var(--danger);
}
.err-tip {
  color: var(--text-3);
  font-size: 10.5px;
}
.note {
  margin: 10px 0 0;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--text-3);
}
.foot {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 6px;
  padding: 14px 16px 22px;
  font-size: 11px;
  color: var(--text-3);
}
.foot a {
  color: var(--text-2);
  text-decoration: underline;
  text-underline-offset: 2px;
}
.foot a:hover {
  color: var(--aurora-3);
}
@media (max-width: 1080px) {
  .layout {
    grid-template-columns: 1fr;
  }
  .controls {
    order: 2;
  }
  .stage-col {
    order: 1;
  }
  .empty {
    min-height: 220px;
  }
}
@media (max-width: 560px) {
  .layout {
    width: calc(100% - 20px);
    padding-top: 10px;
    gap: 12px;
  }
  .side-by-side {
    grid-template-columns: 1fr;
  }
  .tools {
    width: 100%;
  }
  .dl {
    margin-left: auto;
  }
}
</style>
