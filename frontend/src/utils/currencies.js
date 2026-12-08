import { useEffect, useState } from 'react'
import { api } from '../api'

let currenciesRequest = null

// The list comes from the API once per page load and is shared by every picker.
export function useCurrencies() {
  const [currencies, setCurrencies] = useState([])
  useEffect(() => {
    let cancelled = false
    currenciesRequest ??= api.listCurrencies().catch((error) => {
      currenciesRequest = null
      throw error
    })
    currenciesRequest.then((list) => !cancelled && setCurrencies(list)).catch(() => {})
    return () => {
      cancelled = true
    }
  }, [])
  return currencies
}

export function decimalsOf(currencies, code) {
  return currencies.find((c) => c.code === code)?.decimals ?? 2
}
