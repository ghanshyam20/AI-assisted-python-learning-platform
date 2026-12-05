import { StudentProgressPage } from '../features/progress/StudentProgressPage'
import { PracticePage } from '../features/practice/PracticePage'
import { LessonsCatalog } from '../features/lessons/LessonsCatalog'
import '../features/dashboard/dashboard.css'
import { useEffect, useState } from 'react'
import { BookOpen, Code2, Flame, ArrowRight, TrendingUp, RotateCw, Sparkles, CheckCircle2 } from 'lucide-react'
import { learningApi, type Lesson } from '../features/lessons/learningApi'
import { lessonExerciseApi, type LessonExerciseHistory } from '../features/lessons/lessonExerciseApi'
import { getPracticeHistory, type PracticeHistory } from '../features/practice/practiceApi'
import { authApi } from '../lib/api'

import { Link } from 'react-router-dom'

type PageProps = {
  title: string
  description: string
}

function Page({ title, description }: PageProps) {
  return (
    <section className="page">
      <h1>{title}</h1>
      <p className="page-description">{description}</p>
      <div className="empty-state">
        <h2>Coming soon</h2>
        <p>This section is under development.</p>
        <Link to="/">Back to dashboard</Link>
      </div>
    </section>
  )
}

type DashboardLesson = {
  lesson: Lesson
  history: LessonExerciseHistory | null
}

type DashboardData = {
  lessons: DashboardLesson[]
  chapterCount: number
  practice: PracticeHistory | null
  unavailable: number
}

const DAILY_TARGET = 5

