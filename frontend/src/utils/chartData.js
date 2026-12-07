import { colorFor, OTHER_COLOR } from './colors'

// Categories with their own colour get their own slice; the rest fold into "Other".
export function buildSlices(rows, colors) {
  const slices = []
  const other = { category: 'Other', total: 0, count: 0, color: OTHER_COLOR, members: 0 }
  for (const row of rows) {
    if (colors[row.category]) {
      slices.push({ ...row, total: Number(row.total), color: colorFor(colors, row.category) })
    } else {
      other.total += Number(row.total)
      other.count += row.count
      other.members += 1
    }
  }
  if (other.members === 1 && rows.some((row) => !colors[row.category] && row.category === 'Other')) {
    slices.push({ ...other, category: 'Other' })
  } else if (other.members === 1) {
    const only = rows.find((row) => !colors[row.category])
    slices.push({ ...only, total: Number(only.total), color: OTHER_COLOR })
  } else if (other.members > 1) {
    slices.push({ ...other, category: `Other (${other.members})` })
  }
  const total = slices.reduce((sum, s) => sum + s.total, 0)
  return slices.map((s) => ({ ...s, share: total ? (s.total / total) * 100 : 0 }))
}

// Fill gaps so months with no spending still appear (as zero). limit = most recent N.
export function fillMonths(rows, limit = Infinity) {
  if (rows.length === 0) return []
  const byMonth = new Map(rows.map((row) => [row.month, row]))
  const [startYear, startMonth] = rows[0].month.split('-').map(Number)
  const [endYear, endMonth] = rows.at(-1).month.split('-').map(Number)

  const filled = []
  for (let y = startYear, m = startMonth; y < endYear || (y === endYear && m <= endMonth); ) {
    const key = `${y}-${String(m).padStart(2, '0')}`
    filled.push(byMonth.get(key) ?? { month: key, total: 0, count: 0 })
    m += 1
    if (m > 12) {
      m = 1
      y += 1
    }
  }
  return filled.slice(-limit)
}

// Round the axis maximum up to 1, 2 or 5 × a power of ten.
export function niceMax(value) {
  if (value <= 0) return 1
  const power = 10 ** Math.floor(Math.log10(value))
  const step = [1, 2, 5, 10].find((s) => s * power >= value)
  return step * power
}
