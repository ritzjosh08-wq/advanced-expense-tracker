// Totals, charts and budgets are in the user's base currency, set once they log in.
let displayCurrency = 'GBP'
const formatters = new Map()

function formatterFor(currency) {
  if (!formatters.has(currency)) {
    formatters.set(currency, new Intl.NumberFormat('en-GB', { style: 'currency', currency }))
  }
  return formatters.get(currency)
}

export function setDisplayCurrency(currency) {
  displayCurrency = currency || 'GBP'
}

export function getDisplayCurrency() {
  return displayCurrency
}

// Uses the currency's own decimals: "£12.50", "¥1,200", "KWD 1.234".
export function formatMoney(amount, currency = displayCurrency) {
  return formatterFor(currency).format(Number(amount))
}

// "£" for GBP, "€" for EUR, "CHF" where there is no symbol.
export function currencySymbol(currency = displayCurrency) {
  return formatterFor(currency).formatToParts(0).find((part) => part.type === 'currency').value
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