export function Dashboard() {
  const [firstName, setFirstName] = useState('')
  const [data, setData] = useState<DashboardData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const [aiTip, setAiTip] = useState('')
  const [tipLoading, setTipLoading] = useState(false)
  const [tipError, setTipError] = useState(false)
  const [tipRevision, setTipRevision] = useState(0)

  useEffect(() => {
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        const [studentResult, chaptersResult] = await Promise.allSettled([
          authApi.me(), learningApi.chapters(),
        ])
        if (!active) return
        if (studentResult.status === 'fulfilled') setFirstName(studentResult.value.first_name)
        if (chaptersResult.status === 'rejected') throw new Error('Lessons could not be loaded.')
        const chapters = [...chaptersResult.value].sort((a, b) => a.position - b.position)
        const lessons = chapters.flatMap(chapter =>
          [...chapter.lessons].sort((a, b) => a.position - b.position),
        )
        const results = await Promise.allSettled([
          ...lessons.map(lesson => lessonExerciseApi.history(lesson.slug)),
          getPracticeHistory(),
        ])
        if (!active) return
        const histories = results.slice(0, lessons.length)
        const practiceResult = results[lessons.length] as PromiseSettledResult<PracticeHistory>
        setData({
          chapterCount: chapters.length,
          lessons: lessons.map((lesson, index) => ({
            lesson,
            history: histories[index]?.status === 'fulfilled'
              ? histories[index].value as LessonExerciseHistory : null,
          })),
          unavailable: histories.filter(result => result.status === 'rejected').length,
          practice: practiceResult.status === 'fulfilled' ? practiceResult.value : null,
        })
      } catch {
        if (active) setError('Could not load your dashboard. Please try again.')
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => { active = false }
  }, [revision])

  const lessons = data?.lessons ?? []
  const available = lessons.filter(item => item.history !== null)
  const attempts = available.flatMap(item => item.history!.attempts)
  const lessonXp = attempts.reduce((sum, attempt) => sum + attempt.xp_awarded, 0)
  const practiceXp = data?.practice?.practice_xp ?? 0
  const completedLessons = available.reduce(
    (sum, item) => sum + item.history!.slots.filter(slot => slot.completed).length, 0,
  )
  const completed = completedLessons + (data?.practice?.completed_exercises ?? 0)
  const next = available.find(item => !item.history!.all_completed)
    ?? (data?.unavailable ? undefined : lessons[0])
  const lessonDone = next?.history?.slots.filter(slot => slot.completed).length ?? 0
  const lessonProgress = Math.min(100, Math.round(lessonDone / 6 * 100))
  const today = new Date().toDateString()
  const todayLessonKeys = new Set(available.flatMap(item =>
    item.history!.attempts
      .filter(attempt => attempt.passed && new Date(attempt.submitted_at).toDateString() === today)
      .map(attempt => `${item.lesson.id}:${attempt.slot}:${attempt.round}`),
  ))
  const todayPractice = data?.practice?.exercises.filter(exercise =>
    exercise.attempts.some(attempt =>
      attempt.passed && new Date(attempt.submitted_at).toDateString() === today,
    ),
  ).length ?? 0
  const todayCompleted = todayLessonKeys.size + todayPractice
  const goalReached = Math.min(DAILY_TARGET, todayCompleted)
  const tip = next?.lesson.tip?.trim() || next?.lesson.tip_example?.trim()
    || 'Write a small Python example to check what you learned.'

  const tipSlug = next?.lesson.slug ?? ''
  useEffect(() => {
    if (!tipSlug || !next?.history) {
      setAiTip('')
      setTipLoading(false)
      return
    }
    let active = true
    const controller = new AbortController()
    async function loadTip() {
      setTipLoading(true)
      setTipError(false)
      setAiTip('')
      try {
        const cookie = document.cookie.split('; ').find(item => item.startsWith('csrftoken='))
        const csrf = cookie ? decodeURIComponent(cookie.slice('csrftoken='.length)) : ''
        const response = await fetch(`/api/learning/lessons/${encodeURIComponent(tipSlug)}/ai/`, {
          method: 'POST',
          credentials: 'include',
          signal: controller.signal,
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
          body: JSON.stringify({
            action: 'dashboard_tip',
            question: String(lessonDone),
            refresh: tipRevision > 0,
          }),
        })
        if (!response.ok) throw new Error('Tip unavailable')
        const result: { answer?: string } = await response.json()
        if (!result.answer?.trim()) throw new Error('Empty tip')
        if (active) setAiTip(result.answer.trim())
      } catch {
        if (active) setTipError(true)
      } finally {
        if (active) setTipLoading(false)
      }
    }
    void loadTip()
    return () => { active = false; controller.abort() }
  }, [tipSlug, lessonDone, tipRevision, next?.history])

  return (
    <section className="page student-dashboard">
      <header className="dash-v2-welcome">
        <div>
          <span className="dash-v2-eyebrow">YOUR LEARNING SPACE</span>
          <h1>{firstName ? `Welcome back, ${firstName}!` : 'Your Python workspace'}</h1>
          <p>Ready to make some progress today?</p>
        </div>
        <span className="dash-v2-brand" aria-hidden="true"><Code2 size={26} /></span>
      </header>

      {loading && <p className="dash-v2-status" role="status">Loading your workspace...</p>}
      {error && <div className="dash-v2-error" role="alert">
        {error}
        <button type="button" onClick={() => setRevision(value => value + 1)}>
          <RotateCw size={15} /> Try again
        </button>
      </div>}

      {data && <>
        <div className="dash-v2-main">
          <section className="dash-v2-learning">
            <div className="dash-v2-learning-top">
              <span>CONTINUE LEARNING</span>
              <BookOpen size={19} aria-hidden="true" />
            </div>
            <div className="dash-v2-learning-body">
              <p className="dash-v2-chapter">{next?.lesson.chapter_title || 'YOUR PYTHON LEARNING PATH'}</p>
              <h2>{next?.lesson.title || 'Explore your Python lessons'}</h2>
              <p>{next ? `${lessonDone} of 6 coding exercises completed` : `${data.chapterCount} chapters available to explore`}</p>
            </div>
            {next && <div className="dash-v2-lesson-progress">
              <div><span>Lesson progress</span><strong>{lessonDone}/6</strong></div>
              <div className="dash-v2-track"><span style={{ width: `${lessonProgress}%` }} /></div>
            </div>}
            <Link className="dash-v2-primary" to={next ? `/lessons/${encodeURIComponent(next.lesson.slug)}` : '/lessons'}>
              {next ? 'Continue lesson' : 'Browse lessons'} <ArrowRight size={17} />
            </Link>
          </section>

          <section className="dash-v2-goal">
            <div className="dash-v2-goal-top"><span className="dash-v2-flame"><Flame size={19} /></span><h2>Today's goal</h2></div>
            <div className="dash-v2-goal-number">{goalReached}<span> / {DAILY_TARGET}</span>{todayCompleted >= DAILY_TARGET && <CheckCircle2 size={21} aria-label="Goal reached" />}</div>
            <p className="dash-v2-goal-message">{todayCompleted >= DAILY_TARGET ? 'Goal reached! Great work today.' : `${DAILY_TARGET - todayCompleted} more exercises to reach your goal.`}</p>
            <div className="dash-v2-goal-track" role="progressbar" aria-label="Daily exercise goal" aria-valuemin={0} aria-valuemax={DAILY_TARGET} aria-valuenow={goalReached}>
              <span style={{ width: `${goalReached / DAILY_TARGET * 100}%` }} />
            </div>
            <p className="dash-v2-goal-detail">{todayCompleted} exercises completed today</p>
            <Link className="dash-v2-secondary" to="/practice">Practice Python <ArrowRight size={16} /></Link>
          </section>
        </div>

        <section className="dash-v2-tip dash-ai-tip" aria-label="Python learning tip">
          <div className="dash-v2-tip-icon"><Sparkles size={21} /></div>
          <div className="dash-v2-tip-content">
            <div className="dash-v2-tip-heading">
              <h2>One idea for your next step</h2>
              <span>{aiTip ? 'PYLEARN AI' : 'LESSON TIP'}</span>
            </div>
            <p aria-live="polite">{tipLoading ? 'Thinking of a tip for your lesson…' : aiTip || tip}</p>
            {next && <small>{tipError ? 'AI is unavailable — showing your lesson tip' : `Based on ${next.lesson.title}`}</small>}
          </div>
          <button type="button" className="dash-ai-tip-refresh" onClick={() => setTipRevision(value => value + 1)} disabled={tipLoading || !next?.history}>
            <RotateCw size={15} /> New tip
          </button>
        </section>

        <div className="dash-v2-actions-title"><h2>What would you like to do?</h2><p>Choose your next step.</p></div>
        <div className="dash-v2-actions">
          {[
            { title: 'Lessons', description: 'Learn Python concepts', to: '/lessons', icon: BookOpen },
            { title: 'Practice', description: 'Write and run Python', to: '/practice', icon: Code2 },
            { title: 'My Progress', description: 'Review your activity', to: '/progress', icon: TrendingUp },
          ].map(({ title, description, to, icon: Icon }) => <Link className="dash-v2-action" key={to} to={to}>
            <span className="dash-v2-action-icon"><Icon size={20} /></span>
            <strong>{title}</strong>
            <small>{description}</small>
          </Link>)}
        </div>

        <footer className="dash-v2-footer">
          <span>Your learning so far</span>
          <strong>{(lessonXp + practiceXp).toLocaleString()} XP</strong>
          <strong>{completed} completed</strong>
        </footer>
        {(data.unavailable > 0 || !data.practice) && <p className="dash-v2-status">Some activity is unavailable, so totals may be incomplete.</p>}
      </>}
    </section>
  )
}

export function Lessons() {
  return <LessonsCatalog />
}

export function Practice() {
  return <PracticePage />
}

export function Progress() {
  return <StudentProgressPage />
}

export function Login() {
  return (
    <Page
      title="Sign In"
      description="Student authentication will be available here."
    />
  )
}

export function Register() {
  return (
    <Page
      title="Create Account"
      description="Student registration will be available here."
    />
  )
}

export function NotFound() {
  return (
    <Page
      title="Page Not Found"
      description="The page you requested does not exist."
    />
  )
}
