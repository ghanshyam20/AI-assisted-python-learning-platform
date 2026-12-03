import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Award, BookOpen, CheckCircle2, ChevronRight, Clock3, Code2, RefreshCw } from 'lucide-react'
import { learningApi, type Lesson } from '../lessons/learningApi'
import { lessonExerciseApi, type LessonExerciseHistory } from '../lessons/lessonExerciseApi'
import './studentProgress.css'

type LessonRecord = { lesson: Lesson; history: LessonExerciseHistory }
type ProgressState = { records: LessonRecord[]; unavailable: number }

export function StudentProgressPage() {
  const [data, setData] = useState<ProgressState | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        const chapters = await learningApi.chapters()
        if (controller.signal.aborted) return
        const lessons = Array.from(new Map(chapters.flatMap(chapter => chapter.lessons).map(lesson => [lesson.slug, lesson])).values())
        // Read saved history only. Opening progress must never generate AI exercises.
        const results = await Promise.allSettled(lessons.map(lesson => lessonExerciseApi.history(lesson.slug)))
        if (!active) return
        const records = results.flatMap((result, index) => result.status === 'fulfilled' ? [{ lesson: lessons[index], history: result.value }] : [])
        const unavailable = results.filter(result => result.status === 'rejected').length
        setData({ records, unavailable })
      } catch {
        if (active) setError('Could not load your learning progress. Please try again.')
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => { active = false; controller.abort() }
  }, [revision])

  const summary = useMemo(() => {
    const records = data?.records ?? []
    const completed = records.reduce((sum, record) => sum + record.history.slots.filter(slot => slot.completed).length, 0)
    const xp = records.reduce((sum, record) => sum + record.history.slots.reduce((n, slot) => n + (slot.completed ? slot.xp_awarded : 0), 0), 0)
    const attempts = records.reduce((sum, record) => sum + record.history.attempts.length, 0)
    const started = records.filter(record => record.history.slots.length > 0 || record.history.attempts.length > 0).length
    const recent = records.flatMap(record => record.history.attempts.map(attempt => ({ ...attempt, slug: record.lesson.slug, lessonTitle: record.lesson.title })))
      .sort((a, b) => Date.parse(b.submitted_at) - Date.parse(a.submitted_at)).slice(0, 5)
    return { completed, xp, attempts, started, recent }
  }, [data])

  return (
    <section className="student-progress-page" aria-labelledby="student-progress-title">
      <header className="student-progress-heading">
        <div className="student-progress-heading-copy"><span className="student-progress-eyebrow"><span className="student-progress-eyebrow-dot" /> PYLEARN / LEARNING JOURNAL</span><h1 id="student-progress-title">Your progress, <em>in motion.</em></h1><p>A clear view of your Python journey. See what you have mastered and pick up right where you left off.</p></div>
        <button type="button" className="student-progress-refresh" onClick={() => setRevision(value => value + 1)} disabled={loading}><RefreshCw size={16} aria-hidden="true" /> Refresh</button>
      </header>
      {loading && <div className="student-progress-message" role="status">Loading your learning record…</div>}
      {error && <div className="student-progress-message" role="alert">{error} <button type="button" onClick={() => setRevision(value => value + 1)}>Try again</button></div>}
      {!loading && !error && data && <>
        {data.unavailable > 0 && <p className="student-progress-warning" role="status">Progress for {data.unavailable} {data.unavailable === 1 ? 'lesson' : 'lessons'} could not be loaded. The totals below cover available records only.</p>}
        <div className="student-progress-overview" aria-label="Learning overview">
          <div className="student-progress-overview-copy">
            <span className="student-progress-overview-kicker">YOUR LEARNING SNAPSHOT</span>
            <h2>{summary.completed > 0 ? 'Every exercise is progress.' : 'Your Python journey starts here.'}</h2>
            <p>{summary.completed > 0 ? `You have completed ${summary.completed} coding ${summary.completed === 1 ? 'exercise' : 'exercises'} across ${summary.started} ${summary.started === 1 ? 'lesson' : 'lessons'}. Keep building on that momentum.` : 'Start a lesson, solve a challenge, and your learning record will grow with you.'}</p>
            <Link to="/lessons" className="student-progress-overview-action">Explore lessons <ChevronRight size={16} aria-hidden="true" /></Link>
          </div>
          <div className="student-progress-overview-art" aria-hidden="true"><div className="student-progress-orbit student-progress-orbit-outer"/><div className="student-progress-orbit student-progress-orbit-inner"/><div className="student-progress-orbit-core"><Code2 size={37} strokeWidth={1.6}/></div><span className="student-progress-orbit-label student-progress-orbit-label-top">LEARN</span><span className="student-progress-orbit-label student-progress-orbit-label-bottom">BUILD</span></div>
        </div>
        <div className="student-progress-stats" aria-label="Learning totals">
          <Stat icon={<CheckCircle2 size={20}/>} label="Exercises completed" value={summary.completed} accent="blue" />
          <Stat icon={<Award size={20}/>} label="Lesson XP earned" value={summary.xp} accent="amber" />
          <Stat icon={<Code2 size={20}/>} label="Submissions" value={summary.attempts} accent="violet" />
          <Stat icon={<BookOpen size={20}/>} label="Lessons started" value={summary.started} accent="teal" />
        </div>
        <section className="student-progress-panel" aria-labelledby="lesson-progress-heading">
          <div className="student-progress-panel-title"><div><h2 id="lesson-progress-heading">Lesson progress</h2><p>Your learning path, one coding challenge at a time.</p></div><Link to="/lessons">Browse lessons <ChevronRight size={16}/></Link></div>
          {data.records.length === 0 && <div className="student-progress-empty">No published lessons are available yet.</div>}
          {data.records.length > 0 && summary.started === 0 && <p className="student-progress-empty">You haven't started any lesson exercises yet. Choose a lesson to begin.</p>}
          <div className="student-progress-lessons">
            {data.records.map(({ lesson, history }) => {
              const completed = history.slots.filter(slot => slot.completed).length
              const earned = history.slots.reduce((sum, slot) => sum + (slot.completed ? slot.xp_awarded : 0), 0)
              const percent = Math.round(completed / 6 * 100)
              return <article className="student-progress-lesson" key={lesson.slug}>
                <div className="student-progress-lesson-heading"><div className="student-progress-lesson-identity"><span className="student-progress-lesson-chapter">{lesson.chapter_title}</span><h3>{lesson.title}</h3></div><span className={completed === 6 ? 'student-progress-status is-complete' : 'student-progress-status'}>{completed === 6 ? 'Completed' : completed ? 'In progress' : 'Not started'}</span></div>
                <div className="student-progress-track-label"><span>{completed} of 6 exercises</span><strong>{percent}%</strong></div>
                <div className="student-progress-track" role="progressbar" aria-label={`${lesson.title} exercises completed`} aria-valuenow={completed} aria-valuemin={0} aria-valuemax={6}><div style={{ width: `${percent}%` }} /></div>
                <div className="student-progress-lesson-footer"><span><Award size={15}/> {earned} XP earned · {history.attempts.length} submissions</span><Link to={`/lessons/${encodeURIComponent(lesson.slug)}`}>{completed === 6 ? 'Review lesson' : completed ? 'Continue learning' : 'Start lesson'} <ChevronRight size={16}/></Link></div>
              </article>
            })}
          </div>
        </section>
        <section className="student-progress-panel" aria-labelledby="recent-activity-heading"><div className="student-progress-panel-title"><div><h2 id="recent-activity-heading">Recent submissions</h2><p>A timeline of the work you have put in.</p></div></div>
          {summary.recent.length === 0 ? <p className="student-progress-empty">Your submitted answers will appear here after you start practicing.</p> : <div className="student-progress-activity">{summary.recent.map(item => <Link className="student-progress-activity-row" to={`/lessons/${encodeURIComponent(item.slug)}`} key={`${item.slug}-${item.id}`}><span className={item.passed ? 'student-progress-activity-icon is-passed' : 'student-progress-activity-icon'}>{item.passed ? <CheckCircle2 size={18}/> : <Clock3 size={18}/>}</span><span className="student-progress-activity-description"><strong>{item.question_title}</strong><small>{item.lessonTitle} · Exercise {item.slot} · {item.passed ? 'Correct' : 'Needs another try'}</small></span><span className="student-progress-activity-right"><strong>{item.xp_awarded > 0 ? `+${item.xp_awarded} XP` : item.passed ? 'Completed' : '0 XP'}</strong><small>{Number.isNaN(Date.parse(item.submitted_at)) ? 'Saved attempt' : new Date(item.submitted_at).toLocaleDateString()}</small></span></Link>)}</div>}
        </section>
      </>}
    </section>
  )
}

function Stat({ icon, label, value, accent }: { icon: React.ReactNode; label: string; value: number; accent: string }) {
  return <div className={`student-progress-stat student-progress-stat--${accent}`}><div className="student-progress-stat-icon" aria-hidden="true">{icon}</div><span>{label}</span><strong>{value.toLocaleString()}</strong></div>
}
