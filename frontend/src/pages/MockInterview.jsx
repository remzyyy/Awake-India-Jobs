import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, toast, useAuth, useFetch } from '../api'
import { Empty, ErrorBox, Skeleton, fmtDate } from '../components/ui'
import VoiceLanguage from '../components/VoiceLanguage'
import { liveVoice } from '../components/liveVoice'
import { portrait } from '../components/portrait'
import './mockinterview.css'

const SR = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null
const LEVELS = [['fresher', 'Fresher (0-1 yrs)'], ['junior', 'Junior (1-3 yrs)'], ['mid', 'Mid-level (3-6 yrs)'], ['senior', 'Senior (6+ yrs)']]
const KINDS = [['mixed', 'Mixed (technical + HR)'], ['technical', 'Technical only'], ['hr', 'HR / behavioral only']]
const ANSWER_SECONDS = 120
const tone = (s) => (s >= 7 ? 'ok' : s >= 4 ? 'warn' : 'bad')
const mmss = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
const WHY = {
  tab_switch: 'You switched to another tab or app',
  window_blur: 'The interview window lost focus',
  fullscreen_exit: 'You left fullscreen',
  camera_off: 'Your camera was off or covered',
  no_face: 'Your face was not visible',
  multiple_faces: 'More than one face was seen',
  paste: 'Pasting is not allowed',
  looking_away: 'You looked away from the screen',
}

function Feedback({ f }) {
  return (
    <div className="mi-fb">
      <div className="spread"><strong>Feedback</strong><span className={`chip ${tone(f.score)}`}>{f.score}/10</span></div>
      {f.strengths?.length > 0 && <><div className="small muted">What worked</div><ul>{f.strengths.map((s) => <li key={s}>{s}</li>)}</ul></>}
      {f.improvements?.length > 0 && <><div className="small muted">Improve</div><ul>{f.improvements.map((s) => <li key={s}>{s}</li>)}</ul></>}
      {f.tip && <p className="small"><strong>Tip:</strong> {f.tip}</p>}
    </div>
  )
}

