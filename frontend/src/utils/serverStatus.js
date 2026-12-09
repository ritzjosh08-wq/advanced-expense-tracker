import { useSyncExternalStore } from 'react'

// The free hosting plan puts the API to sleep after 15 idle minutes; the first request
// then takes up to a minute. When any request has waited longer than WAKING_AFTER_MS,
// the app says the server is waking up, until a response arrives.
const WAKING_AFTER_MS = 4000
let waking = false
const listeners = new Set()

function set(value) {
  if (waking === value) return
  waking = value
  listeners.forEach((listener) => listener())
}

// Call when a request starts; call the returned function when it ends.
export function trackRequest() {
  const timer = window.setTimeout(() => set(true), WAKING_AFTER_MS)
  return (responded) => {
    window.clearTimeout(timer)
    if (responded) set(false)
  }
}

export function useServerWaking() {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
    () => waking,
    () => false,
  )
}
