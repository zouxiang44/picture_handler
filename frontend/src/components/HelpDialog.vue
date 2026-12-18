<script setup>
import { onBeforeUnmount, onMounted } from 'vue'

const props = defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['close'])

function onKey(event) {
  if (props.open && event.key === 'Escape') emit('close')
}

onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <Transition name="fade">
    <div v-if="open" class="overlay" @click.self="emit('close')">
      <div class="dialog" role="dialog" aria-modal="true" aria-labelledby="help-title">
        <header class="head">
          <h2 id="help-title">使用说明</h2>
          <button class="btn btn-icon btn-ghost" type="button" aria-label="关闭" @click="emit('close')">✕</button>
        </header>

        <div class="body">
          <section>
            <h3>三步上手</h3>
            <ol>
              <li>上传雾天照片，或点一个内置示例（也可直接 <kbd>Ctrl</kbd>+<kbd>V</kbd> 粘贴截图）。</li>
              <li>选方法：本文算法为默认推荐，暗通道先验为经典基线，CLAHE / 直方图均衡作为对照。</li>
              <li>点「开始去雾」；想横向比较就点「四法对比」，再挑满意的一版下载。</li>
            </ol>
          </section>

          <section>
            <h3>指标怎么看</h3>
            <dl>
              <dt>对比度</dt><dd>灰度标准差，越大明暗层次越分明。</dd>
              <dt>信息熵</dt><dd>灰度分布的信息量（bit），越大细节越丰富。</dd>
              <dt>平均梯度</dt><dd>相邻像素梯度均值，越大边缘越锐利。</dd>
              <dt>暗通道均值</dt><dd>去雾的核心依据，越小说明残留雾越少。</dd>
              <dt>高光截断</dt><dd>接近纯白像素的占比，过高意味着过曝。</dd>
              <dt>PSNR / SSIM</dt><dd>仅在「合成雾天测试」中出现，需要有清晰参考图，越大越接近参考。</dd>
            </dl>
            <p class="muted">指标用于横向比较，不等于主观观感；四法综合分是启发式加权，仅供选参参考。</p>
          </section>

          <section>
            <h3>算法与参数</h3>
            <p>
              基于大气散射模型 I = J·t + A·(1−t)：先用暗通道先验估计大气光 A 与透射率 t，
              再做导向滤波细化、天空保护与残雾修正，最后反解 J = (I − A)/max(t, t₀) + A。
            </p>
            <ul>
              <li><b>快速 / 精细</b>：快速模式在 ≤800px 上估计 t 与 A 再上采样，约快 2–3 倍。</li>
              <li><b>ω 去雾强度</b>：越大去雾越彻底，过大可能偏暗或出现光晕。</li>
              <li><b>r 滤波半径</b>：暗通道窗口为 2r+1，越大越平滑但更慢。</li>
              <li><b>t₀ 下限</b>：防止除零放大噪声，越大远处越保留雾感（仅暗通道先验）。</li>
            </ul>
          </section>

          <section>
            <h3>限制与隐私</h3>
            <ul>
              <li>单张上限 25 MB、约 2400 万像素；处理结果只保存在服务端内存，约 30 分钟后失效。</li>
              <li>默认仅监听 127.0.0.1，不对外网开放；图片不会写入磁盘。</li>
              <li>接口文档见 <a href="/docs" target="_blank" rel="noopener">/docs</a>。</li>
            </ul>
          </section>
        </div>

        <footer class="foot">
          <button class="btn btn-primary btn-block" type="button" @click="emit('close')">知道了</button>
        </footer>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.overlay {
  position: fixed;
  inset: 0;
  z-index: 70;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(3, 6, 11, 0.72);
  backdrop-filter: blur(6px);
}
.dialog {
  width: min(640px, 100%);
  max-height: min(86vh, 760px);
  display: flex;
  flex-direction: column;
  border-radius: var(--r-lg);
  border: 1px solid var(--border-strong);
  background: linear-gradient(180deg, rgba(15, 25, 38, 0.98), rgba(8, 13, 21, 0.98));
  box-shadow: var(--shadow-pop);
}
.head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border);
}
.head h2 {
  margin: 0;
  font-size: 15px;
  letter-spacing: 0.02em;
}
.body {
  padding: 14px 18px;
  overflow-y: auto;
}
section + section {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed var(--border);
}
h3 {
  margin: 0 0 7px;
  font-size: 12.5px;
  color: var(--aurora-3);
  letter-spacing: 0.04em;
}
p,
li,
dd {
  font-size: 12px;
  line-height: 1.75;
  color: var(--text-2);
}
ol,
ul {
  margin: 0;
  padding-left: 18px;
}
dl {
  margin: 0;
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 4px 12px;
}
dt {
  font-size: 12px;
  color: var(--text-1);
  font-weight: 600;
  white-space: nowrap;
}
dd {
  margin: 0;
}
.muted {
  margin: 8px 0 0;
  color: var(--text-3);
  font-size: 11px;
}
kbd {
  padding: 1px 5px;
  border-radius: 4px;
  border: 1px solid var(--border-strong);
  background: rgba(255, 255, 255, 0.05);
  font-family: var(--font-mono);
  font-size: 10.5px;
}
a {
  color: var(--aurora-1);
  text-decoration: underline;
  text-underline-offset: 2px;
}
.foot {
  padding: 12px 16px 16px;
  border-top: 1px solid var(--border);
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity var(--t-fast);
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
