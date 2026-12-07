import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowRight, ChevronLeft, ChevronRight, Sparkles } from 'lucide-react'
import { LessonContent } from './LessonContent'
import { LessonTipCard } from './LessonTipCard'
import { LessonNavigation } from './LessonNavigation'
import { LessonAIAssistant } from './LessonAIAssistant'
import { PythonEditor } from './components/PythonEditor'
import { lessonExerciseApi, type LessonExercise, type LessonExerciseHint, type LessonExerciseSubmission, type LessonExerciseHistory } from './lessonExerciseApi'
import { learningApi, type Chapter, type Lesson, type PageBlock } from './learningApi'
import './LessonPage.css'
import SafeRichText from './SafeRichText'

function ContentBlock({ block }: { block: PageBlock }) {
  const rich = <SafeRichText value={block.content} />
  switch (block.block_type) {
    case 'heading': {
      const hasHeading = /<h[2-4]\\b/i.test(block.content)
      return hasHeading
        ? <div className="lesson-page__rich-heading">{rich}</div>
        : <h2 className="lesson-page__section-heading">{rich}</h2>
    }
    case 'paragraph': return <div className="lesson-page__rich-text">{rich}</div>
    case 'bullets':
    case 'numbered': {
      // Keep lists created with TipTap, including their inline formatting.
      if (/<(?:ul|ol|li)\b/i.test(block.content)) {
        return <div className="lesson-page__rich-text">{rich}</div>
      }

      // Older lessons may contain separate paragraphs instead of list items.
      const hasHtml = /<[a-z][\s\S]*>/i.test(block.content)
      const text = hasHtml
        ? Array.from(new DOMParser().parseFromString(block.content, 'text/html').body.querySelectorAll('p')).map((p) => p.textContent || '').join('\n')
        : block.content

      const lines = text
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean)

      const items = lines.map((line, index) => (
        <li key={index}>{line.replace(/^([-*]|\d+[.)])\s*/, '')}</li>
      ))

      return block.block_type === 'bullets' ? <ul>{items}</ul> : <ol>{items}</ol>
    }
    case 'code': return <pre className="lesson-page__code"><code>{block.content}</code></pre>
    case 'output': return <div className="lesson-page__output"><strong>Expected output</strong><pre>{block.content}</pre></div>
    case 'tip': return <aside className="lesson-page__callout lesson-page__callout--tip"><strong>Tip</strong>{rich}</aside>
    case 'note': return <aside className="lesson-page__callout"><strong>Note</strong>{rich}</aside>
    default: return <div className="lesson-page__rich-text">{rich}</div>
  }
}

