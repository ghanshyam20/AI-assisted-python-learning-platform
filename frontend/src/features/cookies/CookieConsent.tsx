import { useState } from 'react'
import { Cookie, ShieldCheck, X } from 'lucide-react'
import './cookieConsent.css'

type Choice = 'accepted' | 'rejected'
type View = 'banner' | 'preferences' | 'policy'

const STORAGE_KEY = 'pylearn-cookie-choice'

const references = [
  {
    label: 'Finnish Act on Electronic Communications Services, Section 205',
    url: 'https://www.finlex.fi/en/legislation/2014/917',
  },
  {
    label: 'GDPR, Articles 4(11), 6, 7 and 13',
    url: 'https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng',
  },
]

function readChoice(): Choice | null {
  try {
    const value = localStorage.getItem(STORAGE_KEY)
    return value === 'accepted' || value === 'rejected' ? value : null
  } catch {
    return null
  }
}

export function CookieConsent() {
  const [choice, setChoice] = useState<Choice | null>(readChoice)
  const [view, setView] = useState<View>('banner')
  const [open, setOpen] = useState(() => readChoice() === null)

  function saveChoice(value: Choice) {
    try {
      localStorage.setItem(STORAGE_KEY, value)
    } catch {
      // The choice remains active until the page is reloaded.
    }
    setChoice(value)
    setOpen(false)
    setView('banner')
  }

  return (
    <>
      {!open && (
        <button
          type="button"
          className="pylearn-cookie-reopen"
          onClick={() => {
            setView('preferences')
            setOpen(true)
          }}
          aria-label="Open cookie preferences"
          title="Cookie preferences"
        >
          <Cookie size={19} />
        </button>
      )}

      {open && (
        <section
          className="pylearn-cookie-panel"
          role="dialog"
          aria-modal="false"
          aria-label="PyLearn cookie preferences"
        >
          <div className="pylearn-cookie-heading">
            <span className="pylearn-cookie-icon">
              <ShieldCheck size={20} />
            </span>
            <div>
              <strong>
                {view === 'banner'
                  ? 'Your privacy matters'
                  : view === 'preferences'
                    ? 'Your cookie preferences'
                    : 'PyLearn cookie policy'}
              </strong>
              <small>PyLearn · Privacy and storage</small>
            </div>
            {choice !== null && (
              <button
                className="pylearn-cookie-close"
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Close cookie panel"
              >
                <X size={18} />
              </button>
            )}
          </div>

          {view === 'banner' && (
            <>
              <p>
                PyLearn uses essential cookies for secure sign-in and account
                protection. We do not currently use advertising or analytics
                cookies.
              </p>
              <div className="pylearn-cookie-actions">
                <button type="button" onClick={() => saveChoice('rejected')}>
                  Reject optional
                </button>
                <button type="button" onClick={() => saveChoice('accepted')}>
                  Accept all
                </button>
              </div>
            </>
          )}

          {view === 'preferences' && (
            <>
              <p>
                These are the browser storage features identified in PyLearn.
                There are currently no optional tracking cookies to enable.
              </p>
              <div className="pylearn-cookie-category">
                <div>
                  <strong>Essential security</strong>
                  <small>
                    Django session and CSRF cookies protect signed-in accounts
                    and requests.
                  </small>
                </div>
                <span>Required</span>
              </div>
              <div className="pylearn-cookie-category">
                <div>
                  <strong>Learning convenience</strong>
                  <small>
                    Browser storage remembers your last selected lesson.
                    Admin session storage remembers the active dashboard section.
                  </small>
                </div>
                <span>In use</span>
              </div>
              <div className="pylearn-cookie-category">
                <div>
                  <strong>Analytics and advertising</strong>
                  <small>No analytics or advertising integration was found.</small>
                </div>
                <span>Not used</span>
              </div>
              <div className="pylearn-cookie-actions">
                <button type="button" onClick={() => saveChoice('rejected')}>
                  Reject optional
                </button>
                <button type="button" onClick={() => saveChoice('accepted')}>
                  Save choice
                </button>
              </div>
            </>
          )}

          {view === 'policy' && (
            <div className="pylearn-cookie-policy">
              <p>
                PyLearn is a student-developed Python learning platform. Its
                browser storage supports account security and learning features.
              </p>
              <strong>Authentication and security</strong>
              <p>
                Django uses a session cookie to identify signed-in users and a
                CSRF cookie to protect requests. These are used for essential
                account functions.
              </p>
              <strong>Learning and interface storage</strong>
              <p>
                PyLearn stores the last selected lesson in local storage and
                the active admin dashboard section in session storage.
              </p>
              <strong>Your choice</strong>
              <p>
                Your banner choice is saved locally as
                <code> pylearn-cookie-choice</code>. You can reopen this panel
                and change that choice. It does not currently control any
                analytics or advertising services.
              </p>
              <strong>Legal references</strong>
              {references.map(reference => (
                <a
                  key={reference.url}
                  href={reference.url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {reference.label}
                </a>
              ))}
            </div>
          )}

          <div className="pylearn-cookie-links">
            <button
              type="button"
              onClick={() => setView(view === 'preferences' ? 'banner' : 'preferences')}
            >
              {view === 'preferences' ? 'Back' : 'Manage preferences'}
            </button>
            <button
              type="button"
              onClick={() => setView(view === 'policy' ? 'banner' : 'policy')}
            >
              {view === 'policy' ? 'Back to banner' : 'Cookie policy'}
            </button>
          </div>
        </section>
      )}
    </>
  )
}
