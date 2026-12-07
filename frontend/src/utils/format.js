const currencyFormatter = new Intl.NumberFormat('en-GB', {
  style: 'currency',
  currency: 'GBP',
})

export function formatMoney(amount) {
  return currencyFormatter.format(Number(amount))
}

export function formatDate(isoDate) {
  return new Date(`${isoDate}T00:00`).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export function todayISO() {
  return new Date().toLocaleDateString('en-CA')
}

export function formatMonth(yearMonth, { long = false } = {}) {
  return new Date(`${yearMonth}-01T00:00`).toLocaleDateString('en-GB', {
    month: long ? 'long' : 'short',
    year: long ? 'numeric' : '2-digit',
  })
}

export function currentMonth() {
  return todayISO().slice(0, 7)
}
