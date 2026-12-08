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
    { label: 'Too short', color: 'bg-negative', text: 'text-negative' },
    { label: 'Weak', color: 'bg-negative', text: 'text-negative' },
    { label: 'Fair', color: 'bg-warning', text: 'text-warning' },
    { label: 'Good', color: 'bg-positive', text: 'text-positive' },
    { label: 'Strong', color: 'bg-positive', text: 'text-positive' },
  ].map((level, index) => ({ ...level, score: index }))[score]
}