export function LessonPage() {
  const { slug } = useParams<{ slug: string }>()
  const navigate = useNavigate()
  const [lesson, setLesson] = useState<Lesson | null>(null)
  const [chapters, setChapters] = useState<Chapter[]>([])
  const [searchParams, setSearchParams] = useSearchParams()
  const requestedPage = Number(searchParams.get('page') || '1')
  const pageIndex = Number.isInteger(requestedPage) && requestedPage > 0
    ? requestedPage - 1
    : 0

  function setPageIndex(index: number | ((current: number) => number)) {
    const nextIndex = typeof index === 'function' ? index(pageIndex) : index
    setSearchParams((current) => {
      const updated = new URLSearchParams(current)
      if (nextIndex === 0) updated.delete('page')
      else updated.set('page', String(nextIndex + 1))
      return updated
    })
  }
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [generatedExercise, setGeneratedExercise] = useState<LessonExercise | null>(null)
  const [generatingExercise, setGeneratingExercise] = useState(false)
  const [exerciseError, setExerciseError] = useState('')
  const [switchingVariant, setSwitchingVariant] = useState(false)
  const [saveStatus, setSaveStatus] = useState('')
  const [revealingHint, setRevealingHint] = useState(false)
  const [revealedHints, setRevealedHints] = useState<LessonExerciseHint[]>([])
  const [checkingAnswer, setCheckingAnswer] = useState(false)
  const [checkResult, setCheckResult] = useState<{ passed: boolean; message: string } | null>(null)
  const [checkedCode, setCheckedCode] = useState<string | null>(null)
  const checkedExerciseId = useRef<number | null>(null)
  const checkVersion = useRef(0)
  const [submittingAnswer, setSubmittingAnswer] = useState(false)
  const [submissionResult, setSubmissionResult] = useState<LessonExerciseSubmission | null>(null)
  const [loadingNextExercise, setLoadingNextExercise] = useState(false)
  const [exerciseHistory, setExerciseHistory] = useState<LessonExerciseHistory | null>(null)
  const [historyLoading, setHistoryLoading] = useState(false)
  const [historyError, setHistoryError] = useState('')
  const [showAttempts, setShowAttempts] = useState(false)
  const latestEditorCode = useRef<string | null>(null)
  const pendingCode = useRef<string | null>(null)
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const saveQueue = useRef<Promise<void>>(Promise.resolve())
  const exerciseRef = useRef<LessonExercise | null>(null)
  useEffect(() => {
    checkVersion.current += 1
    checkedExerciseId.current = null
    setCheckedCode(null)
    setCheckResult(null)
  }, [generatedExercise?.id, generatedExercise?.variant_number, slug])

  const slugRef = useRef(slug)
  slugRef.current = slug

  useEffect(() => {
    let active = true

    if (!slug) {
      Promise.resolve().then(() => {
        if (!active) return
        setLoading(false)
        setError('Lesson not found.')
      })
      return () => { active = false }
    }

    Promise.resolve().then(() => {
      if (!active) return
      setLoading(true)
      setError('')

      setGeneratedExercise(null)
      exerciseRef.current = null
      pendingCode.current = null
      latestEditorCode.current = null
      setExerciseHistory(null)
      setSubmissionResult(null)
      setRevealedHints([])
      setShowAttempts(false)
      setExerciseError('')
    })

    Promise.all([learningApi.lesson(slug), learningApi.chapters()])
      .then(([lessonData, chapterData]) => {
        if (!active) return
        setLesson(lessonData)
        setChapters(chapterData)
      })
      .catch((err: unknown) => {
        if (!active) return
        setLesson(null)
        setError(err instanceof Error ? err.message : 'Unable to load lesson.')
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [slug])

  useEffect(() => {
    if (!slug) return

    let active = true

    Promise.resolve().then(() => {
      if (!active) return
      setHistoryLoading(true)
      setHistoryError('')
    })

    async function restoreExercise() {
      try {
        const history = await lessonExerciseApi.history(slug!)
        if (!active) return

        setExerciseHistory(history)

        // A saved progress record means this slot was already opened.
        // Never generate a new exercise just because the page refreshed.
        const existingSlot = history.slots.find(
          (item) => item.slot === history.current_slot,
        )

        if (!existingSlot) return

        const exercise = await lessonExerciseApi.load(
          slug!,
          history.current_slot,
        )

        if (!active) return

        exerciseRef.current = exercise
        pendingCode.current = null
        latestEditorCode.current = null
        setGeneratedExercise(exercise)
        setRevealedHints([])
        setSaveStatus('')
      } catch (err) {
        if (!active) return
        setHistoryError(
          err instanceof Error
            ? err.message
            : 'Could not restore exercise progress.',
        )
      } finally {
        if (active) setHistoryLoading(false)
      }
    }

    void restoreExercise()

    return () => {
      active = false
    }
  }, [slug])

  async function refreshExerciseHistory() {
    if (!slug) return

    try {
      const history = await lessonExerciseApi.history(slug)
      setExerciseHistory(history)
      setHistoryError('')
    } catch (err) {
      setHistoryError(
        err instanceof Error
          ? err.message
          : 'Could not refresh exercise history.',
      )
    }
  }

  if (loading || (lesson && lesson.slug !== slug && !error)) {
    return <section className="lesson-page"><p role="status">Loading lesson...</p></section>
  }
  if (error || !lesson) {
    return <section className="lesson-page"><h1>Lesson unavailable</h1><p role="alert">{error || 'Lesson not found.'}</p><Link to="/lessons">Back to lessons</Link></section>
  }

  const chapterIndex = chapters.findIndex((chapter) => chapter.id === lesson.chapter)
  const chapter = chapters[chapterIndex]
  const lessons = chapter?.lessons ?? []
  const lessonIndex = lessons.findIndex((item) => item.id === lesson.id)
  const previous = lessonIndex > 0 ? lessons[lessonIndex - 1] : undefined
  const next = lessonIndex >= 0 ? lessons[lessonIndex + 1] : undefined
  const pages = [...(lesson.pages ?? [])].sort((a, b) => a.position - b.position || a.id - b.id)
  const activePage = pages[pageIndex]
  const hasPages = pages.length > 0

  async function handleGenerateLessonExercise() {
    if (generatingExercise || switchingVariant || !slug) return
    invalidateAnswerCheck()
    setGeneratingExercise(true)
    setExerciseError('')
    try {
      // Save the current answer before reloading the lesson exercise.
      await savePendingCode()
      // Continue the first incomplete slot. Variant changes stay
      // inside that slot and never unlock the next exercise.
      const history = await lessonExerciseApi.history(slug)
      setExerciseHistory(history)
      const result = await lessonExerciseApi.load(
        slug,
        history.current_slot,
      )
      exerciseRef.current = result
      pendingCode.current = null
      latestEditorCode.current = null
      setSubmissionResult(null)
      setRevealedHints([])
      setSaveStatus('')
      setGeneratedExercise(result)
    } catch (err) {
      setExerciseError(err instanceof Error ? err.message : 'Exercise generation failed.')
    } finally {
      setGeneratingExercise(false)
    }
  }

  function savePendingCode(): Promise<void> {
    if (saveTimer.current) {
      clearTimeout(saveTimer.current)
      saveTimer.current = null
    }

    const codeToSave = pendingCode.current
    const exercise = exerciseRef.current
    const currentSlug = slugRef.current

    // Completed exercises are read-only for autosave; submission already stored the code.
    if (exercise?.completed) {
      pendingCode.current = null
      setSaveStatus('')
      return Promise.resolve()
    }
    if (codeToSave === null || !exercise || !currentSlug) {
      return saveQueue.current
    }

    pendingCode.current = null

    const save = saveQueue.current.then(async () => {
      // A queued save may start after a successful submission.
      if (exerciseRef.current?.completed) return
      await lessonExerciseApi.saveCode(
        currentSlug,
        exercise.slot,
        exercise.id,
        codeToSave,
      )
    })

    saveQueue.current = save.catch(() => {})
    setSaveStatus('Saving...')

    return save.then(() => {
      if (pendingCode.current === null) {
        setSaveStatus('Saved')
      } else {
        setSaveStatus('Unsaved changes')
      }
    }).catch((error: unknown) => {
      if (pendingCode.current === null) {
        pendingCode.current = codeToSave
      }
      setSaveStatus('Save failed — retry required')
      throw error
    })
  }

  function invalidateAnswerCheck() {
    checkVersion.current += 1
    checkedExerciseId.current = null
    setCheckedCode(null)
    setCheckResult(null)
  }

  function handleExerciseCodeChange(updatedCode: string) {
    checkVersion.current += 1
    checkedExerciseId.current = null
    setCheckedCode(null)
    setCheckResult(null)
    if (exerciseRef.current?.completed) return
    // Keep the latest editor text independently of the autosave queue.
    latestEditorCode.current = updatedCode
    pendingCode.current = updatedCode
    setSaveStatus('Unsaved changes')

    if (saveTimer.current) clearTimeout(saveTimer.current)

    saveTimer.current = setTimeout(() => {
      void savePendingCode().catch(() => {
        setExerciseError('Unable to save your code. Please try again.')
      })
    }, 1000)
  }

  async function handleCheckAnswer() {
    if (!slug || !generatedExercise || generatedExercise.completed) return
    if (checkingAnswer || submittingAnswer || switchingVariant || revealingHint || loadingNextExercise) return

    const codeToCheck = latestEditorCode.current ??
      generatedExercise.saved_code ??
      generatedExercise.starter_code

    const version = ++checkVersion.current
    const exerciseId = generatedExercise.id

    setCheckingAnswer(true)
    setCheckResult(null)
    setCheckedCode(null)
    checkedExerciseId.current = null
    setExerciseError('')

    try {
      const result = await lessonExerciseApi.checkAnswer(
        slug,
        generatedExercise.slot,
        codeToCheck,
      )

      if (version !== checkVersion.current || exerciseRef.current?.id !== exerciseId) return

      setCheckResult(result)
      if (result.passed) {
        checkedExerciseId.current = exerciseId
        setCheckedCode(codeToCheck)
      }
    } catch (error) {
      if (version !== checkVersion.current) return
      setExerciseError(error instanceof Error ? error.message : 'Unable to check your answer.')
    } finally {
      if (version === checkVersion.current) {
        setCheckingAnswer(false)
      }
    }
  }

  async function handleSubmitAnswer() {
    if (!slug || !generatedExercise || submittingAnswer || switchingVariant) return
    if (generatedExercise.completed || revealingHint || loadingNextExercise) return

    const currentCode = latestEditorCode.current ??
      generatedExercise.saved_code ??
      generatedExercise.starter_code

    if (checkedExerciseId.current !== generatedExercise.id || checkedCode !== currentCode) {
      setExerciseError('Check your current answer before submitting.')
      return
    }

    setSubmittingAnswer(true)
    setExerciseError('')
    setSubmissionResult(null)

    try {
      // Read the latest Monaco code, even when autosave has cleared its queue.
      const currentCode = latestEditorCode.current ??
        generatedExercise.saved_code ??
        generatedExercise.starter_code

      const result = await lessonExerciseApi.submitAnswer(
        slug,
        generatedExercise.slot,
        currentCode,
      )

      setSubmissionResult(result)

      // Every submission, including an incorrect answer, is saved
      // by the backend and should appear in My Attempts.
      void refreshExerciseHistory()

      if (result.passed) {
        // Stop delayed saves before the backend marks this slot read-only.
        if (saveTimer.current) clearTimeout(saveTimer.current)
        saveTimer.current = null
        pendingCode.current = null
        if (exerciseRef.current) exerciseRef.current = {
          ...exerciseRef.current,
          completed: true,
          xp_awarded: result.xp_awarded,
        }
        setSaveStatus('')
        setGeneratedExercise((current) =>
          current
            ? { ...current, completed: true, xp_awarded: result.xp_awarded }
            : current,
        )
      }
    } catch (error) {
      setExerciseError(
        error instanceof Error ? error.message : 'Unable to submit your answer.',
      )
    } finally {
      setSubmittingAnswer(false)
    }
  }

  async function handlePracticeAgain() {
    invalidateAnswerCheck()
    if (!slug || loadingNextExercise || !exerciseHistory?.all_completed) return
    setLoadingNextExercise(true)
    setExerciseError('')
    try {
      await savePendingCode()
      await lessonExerciseApi.practiceAgain(slug)
      const history = await lessonExerciseApi.history(slug)
      setExerciseHistory(history)
      exerciseRef.current = null
      pendingCode.current = null
      latestEditorCode.current = null
      setGeneratedExercise(null)
      setSubmissionResult(null)
      setRevealedHints([])
      setSaveStatus('')
      // Do not generate until the learner requests the first question.
    } catch (error) {
      setExerciseError(error instanceof Error ? error.message : 'Could not start a new round.')
    } finally {
      setLoadingNextExercise(false)
    }
  }

  async function handleNextExercise() {
    invalidateAnswerCheck()
    if (!slug || !generatedExercise || loadingNextExercise) return
    if (!generatedExercise.completed || generatedExercise.slot >= 6) return

    setLoadingNextExercise(true)
    setExerciseError('')

    try {
      // The backend verifies that the previous exercise was completed
      // before allowing access to the next slot.
      const result = await lessonExerciseApi.load(
        slug,
        generatedExercise.slot + 1,
      )

      void refreshExerciseHistory()
      exerciseRef.current = result
      pendingCode.current = null
      latestEditorCode.current = null
      setGeneratedExercise(result)
      setSubmissionResult(null)
      setRevealedHints([])
      setSaveStatus('')
    } catch (error) {
      setExerciseError(
        error instanceof Error
          ? `Exercise ${generatedExercise.slot + 1} is not ready yet: ${error.message}`
          : 'Unable to prepare the next exercise. Please try again.',
      )
    } finally {
      setLoadingNextExercise(false)
    }
  }

  async function handleRevealHint() {
    if (!slug || !generatedExercise || revealingHint || switchingVariant) return
    if (generatedExercise.completed || generatedExercise.hint_level >= 3) return

    setRevealingHint(true)
    setExerciseError('')

    try {
      const result = await lessonExerciseApi.revealHint(
        slug,
        generatedExercise.slot,
      )

      // The server owns hint progression and the resulting XP ceiling.
      setGeneratedExercise((current) =>
        current ? { ...current, hint_level: result.hint_level } : current,
      )
      setRevealedHints((current) => [...current, result])
    } catch (error) {
      setExerciseError(
        error instanceof Error ? error.message : 'Unable to reveal hint.',
      )
    } finally {
      setRevealingHint(false)
    }
  }

  async function handleSwitchVariant(variant: number) {
    invalidateAnswerCheck()
    if (!slug || !generatedExercise || switchingVariant || generatingExercise) return
    if (generatedExercise.completed || variant === generatedExercise.variant_number) return

    setSwitchingVariant(true)
    setExerciseError('')

    try {
      await savePendingCode()
      const result = await lessonExerciseApi.switchVariant(
        slug,
        generatedExercise.slot,
        variant,
      )
      exerciseRef.current = result
      pendingCode.current = null
      latestEditorCode.current = null
      setSubmissionResult(null)
      setRevealedHints([])
      setSaveStatus('')
      setGeneratedExercise(result)
    } catch (err) {
      setExerciseError(
        err instanceof Error ? err.message : 'Unable to switch question.',
      )
    } finally {
      setSwitchingVariant(false)
    }
  }

  const showPractice = !hasPages || pageIndex === pages.length - 1

  return (
    <div className="lesson-page">
      <Link to="/lessons" className="lesson-page__back">All lessons</Link>
      <div className="lesson-page__heading">
        <span className="lesson-page__eyebrow">
          {chapterIndex >= 0 ? `CHAPTER ${String(chapterIndex + 1).padStart(2, '0')}` : lesson.chapter_title}
          {' / '}
          {lessonIndex >= 0 ? `LESSON ${String(lessonIndex + 1).padStart(2, '0')}` : 'LESSON'}
        </span>
        <h1>{lesson.title}</h1>
        {lesson.introduction && <p>{lesson.introduction}</p>}
      </div>

      {hasPages ? (
        <div className="lesson-page__workspace">
          <aside className="lesson-page__outline">
            <div className="lesson-page__outline-heading">
              <span className="lesson-page__eyebrow">LESSON CONTENT</span>
              <strong>{lesson.title}</strong>
              <span>{pages.length} pages</span>
            </div>

            <nav aria-label="Lesson pages" className="lesson-page__page-list">
              {pages.map((page, index) => (
                <button
                  key={page.id}
                  type="button"
                  className={`lesson-page__page-link ${index === pageIndex ? 'is-active' : ''}`}
                  aria-current={index === pageIndex ? 'step' : undefined}
                  onClick={() => setPageIndex(index)}
                >
                  <span>{String(index + 1).padStart(2, '0')}</span>
                  <span>{page.title || `Page ${index + 1}`}</span>
                </button>
              ))}
            </nav>

            <div className="lesson-page__outline-footer">
              <span>Page {pageIndex + 1} of {pages.length}</span>
              <div className="lesson-page__outline-progress">
                <span style={{ width: `${((pageIndex + 1) / pages.length) * 100}%` }} />
              </div>
            </div>
          </aside>

          <section aria-label="Lesson reading content" className="lesson-page__reader">
            {activePage && (
              <article key={activePage.id} className="lesson-page__article">
                <span className="lesson-page__eyebrow">
                  PAGE {pageIndex + 1} OF {pages.length}
                </span>
                <h2>{activePage.title}</h2>

                {[...activePage.blocks]
                  .sort((a, b) => a.position - b.position)
                  .map((block) => <ContentBlock key={block.id} block={block} />)}

                {activePage.blocks.length === 0 && (
                  <p>This page has no published content yet.</p>
                )}
              </article>
            )}

            <nav className="lesson-page__page-actions" aria-label="Page navigation">
              <button
                type="button"
                disabled={pageIndex === 0}
                onClick={() => setPageIndex((index) => Math.max(0, index - 1))}
              >
                <ChevronLeft size={17} /> Previous page
              </button>

              {pageIndex < pages.length - 1 ? (
                <button
                  type="button"
                  className="lesson-page__next-page"
                  onClick={() => setPageIndex((index) => index + 1)}
                >
                  Next page <ChevronRight size={17} />
                </button>
              ) : (
                <a className="lesson-page__next-page" href="#lesson-practice">
                  Coding practice <ArrowRight size={17} />
                </a>
              )}
            </nav>
          </section>
        </div>
      ) : (
        <>
          <LessonContent
            title={lesson.title}
            introduction={lesson.introduction}
            objectives={lesson.objectives}
            explanation={lesson.explanation}
            exampleCode={lesson.example_code}
            exampleExplanation={lesson.example_explanation}
          />
          {lesson.tip && (
            <LessonTipCard
              title={lesson.tip_title || 'Python tip'}
              tip={lesson.tip}
              example={lesson.tip_example}
            />
          )}
        </>
      )}

      {!generatedExercise && (
        <div id="lesson-ai-assistant">
          <LessonAIAssistant
            slug={slug || ''}
            pageId={hasPages ? pages[pageIndex]?.id : undefined}
          />
        </div>
      )}
      {showPractice && (<>
      {(
        <section id="lesson-practice" aria-label="Lesson coding exercise" style={{ marginTop: 28 }}>
          <div className="lesson-page__challenge">
            <span className="lesson-page__eyebrow">AI-ASSISTED PRACTICE</span>
            <h2>Apply what you learned</h2>
            <p>Solve six Python exercises based on this lesson. Run your code, submit your answer, and ask for a hint when needed.</p>
            {!generatedExercise && <div className="lesson-page__practice-actions">
              <button
                type="button"
                className="lesson-page__generate-button"
                onClick={() => void handleGenerateLessonExercise()}
                disabled={generatingExercise || switchingVariant}
              >
                <Sparkles size={18} />
                {generatingExercise
                  ? 'Preparing your exercise...'
                  : exerciseHistory?.all_completed
                    ? 'Review completed exercises'
                    : exerciseHistory?.slots.length
                      ? `Continue Exercise ${exerciseHistory.current_slot}`
                      : 'Generate AI Exercise'}
              </button>


            </div>}
            {exerciseError && <p role="alert">{exerciseError}</p>}
          </div>
          {generatedExercise ? (
            <div style={{ marginTop: 18 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, alignItems: 'center' }}>
                <h3>Exercise {generatedExercise.slot} of 6</h3>
                <div className="lesson-page__exercise-stats">
                  {generatedExercise.completed ? (
                    <strong>{generatedExercise.xp_awarded} XP earned</strong>
                  ) : (
                    <span>In progress</span>
                  )}
                </div>
              </div>

              <div style={{ marginBottom: 16 }}>
                <button
                  type="button"
                  className="lesson-page__another-question"
                  onClick={() => {
                    const nextVariant = generatedExercise.variant_number % 3 + 1
                    void handleSwitchVariant(nextVariant)
                  }}
                  disabled={
                    switchingVariant ||
                    generatingExercise ||
                    revealingHint ||
                    generatedExercise.completed
                  }
                >
                  {switchingVariant
                    ? 'Getting another question...'
                    : 'Get another question like this'}
                </button>
                <p style={{ fontSize: 13, opacity: 0.75 }}>
                  Try another question without losing your exercise progress.
                </p>
              </div>

              <section className="lesson-page__question-card" aria-label="Current coding challenge">
                <div className="lesson-page__question-heading">
                  <span className="lesson-page__question-label">
                    Coding challenge
                  </span>
                  <span className="lesson-page__question-number">
                    Exercise {generatedExercise.slot} of 6
                  </span>
                </div>

                <h3>{generatedExercise.title}</h3>

                <div className="lesson-page__question-instructions">
                  <strong>What you need to do</strong>
                  <p>{generatedExercise.instructions}</p>
                </div>
              </section>
              <PythonEditor
                key={`${generatedExercise.id}-${generatedExercise.variant_number}`}
                initialCode={generatedExercise.saved_code || generatedExercise.starter_code || '# Write your solution here\n'}
                onCodeChange={handleExerciseCodeChange}
                submitAction={!generatedExercise.completed && (
                  <>
                    <button
                      type="button"
                      className="python-workspace__submit"
                      onClick={() => void handleCheckAnswer()}
                      disabled={checkingAnswer || submittingAnswer || switchingVariant || revealingHint || generatingExercise || loadingNextExercise}
                    >
                      {checkingAnswer ? 'Checking...' : 'Check Answer'}
                    </button>
                    <button
                      type="button"
                      className="python-workspace__submit"
                      onClick={() => void handleSubmitAnswer()}
                      disabled={
                        checkingAnswer ||
                        submittingAnswer ||
                        switchingVariant ||
                        revealingHint ||
                        generatingExercise ||
                        loadingNextExercise ||
                        checkedExerciseId.current !== generatedExercise.id ||
                        checkedCode !== (latestEditorCode.current ?? generatedExercise.saved_code ?? generatedExercise.starter_code)
                      }
                    >
                      {submittingAnswer ? 'Submitting...' : 'Submit Answer'}
                    </button>
                  </>
                )}
                hintAction={!generatedExercise.completed && (
                  <button
                    type="button"
                    className="lesson-page__hint-button"
                    onClick={() => void handleRevealHint()}
                    disabled={revealingHint || switchingVariant || submittingAnswer || generatingExercise || loadingNextExercise || generatedExercise.hint_level >= 3}
                  >
                    {revealingHint
                      ? 'Loading hint...'
                      : generatedExercise.hint_level >= 3
                        ? 'All hints revealed'
                        : generatedExercise.hint_level === 2
                          ? 'Get Hint 3 · Full solution'
                          : `Get Hint ${generatedExercise.hint_level + 1}`}
                  </button>
                )}
              />
              <p role="status" style={{ fontSize: 12, opacity: 0.7 }}>
                {saveStatus}
              </p>
              <section
                aria-label="Exercise feedback and revealed hints"
                style={{
                  marginTop: 20,
                  padding: 18,
                  border: '1px solid #cbd5e1',
                  borderRadius: 12,
                  background: '#f8fafc',
                }}
              >
                <div style={{ marginBottom: 20 }}>

                  {checkResult && !generatedExercise.completed && (
                    <div
                      role="status"
                      aria-live="polite"
                      className={checkResult.passed
                        ? 'lesson-page__submission-result lesson-page__submission-result--passed'
                        : 'lesson-page__submission-result lesson-page__submission-result--failed'}
                      style={{ marginBottom: 12 }}
                    >
                      <strong>{checkResult.passed ? 'Answer verified' : 'Not correct yet'}</strong>
                      <p>{checkResult.message}</p>
                      {checkResult.passed && <p>No XP awarded yet. Submit your answer to complete the exercise.</p>}
                    </div>
                  )}
                  {submissionResult && (
                    <div role="status" aria-live="polite" className={submissionResult.passed ? 'lesson-page__submission-result lesson-page__submission-result--passed' : 'lesson-page__submission-result lesson-page__submission-result--failed'}>
                      <strong>
                        {submissionResult.passed
                          ? `Correct! +${submissionResult.xp_awarded} XP`
                          : 'Not correct yet'}
                      </strong>
                      <p style={{ whiteSpace: 'pre-wrap' }}>
                        {submissionResult.feedback}
                      </p>
                    </div>
                  )}
                </div>

                {generatedExercise.completed && generatedExercise.slot < 6 && (
                  <button
                    type="button"
                    onClick={() => void handleNextExercise()}
                    disabled={loadingNextExercise}
                    className="lesson-page__generate-button"
                    style={{ marginBottom: 16 }}
                  >
                    {loadingNextExercise
                      ? 'Loading next exercise...'
                      : `Next Exercise (${generatedExercise.slot + 1} of 6)`}
                  </button>
                )}

                {generatedExercise.completed && generatedExercise.slot === 6 && (
                  <p role="status">
                    All six exercises completed! Your results and XP are saved.
                  </p>
                )}
                {generatedExercise.completed && generatedExercise.slot === 6 && exerciseHistory?.all_completed && (
                  <button type="button" className="lesson-page__generate-button"
                    disabled={loadingNextExercise} onClick={() => void handlePracticeAgain()}>
                    {loadingNextExercise ? 'Starting new round...' : 'Practice again with new questions'}
                  </button>
                )}

                {revealedHints.length > 0 && <h3>Your revealed hints</h3>}
                {revealedHints.map((item) => (
                  <div key={item.hint_level} style={{ marginBottom: 12 }}>
                    <strong>
                      {item.hint_level === 3
                        ? 'Full solution'
                        : `Hint ${item.hint_level}`}
                    </strong>
                    <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>
                      {item.hint}
                    </pre>
                  </div>
                ))}

              </section>
              <section className="lesson-page__exercise-assistant" id="lesson-ai-assistant" aria-label="Exercise AI tutor">
                <LessonAIAssistant
                  slug={slug || ''}
                  exerciseId={generatedExercise.id}
                  exerciseTitle={generatedExercise.title}
                  exerciseInstructions={generatedExercise.instructions}
                  currentCode={latestEditorCode.current ?? generatedExercise.saved_code}
                />
              </section>
            </div>
          ) : (
            <div style={{ marginTop: 18 }}>
              <h3>Python playground</h3>
              <p>Experiment freely, or generate an AI challenge above.</p>
              <PythonEditor key={lesson.slug} initialCode={lesson.starter_code || lesson.example_code || '# Write your Python code here\n'} />
            </div>
          )}
        </section>
      )}
      <section className="lesson-page__attempts" aria-label="My exercise attempts">
        <div className="lesson-page__attempts-heading">
          <div>
            <span className="lesson-page__eyebrow">YOUR LEARNING RECORD</span>
            <h2>My Attempts</h2>
            <p>Review your submitted questions, code, feedback and earned XP.</p>
          </div>
          <button
            type="button"
            className="lesson-page__assistant-button"
            onClick={() => setShowAttempts((current) => !current)}
          >
            {showAttempts ? 'Hide Attempts' : 'View My Attempts'}
            {exerciseHistory ? ` (${exerciseHistory.attempts.length})` : ''}
          </button>
        </div>

        {historyLoading && <p role="status">Loading saved progress...</p>}
        {historyError && <p role="alert">{historyError}</p>}

        {exerciseHistory && (
          <div className="lesson-page__attempts-summary">
            <span>
              Completed exercises: {
                exerciseHistory.slots.filter((item) => item.completed).length
              } / 6
            </span>
            <span>
              Lesson XP: {
                exerciseHistory.slots.reduce(
                  (total, item) => total + item.xp_awarded,
                  0,
                )
              }
            </span>
            <span>Total account XP: {exerciseHistory.total_xp}</span>
          </div>
        )}

        {showAttempts && (
          <div className="lesson-page__attempts-list">
            {!exerciseHistory?.attempts.length ? (
              <p>No submissions yet. Submit an exercise to see it here.</p>
            ) : (
              exerciseHistory.attempts.map((attempt) => (
                <article
                  key={attempt.id}
                  className="lesson-page__attempt-card"
                >
                  <div className="lesson-page__attempt-meta">
                    <strong>
                      Exercise {attempt.slot}
                    </strong>
                    <span>
                      {attempt.passed ? 'Correct' : 'Needs improvement'}
                      {' · '}
                      +{attempt.xp_awarded} XP
                    </span>
                  </div>
                  <h3>{attempt.question_title}</h3>
                  <p>{attempt.instructions}</p>
                  <p className="lesson-page__attempt-date">
                    Submitted {new Date(attempt.submitted_at).toLocaleString()}
                  </p>
                  <pre className="lesson-page__attempt-code">
                    <code>{attempt.submitted_code}</code>
                  </pre>
                  <p><strong>Feedback:</strong> {attempt.feedback}</p>
                </article>
              ))
            )}
          </div>
        )}
      </section>
      <LessonNavigation
        chapterTitle={chapter?.title ?? lesson.chapter_title}
        lessonTitle={lesson.title}
        currentLesson={lessonIndex + 1}
        totalLessons={lessons.length}
        onPrevious={previous ? () => navigate(`/lessons/${previous.slug}`) : undefined}
        onNext={next ? () => navigate(`/lessons/${next.slug}`) : undefined}
      />
      </>)}
      {next && <p style={{ textAlign: 'right' }}><Link to={`/lessons/${next.slug}`}>Next lesson <ArrowRight size={14} /></Link></p>}
    </div>
  )
}
