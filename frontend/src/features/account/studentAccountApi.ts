import { authApi, type Student, ApiError } from '../../lib/api'

export type AccountDetails = Student & { date_joined?: string }
export type AccountNameChange = { first_name: string; last_name: string }
export type PasswordChange = { current_password: string; new_password: string; confirm_password: string }
export type PrivacyRequestKind = 'access' | 'rectification' | 'restriction' | 'objection' | 'erasure'

// Keep the account actions in one place so the page does not guess server responses.
const ACCOUNT_ROOT = '/api/auth/account'

function csrfCookie(): string | null {
  const entry = document.cookie.split('; ').find(part => part.startsWith('csrftoken='))
  return entry ? decodeURIComponent(entry.slice('csrftoken='.length)) : null
}

async function accountRequest<T>(path: string, method: 'POST' | 'PATCH' | 'DELETE', body: object): Promise<T> {
  const csrf = await fetch('/api/auth/csrf/', { credentials: 'include' })
  if (!csrf.ok) throw new Error('Could not start a secure request. Please try again.')
  const token = csrfCookie()
  if (!token) throw new Error('Security token is missing. Refresh the page and try again.')
  const response = await fetch(`${ACCOUNT_ROOT}${path}`, {
    method, credentials: 'include',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token },
    body: JSON.stringify(body),
  })
  if (!response.ok) {
    let details: Record<string, unknown> = {}
    try {
      const payload: unknown = await response.json()
      if (payload && typeof payload === 'object' && !Array.isArray(payload)) details = payload as Record<string, unknown>
    } catch { details = { detail: `Request failed (${response.status}).` } }
    if (response.status === 404 || response.status === 405 || response.status === 501) {
      throw new Error('This account action is not available on the server yet.')
    }
    throw new ApiError(response.status, details)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const studentAccountApi = {
  details: () => authApi.me() as Promise<AccountDetails>,
  updateName: (changes: AccountNameChange) => accountRequest<AccountDetails>('/details/', 'PATCH', changes),
  requestEmailChange: (email: string, password: string) => accountRequest<{ detail: string }>('/email-change/', 'POST', { email, password }),
  confirmEmailChange: (token: string) => accountRequest<{ detail: string }>('/email-change/confirm/', 'POST', { token }),
  changePassword: (change: PasswordChange) => accountRequest<{ detail: string }>('/password/', 'POST', change),
  signOutOtherSessions: (password: string) => accountRequest<{ detail: string }>('/sessions/revoke/', 'POST', { password }),
  requestExport: async () => {
    const response = await fetch(`${ACCOUNT_ROOT}/exports/`, {
      credentials: 'include',
      cache: 'no-store',
    })

    if (!response.ok) {
      throw new Error('Your data could not be downloaded. Please try again.')
    }

    const file = await response.blob()
    const url = URL.createObjectURL(file)
    const link = document.createElement('a')

    link.href = url
    link.download = 'pylearn-my-data.json'
    document.body.appendChild(link)
    link.click()
    link.remove()

    setTimeout(() => URL.revokeObjectURL(url), 1000)

    return { detail: 'Your PyLearn data has been downloaded.' }
  },
  requestLearningErase: (password: string) => accountRequest<{ detail: string }>('/learning-data/erase/', 'POST', { password }),
  submitPrivacyRequest: (kind: PrivacyRequestKind, description: string) => accountRequest<{ detail: string }>('/privacy-requests/', 'POST', { kind, description }),
  deleteAccount: (password: string, confirmation: string) => accountRequest<{ detail: string }>('/delete/', 'POST', { password, confirmation }),
}
