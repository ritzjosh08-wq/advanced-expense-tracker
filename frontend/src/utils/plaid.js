// Plaid Link must be loaded from Plaid's own CDN (it can't be bundled), so it is added
// to the page only when someone connects a bank.
const SCRIPT = 'https://cdn.plaid.com/link/v2/stable/link-initialize.js'
let loading = null

function loadPlaid() {
  if (window.Plaid) return Promise.resolve(window.Plaid)
  loading ??= new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SCRIPT
    script.async = true
    script.onload = () => resolve(window.Plaid)
    script.onerror = () => {
      loading = null
      reject(new Error('Plaid couldn’t be loaded. Check your connection and try again.'))
    }
    document.head.appendChild(script)
  })
  return loading
}

// Opens Plaid Link. Resolves with { publicToken, institution } once a bank is connected,
// or null if the person closes Link; rejects if Link reports an error.
export async function openPlaidLink(linkToken) {
  const Plaid = await loadPlaid()
  return new Promise((resolve, reject) => {
    const handler = Plaid.create({
      token: linkToken,
      onSuccess: (publicToken, metadata) => {
        handler.destroy()
        resolve({ publicToken, institution: metadata?.institution?.name ?? null })
      },
      onExit: (err) => {
        handler.destroy()
        if (err) reject(new Error(err.display_message || err.error_message || 'The bank connection didn’t finish.'))
        else resolve(null)
      },
    })
    handler.open()
  })
}
