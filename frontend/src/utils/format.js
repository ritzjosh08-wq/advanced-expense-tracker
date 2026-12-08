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

const SHORT_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

// Short form is fixed ("Sep 26"): browsers disagree on "Sep" and "Sept", which breaks chart axes.
export function formatMonth(yearMonth, { long = false } = {}) {
  if (!long) {
    const [year, month] = yearMonth.split('-')
    return `${SHORT_MONTHS[Number(month) - 1]} ${year.slice(2)}`
  }
  return new Date(`${yearMonth}-01T00:00`).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })
}

export function currentMonth() {
  return todayISO().slice(0, 7)
}