/* ---------------- Setup + history ---------------- */
export function MockInterviews() {
  const nav = useNavigate()
  const [sp] = useSearchParams()
  const jobId = sp.get('job') || ''
  const sug = useFetch('/mock-interviews/suggestions')
  const hist = useFetch('/mock-interviews')
  const [f, setF] = useState({ role: '', level: 'junior', kind: 'mixed', count: 5 })
  const [busy, setBusy] = useState(false)
  const job = useFetch(jobId ? `/jobs/${jobId}` : '/mock-interviews/suggestions')

  useEffect(() => { if (jobId && job.data?.title && !f.role) setF((x) => ({ ...x, role: job.data.title })) }, [job.data]) // eslint-disable-line

  async function start(e) {
    e.preventDefault()
    setBusy(true)
    try {
      const r = await api('/mock-interviews', { method: 'POST', body: { ...f, count: Number(f.count), job_id: jobId ? Number(jobId) : null } })
      if (r.resumed) toast('You already have this interview open. Continuing it.')
      nav(`/mock-interview/${r.id}`)
    } catch (err) { toast(err.message) } finally { setBusy(false) }
  }
  async function remove(id) {
    if (!window.confirm('Delete this mock interview?')) return
    try { await api(`/mock-interviews/${id}`, { method: 'DELETE' }); hist.reload() } catch (err) { toast(err.message) }
  }

  return (
    <div className="mi">
      <h1>AI mock interview</h1>
      <p className="muted">A live interview with an AI interviewer. It asks questions from your resume, you answer on camera, and you get a scored report at the end.</p>
      {sug.data && (sug.data.resume
        ? <div className="alert ok">Questions will be based on your latest resume: <strong>{sug.data.resume.filename}</strong>.</div>
        : <div className="alert warn">No resume found. Questions will use your profile skills only. <Link to="/profile">Upload your resume</Link> for questions about your own projects and experience.</div>)}
      <form className="card" onSubmit={start}>
        <h3>Start an interview</h3>
        {jobId && job.data?.title && <div className="alert ok">Questions will also use <strong>{job.data.title}</strong>{job.data.company?.name ? ` at ${job.data.company.name}` : ''}.</div>}
        <label htmlFor="mi-role">Role you are preparing for</label>
        <input id="mi-role" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })} maxLength={100} placeholder="e.g. Backend Developer" required />
        {sug.data?.roles?.length > 0 && (
          <div className="chips-row">{sug.data.roles.map((r) => <button type="button" key={r} className="chip info mi-pick" onClick={() => setF({ ...f, role: r })}>{r}</button>)}</div>)}
        <div className="row">
          <div><label htmlFor="mi-level">Level</label><select id="mi-level" value={f.level} onChange={(e) => setF({ ...f, level: e.target.value })}>{LEVELS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
          <div><label htmlFor="mi-kind">Type</label><select id="mi-kind" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>{KINDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
          <div><label htmlFor="mi-n">Questions</label><select id="mi-n" value={f.count} onChange={(e) => setF({ ...f, count: e.target.value })}>{[3, 5, 7, 10].map((n) => <option key={n}>{n}</option>)}</select></div>
        </div>
        <button className="btn" style={{ marginTop: 12 }} disabled={busy || !f.role.trim()}>{busy ? 'Preparing questions...' : 'Continue'}</button>
      </form>

      <h2 style={{ marginTop: 24 }}>Your interviews</h2>
      {hist.loading ? <Skeleton n={2} h={60} /> : hist.error ? <ErrorBox error={hist.error} retry={hist.reload} /> : !hist.data?.length
        ? <Empty icon="🎤" title="No interviews yet">Start your first mock interview above.</Empty>
        : hist.data.map((m) => (
          <div key={m.id} className="card mi-row">
            <div>
              <strong>{m.role}</strong> <span className="chip">{m.kind}</span> <span className="chip">{m.level}</span>
              <div className="small muted">{fmtDate(m.created_at)} · {m.answered}/{m.total} answered</div>
            </div>
            <div className="row nogrow">
              {m.status === 'finished' ? <span className={`chip ${m.score >= 60 ? 'ok' : m.score >= 40 ? 'warn' : 'bad'}`}>{m.score}%</span> : <span className="chip info">In progress</span>}
              <Link className="btn sm secondary" to={`/mock-interview/${m.id}`}>{m.status === 'finished' ? 'View report' : 'Continue'}</Link>
              <button className="btn sm ghost" onClick={() => remove(m.id)} aria-label={`Delete ${m.role} interview`}>Delete</button>
            </div>
          </div>))}
    </div>
  )
}

