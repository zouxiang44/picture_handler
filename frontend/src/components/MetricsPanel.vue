<script setup>
import { computed } from 'vue'

import { deltaClass, fmtMs, fmtNum } from '@/utils/format'

const props = defineProps({
  metrics: { type: Object, default: null },
  elapsed: { type: Object, default: null },
  engine: { type: String, default: '' },
  width: { type: Number, default: 0 },
  height: { type: Number, default: 0 },
  analysis: { type: Object, default: null },
})

const ROWS = [
  { key: 'contrast', name: '对比度', desc: '灰度标准差，越高层次越分明', digits: 1 },
  { key: 'entropy', name: '信息熵', desc: '单位 bit，越高保留细节越多', digits: 3 },
  { key: 'gradient', name: '平均梯度', desc: '相邻像素梯度均值，越高越锐利', digits: 1 },
  { key: 'dark', name: '暗通道均值', desc: '去雾的核心依据，越低说明雾越少', digits: 4, invert: true },
  { key: 'clip_ratio', name: '高光截断', desc: '接近纯白的像素占比，越低越好', digits: 1, percent: true, invert: true },
]

const rows = computed(() => {
  const m = props.metrics
  if (!m?.before || !m?.after) return []
  return ROWS.map((row) => {
    const before = Number(m.before[row.key] ?? 0)
    const after = Number(m.after[row.key] ?? 0)
    const delta = after - before
    return {
      ...row,
      before,
      after,
      delta,
      beforeText: row.percent ? `${fmtNum(before, 1)}%` : fmtNum(before, row.digits),
      afterText: row.percent ? `${fmtNum(after, 1)}%` : fmtNum(after, row.digits),
      deltaText: `${delta >= 0 ? '+' : ''}${fmtNum(delta, row.digits)}${row.percent ? 'pp' : ''}`,
      cls: deltaClass(delta, Boolean(row.invert)),
    }
  })
})

const atmo = computed(() => {
  const a = props.analysis?.A
  if (!Array.isArray(a) || a.length < 3) return ''
  const scale = Math.max(...a) <= 1.5 ? 255 : 1
  return a
    .slice(0, 3)
    .map((v) => Math.round(v * scale))
    .join(', ')
})

const tRange = computed(() => {
  const an = props.analysis
  if (!an || an.tMin === undefined) return ''
  return `${fmtNum(an.tMin, 3)} – ${fmtNum(an.tMax, 3)}（均值 ${fmtNum(an.tMean, 3)}）`
})

const breakdown = computed(() => {
  const e = props.elapsed
  if (!e) return []
  return [
    { name: '解码', ms: e.decodeMs },
    { name: '计算', ms: e.computeMs },
    { name: '编码', ms: e.encodeMs },
  ]
})
</script>

<template>
  <section v-if="rows.length" class="card metrics">
    <div class="card-head">
      <span class="card-title">质量指标</span>
      <span class="head-chips">
        <span v-if="engine" class="chip mono">{{ engine }}</span>
        <span v-if="width" class="chip mono">{{ width }} × {{ height }}</span>
      </span>
    </div>

    <div class="table">
      <div class="tr th">
        <span>指标</span>
        <span>原图</span>
        <span>去雾后</span>
        <span>变化</span>
      </div>
      <div v-for="row in rows" :key="row.key" class="tr" :title="row.desc">
        <span class="name">{{ row.name }}</span>
        <span class="mono num">{{ row.beforeText }}</span>
        <span class="mono num strong">{{ row.afterText }}</span>
        <span class="mono delta" :class="row.cls">{{ row.deltaText }}</span>
      </div>
    </div>

    <div class="foot">
      <div v-if="elapsed" class="time">
        <span class="mono total">{{ fmtMs(elapsed.totalMs) }}</span>
        <span class="time-parts mono">
          <template v-for="(part, i) in breakdown" :key="part.name">
            <span v-if="i" class="sep">·</span>{{ part.name }} {{ fmtMs(part.ms) }}
          </template>
        </span>
      </div>
      <dl v-if="atmo || tRange" class="analysis">
        <div v-if="atmo">
          <dt>大气光 A</dt>
          <dd class="mono">{{ atmo }}</dd>
        </div>
        <div v-if="tRange">
          <dt>透射率 t</dt>
          <dd class="mono">{{ tRange }}</dd>
        </div>
      </dl>
    </div>
  </section>
</template>

<style scoped>
.metrics {
  padding: 14px;
}
.head-chips {
  display: flex;
  gap: 6px;
}
.table {
  margin-top: 2px;
}
.tr {
  display: grid;
  grid-template-columns: 1.15fr 0.9fr 0.9fr 0.85fr;
  align-items: center;
  gap: 6px;
  padding: 6px 0;
  font-size: 12.5px;
  border-bottom: 1px dashed rgba(120, 160, 200, 0.12);
}
.tr:last-child {
  border-bottom: 0;
}
.tr.th {
  font-size: 10.5px;
  letter-spacing: 0.06em;
  color: var(--text-3);
  border-bottom-style: solid;
  padding-bottom: 4px;
}
.tr.th span:not(:first-child),
.num,
.delta {
  text-align: right;
}
.name {
  color: var(--text-2);
}
.num {
  color: var(--text-2);
  font-size: 12px;
}
.num.strong {
  color: var(--text-1);
}
.delta {
  font-size: 11.5px;
  padding: 1px 0;
}
.delta.up {
  color: var(--emerald);
}
.delta.down {
  color: var(--danger);
}
.delta.flat {
  color: var(--text-3);
}
.foot {
  margin-top: 10px;
  padding-top: 9px;
  border-top: 1px solid var(--border);
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.time {
  display: flex;
  align-items: baseline;
  gap: 8px;
}
.total {
  font-size: 15px;
  color: var(--aurora-3);
}
.time-parts {
  font-size: 10.5px;
  color: var(--text-3);
}
.sep {
  margin: 0 4px;
  opacity: 0.5;
}
.analysis {
  display: flex;
  gap: 14px;
  margin: 0;
  font-size: 10.5px;
}
.analysis div {
  display: flex;
  gap: 5px;
  align-items: baseline;
}
.analysis dt {
  color: var(--text-3);
}
.analysis dd {
  margin: 0;
  color: var(--text-2);
}
</style>
