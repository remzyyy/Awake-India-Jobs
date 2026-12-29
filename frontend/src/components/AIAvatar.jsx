import VoiceLanguage from './VoiceLanguage'
import { liveVoice } from './liveVoice'
import { portrait } from './portrait'
import { useEffect, useMemo, useRef, useState } from 'react'

import { feedbackSections } from './feedback.mjs'
import './guided-review.css'
export default function AIAvatar({ result, auto = false }) {
  const stage = useRef(null)
  const control = useRef(null)
  const [language, setLanguage] = useState(() => localStorage.getItem('liveLanguage') || 'auto')
  const [reading, setReading] = useState(false)
  const [resume, setResume] = useState(false)
  const initialLanguage = useRef(language)
  const [live, setLive] = useState(false)
  const [status, set] = useState('Loading presenter')
  const sections = useMemo(() => feedbackSections(result), [result])
  const [current, select] = useState(0)
  const section = sections[current] || sections[0]
  useEffect(() => {
    let head, hangup, closed = false
    const container = stage.current
    select(0)
    function stop() {
      hangup?.()
      hangup = null
      setReading(false)
      setResume(false)
      setLive(false)
      set('Ready')
    }
    function narrate(position, lang) {
      if (closed) return
      select(position)
      setResume(false)
      setReading(true)
      set('Connecting to Gemini')
      hangup = liveVoice(head, sections[position].text, lang, set, message => {
        if (closed) return
        hangup = null
        if (message === 'spoken' && position + 1 < sections.length) {
          narrate(position + 1, lang)
          return
        }
        setReading(false)
        setResume(message !== 'spoken')
        set(message === 'spoken' ? 'Feedback complete' : message)
      }, 'feedback')
    }
    async function init() {
      head = portrait(container)
      await head.load()
      if (closed) return
      head.mount()
      control.current = {
        narrate,
        pause() {
          stop()
          setResume(true)
          set('Feedback stopped')
        },
        review(position) {
          stop()
          select(position)
        },
        talk(review, language) {
          stop()
          setLive(true)
          set('Connecting')
          hangup = liveVoice(head, review, language, set, message => {
            hangup = null
            setLive(false)
            set(message)
          })
        },
        stop
      }
      set('Ready')
      if (auto) narrate(0, initialLanguage.current)
    }
    init().catch(e => { if (!closed) { set('Presenter unavailable'); console.warn(e) } })
    return () => {
      closed = true
      hangup?.()
      head?.dispose()
      control.current = null
      container.replaceChildren()
    }
  }, [sections, auto])
  const dialog = useRef(null)
  const presenter = useRef(null)
  const page = useRef(null)
  const q = section.question
  const last = sections.length - 1
  useEffect(() => {
    const modal = dialog.current
    if (!q) {
      modal.close()
      return
    }
    // Keep the active audio and canvas alive between review pages.
    const home = stage.current
    const canvas = home.querySelector('canvas')
    if (canvas) presenter.current.append(canvas)
    if (!modal.open) modal.showModal()
    modal.scrollTop = 0
    page.current?.focus({ preventScroll:true })
    return () => { if (canvas) home.append(canvas) }
  }, [q, current])

  function exitReview() {
    control.current?.stop()
    select(0)
  }
  const talk = <div style={{marginBlock:12}}>
    <VoiceLanguage language={language} setLanguage={setLanguage} live={live || reading} />
    {reading && <button className="btn sm" onClick={() => control.current.pause()}>Stop feedback</button>}
    {resume && <button className="btn sm" onClick={() => control.current.narrate(current, language)}>Resume feedback</button>}
    {reading && <div className="small muted">Automatic feedback - mic off</div>}
    <button className="btn sm secondary" disabled={!control.current} onClick={() =>
      live ? control.current.stop() : control.current.talk(section.text, language)}>
      {live ? 'End call' : 'Talk to AI'}
    </button>
    <div className="small muted" role="status">{status !== 'Ready' ? status : 'Gemini Live uses your mic and this feedback. Up to 10 min.'}</div>
  </div>
  return <>
    <section className="card feedback-home">
      <div ref={stage} className="feedback-face" aria-hidden="true" />
      <div>
        <h2>AI assessment evaluator</h2>
        {talk}
        <p>{sections[0].text}</p>
        {last > 0 && <div className="feedback-topics">
          {sections[0].topics.map(t => <button key={t.topic} disabled={!control.current}
            onClick={() => control.current.review(sections.findIndex(s => s.topic === t.topic))}>
            <strong>{t.topic}</strong> · {t.summary} {t.focus && <span>Review {t.focus}</span>} →
          </button>)}
        </div>}
      </div>
    </section>
    <dialog ref={dialog} className="feedback-screen" aria-label="Question feedback"
      onCancel={event => { event.preventDefault(); exitReview() }}>
      {q && <div className="feedback-wrap">
        <header>
          <strong>Assessment feedback</strong>
          <button onClick={exitReview}>Exit review ×</button>
        </header>
        <progress aria-label="Review progress" value={current} max={last} />
        <div className="feedback-layout">
          <aside>
            <div className="feedback-face" ref={presenter} aria-hidden="true" />
            {talk}
          </aside>
          <article key={current}>
            <small>Review {current} of {last} · {section.title}</small>
            {q.concept && q.concept !== q.topic && <div><strong>Concept</strong>{q.concept}</div>}
            <h2 ref={page} tabIndex={-1}>{q.text}</h2>
            <div className="feedback-missed"><strong>Your answer</strong>
              {q.your_answer == null ? 'Skipped' : q.options[q.your_answer]}
            </div>
            <div className="feedback-correct"><strong>Correct answer</strong>
              {q.options[q.correct_answer]}
            </div>
            {section.explanation && <><h3>Why this answer works</h3>{section.explanation}</>}
            <h3>{section.example ? 'Example' : 'Try it yourself'}</h3>
            {section.example || section.practice}
          </article>
        </div>
        <footer>
          <button onClick={() => current === 1 ? exitReview() : control.current.review(current - 1)}>
            {current === 1 ? 'Overview' : 'Previous'}
          </button>
          <button onClick={() => current === last ? exitReview() : control.current.review(current + 1)}>
            {current === last ? 'Finish review' : 'Next question'}
          </button>
        </footer>
      </div>}
    </dialog>
  </>
}