/* ---------------- Report ---------------- */
function Report({ m }) {
  const r = m.report
  const ig = r.integrity
  const flags = ig ? Object.entries(ig.events || {}) : []
  return (
    <div className="mi">
      <h1>Interview report</h1>
      <div className="muted">{m.role} · {m.level} · {m.kind}{m.resume_used ? ' · based on your resume' : ''}</div>
      {ig?.ended && <div className="alert error" role="alert"><strong>This interview was ended early.</strong> It was closed after {ig.max} integrity violations. Only the answers given before that are scored.</div>}
      <div className="card mi-score">
        <div className="mi-ring" style={{ background: `conic-gradient(${r.overall >= 60 ? 'var(--accent)' : 'var(--danger)'} ${r.overall * 3.6}deg, var(--surface-2) 0)` }} role="img" aria-label={`Score ${r.overall} percent`}>
          <div><strong>{r.overall}%</strong></div>
        </div>
        <div>
          <h2>{r.band}</h2>
          <p>{r.summary}</p>
          <div>{r.areas.map((a) => <span key={a.label} className={`chip ${tone(a.score / 10)}`}>{a.label}: {a.score}%</span>)}</div>
        </div>
      </div>
      {ig && (
        <div className="card">
          <div className="spread"><h3>Interview integrity</h3><span className={`chip ${ig.clean ? 'ok' : ig.violations ? 'bad' : 'warn'}`}>{ig.clean ? 'Clean' : `${ig.violations} of ${ig.max} violations`}</span></div>
          {flags.length > 0 ? <ul>{flags.map(([k, n]) => <li key={k}>{WHY[k] || k}{n > 1 ? ` (${n} times)` : ''}</li>)}</ul> : <p className="small">No tab switches, camera problems or other flags.</p>}
          <p className="small muted">{ig.note}</p>
        </div>)}
      {r.next_steps?.length > 0 && <div className="card"><h3>What to work on next</h3><ul>{r.next_steps.map((s) => <li key={s}>{s}</li>)}</ul></div>}
      {r.note && <p className="small muted">{r.note}</p>}
      <h3 style={{ marginTop: 20 }}>Question by question</h3>
      {m.questions.map((q) => (
        <div key={q.index} className="card">
          <div className="spread"><strong>Q{q.index + 1}. {q.q}</strong><span>{q.from === 'resume' && <span className="chip info">From your resume</span>}<span className="chip">{q.type}</span></span></div>
          {q.answer ? <><p className="mi-ans">{q.answer.text}</p><Feedback f={q.answer} /></> : <p className="muted small">Not answered.</p>}
        </div>))}
      <div className="row nogrow" style={{ marginTop: 16 }}><Link className="btn" to="/mock-interview">Practise again</Link></div>
    </div>
  )
}

/* ---------------- Live interview room ---------------- */
let detectorPromise = null
function loadFaceDetector() {
  // Model and wasm are served from /public/mediapipe, so face checks work without any outside service.
  detectorPromise ||= import('@mediapipe/tasks-vision').then(async ({ FilesetResolver, FaceDetector }) => {
    const files = await FilesetResolver.forVisionTasks('/mediapipe/wasm')
    return FaceDetector.createFromOptions(files, { baseOptions: { modelAssetPath: '/mediapipe/blaze_face_short_range.tflite' }, runningMode: 'VIDEO', minDetectionConfidence: 0.5 })
  })
  detectorPromise.catch(() => { detectorPromise = null })
  return detectorPromise
}

