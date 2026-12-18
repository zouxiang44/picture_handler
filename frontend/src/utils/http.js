import axios from 'axios'

// 统一 API 实例：同源 /api（开发模式由 Vite 代理到 127.0.0.1:8010）
const http = axios.create({
  baseURL: '/api',
  timeout: 120000,
})

http.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const data = error?.response?.data
    const err = new Error(data?.error || (error?.code === 'ECONNABORTED' ? '请求超时，请稍后重试' : '网络异常，请确认后端服务已启动'))
    err.code = data?.code || (error?.code === 'ECONNABORTED' ? 'timeout' : 'network')
    err.status = error?.response?.status || 0
    return Promise.reject(err)
  },
)

export default http