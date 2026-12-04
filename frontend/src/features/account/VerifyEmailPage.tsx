import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { studentAccountApi } from './studentAccountApi'

export function VerifyEmailPage() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [verified, setVerified] = useState(false)

  async function confirmEmail() {
    if (!token || busy) return

    setBusy(true)
    setMessage('')

    try {
      const result = await studentAccountApi.confirmEmailChange(token)
      setVerified(true)
      setMessage(result.detail)
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : 'Email verification failed. Please try again.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <main style={{
      minHeight: '100vh',
      display: 'grid',
      placeItems: 'center',
      padding: '24px',
      background: '#f5f7fb',
    }}>
      <section style={{
        width: '100%',
        maxWidth: '440px',
        padding: '32px',
        borderRadius: '16px',
        background: '#ffffff',
        boxShadow: '0 8px 32px rgba(0,0,0,0.06)',
      }}>
        <h1>Verify your email</h1>
        <p>Confirm your new email address for your PyLearn account.</p>

        {!token && (
          <p>This verification link is missing its token.</p>
        )}

        {message && (
          <p role="status">{message}</p>
        )}

        {token && !verified && (
          <button
            type="button"
            onClick={confirmEmail}
            disabled={busy}
            style={{
              padding: '12px 20px',
              border: 0,
              borderRadius: '8px',
              background: '#2563eb',
              color: '#ffffff',
              cursor: busy ? 'wait' : 'pointer',
            }}
          >
            {busy ? 'Verifying...' : 'Confirm email address'}
          </button>
        )}

        <p style={{ marginTop: '24px' }}>
          <Link to={verified ? '/account' : '/login'}>
            {verified ? 'Back to account' : 'Go to sign in'}
          </Link>
        </p>
      </section>
    </main>
  )
}
