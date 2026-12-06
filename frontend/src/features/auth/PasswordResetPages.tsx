import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { authApi } from '../../lib/api'
import { getPasswordChecks } from './password'
import './auth.css'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [sent, setSent] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (loading) return

    setLoading(true)
    setError('')

    try {
      await authApi.requestPasswordReset(email.trim())
      setSent(true)
    } catch {
      setError('Unable to send reset instructions. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <Link className="auth-brand" to="/">PyLearn</Link>

        <div className="auth-heading">
          <h1>Forgot your password?</h1>
          <p>Enter your email address and we'll send you a link to reset your password.</p>
        </div>

        {sent ? (
          <>
            <p className="auth-success" role="status">
              If an account exists with that email, we've sent password reset instructions.
              Please check your inbox and spam folder.
            </p>
            <p className="auth-footer"><Link to="/login">Back to sign in</Link></p>
          </>
        ) : (
          <>
            <form className="auth-form" onSubmit={handleSubmit}>
              <label>
                Email address
                <input
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                />
              </label>

              {error && <p className="auth-error" role="alert">{error}</p>}

              <button className="auth-submit" type="submit" disabled={loading}>
                {loading ? 'Sending...' : 'Send reset link'}
              </button>
            </form>

            <p className="auth-footer"><Link to="/login">Back to sign in</Link></p>
          </>
        )}
      </section>
    </main>
  )
}

export function ResetPasswordPage() {
  const { uid, token } = useParams()
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const checks = getPasswordChecks(password, confirmation)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (loading) return

    if (!uid || !token) {
      setError('This password reset link is invalid.')
      return
    }

    if (checks.some((check) => check.required && !check.passed)) {
      setError('Please check your new password and confirmation.')
      return
    }

    setLoading(true)
    setError('')

    try {
      await authApi.confirmPasswordReset({
        uid,
        token,
        password,
        confirm_password: confirmation,
      })

      navigate('/login', {
        replace: true,
        state: { message: 'Your password has been reset. You can now sign in.' },
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reset your password.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <Link className="auth-brand" to="/">PyLearn</Link>

        <div className="auth-heading">
          <h1>Set a new password</h1>
          <p>Choose a new password for your PyLearn account.</p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          <label>
            New password
            <input
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              minLength={8}
              required
            />
          </label>

          <label>
            Confirm new password
            <input
              type="password"
              autoComplete="new-password"
              value={confirmation}
              onChange={(event) => setConfirmation(event.target.value)}
              minLength={8}
              required
            />
          </label>

          <div className="auth-password-checks">
            <p>Password requirements</p>
            <ul>
              {checks.map((check) => (
                <li
                  key={check.label}
                  className={check.passed ? 'is-valid' : 'is-pending'}
                >
                  <span>{check.passed ? '✓' : '○'}</span>
                  {check.label}
                </li>
              ))}
            </ul>
          </div>

          {error && <p className="auth-error" role="alert">{error}</p>}

          <button className="auth-submit" type="submit" disabled={loading}>
            {loading ? 'Updating password...' : 'Reset password'}
          </button>
        </form>

        <p className="auth-footer"><Link to="/login">Back to sign in</Link></p>
      </section>
    </main>
  )
}
