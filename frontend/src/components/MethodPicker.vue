<script setup>
import { useStudioStore } from '@/stores/studio'

const store = useStudioStore()

const METHODS = [
  { key: 'ours', name: '本文算法', tag: '推荐', desc: '稳健大气光 · 自适应透射率下限 · 残雾迭代 · 天空保护' },
  { key: 'dcp', name: '暗通道先验', tag: '经典', desc: 'He et al. 暗通道 + 引导滤波细化透射率' },
  { key: 'clahe', name: 'CLAHE', tag: '增强', desc: '分块限幅直方图均衡，双线性插值拼合' },
  { key: 'he', name: '直方图均衡', tag: '基线', desc: '全局亮度均衡，最快，易过曝' },
]
</script>

<template>
  <section class="card pick-card">
    <div class="card-head">
      <span class="card-title">去雾方法</span>
      <span class="chip mono">{{ store.methodLabel }}</span>
    </div>
    <div class="grid" role="radiogroup" aria-label="去雾方法">
      <button
        v-for="m in METHODS"
        :key="m.key"
        type="button"
        role="radio"
        :aria-checked="store.params.method === m.key"
        class="opt"
        :class="{ on: store.params.method === m.key }"
        :title="m.desc"
        @click="store.setMethod(m.key)"
      >
        <span class="opt-name">{{ m.name }}</span>
        <span class="opt-tag mono">{{ m.tag }}</span>
      </button>
    </div>
    <p class="desc">{{ METHODS.find((m) => m.key === store.params.method).desc }}</p>
  </section>
</template>

<style scoped>
.pick-card {
  padding: 14px;
}
.grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 7px;
}
.opt {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 8px 10px;
  border-radius: var(--r-sm);
  border: 1px solid var(--border);
  background: var(--surface);
  text-align: left;
  transition: border-color var(--t-fast), background var(--t-fast), box-shadow var(--t-fast);
}
.opt:hover {
  border-color: var(--border-strong);
  background: var(--surface-hover);
}
.opt.on {
  border-color: var(--aurora-1);
  background: linear-gradient(135deg, rgba(56, 189, 248, 0.2), rgba(2, 132, 199, 0.1));
  box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.35) inset, 0 6px 18px rgba(56, 189, 248, 0.14);
}
.opt-name {
  font-size: 13px;
  font-weight: 650;
  white-space: nowrap;
}
.opt.on .opt-name {
  color: var(--aurora-3);
}
.opt-tag {
  font-size: 10px;
  color: var(--text-3);
  letter-spacing: 0.04em;
}
.opt.on .opt-tag {
  color: var(--aurora-1);
}
.desc {
  margin-top: 9px;
  font-size: 11.5px;
  color: var(--text-2);
  line-height: 1.6;
  min-height: 2.6em;
}
</style>
