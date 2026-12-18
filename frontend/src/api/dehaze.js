import http from '@/utils/http'

// 服务健康检查
export const health = () => http.get('/health')

// 单方法去雾：multipart，返回 jobId + 指标 + 耗时
export const dehaze = (form) => http.post('/dehaze', form)

// 四法横评
export const compare = (form) => http.post('/compare', form)

// 合成雾天定量测试（清晰图 → 加雾 → 去雾 → PSNR/SSIM）
export const synthTest = (form) => http.post('/synth-test', form)

// 结果图地址（由后端内存任务仓库提供）
export const jobImage = (jobId, kind) => `/api/jobs/${jobId}/${kind}`
export const jobDownload = (jobId, kind) => `/api/jobs/${jobId}/${kind}?download=1`

export default { health, dehaze, compare, synthTest }