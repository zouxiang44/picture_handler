<script setup>
import { computed } from 'vue'

import { jobDownload } from '@/api/dehaze'
import { useStudioStore } from '@/stores/studio'
import { fmtMs, fmtNum } from '@/utils/format'

const store = useStudioStore()
const s = computed(() => store.synthResult)
</script>

<template>
  <section v-if="s" class="card synth-result">
    <div class="card-head">
      <span class="card-title">合成测试结果</span>
      <span class="head-chips">
        <span class="chip">{{ s.label }} · 有参考指标</span>
        <span class="chip mono">β {{ fmtNum(s.beta, 2) }}</span>
      </span>
    </div>

    <div class="triple">
      <figure>
        <img :src="s.images.reference" alt="清晰参考图" loading="lazy" />
        <figcaption>清晰参考</figcaption>
      </figure>
      <figure>
        <img :src="s.images.hazy" alt="合成雾图" loading="lazy" />
        <figcaption>合成雾图</figcaption>
      </figure>
      <figure>
        <img :src="s.images.result" alt="去雾结果" loading="lazy" />
        <figcaption class="accent">去雾后</figcaption>
      </figure>
    </div>

    <div class="nums">
      <div class="metric">
        <span class="k">PSNR 相对参考</span>
        <span class="v mono">{{ fmtNum(s.metrics.psnrHazy, 2) }} <i>→</i> {{ fmtNum(s.metrics.psnr, 2) }} dB</span>
        <span class="chip" :class="s.metrics.psnrGain > 0 ? 'chip-emerald' : 'chip-amber'">
          {{ s.metrics.psnrGain >= 0 ? '+' : '' }}{{ fmtNum(s.metrics.psnrGain, 2) }} dB
        </span>
      </div>
      <div class="metric">
        <span class="k">SSIM 结构相似度</span>
        <span class="v mono">{{ fmtNum(s.metrics.ssim, 4) }}</span>
        <span class="chip mono">{{ fmtMs(s.elapsed?.totalMs) }}</span>
      </div>
    </div>

    <p class="note">
      PSNR / SSIM 越大越接近清晰参考；雨雾合成用相同大气光与衰减模型，数值主要反映去雾对人工雾的还原程度，不等同于真实雾天的主观观感。
    </p>

    <button class="btn btn-sm btn-ghost btn-block" type="button" @click="jobDownload(s.jobId, 'result')">
      下载去雾结果
    </button>
  </section>
</template>

<style scoped>
.synth-result {
  padding: 14px;
}
.head-chips {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.triple {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 7px;
}
.triple figure {
  margin: 0;
}
.triple img {
  display: block;
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  border-radius: var(--r-sm);
  background: #04070c;
  border: 1px solid var(--border);
}
.triple figcaption {
  margin-top: 4px;
  font-size: 10.5px;
  text-align: center;
  color: var(--text-3);
}
.triple figcaption.accent {
  color: var(--aurora-3);
}
.nums {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 11px;
}
.metric {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 11.5px;
}
.k {
  min-width: 104px;
  color: var(--text-3);
}
.v {
  color: var(--text-1);
  font-size: 12px;
}
.v i {
  font-style: normal;
  color: var(--text-3);
  margin: 0 2px;
}
.note {
  margin: 10px 0;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--text-3);
}
</style>
