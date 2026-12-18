<script setup>
import { computed } from 'vue'

import { fmtMs, fmtNum } from '@/utils/format'

const props = defineProps({
  compare: { type: Object, default: null },
  busy: { type: Boolean, default: false },
})
const emit = defineEmits(['use'])

const cards = computed(() => {
  const c = props.compare
  if (!c?.results?.length) return []
  const rankMap = new Map((c.ranking || []).map((r) => [r.method, r]))
  const best = c.ranking?.[0]?.method
  return c.results.map((r) => {
    const rank = rankMap.get(r.method) || {}
    return {
      ...r,
      score: rank.score,
      penalties: rank.penalties || [],
      isBest: r.method === best,
      entropy: r.metrics?.entropy,
      gradient: r.metrics?.gradient,
      dark: r.metrics?.dark,
    }
  })
})

const ranked = computed(() => {
  const order = (props.compare?.ranking || []).map((r) => r.method)
  return [...cards.value].sort((a, b) => order.indexOf(a.method) - order.indexOf(b.method))
})
</script>

<template>
  <section v-if="ranked.length" class="card compare">
    <div class="card-head">
      <span class="card-title">四法横评</span>
      <span class="chip mono">{{ compare.width }} × {{ compare.height }} · {{ fmtMs(compare.elapsed?.totalMs) }}</span>
    </div>

    <div class="grid">
      <article v-for="card in ranked" :key="card.method" class="item" :class="{ best: card.isBest }">
        <div class="thumb">
          <img :src="card.url" :alt="`${card.label} 去雾结果`" loading="lazy" />
          <span v-if="card.isBest" class="badge">推荐</span>
          <span class="score mono" :title="card.penalties.length ? card.penalties.join('；') : '启发式综合分'">
            {{ fmtNum(card.score, 3) }}
          </span>
        </div>
        <div class="meta">
          <div class="line1">
            <b>{{ card.label }}</b>
            <span class="mono ms">{{ fmtMs(card.elapsedMs) }}</span>
          </div>
          <div class="mini mono">
            熵 {{ fmtNum(card.entropy, 2) }} · 梯度 {{ fmtNum(card.gradient, 1) }} · 暗通道 {{ fmtNum(card.dark, 3) }}
          </div>
          <p v-if="card.penalties.length" class="penalty">{{ card.penalties.join('；') }}</p>
        </div>
        <button class="btn btn-sm btn-ghost use" type="button" :disabled="busy" @click="emit('use', card.method)">
          用此方法
        </button>
      </article>
    </div>

    <p class="note">综合分由信息熵、平均梯度、对比度与暗通道残留加权得出，属启发式排序，仅供参数选择参考，不代表感知质量。</p>
  </section>
</template>

<style scoped>
.compare {
  padding: 14px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.item {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  background: rgba(8, 14, 22, 0.55);
  overflow: hidden;
  transition: border-color var(--t-fast), transform var(--t-fast);
}
.item:hover {
  border-color: var(--border-strong);
}
.item.best {
  border-color: rgba(56, 189, 248, 0.45);
  box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.18);
}
.thumb {
  position: relative;
  aspect-ratio: 4 / 3;
  background: #04070c;
  overflow: hidden;
}
.thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.badge {
  position: absolute;
  top: 7px;
  left: 7px;
  padding: 2px 7px;
  border-radius: var(--r-pill);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: #04121d;
  background: var(--grad-aurora);
}
.score {
  position: absolute;
  right: 7px;
  bottom: 7px;
  padding: 2px 7px;
  border-radius: var(--r-pill);
  font-size: 10.5px;
  color: var(--aurora-3);
  background: rgba(4, 8, 14, 0.7);
  border: 1px solid rgba(56, 189, 248, 0.35);
  backdrop-filter: blur(6px);
}
.meta {
  padding: 8px 9px 6px;
  flex: 1;
}
.line1 {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
}
.line1 b {
  font-size: 12.5px;
}
.ms {
  font-size: 10.5px;
  color: var(--text-3);
}
.mini {
  margin-top: 3px;
  font-size: 10px;
  color: var(--text-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.penalty {
  margin: 4px 0 0;
  font-size: 10px;
  color: var(--amber);
  line-height: 1.45;
}
.use {
  margin: 0 9px 9px;
}
.note {
  margin: 10px 0 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--text-3);
}
@media (max-width: 720px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
