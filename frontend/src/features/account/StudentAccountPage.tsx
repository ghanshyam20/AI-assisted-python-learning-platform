import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertCircle, ArrowRight, BookOpenCheck, Check, ChevronRight, CircleHelp, Download, FileClock, Fingerprint, KeyRound, LockKeyhole, Mail, RefreshCw, Shield, ShieldAlert, ShieldCheck, Trash2, UserRound, type LucideIcon } from 'lucide-react'
import { studentAccountApi, type AccountDetails, type PrivacyRequestKind } from './studentAccountApi'
import './studentAccount.css'

type Section = 'personal' | 'security' | 'data' | 'privacy' | 'delete'
type Notice = { kind: 'success' | 'error'; text: string } | null

const sections: { id: Section; title: string; description: string; icon: LucideIcon }[] = [
  { id: 'personal', title: 'Personal details', description: 'Name and email', icon: UserRound },
  { id: 'security', title: 'Account security', description: 'Password and sessions', icon: LockKeyhole },
  { id: 'data', title: 'Learning data', description: 'Export and reset', icon: BookOpenCheck },
  { id: 'privacy', title: 'Privacy & rights', description: 'Requests and information', icon: ShieldCheck },
  { id: 'delete', title: 'Close account', description: 'Permanent deletion', icon: Trash2 },
]

