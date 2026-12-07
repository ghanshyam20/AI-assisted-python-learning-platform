import { useEffect, useState, useRef} from 'react'
import { Brain, Bug, Code2, Lightbulb, MessageCircle, Sparkles, Terminal, LoaderCircle, BookOpen, Globe2, FlaskConical } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { LessonQuiz } from './LessonQuiz'
import './LessonAIAssistant.css'

type ChatMessage = { id?: number; role: 'user' | 'assistant'; content: string }

type Action = 'explain' | 'tutor' | 'examples' | 'quiz' | 'explain_code' | 'debug'
const actions: { id: Action; title: string; description: string; icon: typeof Sparkles }[] = [
  { id: 'explain', title: 'Explain simply', description: 'Understand the concept', icon: Lightbulb },
  { id: 'tutor', title: 'Ask AI Tutor', description: 'Chat about any Python topic', icon: MessageCircle },
  { id: 'examples', title: 'Generate examples', description: 'Explore more Python code', icon: Code2 },
  { id: 'quiz', title: 'Quiz me', description: 'Test your knowledge', icon: Brain },
  { id: 'explain_code', title: 'Explain my code', description: 'Understand every line', icon: Terminal },
  { id: 'debug', title: 'Debug with AI', description: 'Find and fix mistakes', icon: Bug },
]

const explanationSections = [
  { title: 'What your code does', icon: BookOpen, style: 'overview' },
  { title: 'How your code works', icon: Code2, style: 'steps' },
  { title: 'Real-life connection', icon: Globe2, style: 'real-life' },
  { title: 'Expected behavior and edge cases', icon: FlaskConical, style: 'behavior' },
  { title: 'What you learned', icon: Lightbulb, style: 'takeaway' },
]

