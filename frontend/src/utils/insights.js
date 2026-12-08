// How the forecast was made, in words. Takes the number of full months used.
export const METHOD_TEXT = {
  none: () => 'Not enough history yet',
  average: (n) => `Average of your last ${n} full ${n === 1 ? 'month' : 'months'}`,
  trend: (n) => `Trend across your last ${n} full months`,
  ets: (n) => `Exponential smoothing over your last ${n} full months`,
}

// Short names for the forecasting models in the backtest table.
export const MODEL_NAMES = {
  trend: 'Trend line (6 months)',
  average: 'Average (6 months)',
  ets: 'Exponential smoothing',
  naive: 'Same as last month',
}

// Change between the forecast and the last full month, or null.
export function forecastChange(forecast) {
  const last = forecast?.history?.at(-1)
  if (forecast?.predicted == null || !last || Number(last.total) === 0) return null
  const amount = Number(forecast.predicted) - Number(last.total)
  return { amount, percent: (amount / Number(last.total)) * 100 }
}
