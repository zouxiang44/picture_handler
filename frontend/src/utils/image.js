// 客户端上传前校验（服务端仍会再校验一次）
export function validateFile(file, limits = {}) {
  if (!file) return '请选择一张图片'
  if (file.type && !/^image\//.test(file.type)) {
    return '仅支持图片文件（JPG / PNG / WebP / BMP）；HEIC 等格式请先转换为 JPG/PNG'
  }
  const maxMB = Number(limits.maxUploadMB || 25)
  if (file.size > maxMB * 1024 * 1024) return `图片 ${(file.size / 1048576).toFixed(1)}MB 超过上限 ${maxMB}MB`
  return ''
}

// 从同源静态地址加载示例图并包装为 File，便于走同一条上传接口
export async function urlToFile(url, name, type = 'image/jpeg') {
  const res = await fetch(url)
  if (!res.ok) throw new Error('示例图加载失败')
  const blob = await res.blob()
  return new File([blob], name, { type: blob.type || type })
}

export function baseName(name = '') {
  return name.replace(/\.[^.]+$/, '') || 'image'
}