<script setup>
import { computed } from 'vue'

import { useStudioStore } from '@/stores/studio'

const store = useStudioStore()
const p = computed(() => store.params)

const STATES = [
  { key: 'fast', name: '快速', hint: '在 ≤800px 上估计透射率，再上采样到全分辨率应用；约快 2–3×，PSNR 与精细模式相差约 25–30dB。' },
  { key: 'fine', name: '精细', hint: '全分辨率计算透射率与大气光（论文原口径），大图可能需数秒到十余秒。' },
]
const SIZES = [1200, 1600, 2000, 3200, 4096]
</script>

<template>
  <section class="card param-card">
    <div class="card-head">
      <span class="card-title">参数</span>
      <span class="chip mono">{{ store.params.mode === 'fast' ? 'multiscale ≤800' : 'full-res' }}</span>
    </div>

    <div class="row">
      <span class="label">引擎</span>
      <div class="seg" role="radiogroup" aria-label="计算引擎">
        <button
          v-for="s in STATES"
          :key="s.key"
          type="button"
          role="radio"
          :aria-checked="p.mode === s.key"
          :class="{ on: p.mode === s.key }"
          @click="p.mode = s.key"
        >{{ s.name }}</button>
      </div>
    </div>
    <p class="hint">{{ STATES.find((s) => s.key === p.mode).hint }}</p>

    <div class="two">
      <label class="field">
        <span class="label">处理尺寸（长边上限）</span>
        <select v-model.number="p.max_side" class="control">
          <option v-for="s in SIZES" :key="s" :value="s">{{ s }} px</option>
        </select>
      </label>
      <label class="field">
        <span class="label">输出格式</span>
        <select v-model="p.format" class="control">
          <option value="jpeg">JPEG（小）</option>
          <option value="png">PNG（无损）</option>
        </select>
      </label>
    </div>

    <label v-if="p.format === 'jpeg'" class="field">
      <span class="label">JPEG 质量 <b class="mono val">{{ Math.round(p.quality * 100) }}</b></span>
      <input v-model.number="p.quality" type="range" min="0.6" max="1" step="0.01" aria-label="JPEG 质量" />
    </label>

    <details class="adv" :open="false">
      <summary>高级参数</summary>
      <div class="adv-body">
        <label class="field">
          <span class="label">滤波半径 r <b class="mono val">{{ p.r }} px</b></span>
          <input v-model.number="p.r" type="range" min="3" max="15" step="1" aria-label="滤波半径 r" />
          <span class="tip">最小值滤波窗口 = 2r+1；越小越快、越大越平滑</span>
        </label>

        <label class="field">
          <span class="label">去雾强度 ω <b class="mono val">{{ Number(p.omega).toFixed(2) }}</b></span>
          <input v-model.number="p.omega" type="range" min="0.5" max="1" step="0.01" aria-label="去雾强度 omega" @input="store.touchOmega()" />
          <span class="tip">透射率 t = 1 − ω·暗通道；越大去雾越彻底，过大会变暗或光晕</span>
        </label>

        <label v-if="p.method === 'dcp'" class="field">
          <span class="label">透射率下限 t₀ <b class="mono val">{{ Number(p.t0).toFixed(2) }}</b></span>
          <input v-model.number="p.t0" type="range" min="0.05" max="0.3" step="0.005" aria-label="透射率下限 t0" />
          <span class="tip">防止除以过小透射率放大噪声；下限越大远处越保留雾感</span>
        </label>

        <template v-if="p.method === 'clahe'">
          <label class="field">
            <span class="label">分块数 tiles <b class="mono val">{{ p.tiles }} × {{ p.tiles }}</b></span>
            <input v-model.number="p.tiles" type="range" min="4" max="16" step="1" aria-label="CLAHE 分块数" />
          </label>
          <label class="field">
            <span class="label">限幅系数 clip <b class="mono val">{{ Number(p.clip).toFixed(1) }}</b></span>
            <input v-model.number="p.clip" type="range" min="1" max="4" step="0.1" aria-label="CLAHE 限幅系数" />
          </label>
        </template>

        <template v-if="p.method === 'ours'">
          <label class="check">
            <input v-model="p.refine" type="checkbox" />
            <span>残雾迭代修正<small>输出暗通道仍偏高时再迭代一次</small></span>
          </label>
          <label class="check">
            <input v-model="p.sky_protect" type="checkbox" />
            <span>天空区域保护<small>天空被过度压暗时抬升亮度</small></span>
          </label>
        </template>

        <button class="btn btn-sm btn-ghost reset" type="button" @click="store.resetParams()">恢复默认参数</button>
      </div>
    </details>
  </section>
</template>

<style scoped>
.param-card {
  padding: 14px;
}
.row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.label {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
  font-size: 11.5px;
  color: var(--text-2);
  letter-spacing: 0.02em;
}
.val {
  color: var(--aurora-3);
  font-size: 11.5px;
}
.seg {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 3px;
  padding: 3px;
  border-radius: var(--r-sm);
  border: 1px solid var(--border);
  background: rgba(6, 10, 17, 0.45);
}
.seg button {
  border: 0;
  background: transparent;
  padding: 5px 8px;
  border-radius: 6px;
  font-size: 12.5px;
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
.hint {
  margin: 7px 0 11px;
  font-size: 11px;
  line-height: 1.65;
  color: var(--text-3);
}
.two {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 9px;
  margin-bottom: 9px;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 8px;
}
.tip {
  font-size: 10.5px;
  color: var(--text-3);
  line-height: 1.55;
}
.adv {
  margin-top: 4px;
  border-top: 1px dashed var(--border);
  padding-top: 8px;
}
.adv summary {
  cursor: pointer;
  font-size: 12px;
  color: var(--text-2);
  user-select: none;
  list-style: none;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 3px 0;
}
.adv summary::-webkit-details-marker {
  display: none;
}
.adv summary::before {
  content: '▸';
  color: var(--aurora-1);
  transition: transform var(--t-fast);
  font-size: 11px;
}
.adv[open] summary::before {
  transform: rotate(90deg);
}
.adv-body {
  padding-top: 8px;
}
.check {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 12.5px;
  margin: 8px 0;
  cursor: pointer;
}
.check small {
  display: block;
  font-size: 10.5px;
  color: var(--text-3);
  line-height: 1.5;
}
.reset {
  margin-top: 6px;
  width: 100%;
}
</style>