function Room({ s, setS }) {
  const nav = useNavigate()
  const { user } = useAuth()
  const root = useRef(null)
  const faceBox = useRef(null)
  const videoRef = useRef(null)
  const headRef = useRef(null)
  const streamRef = useRef(null)
  const detRef = useRef(null)
  const recRef = useRef(null)
  const lastEv = useRef({})
  const closing = useRef(false)
  const finalText = useRef('')
  const [phase, setPhase] = useState('pre') // pre | asking | listening | saving
  const [pos, setPos] = useState(() => Math.max(0, s.questions.findIndex((q) => !q.answer)))
  const [text, setText] = useState('')
  const [left, setLeft] = useState(ANSWER_SECONDS)
  const [warn, setWarn] = useState(s.violations ? { count: s.violations, max: s.max_violations } : null)
  const [needFs, setNeedFs] = useState(false)
  const [err, setErr] = useState('')
  const [stream, setStream] = useState(null)
  const [face, setFace] = useState('Starting camera...')
  const [faceBad, setFaceBad] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const [firstAsk, setFirstAsk] = useState(true)
  const [ack, setAck] = useState('')
  const [rep, setRep] = useState(0)

  // latest values for callbacks that outlive a render
  const live = useRef({})
  live.current = { s, pos, phase, text }
  const total = s.questions.length
  const q = s.questions[pos]
  const armed = phase !== 'pre'

  /* ----- interviewer face and voice ----- */
  useEffect(() => {
    let closed = false, head
    ;(async () => {
      head = portrait(faceBox.current)
      await head.load()
      if (closed) { head.dispose(); return }
      head.mount()
      headRef.current = head
    })().catch((e) => console.warn(e))
    return () => { closed = true; headRef.current = null; try { head?.dispose() } catch { /* already closed */ } }
  }, [])

  const cancelQuestion = useRef(null)
  const [language, setLanguage] = useState(() => localStorage.getItem('liveLanguage') || 'auto')
  const spoken = language === 'auto' ? 'en-IN' : language
  const silence = useCallback(() => {
    cancelQuestion.current?.()
    cancelQuestion.current = null
    setSpeaking(false)
  }, [])

  const say = useCallback((words, done) => {
    silence()
    const head = headRef.current
    if (!head) { toast('Read the question on screen.'); done(); return }
    setSpeaking(true)
    cancelQuestion.current = liveVoice(head, words, spoken, () => {}, result => {
      cancelQuestion.current = null
      setSpeaking(false)
      if (result !== 'spoken') toast('Gemini voice unavailable. Read the question on screen or press Repeat.')
      done()
    }, 'interview')
  }, [spoken, silence])

  /* ----- listening (speech to text) ----- */
  const stopListening = useCallback(() => {
    const r = recRef.current
    recRef.current = null
    if (r) { r.onend = null; try { r.stop() } catch { /* not running */ } }
  }, [])

  const startListening = useCallback(() => {
    setPhase('listening'); setLeft(ANSWER_SECONDS); setText(''); finalText.current = ''
    if (!SR) return
    const begin = () => {
      const r = new SR()
      r.lang = spoken === 'hinglish' ? 'hi-IN' : spoken; r.interimResults = true; r.continuous = true
      r.onresult = (e) => {
        let interim = ''
        for (let i = e.resultIndex; i < e.results.length; i++) {
          if (e.results[i].isFinal) finalText.current += e.results[i][0].transcript + ' '
          else interim += e.results[i][0].transcript
        }
        setText((finalText.current + interim).trim())
      }
      r.onend = () => { if (recRef.current === r) { try { begin() } catch { /* ignore */ } } } // Chrome stops after a pause; keep listening
      r.onerror = (e) => { if (e.error === 'not-allowed') toast('Microphone permission was blocked.') }
      recRef.current = r
      try { r.start() } catch { /* already started */ }
    }
    begin()
  }, [spoken])

  /* ----- integrity events ----- */
  const endNow = useCallback(async () => {
    closing.current = true
    stopListening(); silence()
    try { setS(await api(`/mock-interviews/${live.current.s.id}`)) } catch (e) { toast(e.message) }
  }, [setS, silence, stopListening])

  const report = useCallback(async (kind) => {
    if (closing.current) return
    const now = Date.now()
    if (now - (lastEv.current[kind] || 0) < 5000) return
    lastEv.current[kind] = now
    try {
      const r = await api(`/mock-interviews/${live.current.s.id}/event`, { method: 'POST', body: { kind } })
      if (r.counted) setWarn({ kind, count: r.count, max: r.max })
      if (r.ended) endNow()
    } catch { /* the interview keeps going if the report could not be sent */ }
  }, [endNow])

  useEffect(() => {
    if (!armed) return
    const onVis = () => { if (document.hidden) report('tab_switch') }
    const onBlur = () => setTimeout(() => { if (!document.hidden && !document.hasFocus()) report('window_blur') }, 400)
    const onFs = () => { if (!document.fullscreenElement && !closing.current) { setNeedFs(true); report('fullscreen_exit') } else setNeedFs(false) }
    const stop = (e) => e.preventDefault()
    const onPaste = (e) => { e.preventDefault(); report('paste') }
    document.addEventListener('visibilitychange', onVis)
    window.addEventListener('blur', onBlur)
    document.addEventListener('fullscreenchange', onFs)
    document.addEventListener('paste', onPaste)
    document.addEventListener('copy', stop); document.addEventListener('cut', stop); document.addEventListener('contextmenu', stop)
    return () => {
      document.removeEventListener('visibilitychange', onVis); window.removeEventListener('blur', onBlur)
      document.removeEventListener('fullscreenchange', onFs); document.removeEventListener('paste', onPaste)
      document.removeEventListener('copy', stop); document.removeEventListener('cut', stop); document.removeEventListener('contextmenu', stop)
    }
  }, [armed, report])

  /* ----- camera, face checks ----- */
  useEffect(() => { if (videoRef.current && stream) videoRef.current.srcObject = stream }, [stream, armed])

  useEffect(() => {
    if (!armed) return
    let off = false
    loadFaceDetector().then((d) => { if (!off) detRef.current = d }).catch(() => { if (!off) setFace('Face check unavailable. Other checks are still on.') })
    const cv = document.createElement('canvas'); cv.width = 16; cv.height = 12
    const ctx = cv.getContext('2d', { willReadFrequently: true })
    const n = { none: 0, many: 0, away: 0, dark: 0 }
    const t = setInterval(() => {
      const v = videoRef.current
      const tr = streamRef.current?.getVideoTracks()[0]
      if (!v || v.readyState < 2) return
      ctx.drawImage(v, 0, 0, 16, 12)
      const px = ctx.getImageData(0, 0, 16, 12).data
      let sum = 0
      for (let i = 0; i < px.length; i += 4) sum += (px[i] + px[i + 1] + px[i + 2]) / 3
      const dead = !tr || tr.readyState === 'ended' || !tr.enabled || sum / (px.length / 4) < 12 // lens covered or camera stopped
      n.dark = dead ? n.dark + 1 : 0
      if (n.dark >= 4) { setFace('Camera is off or covered'); setFaceBad(true); report('camera_off'); n.dark = 0; return }
      if (dead) return
      const d = detRef.current
      if (!d) return
      let dets = []
      try { dets = d.detectForVideo(v, performance.now()).detections || [] } catch { return }
      n.none = dets.length === 0 ? n.none + 1 : 0
      n.many = dets.length > 1 ? n.many + 1 : 0
      let away = false
      if (dets.length === 1 && dets[0].keypoints?.length >= 3) {
        const [re, le, nose] = dets[0].keypoints
        const gap = Math.abs(le.x - re.x) || 1
        away = Math.abs((nose.x - (re.x + le.x) / 2) / gap) > 0.55 // nose far from the middle of the eyes: head turned sideways
      }
      n.away = away ? n.away + 1 : 0
      setFaceBad(dets.length !== 1 || away)
      setFace(dets.length === 0 ? 'No face visible' : dets.length > 1 ? 'More than one face' : away ? 'Look at the screen' : 'Face detected')
      if (n.none >= 5) { report('no_face'); n.none = 0 }
      if (n.many >= 3) { report('multiple_faces'); n.many = 0 }
      if (n.away >= 5) { report('looking_away'); n.away = 0 }
    }, 700)
    return () => { off = true; clearInterval(t) }
  }, [armed, report])

  /* ----- the interview itself ----- */
  const goNext = useCallback(async (nextPos) => {
    const sv = live.current.s
    if (nextPos >= sv.questions.length) {
      setPhase('saving')
      toast('Interview complete. Preparing your report...')
      try {
        closing.current = true
        const r = await api(`/mock-interviews/${sv.id}/finish`, { method: 'POST' })
        silence(); setS(r)
      } catch (e) { closing.current = false; toast(e.message); setPhase('listening') }
      return
    }
    setPos(nextPos); setPhase('asking')
  }, [setS, silence])

  useEffect(() => { // the interviewer asks the question
    if (phase !== 'asking' || !q) return
    const lead = firstAsk ? `Hello ${(user?.name || '').split(' ')[0] || 'there'}. I am your AI interviewer today for the ${s.role} role. Let us begin. ` : ack ? ack + ' ' : ''
    setFirstAsk(false); setAck('')
    say(lead + q.q, () => startListening())
  }, [phase, pos, rep]) // eslint-disable-line

  useEffect(() => { // answer timer
    if (phase !== 'listening') return
    const t = setInterval(() => setLeft((x) => x - 1), 1000)
    return () => clearInterval(t)
  }, [phase])
  useEffect(() => { if (phase === 'listening' && left <= 0) submit(true) }, [left]) // eslint-disable-line

  async function submit(auto = false) {
    const { s: sv, pos: p, phase: ph } = live.current
    if (ph !== 'listening') return
    const txt = live.current.text.trim()
    if (txt.length < 2) {
      if (!auto) { toast('I did not hear an answer. Please speak, then press Done.'); return }
      stopListening(); setAck('No problem, let us move on.'); goNext(p + 1); return
    }
    stopListening(); setPhase('saving')
    try {
      const r = await api(`/mock-interviews/${sv.id}/answer`, { method: 'POST', body: { index: p, text: txt } })
      setS((prev) => ({ ...prev, answered: r.answered, questions: prev.questions.map((x) => (x.index === p ? { ...x, answer: r.feedback } : x)) }))
      setAck(['Thank you.', 'Okay, noted.', 'Alright, got it.'][p % 3])
      goNext(p + 1)
    } catch (e) { toast(e.message); setPhase('listening') }
  }

  function repeat() { stopListening(); silence(); setPhase('asking'); setRep((x) => x + 1) }

  async function begin() {
    headRef.current?.audioCtx.resume().catch(() => {})
    setErr('')
    if (!navigator.mediaDevices?.getUserMedia) { setErr('This browser cannot open the camera. Use the latest Chrome or Edge.'); return }
    let st
    try { st = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480, facingMode: 'user' }, audio: true }) } catch (e) {
      setErr(e.name === 'NotAllowedError' ? 'Camera and microphone are blocked. Allow them in the address bar and try again.' : 'No camera or microphone was found.')
      return
    }
    try { await root.current.requestFullscreen() } catch { st.getTracks().forEach((t) => t.stop()); setErr('Fullscreen is needed for the interview. Allow it and try again.'); return }
    streamRef.current = st
    st.getVideoTracks()[0].addEventListener('ended', () => report('camera_off'))
    setStream(st); setPhase('asking')
  }

  function leave() {
    if (!window.confirm('Leave the interview? You can continue it later, but violations so far stay on record.')) return
    closing.current = true
    nav('/mock-interview')
  }

  useEffect(() => { closing.current = false; return () => { // always release the camera, microphone, voice and fullscreen
    closing.current = true
    cancelQuestion.current?.()
    try { recRef.current && (recRef.current.onend = null, recRef.current.stop()) } catch { /* ignore */ }
    streamRef.current?.getTracks().forEach((t) => t.stop())
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {})
  } }, [])

  const words = text.trim() ? text.trim().split(/\s+/).length : 0
  const status = speaking ? 'Speaking...' : phase === 'listening' ? 'Listening...' : phase === 'saving' ? 'One moment...' : ''

  return (
    <div ref={root} className={`mi-room ${armed ? 'live' : ''}`}>
      {armed && (
        <div className="mi-top">
          <div><strong>{s.role}</strong> <span className="small mi-dim">Question {Math.min(pos + 1, total)} of {total}{s.resume_used ? ' · from your resume' : ''}</span></div>
          <div className="row nogrow">
            {phase === 'listening' && <span className={`chip ${left <= 20 ? 'bad' : 'info'}`}>⏱ {mmss(Math.max(0, left))}</span>}
            <span className={`chip ${warn?.count ? 'bad' : 'ok'}`} title="Integrity violations">⚠ {warn?.count || 0} / {s.max_violations}</span>
            <button className="btn sm secondary" onClick={leave}>Leave</button>
          </div>
        </div>)}

      <div className="mi-stage">
        <div className="mi-interviewer">
          <div ref={faceBox} className="mi-face" aria-hidden="true" />
          <div className="mi-name">AI Interviewer {status && <span className={`mi-state ${speaking ? 'talk' : ''}`}>{status}</span>}</div>
          {armed && q && <p className="mi-caption" aria-live="polite">{q.q}</p>}
          {!armed && (
            <div className="mi-pre">
              <h2>Before you start</h2>
              <ul>
                <li>This is a live interview. The AI interviewer speaks each question and you <strong>answer out loud</strong> on camera.</li>
                <li>Your <strong>camera and microphone</strong> must stay on and the interview runs in <strong>fullscreen</strong>.</li>
                <li>These are flagged: switching tab or window, leaving fullscreen, covering the camera, no face or more than one face, and pasting text.</li>
                <li><strong>{s.max_violations} violations end the interview.</strong> Looking away is noted in your report but does not end it.</li>
                <li>Your video stays on your device. It is not recorded or uploaded. Only the type and time of a flag is saved.</li>
                <li>Questions are {s.resume_used ? 'based on your resume' : 'based on your profile skills'}. Each answer gets about {Math.round(ANSWER_SECONDS / 60)} minutes.</li>
              </ul>
              <VoiceLanguage interview language={language} setLanguage={setLanguage} />
              {!SR && <div className="alert warn">Voice answers need Chrome or Edge. In this browser you will type your answers (pasting is blocked).</div>}
              {s.violations > 0 && <div className="alert warn">You already have {s.violations} violation{s.violations > 1 ? 's' : ''} on this interview.</div>}
              {err && <div className="alert error" role="alert">{err}</div>}
              <div className="row nogrow"><button className="btn" onClick={begin}>Allow camera and start</button><Link className="btn secondary" to="/mock-interview">Back</Link></div>
            </div>)}
        </div>

        <div className="mi-side">
          <div className={`mi-cam ${armed && faceBad ? 'bad' : ''}`}>
            <video ref={videoRef} autoPlay muted playsInline aria-label="Your camera" />
            {armed && <div className="small mi-camstate">{face}</div>}
          </div>
          {armed && (
            <div className="mi-transcript">
              <div className="small mi-dim">Your answer {phase === 'listening' && SR ? '(live captions)' : ''}</div>
              {SR
                ? <p>{text || (phase === 'listening' ? 'Start speaking...' : '')}</p>
                : <textarea rows={5} value={text} disabled={phase !== 'listening'} onChange={(e) => setText(e.target.value)} onPaste={(e) => { e.preventDefault(); report('paste') }} placeholder="Type your answer" aria-label="Your answer" />}
              <div className="small mi-dim">{words} words</div>
            </div>)}
        </div>
      </div>

      {armed && (
        <div className="mi-controls">
          <button className="btn secondary" onClick={repeat} disabled={phase === 'saving'}>↻ Repeat question</button>
          <button className="btn" onClick={() => submit(false)} disabled={phase !== 'listening' || text.trim().length < 2}>{phase === 'saving' ? 'Saving...' : '✓ Done answering'}</button>
        </div>)}

      {needFs && armed && (
        <div className="mi-block" role="alertdialog" aria-label="Return to fullscreen">
          <h2>You left fullscreen</h2>
          <p>This counted as a violation. Return to fullscreen to continue.</p>
          <button className="btn" onClick={() => root.current?.requestFullscreen().catch(() => toast('Press F11 or allow fullscreen.'))}>Return to fullscreen</button>
        </div>)}
      {warn?.kind && armed && !needFs && warn.count < warn.max && (
        <div className="mi-warn" role="alert" onAnimationEnd={() => setWarn((w) => ({ ...w, kind: null }))}>
          ⚠ Warning {warn.count} of {warn.max}: {WHY[warn.kind] || 'integrity check'}. {warn.max - warn.count} more will end the interview.
        </div>)}
    </div>
  )
}

export function MockInterviewSession() {
  const { id } = useParams()
  const { data, error, loading, reload } = useFetch(`/mock-interviews/${id}`)
  const [s, setS] = useState(null)
  useEffect(() => { if (data) setS(data) }, [data])
  if (error) return <ErrorBox error={error} retry={reload} />
  if (!s || (loading && !s)) return <Skeleton n={2} h={120} />
  if (s.status === 'finished') return <Report m={s} />
  return <Room s={s} setS={setS} />
}
