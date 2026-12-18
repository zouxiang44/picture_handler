<script setup>
import { ref } from 'vue'

import { SAMPLES } from '@/stores/studio'
import { fmtBytes } from '@/utils/format'

const props = defineProps({
  file: { type: Object, default: null },
  previewUrl: { type: String, default: '' },
  busy: { type: Boolean, default: false },
  maxMB: { type: Number, default: 25 },
})
const emit = defineEmits(['file', 'sample', 'clear'])

const input = ref(null)
const drag = ref(false)

function pick() {
  if (!props.busy) input.value?.click()
}
function onPick(e) {
  const f = e.target.files?.[0]
  if (f) emit('file', f)
  e.target.value = ''
}
function onDrop(e) {
  drag.value = false
  if (props.busy) return
  const f = e.dataTransfer?.files?.[0]
  if (f) emit('file', f)
}
</script>

<template>
  <section class="card drop-card">
    <div class="card-head">
      <span class="card-title">上传图片</span>
      <span class="chip mono">≤ {{ maxMB }}MB</span>
    </div>

    <div
      v-if="!file"
      class="zone"
      :class="{ drag }"
      role="button"
      tabindex="0"
      aria-label="选择或拖入一张图片"
      @click="pick"
      @keydown.enter.prevent="pick"
      @keydown.space.prevent="pick"
      @dragover.prevent="drag = true"
      @dragleave.prevent="drag = false"
      @drop.prevent="onDrop"
    >
      <input ref="input" class="sr-only" type="file" accept="image/*" aria-hidden="true" tabindex="-1" @change="onPick" />
      <svg class="z-icon" viewBox="0 0 48 48" width="38" height="38" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M24 32V12M15 20l9-9 9 9" />
        <path d="M8 30v6a4 4 0 0 0 4 4h24a4 4 0 0 0 4-4v-6" />
      </svg>
      <p class="z-main">拖入图片，或 <em>点击选择</em></p>
      <p class="z-sub">JPG / PNG / WebP / BMP · 也可直接 Ctrl+V 粘贴截图</p>
    </div>

    <div v-else class="picked">
      <div class="thumb"><img :src="previewUrl" alt="待处理图片预览" /></div>
      <div class="meta">
        <p class="fname" :title="file.name">{{ file.name }}</p>
        <p class="fsize mono">{{ fmtBytes(file.size) }}</p>
      </div>
      <button class="btn btn-sm btn-ghost" type="button" :disabled="busy" @click="$emit('clear')">换一张</button>
    </div>

    <div class="samples">
      <span class="s-label">示例</span>
      <button
        v-for="s in SAMPLES"
        :key="s.key"
        class="s-item"
        type="button"
        :title="s.desc"
        :disabled="busy"
        @click="$emit('sample', s)"
      >
        <img :src="s.thumb" :alt="`示例：${s.title}（雾天合成图）`" loading="lazy" />
        <span>{{ s.title }}</span>
      </button>
    </div>
  </section>
</template>

<style scoped>
.drop-card {
  padding: 14px;
}
.zone {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 22px 12px 20px;
  border-radius: var(--r-md);
  border: 1.5px dashed var(--border-strong);
  background: radial-gradient(320px 140px at 50% 0%, var(--glow-sky), transparent 70%), rgba(6, 10, 17, 0.35);
  text-align: center;
  cursor: pointer;
  transition: border-color var(--t-fast), background var(--t-fast), transform var(--t-fast);
}
.zone:hover,
.zone.drag {
  border-color: var(--aurora-1);
  background: radial-gradient(340px 160px at 50% 0%, rgba(56, 189, 248, 0.24), transparent 72%), rgba(6, 10, 17, 0.5);
}
.zone.drag {
  transform: scale(1.01);
}
.z-icon {
  color: var(--aurora-1);
  filter: drop-shadow(0 0 12px rgba(56, 189, 248, 0.45));
}
.z-main {
  font-size: 13.5px;
  color: var(--text-1);
}
.z-main em {
  font-style: normal;
  color: var(--aurora-1);
  font-weight: 700;
}
.z-sub {
  font-size: 11.5px;
  color: var(--text-3);
}
.picked {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 8px;
  border-radius: var(--r-md);
  border: 1px solid var(--border);
  background: rgba(6, 10, 17, 0.35);
}
.thumb {
  width: 66px;
  height: 50px;
  flex: none;
  border-radius: var(--r-sm);
  overflow: hidden;
  background: var(--bg-3);
  border: 1px solid var(--border);
}
.thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.meta {
  min-width: 0;
  flex: 1;
}
.fname {
  font-size: 12.5px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.fsize {
  font-size: 11px;
  color: var(--text-3);
}
.samples {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 11px;
}
.s-label {
  font-size: 11px;
  color: var(--text-3);
  flex: none;
}
.s-item {
  flex: 1;
  min-width: 0;
  padding: 0;
  border: 1px solid var(--border);
  border-radius: var(--r-sm);
  background: var(--bg-3);
  overflow: hidden;
  position: relative;
  transition: border-color var(--t-fast), transform var(--t-fast);
}
.s-item img {
  width: 100%;
  height: 46px;
  object-fit: cover;
  display: block;
  opacity: 0.9;
}
.s-item span {
  display: block;
  padding: 3px 2px 4px;
  font-size: 10.5px;
  color: var(--text-2);
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.s-item:hover:not(:disabled) {
  border-color: var(--border-strong);
  transform: translateY(-1px);
}
.s-item:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
</style>
