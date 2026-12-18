<script setup>
defineProps({
  health: { type: Object, default: null },
  online: { type: Boolean, default: null },
})
defineEmits(['help'])
</script>

<template>
  <header class="top">
    <div class="brand">
      <span class="mark" aria-hidden="true">
        <svg viewBox="0 0 28 28" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round">
          <path d="M4 17h20M7 21h14M8 9a6 6 0 0 1 12 0M5 12h18" />
        </svg>
      </span>
      <div class="names">
        <h1><span class="grad-text">雾散</span> Dehaze Studio</h1>
        <p class="mono sub">IMAGE DEHAZING LAB · 四种去雾算法在线对比</p>
      </div>
    </div>
    <div class="right">
      <span class="chip" :class="online === false ? 'chip-danger' : online ? 'chip-emerald' : ''" :title="online ? '后端服务正常' : '正在检测后端'">
        <i class="dot" :class="{ off: online === false }" aria-hidden="true"></i>
        {{ online === false ? '后端未连接' : online ? '服务在线' : '检测中…' }}
      </span>
      <span v-if="health" class="chip mono hide-sm">v{{ health.version }}</span>
      <button class="btn btn-sm" type="button" @click="$emit('help')">使用说明</button>
    </div>
  </header>
</template>

<style scoped>
.top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 18px clamp(16px, 3vw, 36px) 12px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}
.mark {
  width: 42px;
  height: 42px;
  flex: none;
  display: grid;
  place-items: center;
  border-radius: 12px;
  color: var(--aurora-3);
  background: linear-gradient(160deg, rgba(56, 189, 248, 0.22), rgba(2, 132, 199, 0.08));
  border: 1px solid var(--border-strong);
  box-shadow: 0 8px 24px rgba(56, 189, 248, 0.16);
}
.names h1 {
  font-size: 19px;
  font-weight: 800;
  letter-spacing: 0.04em;
  line-height: 1.25;
  white-space: nowrap;
}
.sub {
  font-size: 10.5px;
  letter-spacing: 0.16em;
  color: var(--text-3);
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: none;
}
.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  box-shadow: 0 0 8px currentColor;
}
.dot.off {
  box-shadow: none;
}
@media (max-width: 720px) {
  .hide-sm {
    display: none;
  }
  .sub {
    display: none;
  }
}
</style>