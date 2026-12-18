<script setup>
import { computed } from 'vue'

import { useStudioStore } from '@/stores/studio'

const store = useStudioStore()
const disabled = computed(() => !store.file || Boolean(store.busy))
const running = computed(() => store.busy === 'synth')
</script>

<template>
  <section class="card synth-panel">
    <div class="card-head">
      <span class="card-title">有参考的定量测试</span>
      <span class="chip">可选</span>
    </div>
    <p class="desc">
      以当前图为「清晰参考」，按大气散射模型人工加雾，再用当前方法去雾，回算 PSNR / SSIM，得到不依赖主观判断的数值。
    </p>
    <label class="field">
      <span class="label">加雾浓度 β <b class="mono val">{{ Number(store.beta).toFixed(2) }}</b></span>
      <input v-model.number="store.beta" type="range" min="0.8" max="3" step="0.05" aria-label="加雾浓度 beta" />
      <span class="tip">β 越大雾越浓（1.0 薄雾 · 1.8 常见 · 3.0 浓雾）</span>
    </label>
    <button class="btn btn-ghost btn-block" type="button" :disabled="disabled" @click="store.runSynth()">
      <span v-if="running" class="spinner" aria-hidden="true"></span>
      {{ running ? '合成并评测中…' : '合成雾天测试' }}
    </button>
    <p v-if="!store.file" class="hint">先上传一张清晰风景图。</p>
  </section>
</template>

<style scoped>
.synth-panel {
  padding: 14px;
}
.desc {
  margin: 0 0 10px;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--text-3);
}
.field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
}
.label {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--text-2);
}
.val {
  color: var(--aurora-3);
}
.tip {
  font-size: 10.5px;
  color: var(--text-3);
}
.hint {
  margin: 8px 0 0;
  font-size: 10.5px;
  color: var(--text-3);
  text-align: center;
}
</style>
