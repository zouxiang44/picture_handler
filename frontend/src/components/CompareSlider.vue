<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  before: { type: String, default: '' },
  after: { type: String, default: '' },
  view: { type: String, default: 'split' },
  zoom: { type: String, default: 'fit' },
  width: { type: Number, default: 0 },
  height: { type: Number, default: 0 },
  beforeLabel: { type: String, default: '原图' },
  afterLabel: { type: String, default: '去雾后' },
})
const emit = defineEmits(['image-error'])

const frameEl = ref(null)
const pos = ref(50)
const dragging = ref(false)
let pointerId = null

const ar = computed(() => {
  const w = props.width || 4
  const h = props.height || 3
  return `${w} / ${h}`
})

const frameStyle = computed(() => {
  if (props.zoom === 'actual') {
    return {
      width: `${props.width || 0}px`,
      height: `${props.height || 0}px`,
      aspectRatio: ar.value,
    }
  }
  return {
    aspectRatio: ar.value,
    width: `min(100%, calc(62vh * ${props.width || 4} / ${props.height || 3}))`,
  }
})

const clipStyle = computed(() => ({ clipPath: `inset(0 0 0 ${pos.value}%)` }))

function updateFromEvent(event) {
  const el = frameEl.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  if (!rect.width) return
  const ratio = ((event.clientX - rect.left) / rect.width) * 100
  pos.value = Math.min(100, Math.max(0, Math.round(ratio * 10) / 10))
}

function onDown(event) {
  if (props.view !== 'split' || event.button !== 0) return
  dragging.value = true
  pointerId = event.pointerId
  updateFromEvent(event)
  try {
    frameEl.value?.setPointerCapture(event.pointerId)
  } catch {
    /* 某些浏览器不支持捕获，退回普通拖拽 */
  }
}

function onMove(event) {
  if (!dragging.value) return
  if (pointerId !== null && event.pointerId !== pointerId) return
  updateFromEvent(event)
}

function onUp(event) {
  if (!dragging.value) return
  dragging.value = false
  if (pointerId !== null && frameEl.value?.hasPointerCapture?.(pointerId)) {
    frameEl.value.releasePointerCapture(pointerId)
  }
  pointerId = null
  if (event?.pointerId !== undefined) updateFromEvent(event)
}

function onKey(event) {
  const step = event.shiftKey ? 10 : 2
  let next = pos.value
  if (event.key === 'ArrowLeft') next -= step
  else if (event.key === 'ArrowRight') next += step
  else if (event.key === 'Home') next = 0
  else if (event.key === 'End') next = 100
  else return
  event.preventDefault()
  pos.value = Math.min(100, Math.max(0, next))
}
</script>

<template>
  <div class="wrap" :class="zoom">
    <div
      ref="frameEl"
      class="frame"
      :class="{ dragging }"
      :style="frameStyle"
      @pointerdown="onDown"
      @pointermove="onMove"
      @pointerup="onUp"
      @pointercancel="onUp"
    >
      <img
        v-if="view !== 'after'"
        class="img base"
        :src="before"
        alt="原图"
        draggable="false"
        @error="emit('image-error')"
      />
      <img
        v-if="view !== 'before'"
        class="img top"
        :src="after"
        :style="view === 'split' ? clipStyle : null"
        :alt="afterLabel"
        draggable="false"
        @error="emit('image-error')"
      />

      <span v-if="view !== 'after'" class="tag left">{{ beforeLabel }}</span>
      <span v-if="view !== 'before'" class="tag right">{{ afterLabel }}</span>

      <template v-if="view === 'split'">
        <div class="line" :style="{ left: `${pos}%` }" aria-hidden="true">
          <span class="dot"></span>
        </div>
        <button
          class="handle"
          type="button"
          role="slider"
          aria-label="拖动对比分隔线"
          aria-valuemin="0"
          aria-valuemax="100"
          :aria-valuenow="Math.round(pos)"
          :aria-valuetext="`左侧原图 ${Math.round(pos)}%`"
          :style="{ left: `${pos}%` }"
          @keydown="onKey"
        >
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M9 7 5 12l4 5M15 7l4 5-4 5" />
          </svg>
        </button>
      </template>
    </div>
  </div>
</template>

<style scoped>
.wrap {
  width: 100%;
}
.wrap.actual {
  overflow: auto;
  max-height: 62vh;
  border-radius: var(--r-md);
}
.frame {
  position: relative;
  margin: 0 auto;
  border-radius: var(--r-md);
  overflow: hidden;
  background: #04070c;
  box-shadow: inset 0 0 0 1px var(--border);
  touch-action: none;
  user-select: none;
  cursor: default;
}
.frame.dragging {
  cursor: ew-resize;
}
.img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
  pointer-events: none;
  -webkit-user-drag: none;
}
.tag {
  position: absolute;
  top: 8px;
  padding: 3px 9px;
  border-radius: var(--r-pill);
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--text-1);
  background: rgba(4, 8, 14, 0.62);
  border: 1px solid var(--border);
  backdrop-filter: blur(8px);
  pointer-events: none;
}
.tag.left {
  left: 8px;
}
.tag.right {
  right: 8px;
  color: var(--aurora-3);
  border-color: rgba(56, 189, 248, 0.4);
}
.line {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 1.5px;
  margin-left: -0.75px;
  background: rgba(226, 242, 255, 0.85);
  box-shadow: 0 0 10px rgba(56, 189, 248, 0.55);
  pointer-events: none;
}
.dot {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 10px;
  height: 10px;
  margin: -5px 0 0 -5px;
  border-radius: 50%;
  background: var(--aurora-3);
  opacity: 0.9;
}
.handle {
  position: absolute;
  top: 50%;
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  margin: -17px 0 0 -17px;
  border-radius: 50%;
  border: 1px solid rgba(186, 230, 253, 0.6);
  background: rgba(8, 15, 24, 0.82);
  color: var(--aurora-3);
  cursor: ew-resize;
  backdrop-filter: blur(8px);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.45);
  transition: transform var(--t-fast), background var(--t-fast);
}
.handle:hover {
  background: rgba(14, 26, 40, 0.92);
  transform: scale(1.06);
}
.handle:focus-visible {
  outline: 2px solid var(--aurora-1);
  outline-offset: 2px;
}
</style>
