<script setup>
import { useStudioStore } from '@/stores/studio'

const store = useStudioStore()
</script>

<template>
  <div class="toast-host" aria-live="polite" aria-atomic="true">
    <Transition name="toast">
      <div v-if="store.toast.visible" class="toast" :class="store.toast.type" role="status">
        <span class="dot" aria-hidden="true"></span>
        <span class="msg">{{ store.toast.msg }}</span>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.toast-host {
  position: fixed;
  left: 50%;
  bottom: 22px;
  transform: translateX(-50%);
  z-index: 60;
  pointer-events: none;
}
.toast {
  display: flex;
  align-items: center;
  gap: 9px;
  max-width: min(92vw, 560px);
  padding: 9px 15px;
  border-radius: var(--r-pill);
  border: 1px solid var(--border-strong);
  background: rgba(9, 16, 26, 0.92);
  backdrop-filter: blur(14px);
  box-shadow: var(--shadow-pop);
  font-size: 12.5px;
  color: var(--text-1);
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--aurora-1);
  flex: 0 0 auto;
}
.toast.ok .dot {
  background: var(--emerald);
}
.toast.warn .dot {
  background: var(--amber);
}
.toast.error {
  border-color: rgba(248, 113, 113, 0.45);
}
.toast.error .dot {
  background: var(--danger);
}
.msg {
  line-height: 1.5;
}
.toast-enter-active,
.toast-leave-active {
  transition: opacity var(--t-fast), transform var(--t-fast);
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(8px);
}
</style>
