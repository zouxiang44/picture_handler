export const fmtMs = (ms) => {
  if (ms === null || ms === undefined || Number.isNaN(Number(ms))) return '—'
  const v = Number(ms)
  return v >= 1000 ? `${(v / 1000).toFixed(2)} s` : `${Math.round(v)} ms`
}

export const fmtNum = (v, digits = 2) => {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—'
  return Number(v).toFixed(digits)
}

export const fmtBytes = (n) => {
  if (!n && n !== 0) return '—'
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / 1024 / 1024).toFixed(2)} MB`
}

export const fmtTime = (d = new Date()) => {
  const p = (x) => String(x).padStart(2, '0')
  return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}

// 增量显示：带符号与颜色类
export const deltaClass = (v, invert = false) => {
  if (!Number.isFinite(Number(v)) || Math.abs(Number(v)) < 1e-9) return 'flat'
  const good = invert ? Number(v) < 0 : Number(v) > 0
  return good ? 'up' : 'down'
}