function FormField({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return <label className="account-field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>
}

function AccountButton({ children, busy, danger = false }: { children: ReactNode; busy?: boolean; danger?: boolean }) {
  return <button type="submit" disabled={busy} className={`account-primary-button${danger ? ' is-danger' : ''}`}>{busy ? <RefreshCw size={16} className="account-spin" /> : <Check size={16} />}{busy ? 'Please wait…' : children}</button>
}

export function StudentAccountPage() {
  const navigate = useNavigate()
  const [section, setSection] = useState<Section>('personal')
  const [student, setStudent] = useState<AccountDetails | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [notice, setNotice] = useState<Notice>(null)
  const [busy, setBusy] = useState(false)
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [newEmail, setNewEmail] = useState('')
  const [emailPassword, setEmailPassword] = useState('')
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPasswords, setShowPasswords] = useState(false)
  const [sessionPassword, setSessionPassword] = useState('')
  const [erasePassword, setErasePassword] = useState('')
  const [eraseConfirm, setEraseConfirm] = useState(false)
  const [privacyKind, setPrivacyKind] = useState<PrivacyRequestKind>('access')
  const [privacyDescription, setPrivacyDescription] = useState('')
  const [deletePassword, setDeletePassword] = useState('')
  const [deleteConfirmation, setDeleteConfirmation] = useState('')

  useEffect(() => {
    let active = true
    studentAccountApi.details().then(account => {
      if (!active) return
      setStudent(account)
      setFirstName(account.first_name)
      setLastName(account.last_name)
      setNewEmail(account.email)
    }).catch(() => { if (active) setLoadError('Your account details could not be loaded. Check your connection and try again.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  function switchSection(next: Section) {
    setSection(next)
    setNotice(null)
  }

  async function runAction(
    action: () => Promise<unknown>,
    onSuccess?: () => void,
    successMessage = 'Your changes were saved successfully.',
  ) {
    if (busy) return

    setBusy(true)
    setNotice(null)

    try {
      const result = await action()
      onSuccess?.()

      const message =
        result &&
        typeof result === 'object' &&
        'detail' in result &&
        typeof result.detail === 'string'
          ? result.detail
          : successMessage

      setNotice({ kind: 'success', text: message })
    } catch (error) {
      setNotice({
        kind: 'error',
        text: error instanceof Error
          ? error.message
          : 'Something went wrong. Please try again.',
      })
    } finally {
      setBusy(false)
    }
  }

  function updateName(event: FormEvent) {
    event.preventDefault()
    const first = firstName.trim(), last = lastName.trim()
    if (!first || !last || first.length > 150 || last.length > 150) {
      setNotice({ kind: 'error', text: 'Enter your first and last name (up to 150 characters each).' }); return
    }
    void runAction(async () => {
      const updated = await studentAccountApi.updateName({ first_name: first, last_name: last })
      setStudent(updated)
    })
  }

  function changeEmail(event: FormEvent) {
    event.preventDefault()
    if (!student || newEmail.trim().toLowerCase() === student.email.toLowerCase()) {
      setNotice({ kind: 'error', text: 'Enter a different email address.' }); return
    }
    if (!emailPassword) { setNotice({ kind: 'error', text: 'Enter your password to request an email change.' }); return }
    void runAction(() => studentAccountApi.requestEmailChange(newEmail.trim(), emailPassword), () => setEmailPassword(''))
  }

  function updatePassword(event: FormEvent) {
    event.preventDefault()
    if (newPassword.length < 12 || newPassword.length > 128) {
      setNotice({ kind: 'error', text: 'Use a new password with 12–128 characters.' }); return
    }
    if (newPassword !== confirmPassword) { setNotice({ kind: 'error', text: 'New passwords do not match.' }); return }
    if (currentPassword === newPassword) { setNotice({ kind: 'error', text: 'Choose a different password from your current one.' }); return }
    void runAction(() => studentAccountApi.changePassword({ current_password: currentPassword, new_password: newPassword, confirm_password: confirmPassword }), () => {
      setCurrentPassword(''); setNewPassword(''); setConfirmPassword('')
    })
  }

  function eraseLearning(event: FormEvent) {
    event.preventDefault()
    if (!eraseConfirm || !erasePassword) { setNotice({ kind: 'error', text: 'Confirm the impact and enter your password first.' }); return }
    void runAction(() => studentAccountApi.requestLearningErase(erasePassword), () => { setErasePassword(''); setEraseConfirm(false) })
  }

  function closeAccount(event: FormEvent) {
    event.preventDefault()
    if (deleteConfirmation !== 'DELETE MY ACCOUNT' || !deletePassword) {
      setNotice({ kind: 'error', text: 'Enter your password and type DELETE MY ACCOUNT exactly.' }); return
    }
    if (!window.confirm('Send the account deletion request? This may permanently remove your account and eligible learning data.')) return
    void runAction(() => studentAccountApi.deleteAccount(deletePassword, deleteConfirmation), () => navigate('/login', { replace: true }))
  }

  const initials = `${student?.first_name?.[0] ?? ''}${student?.last_name?.[0] ?? ''}`.toUpperCase() || 'S'
  const fullName = student ? `${student.first_name} ${student.last_name}`.trim() : 'Student account'

  return <section className="student-account-page" aria-labelledby="account-heading">
    <header className="account-page-heading"><span className="account-eyebrow"><Fingerprint size={15} /> PYLEARN / YOUR ACCOUNT</span><h1 id="account-heading">Your space. <em>Your control.</em></h1><p>Keep your account up to date, protect your login and manage your personal data.</p></header>
    {loading && <div className="account-status" role="status">Loading your account…</div>}
    {loadError && <div className="account-status is-error" role="alert">{loadError} <button type="button" onClick={() => window.location.reload()}>Retry</button></div>}
    {!loading && student && <>
      <div className="account-identity"><div className="account-avatar" aria-hidden="true">{initials}</div><div className="account-identity-copy"><span className="account-overline">STUDENT ACCOUNT</span><h2>{fullName}</h2><p>{student.email}</p></div><span className="account-identity-tag"><Shield size={14} /> Account settings</span></div>
      <div className="account-layout"><nav className="account-section-nav" aria-label="Account settings">
        {sections.map(item => <button key={item.id} type="button" className={`account-nav-item${section === item.id ? ' is-active' : ''}${item.id === 'delete' ? ' is-caution' : ''}`} onClick={() => switchSection(item.id)} aria-current={section === item.id ? 'page' : undefined}><item.icon size={19}/><span><strong>{item.title}</strong><small>{item.description}</small></span><ChevronRight size={16} className="account-nav-chevron" /></button>)}
      </nav><div className="account-content" key={section}>
        {notice && <div role={notice.kind === 'error' ? 'alert' : 'status'} className={`account-notice is-${notice.kind}`}>{notice.kind === 'error' ? <AlertCircle size={18}/> : <Check size={18}/>}<span>{notice.text}</span></div>}
        {section === 'personal' && <>
          <SectionHeading eyebrow="01 / PROFILE" icon={UserRound} title="Personal details" description="Your name appears in your learning workspace. You can request an email change separately." />
          <form onSubmit={updateName} className="account-form"><div className="account-form-grid"><FormField label="First name"><input required maxLength={150} autoComplete="given-name" value={firstName} onChange={event => setFirstName(event.target.value)} /></FormField><FormField label="Last name"><input required maxLength={150} autoComplete="family-name" value={lastName} onChange={event => setLastName(event.target.value)} /></FormField></div><div className="account-form-actions"><AccountButton busy={busy}>Save name</AccountButton></div></form>
          <div className="account-rule" /><div className="account-subheading"><Mail size={18}/><h3>Email address</h3></div><p className="account-supporting">Your current address is <strong>{student.email}</strong>. Changing it requires confirmation from the new address once the server supports verification.</p>
          <form onSubmit={changeEmail} className="account-form"><FormField label="New email address"><input type="email" required maxLength={254} autoComplete="email" value={newEmail} onChange={event => setNewEmail(event.target.value)}/></FormField><FormField label="Current password" hint="We ask for your password before starting an email change."><input type="password" required autoComplete="current-password" value={emailPassword} onChange={event => setEmailPassword(event.target.value)}/></FormField><div className="account-form-actions"><AccountButton busy={busy}>Request email change</AccountButton></div></form>
        </>}
        {section === 'security' && <>
          <SectionHeading eyebrow="02 / SECURITY" icon={KeyRound} title="Password & sessions" description="Use a unique password. We never display your existing password." />
          <form onSubmit={updatePassword} className="account-form"><FormField label="Current password"><input required type={showPasswords ? 'text' : 'password'} autoComplete="current-password" value={currentPassword} onChange={event => setCurrentPassword(event.target.value)}/></FormField><FormField label="New password" hint="At least 12 characters. Longer passphrases are a good choice."><input required type={showPasswords ? 'text' : 'password'} autoComplete="new-password" value={newPassword} onChange={event => setNewPassword(event.target.value)}/></FormField><FormField label="Confirm new password"><input required type={showPasswords ? 'text' : 'password'} autoComplete="new-password" value={confirmPassword} onChange={event => setConfirmPassword(event.target.value)}/></FormField><label className="account-check"><input type="checkbox" checked={showPasswords} onChange={event => setShowPasswords(event.target.checked)}/> Show password fields</label><div className="account-form-actions"><AccountButton busy={busy}>Change password</AccountButton></div></form>
          <div className="account-rule"/><div className="account-subheading"><Shield size={18}/><h3>Other sessions</h3></div><p className="account-supporting">Request that other signed-in devices be logged out. Your current session should remain active.</p><form onSubmit={event => { event.preventDefault(); void runAction(() => studentAccountApi.signOutOtherSessions(sessionPassword), () => setSessionPassword('')) }} className="account-form"><FormField label="Confirm your password"><input type="password" required autoComplete="current-password" value={sessionPassword} onChange={event => setSessionPassword(event.target.value)}/></FormField><div className="account-form-actions"><AccountButton busy={busy}>Sign out other devices</AccountButton></div></form>
        </>}
        {section === 'data' && <>
          <SectionHeading eyebrow="03 / YOUR DATA" icon={Download} title="Learning records" description="Your learning activity belongs in a place where you can review and manage it." />
          <div className="account-action-card"><div className="account-action-icon"><Download size={21}/></div><div><h3>Request a copy of your data</h3><p>Request account details, saved exercise attempts, progress and relevant AI learning records. The server will prepare an export when available.</p><button className="account-outline-button" disabled={busy} type="button" onClick={() => void runAction(studentAccountApi.requestExport)}>Request data export <ArrowRight size={16}/></button></div></div>
          <div className="account-action-card"><div className="account-action-icon is-amber"><FileClock size={21}/></div><div><h3>How long is my data kept?</h3><p>Retention periods and any legal exceptions must be explained in the published privacy notice. A learning-data reset is different from closing your account.</p></div></div>
          <div className="account-rule"/><div className="account-subheading"><Trash2 size={18}/><h3>Delete learning activity</h3></div><p className="account-supporting">Request deletion of eligible saved exercise submissions, XP and progress. Your login account stays in place. Some records may be retained when legally required.</p>
          <form className="account-form" onSubmit={eraseLearning}><FormField label="Account password"><input required type="password" autoComplete="current-password" value={erasePassword} onChange={event => setErasePassword(event.target.value)}/></FormField><label className="account-check"><input type="checkbox" checked={eraseConfirm} onChange={event => setEraseConfirm(event.target.checked)}/> I understand that deleted learning records may not be recoverable.</label><div className="account-form-actions"><AccountButton danger busy={busy}>Request learning-data deletion</AccountButton></div></form>
        </>}
        {section === 'privacy' && <>
          <SectionHeading eyebrow="04 / PRIVACY" icon={ShieldCheck} title="Privacy & your rights" description="Understand your options and contact the team about personal-data processing." />
          <div className="account-info-panel"><CircleHelp size={20}/><p>PyLearn needs some account and learning information to provide the service. Optional processing should be described separately and should only be enabled where a valid legal basis exists. The published privacy notice must explain the actual processing, retention and recipients.</p></div>
          <h3 className="account-small-heading">Send a privacy request</h3><form className="account-form" onSubmit={event => { event.preventDefault(); void runAction(() => studentAccountApi.submitPrivacyRequest(privacyKind, privacyDescription.trim()), () => setPrivacyDescription('')) }}><FormField label="Request type"><select value={privacyKind} onChange={event => setPrivacyKind(event.target.value as PrivacyRequestKind)}><option value="access">Access to personal data</option><option value="rectification">Correct my personal data</option><option value="restriction">Restrict processing</option><option value="objection">Object to processing</option><option value="erasure">Request erasure</option></select></FormField><FormField label="Tell us what you need" hint="Do not include passwords or sensitive information in this message."><textarea required maxLength={2000} rows={5} value={privacyDescription} onChange={event => setPrivacyDescription(event.target.value)} placeholder="Describe your request…" /></FormField><div className="account-form-actions"><AccountButton busy={busy}>Send privacy request</AccountButton></div></form>
          <p className="account-fineprint">Some rights depend on the legal basis and circumstances. The backend must record requests securely and support appropriate response deadlines and identity verification.</p>
        </>}
        {section === 'delete' && <>
          <SectionHeading eyebrow="05 / ACCOUNT CLOSURE" icon={ShieldAlert} title="Delete your account" description="This action can affect access to your lessons and saved learning history." />
          <div className="account-danger-panel"><ShieldAlert size={22}/><div><strong>Read this before continuing</strong><p>An account deletion request may permanently remove your profile and eligible learning data. Some information may need to be retained for legal reasons. Export anything you need first.</p></div></div>
          <form className="account-form" onSubmit={closeAccount}><FormField label="Current password"><input required type="password" autoComplete="current-password" value={deletePassword} onChange={event => setDeletePassword(event.target.value)}/></FormField><FormField label="Type DELETE MY ACCOUNT to confirm"><input required autoComplete="off" spellCheck={false} value={deleteConfirmation} onChange={event => setDeleteConfirmation(event.target.value)} placeholder="DELETE MY ACCOUNT"/></FormField><div className="account-form-actions"><AccountButton danger busy={busy}>Request account deletion</AccountButton></div></form>
          <p className="account-fineprint">Deletion is enforced by the server, not this page. The server must verify your password, check applicable retention requirements and handle active sessions.</p>
        </>}
      </div></div>
    </>}
  </section>
}

function SectionHeading({ eyebrow, icon: Icon, title, description }: { eyebrow: string; icon: LucideIcon; title: string; description: string }) {
  return <header className="account-section-heading"><span className="account-section-eyebrow">{eyebrow}</span><div className="account-section-heading-main"><span className="account-section-icon"><Icon size={22}/></span><div><h2>{title}</h2><p>{description}</p></div></div></header>
}
