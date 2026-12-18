<script setup>
import { useStudioStore } from '@/stores/studio'
import { fmtMs, fmtTime } from '@/utils/format'

const store = useStudioStore()
</script>

<template>
  <section v-if="store.history.length" class="strip">
    <div class="strip-head">
      <span class="card-title">本次会话</span>
      <span class="chip mono">{{ store.history.length }}</span>
    </div>
    <div class="rail">
      <button
        v-for="item in store.history"
        :key="item.id"
        class="entry"
        type="button"
        :title="`${item.label} · ${fmtMs(item.ms)} · ${fmtTime(item.at)}`"
        @click="store.openHistory(item)"
      >
        <img :src="item.thumb" :alt="item.label" loading="lazy" />
        <span class="cap">{{ item.label }}</span>
        <span class="ms mono">{{ fmtTime(item.at) }}</span>
      </button>
    </div>
  </section>
</template>

<style scoped>
.strip {
  padding: 4px 2px;
}
.strip-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 7px;
}
.rail {
  display: flex;
  gap: 8px;
  overflow-x: auto;
  padding-bottom: 4px;
}
.entry {
  flex: 0 0 92px;
  padding: 0;
  border: 1px solid var(--border);
  border-radius: var(--r-sm);
  background: rgba(8, 14, 22, 0.6);
  overflow: hidden;
  text-align: left;
  transition: border-color var(--t-fast), transform var(--t-fast);
}
.entry:hover {
  border-color: rgba(56, 189, 248, 0.45);
  transform: translateY(-1px);
}
.entry img {
  display: block;
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  background: #04070c;
}
.cap {
  display: block;
  padding: 4px 6px 0;
  font-size: 10.5px;
  color: var(--text-2);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.ms {
  display: block;
  padding: 1px 6px 5px;
  font-size: 9.5px;
  color: var(--text-3);
}
</style>