function splitCodeExplanation(answer: string) {
  const sections: { title: string; content: string; style: string; icon: typeof Code2 }[] = []
  const lines = answer.split(/\r?\n/)
  let current: (typeof sections)[number] | null = null
  let content: string[] = []
  let codeFence = false

  const saveSection = () => {
    if (current) {
      sections.push({ ...current, content: content.join('\n').trim() })
    }
    content = []
  }

  for (const line of lines) {
    if (/^\s*```/.test(line)) {
      codeFence = !codeFence
      if (current) content.push(line)
      continue
    }

    if (!codeFence) {
      const heading = line.trim()
        .replace(/^#{1,6}\s*/, '')
        .replace(/^\*\*(.*?)\*\*:?$/, '$1')
        .replace(/^[0-9]+[.)]\s*/, '')
        .replace(/:$/, '')
        .trim()
        .toLowerCase()

      const definition = explanationSections.find(
        section => section.title.toLowerCase() === heading
      )

      if (definition) {
        saveSection()
        current = { ...definition, content: '' }
        continue
      }
    }

    if (current) content.push(line)
  }

  saveSection()

  if (sections.length === 0) return null

  return sections
}

function csrfToken() {
  const cookie = document.cookie.split('; ').find(item => item.startsWith('csrftoken='))
  return cookie ? decodeURIComponent(cookie.slice('csrftoken='.length)) : ''
}

export function LessonAIAssistant({
  slug, pageId, exerciseId, exerciseTitle, exerciseInstructions, currentCode,
}: {
  slug: string
  pageId?: number
  exerciseId?: number
  exerciseTitle?: string
  exerciseInstructions?: string
  currentCode?: string
}) {
  const [action, setAction] = useState<Action>('explain')
  const [question, setQuestion] = useState('')
  const [code, setCode] = useState('')
  const [answer, setAnswer] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [chat, setChat] = useState<ChatMessage[]>([])
  const chatScrollRef = useRef<HTMLDivElement>(null)

  const [chatLoading, setChatLoading] = useState(false)
  useEffect(() => {
    if (action !== 'tutor' || chatLoading) return
    const panel = chatScrollRef.current
    if (panel) panel.scrollTop = panel.scrollHeight
  }, [action, chatLoading, chat])
  useEffect(() => {
    let active = true
    // Clear the previous conversation when the lesson changes.
    Promise.resolve().then(() => {
      if (!active) return
      setChat([])
      setChatLoading(true)
    })
    fetch(`/api/learning/lessons/${encodeURIComponent(slug)}/ai/`, { credentials: 'include' })
      .then(async response => { if (!response.ok) throw new Error('Chat history unavailable'); return response.json() })
      .then((data: { messages?: ChatMessage[] }) => { if (active) setChat(data.messages || []) })
      .catch(() => { if (active) setError('Could not load previous chat messages.') })
      .finally(() => { if (active) setChatLoading(false) })
    return () => { active = false }
  }, [slug])
  useEffect(() => {
    // Reset the input when the lesson or exercise changes.
    Promise.resolve().then(() => {
      setAnswer('')
      setError('')
      setQuestion('')
      setCode('')
    })
  }, [slug, pageId, exerciseId])

  async function run(selected: Action) {
    if (loading) return
    setAction(selected)
    setAnswer('')
    setError('')
    if (selected === 'tutor' && !question.trim()) { setError('Write your question first.'); return }
    if ((selected === 'debug' || selected === 'explain_code') && !(exerciseId ? currentCode : code)?.trim()) {
      setError('Write some Python code first.')
      return
    }
    setLoading(true)
    try {
      const response = await fetch(`/api/learning/lessons/${encodeURIComponent(slug)}/ai/`, {
        method: 'POST', credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
        body: JSON.stringify({
          action: selected,
          ...(pageId ? { page_id: pageId } : {}),
          ...(exerciseId ? { exercise_id: exerciseId } : {}),
          question,
          code: exerciseId ? (currentCode || '') : code,
        }),
      })
      const data: { answer?: string; detail?: string; question?: string[]; code?: string[] } = await response.json()
      if (!response.ok) throw new Error(data.detail || data.question?.[0] || data.code?.[0] || `AI request failed (${response.status})`)
      if (selected === 'tutor') {
        setChat(previous => [...previous,
          { role: 'user', content: question.trim() },
          { role: 'assistant', content: data.answer || 'No answer returned.' },
        ])
        setQuestion('')
      } else setAnswer(data.answer || 'No answer returned.')
    } catch (err) { setError(err instanceof Error ? err.message : 'AI request failed.') }
    finally { setLoading(false) }
  }

  return <section className="pylearn-ai" aria-label="AI learning assistant">
    <div className="pylearn-ai__heading"><span className="pylearn-ai__symbol"><Sparkles size={20}/></span><div><h2>Learn with AI</h2><p>{exerciseId
      ? `Help with: ${exerciseTitle || 'Current exercise'}`
      : 'Personalized assistance for this lesson page'}</p></div></div>
    <div className="pylearn-ai__grid">{actions.map(item => {
      const Icon = item.icon
      return <button key={item.id} type="button" className={`pylearn-ai__action ${action === item.id ? 'is-active' : ''}`} onClick={() => {
        if (loading) return

        // Tutor needs a question; code tools need Python code.
        // Quiz already starts when its panel is selected.
        const needsInput =
          item.id === 'tutor' ||
          item.id === 'quiz' ||
          ((item.id === 'debug' || item.id === 'explain_code') &&
            !(exerciseId ? currentCode : code)?.trim())

        if (needsInput) {
          setAction(item.id)
          setAnswer('')
          setError('')
          return
        }

        // Reuse the same working action as the Run button.
        void run(item.id)
      }} aria-pressed={action === item.id}>
        <span className="pylearn-ai__action-icon"><Icon size={20} strokeWidth={2}/></span>
        <span className="pylearn-ai__action-copy"><strong>{item.title}</strong><small>{item.description}</small></span>
        <span className="pylearn-ai__action-arrow" aria-hidden="true">›</span>
      </button>
    })}</div>
    {exerciseId && exerciseInstructions && (
      <section className="pylearn-ai__exercise-context" aria-label="Current exercise question">
        <div className="pylearn-ai__context-heading">
          <Code2 size={17} />
          <strong>Current coding question</strong>
        </div>
        {exerciseTitle && <h3>{exerciseTitle}</h3>}
        <p>{exerciseInstructions}</p>
      </section>
    )}
    {action === 'tutor' && <div className="pylearn-ai__tutor-compose">
      <label className="pylearn-ai__field" htmlFor="pylearn-tutor-question">Your question</label>
      <div className="pylearn-ai__tutor-input-row">
        <textarea
          id="pylearn-tutor-question"
          value={question}
          onChange={event => setQuestion(event.target.value)}
          maxLength={2000}
          placeholder="Ask anything about Python, or follow up on our conversation..."
          rows={3}
        />
        <button
          type="button"
          className="pylearn-ai__send"
          onClick={() => void run('tutor')}
          disabled={loading || chatLoading || !question.trim()}
          aria-label="Send question to AI Tutor"
          title="Send question"
        >
          <span aria-hidden="true">➤</span>
        </button>
      </div>
    </div>}
    {(action === 'explain_code' || action === 'debug') && !exerciseId && <label className="pylearn-ai__field">Your Python code<textarea value={code} onChange={event => setCode(event.target.value)} maxLength={6000} placeholder={'name = "Python"\nprint(name)'} rows={7} spellCheck={false}/></label>}
    {action === 'tutor' && <div ref={chatScrollRef} className="pylearn-ai__chat" aria-label="Python tutor conversation">
      {chatLoading && <p className="pylearn-ai__chat-empty">Loading your conversation...</p>}
      {!chatLoading && chat.length === 0 && <p className="pylearn-ai__chat-empty">Ask me about Python syntax, errors, functions, projects, or this exercise.</p>}
      {chat.map((message, index) => <div key={message.id ?? index} className={`pylearn-ai__bubble pylearn-ai__bubble--${message.role}`}>
        <strong>{message.role === 'user' ? 'You' : 'PyLearn Tutor'}</strong>
        {message.role === 'assistant' ? (
          <div className="pylearn-ai__chat-markdown">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                code({ className, children, ...props }) {
                  const value = String(children).replace(/\\n$/, '')
                  const isBlock = Boolean(className?.includes('language-') || value.includes('\\n'))

                  if (!isBlock) return <code {...props}>{children}</code>

                  const language = className?.replace('language-', '') || 'Code'

                  return (
                    <div className="pylearn-ai__chat-code">
                      <div className="pylearn-ai__chat-code-heading">
                        <span><Code2 size={15} /> {language}</span>
                        <button
                          type="button"
                          onClick={() => void navigator.clipboard.writeText(value)}
                        >
                          Copy
                        </button>
                      </div>
                      <pre><code>{value}</code></pre>
                    </div>
                  )
                },
              }}
            >
              {message.content}
            </ReactMarkdown>
          </div>
        ) : <p>{message.content}</p>}
      </div>)}
    </div>}
    {action === 'quiz' && <LessonQuiz key={slug} slug={slug} />}
    {action !== 'quiz' && <button type="button" className="pylearn-ai__run" disabled={loading} onClick={() => void run(action)}>{loading ? <LoaderCircle size={16} className="pylearn-ai__spin"/> : <Sparkles size={16}/>} {loading ? 'Thinking...' : `Run ${actions.find(item => item.id === action)?.title}`}</button>}
    {error && <p className="pylearn-ai__error" role="alert">{error}</p>}
    {action !== 'tutor' && answer && <div className="pylearn-ai__answer" role="status">
      <div className="pylearn-ai__answer-heading"><Sparkles size={17} /><strong>{actions.find(item => item.id === action)?.title}</strong><span>AI tutor</span></div>
      <div className="pylearn-ai__answer-content pylearn-ai__chat-markdown">
        {action === 'explain_code' && splitCodeExplanation(answer) ? (
          <div className="pylearn-ai__explanation-grid">
            {splitCodeExplanation(answer)?.map((section, index) => {
              const Icon = section.icon
              return (
                <section
                  key={section.style}
                  className={`pylearn-ai__explanation-card pylearn-ai__explanation-card--${section.style}`}
                >
                  <div className="pylearn-ai__explanation-heading">
                    <span className="pylearn-ai__explanation-icon">
                      <Icon size={20} />
                    </span>
                    <div>
                      <small>SECTION {String(index + 1).padStart(2, '0')}</small>
                      <h3>{section.title}</h3>
                    </div>
                  </div>
                  <div className="pylearn-ai__explanation-body">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {section.content}
                    </ReactMarkdown>
                  </div>
                </section>
              )
            })}
          </div>
        ) : (
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            components={{
              code({ className, children, ...props }) {
                const value = String(children).replace(/\\n$/, '')
                const isBlock = Boolean(className?.includes('language-') || value.includes('\\n'))

                if (!isBlock) return <code {...props}>{children}</code>

                const language = className?.replace('language-', '') || 'Code'

                return (
                  <div className="pylearn-ai__chat-code">
                    <div className="pylearn-ai__chat-code-heading">
                      <span><Code2 size={15} /> {language}</span>
                      <button
                        type="button"
                        onClick={() => void navigator.clipboard.writeText(value)}
                      >
                        Copy
                      </button>
                    </div>
                    <pre><code>{value}</code></pre>
                  </div>
                )
              },
            }}
          >
            {answer}
          </ReactMarkdown>
        )}
      </div>
      <div className="pylearn-ai__answer-footer"><Lightbulb size={14}/><span>AI can make mistakes. Run and verify code before relying on it.</span></div>
    </div>}
  </section>
}
