// A rough guide only: the server accepts any password of 8+ characters.
export function passwordStrength(password) {
  if (!password) return null
  let score = 0
  if (password.length >= 8) score += 1
  if (password.length >= 12) score += 1
  if (/[a-zA-Z]/.test(password) && /\d/.test(password)) score += 1
  if (/[^a-zA-Z0-9]/.test(password)) score += 1
  if (password.length < 8) score = 0
  return [
    { label: 'Too short', color: 'bg-red-600', text: 'text-red-700' },
    { label: 'Weak', color: 'bg-red-500', text: 'text-red-700' },
    { label: 'Fair', color: 'bg-amber-500', text: 'text-amber-700' },
    { label: 'Good', color: 'bg-emerald-500', text: 'text-emerald-700' },
    { label: 'Strong', color: 'bg-emerald-700', text: 'text-emerald-800' },
  ].map((level, index) => ({ ...level, score: index }))[score]
}
