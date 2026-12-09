import { useState } from 'react'

// Briefly tints its contents green or red when `value` goes up or down (no motion when the
// visitor prefers reduced motion: see .flash-up / .flash-down in index.css).
export default function Flash({ value, children, className = '' }) {
  const number = value === null || value === undefined ? null : Number(value)
  const [previous, setPrevious] = useState(number)
  const [flash, setFlash] = useState({ direction: null, count: 0 })

  if (number !== previous) {
    setPrevious(number)
    if (previous !== null && number !== null) {
      setFlash({ direction: number > previous ? 'up' : 'down', count: flash.count + 1 })
    }
  }

  return (
    <span key={flash.count} className={`${flash.direction ? `flash-${flash.direction}` : ''} ${className}`}>
      {children}
    </span>
  )
}
