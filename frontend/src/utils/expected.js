// "This is expected": helpers shared by the Unusual expenses card, its detail view and the
// expenses list. merchantKey matches the server's app.analytics.anomalies.merchant_key.

// "TESCO STORES 2041" and "Tesco Stores 99" -> "tesco stores".
export function merchantKey(note) {
  const words = String(note ?? '').toLowerCase().match(/[a-z&]+/g) ?? []
  return words.slice(0, 2).join(' ')
}

// A merchant's name for buttons: the description without store numbers or card digits.
export function merchantName(note) {
  const name = String(note ?? '').replace(/[*#]?\d[\d\s/-]*/g, ' ').replace(/\s+/g, ' ').trim()
  return name.length > 28 ? `${name.slice(0, 27)}…` : name
}

// Would marking `expense` as expected with `scope` also cover `other`?
export function coveredBy(expense, scope, other) {
  if (scope === 'this') return other.id === expense.id
  if (scope === 'merchant') {
    const key = merchantKey(expense.note)
    return key !== '' && merchantKey(other.note) === key
  }
  return other.category.name.trim().toLowerCase() === expense.category.name.trim().toLowerCase()
}

export function scopeText(scope, expense) {
  if (scope === 'merchant') return `Always for ${merchantName(expense.note)}`
  if (scope === 'category') return `Always for ${expense.category.name}`
  return 'Just this one'
}
