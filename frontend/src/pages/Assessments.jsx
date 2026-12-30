import CareerGoal from '../components/CareerGoal'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, toast, useFetch } from '../api'
import { Empty, ErrorBox, Skeleton, fmtDate } from '../components/ui'
import './assessments.css'
import AIAvatar from '../components/AIAvatar'

const mmss = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
const LEVEL = { strong: ['ok', 'Strong'], average: ['warn', 'Average'], weak: ['bad', 'Weak'] }

export async function downloadCertificate(id, label = 'Certificate') {
  try {
    const blob = await api(`/assessments/${id}/certificate`, { blob: true })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `${label.replace(/[^\w-]+/g, '_')}.pdf`
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 2000)
  } catch (e) { toast(e.message) }
}

function Ring({ pct, passed }) {
  const col = passed ? 'var(--accent)' : 'var(--danger)'
  return (
    <div className="as-ring" style={{ background: `conic-gradient(${col} ${pct * 3.6}deg, var(--surface-2) 0)` }} role="img" aria-label={`Score ${pct} percent`}>
      <div><strong>{pct}%</strong><span>score</span></div>
    </div>
  )
}

/* ------------------------------------------------------------------------------------------------
   Tailored tests: questions chosen from a job's JD and the candidate's resume (or the resume alone).
   /assessments?job=<id> puts that job first.
------------------------------------------------------------------------------------------------ */
function SubjectChips({ subjects }) {
  return (
    <div className="as-topics">
      {subjects.map((s) => (
        <span key={s.name} className={`chip ${s.why === 'In the job and on your resume' ? 'ok' : ''}`} title={s.why}>{s.name}</span>))}
    </div>
  )
}

function ThisJob({ jobId, busy, start }) {
  const { data, error, loading } = useFetch(`/assessments/for-job/${jobId}`)
  if (loading) return <Skeleton n={1} h={90} />
  if (error) return <ErrorBox error={error} />
  return (
    <div className="as-subject on">
      <div className="spread"><strong>{data.label}</strong><span className="chip info">This job</span></div>
      <SubjectChips subjects={data.subjects} />
      <span className="muted small">15 questions - 15 min. From this job's description and your resume.</span>
      <button className="btn" onClick={() => start('job', { job_id: data.job_id })} disabled={!!busy}>{busy === 'job' ? 'Starting...' : 'Start test for this job'}</button>
    </div>
  )
}

function ForYou({ jobId }) {
  const nav = useNavigate()
  const me = useFetch('/assessments/for-me')
  const resumes = useFetch('/candidate/resumes')
  const latest = resumes.data?.[0]
  const [dirty, setDirty] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [uploading, setUploading] = useState(false)
  function refreshGoal() {
    setRefreshing(true)
    setDirty(false)
    resumes.reload()
    me.reload()
  }
  useEffect(() => { setRefreshing(false) }, [me.data, me.error])
  async function uploadResume(event) {
    const file = event.target.files[0]
    if (!file) return
    event.target.value = ''
    if (dirty && !window.confirm('Replace the current resume and discard unsaved goal changes?')) return
    setUploading(true)
    try {
      const form = new FormData()
      form.append('file', file)
      await api('/candidate/resume', {method:'POST', form})
      refreshGoal()
    } catch (err) { toast(err.message) } finally { setUploading(false) }
  }
  useEffect(() => {
    if (me.data && window.location.hash === '#resume-test') {
      document.getElementById('resume-test')?.scrollIntoView({block:'center'})
    }
  }, [me.data])
  const [busy, setBusy] = useState('')
  async function start(key, body) {
    setBusy(key)
    try {
      const r = await api('/assessments/start', { method: 'POST', body })
      if (r.resumed) toast('You already started this one. Continuing where you left off.')
      nav(`/assessments/${r.id}`)
    } catch (e) { toast(e.message) } finally { setBusy('') }
  }
  if (me.loading) return <Skeleton n={2} h={70} />
  if (me.error) return <ErrorBox error={me.error} retry={me.reload} />
  const d = me.data
  const jobs = d.jobs.filter((j) => String(j.id) !== String(jobId))
  const best = (b) => b && <span className={`chip ${b.passed ? 'ok' : 'warn'}`}>Best {b.percent}%</span>
  return (
    <section aria-labelledby="as-foryou" style={{ marginBottom: 30 }}>
      <h2 id="as-foryou" className="as-step"><span>★</span> Made for you</h2>
      <div id="assessment-goal" style={{scrollMarginTop:100}}>
        <label className="small muted">{uploading ? 'Reading resume...' : latest ? 'Upload a new resume (PDF or DOCX)' : 'Upload your resume to personalise your assessment (PDF or DOCX)'}
          <input type="file" accept=".pdf,.docx" onChange={uploadResume} disabled={uploading || refreshing || !!busy} />
        </label>
        {resumes.error && <ErrorBox error={resumes.error} retry={resumes.reload} />}
        {resumes.loading ? <Skeleton n={1} /> : latest?.career &&
          <CareerGoal key={latest.id} resume={latest} onChangeGoal={() => setDirty(true)} onSaved={refreshGoal} />}
      </div>
      <div className="as-subjects">
        {jobId && <ThisJob jobId={jobId} busy={busy} start={start} />}
        {d.resume_test.available && (
          <div className="as-subject">
            <div id="resume-test" className="spread"><strong>{d.resume_test.goal?.label || 'Based on your resume'}</strong>{best(d.resume_test.best)}</div>
            {d.resume_test.goal && <p>{d.resume_test.goal.role} &middot; {d.resume_test.goal.level} {d.resume_test.goal.focus && ' - ' + d.resume_test.goal.focus}</p>}
            <SubjectChips subjects={d.resume_test.subjects} />
            <strong>{d.resume_test.count} questions &middot; 60 seconds each</strong>
            <span>{d.resume_test.years} years of experience &middot; {d.resume_test.difficulty} for existing skills</span>
            <span className="small muted">Up to {d.resume_test.count} minutes. Each question locks when you move on or time runs out. You cannot go back.</span>
            {latest && <a href="#assessment-goal">{dirty ? 'Save your changes above before starting' : 'Edit career goal'}</a>}
            <span className="muted small">Unlimited attempts. {d.resume_test.goal ? 'Practise your target role using your resume experience.' : 'Questions follow the skills on your resume.'}</span>
            <button className="btn secondary" onClick={() => start('resume', { mode: 'resume' })} disabled={!!busy || dirty || refreshing || uploading}>{busy === 'resume' ? 'Starting...' : 'Start'}</button>
          </div>)}
        {jobs.map((j) => (
          <div key={j.id} className="as-subject">
            <div className="spread"><strong>{j.title}{j.company && <span className="muted"> at {j.company}</span>}</strong>{best(j.best)}</div>
            <SubjectChips subjects={j.subjects} />
            <span className="muted small">{j.applied ? 'You applied' : 'Saved job'} - questions from its JD and your resume.</span>
            <button className="btn secondary" onClick={() => start(`j${j.id}`, { job_id: j.id })} disabled={!!busy}>{busy === `j${j.id}` ? 'Starting...' : 'Start'}</button>
          </div>))}

      </div>
      {!jobId && !jobs.length && <p className="muted small">Apply to or save a job, or open a job and choose "Take the skill test for this job", to get a test made from that job's description.</p>}
    </section>
  )
}

/* ------------------------------------------------------------------------------------------------
   /assessments : tests made for you (JD + resume), then practice by role and subject. Also lists past attempts.
------------------------------------------------------------------------------------------------ */
export function Assessments() {
  const nav = useNavigate()
  const [params, setParams] = useSearchParams()
  const { data, error, loading, reload } = useFetch('/assessments/catalog')
  const hist = useFetch('/assessments/history')
  const roleId = params.get('role') || ''
  const [subject, setSubject] = useState('')
  const [busy, setBusy] = useState(false)
  const role = data?.roles.find((r) => r.id === roleId)
  const subj = role?.subjects.find((s) => s.id === subject)

  useEffect(() => { setSubject('') }, [roleId])
  const [q, setQ] = useState('')
  const matches = useMemo(() => {
    const text = q.toLowerCase().replace(/[^a-z0-9+# ]/g, ' ').replace(/\s+/g, ' ').trim()
    if (!text || !data) return []
    const words = text.split(' ').filter((w) => w.length > 1)
    const hasWord = (hay, w) => ` ${hay} `.includes(` ${w}`)
    return data.roles.map((r) => {
      const name = r.name.toLowerCase(), kw = r.keywords.toLowerCase(), subs = r.subjects.map((s) => s.name.toLowerCase()).join(' ')
      let score = 0
      if (name.includes(text)) score += 10
      if (kw.includes(text)) score += 6
      for (const w of words) {
        if (hasWord(name, w)) score += 3
        if (hasWord(kw, w)) score += 2
        if (hasWord(subs, w)) score += 1
      }
      return { r, score }
    }).filter((x) => x.score > 0).sort((a, b) => b.score - a.score).map((x) => x.r)
  }, [q, data])
  const noMatch = !!q.trim() && !!data && !matches.length
  useEffect(() => {
    const target = matches[0]?.id || (noMatch && data?.roles.some((r) => r.id === 'general') ? 'general' : '')
    if (target && target !== roleId) setParams((p) => { p.set('role', target); return p }, { replace: true })
  }, [matches, noMatch]) // eslint-disable-line react-hooks/exhaustive-deps
  const pickRole = (id) => { setParams((p) => { if (id) p.set('role', id); else p.delete('role'); return p }); setTimeout(() => document.getElementById('as-step2')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50) }

  async function start() {
    setBusy(true)
    try {
      const r = await api('/assessments/start', { method: 'POST', body: { role: roleId, subject } })
      if (r.resumed) toast('You already started this one. Continuing where you left off.')
      nav(`/assessments/${r.id}`)
    } catch (e) { toast(e.message) } finally { setBusy(false) }
  }

  return (
    <>
      <div className="as-hero">
        <h1>Skill assessment</h1>
        <p className="muted">Choose a test based on your resume, a job or a skill. Then see your strong and weak topics and download a certificate if you pass.</p>
      </div>
      <ForYou jobId={params.get('job')} />
      <h2 className="as-step" style={{ marginTop: 10 }}>Practice by role and subject</h2>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton n={3} /> : data && (
        <>
          <section aria-label="Search a profile" style={{ marginBottom: 18 }}>
            <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search any profile, e.g. Data Analyst, React, Tester, DevOps"
              aria-label="Search a profile" style={{ width: '100%', maxWidth: 560 }} />
            {q.trim() && (matches.length
              ? <p className="muted small" role="status">Showing assessments for <strong>{matches[0].name}</strong>.{matches.length > 1 && <> Also related: {matches.slice(1, 4).map((m) => <button key={m.id} type="button" className="chip" onClick={() => pickRole(m.id)}>{m.name}</button>)}</>}</p>
              : <p className="muted small" role="status">We do not have a separate test for "{q}" yet, so we selected the General assessment (aptitude, communication and Excel/office skills) that suits any job.</p>)}
          </section>
          <section aria-labelledby="as-step1">
            <h2 id="as-step1" className="as-step"><span>1</span> Your role</h2>
            <div className="as-roles" role="radiogroup" aria-label="Your role">
              {data.roles.map((r) => (
                <button key={r.id} type="button" role="radio" aria-checked={r.id === roleId} className={`as-role ${r.id === roleId ? 'on' : ''}`} onClick={() => pickRole(r.id)}>
                  <strong>{r.name}</strong>
                  <span className="muted small">{r.subjects.length} subjects</span>
                </button>))}
            </div>
          </section>

          {role && (
            <section aria-labelledby="as-step2" style={{ marginTop: 26 }}>
              <h2 id="as-step2" className="as-step"><span>2</span> Subject for {role.name}</h2>
              <div className="as-subjects" role="radiogroup" aria-label="Subject">
                {role.subjects.map((s) => (
                  <button key={s.id} type="button" role="radio" aria-checked={s.id === subject} className={`as-subject ${s.id === subject ? 'on' : ''}`} onClick={() => setSubject(s.id)}>
                    <div className="spread"><strong>{s.name}</strong>
                      {s.best && <span className={`chip ${s.best.passed ? 'ok' : 'warn'}`}>Best {s.best.percent}%</span>}</div>
                    <div className="as-topics">{s.topics.map((t) => <span key={t} className="chip">{t}</span>)}</div>
                    <span className="muted small">{s.questions} questions - {s.questions} min (1 min each)</span>
                  </button>))}
              </div>
            </section>)}

          {subj && (
            <div className="card as-start" style={{ marginTop: 20 }}>
              <div>
                <h3>Ready to start: {subj.name} ({role.name})</h3>
                <ul className="muted small">
                  <li>{subj.questions} multiple-choice questions, one correct answer each. You get {subj.questions} minutes in total (1 minute per question), and the test submits by itself at zero.</li>
                  <li>Your answers are saved as you go, so a refresh will not lose them.</li>
                  <li>Score {data.pass_percent}% or more to get the certificate. You can take each subject {data.daily_limit} times in 24 hours.</li>
                </ul>
              </div>
              <button className="btn" onClick={start} disabled={busy}>{busy ? 'Starting...' : 'Start assessment'}</button>
            </div>)}
        </>)}

      <h2 style={{ marginTop: 34 }}>My assessments</h2>
      {hist.loading ? <Skeleton n={2} h={50} /> : !hist.data?.length ? <Empty icon="📝" title="No assessments yet">Your results and certificates will appear here.</Empty> : (
        <div className="card as-history">
          <table>
            <thead><tr><th>Subject</th><th>Role</th><th>Date</th><th>Score</th><th aria-label="Actions" /></tr></thead>
            <tbody>
              {hist.data.map((h) => (
                <tr key={h.id}>
                  <td>{h.subject_name}</td><td>{h.role_name}</td><td>{fmtDate(h.submitted_at || h.started_at)}</td>
                  <td>{h.status === 'in_progress' ? <span className="chip info">In progress</span> : <span className={`chip ${h.passed ? 'ok' : 'bad'}`}>{h.percent}% - {h.grade}</span>}</td>
                  <td className="as-actions">
                    {h.status === 'in_progress' ? <Link className="btn sm" to={`/assessments/${h.id}`}>Continue</Link> : <>
                      <Link className="btn sm secondary" to={`/assessments/${h.id}/result`}>Check result</Link>
                      {h.passed && <button className="btn sm" onClick={() => downloadCertificate(h.id, `Certificate_${h.subject_name}_${h.role_name}`)}>Certificate</button>}
                    </>}
                  </td>
                </tr>))}
            </tbody>
          </table>
        </div>)}
    </>
  )
}

/* ------------------------------------------------------------------------------------------------
   /assessments/:id : the test while it runs, then the two options (Check result / Certificate).
------------------------------------------------------------------------------------------------ */
export function AssessmentTake() {
  const completed = useRef(null)
  const { id } = useParams()
  const { data, error, loading, reload } = useFetch(`/assessments/${id}`)
  if (loading) return <Skeleton n={3} />
  if (error) return <ErrorBox error={error} retry={reload} />
  if (data.status === 'in_progress') return <TestRunner a={data} onDone={() => { completed.current = id; reload() }} />
  return <Finished a={data} auto={completed.current === id} />
}

function TestRunner({ a, onDone }) {
  useEffect(() => {
    const face = new Image()
    face.src = '/evaluator-gestures.png'
  }, [])
  const [answers, setAnswers] = useState(() => Object.fromEntries(a.questions.filter((q) => q.selected !== null).map((q) => [q.id, q.selected])))
  const [manualIndex, setI] = useState(() => Math.max(0, a.questions.findIndex((q) => q.selected === null)))
  const [remaining, setLeft] = useState(a.seconds_left)
  const deadline = useRef(Date.now() + a.seconds_left * 1000)
  const i = a.per_question ? a.questions.length - Math.max(1, Math.ceil(remaining / 60)) : manualIndex
  const left = a.per_question && remaining ? ((remaining - 1) % 60) + 1 : remaining
  const [saving, setSaving] = useState(false)
  const [busy, setBusy] = useState(false)
  const ref = useRef(answers)
  ref.current = answers
  const q = a.questions[i]
  const total = a.questions.length
  const done = Object.keys(answers).length

  // Camera: must be on while the test runs. The video stays on this device and is not recorded or uploaded.
  const [cam, setCam] = useState('asking') // asking | on | blocked
  const [camMsg, setCamMsg] = useState('')
  const stream = useRef(null)
  const camReq = useRef(0) // id of the latest camera request; an older or cancelled request closes its own camera when it arrives
  const videoRef = useCallback((el) => { if (el && stream.current) el.srcObject = stream.current }, [cam])
  const stopCam = () => {
    camReq.current += 1 // a request still waiting for permission turns the camera off as soon as it gets it
    stream.current?.getTracks().forEach((t) => t.stop())
    stream.current = null
    document.querySelectorAll('video.as-cam').forEach((v) => { v.srcObject = null })
  }
  async function startCam() {
    setCam('asking'); setCamMsg('')
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error('This browser cannot open the camera. Use Chrome, Edge or Firefox over https.')
      stopCam()
      const req = camReq.current
      const s = await navigator.mediaDevices.getUserMedia({ video: { width: 320, height: 240 }, audio: false })
      if (req !== camReq.current) { s.getTracks().forEach((t) => t.stop()); return } // the test ended or a newer request won
      stream.current = s
      s.getVideoTracks()[0].addEventListener('ended', () => { setCamMsg('Your camera turned off.'); setCam('blocked') })
      setCam('on')
    } catch (e) {
      setCamMsg(e.name === 'NotAllowedError' ? 'Camera permission was denied. Allow the camera in the browser address bar and try again.' : e.name === 'NotFoundError' ? 'No camera was found on this device.' : e.message || 'The camera could not be opened.')
      setCam('blocked')
    }
  }
  useEffect(() => {
    startCam()
    window.addEventListener('pagehide', stopCam) // closing the tab or going to another site
    return () => { window.removeEventListener('pagehide', stopCam); stopCam() }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const sent = useRef(false)
  const camRef = useRef('asking')
  camRef.current = cam
  const dialog = useRef(false) // true while our own confirm() box is open, which also blurs the window
  // Tab switching: every time the candidate leaves this tab or window it counts as a violation (saved on the server).
  const [viol, setViol] = useState(a.violations || 0)
  const [warn, setWarn] = useState(false)
  const maxViol = a.max_violations || 3
  const lastViol = useRef(0)
  useEffect(() => {
    async function report() {
      if (sent.current || dialog.current || camRef.current !== 'on' || Date.now() - lastViol.current < 1500) return // tab switch fires both blur and hidden; count once
      lastViol.current = Date.now()
      try {
        const r = await api(`/assessments/${a.id}/violation`, { method: 'POST' })
        setViol(r.count)
        if (r.ended) { sent.current = true; stopCam(); toast('Test ended: you left the test too many times.'); onDone() } else setWarn(true)
      } catch { /* offline: nothing to count */ }
    }
    const title = document.title
    const onHide = () => {
      if (document.hidden) { report(); document.title = '⚠ Come back to your test!' } else document.title = title
    }
    document.addEventListener('visibilitychange', onHide)
    window.addEventListener('blur', report)
    return () => { document.removeEventListener('visibilitychange', onHide); window.removeEventListener('blur', report); document.title = title }
  }, [a.id]) // eslint-disable-line react-hooks/exhaustive-deps

  async function submit(auto = false) {
    if (sent.current) return
    sent.current = true
    setBusy(true)
    try {
      await api(`/assessments/${a.id}/submit`, { method: 'POST', body: { answers: ref.current } })
      if (auto) toast('Time is up. Your answers were submitted.')
      stopCam()
      onDone()
    } catch (e) {
      toast(e.message)
      if (e.status === 409) { stopCam(); onDone() } else sent.current = false
    } finally { setBusy(false) }
  }
  const submitRef = useRef(submit)
  submitRef.current = submit

  useEffect(() => {
    // Count down from the server's figure, so a wrong clock on the device does not matter.

    const t = setInterval(() => {
      const s = Math.max(0, Math.ceil((deadline.current - Date.now()) / 1000))
      setLeft(s)
      if (s === 0 && !sent.current) submitRef.current(true)
    }, 250)
    return () => clearInterval(t)
  }, [a.id])

  async function nextQuestion() {
    if (!a.per_question) return setI(i + 1)
    setBusy(true)
    try {
      const r = await api('/assessments/' + a.id + '/advance', {
        method: 'POST', body: { index: i, answers: { [q.id]: answers[q.id] } }
      })
      deadline.current = Date.now() + r.seconds_left * 1000
      setLeft(r.seconds_left)
    } catch (e) {
      if (e.status === 409) onDone()
      else toast(e.message)
    } finally { setBusy(false) }
  }

  async function pick(idx) {
    setAnswers((x) => ({ ...x, [q.id]: idx }))
    setSaving(true)
    try { await api(`/assessments/${a.id}/answers`, { method: 'PUT', body: { answers: { [q.id]: idx } } }) } catch {
      if (a.per_question) toast('Answer could not be saved. Press Next before time runs out to retry.')
    }
    setSaving(false)
  }
  function ask(msg) {
    dialog.current = true
    const ok = window.confirm(msg)
    setTimeout(() => { dialog.current = false }, 500)
    return ok
  }
  function endTest() {
    if (ask('End the test now? Your saved answers will be graded and you cannot continue this attempt.')) submit()
  }
  function finish() {
    const missing = total - done
    if (missing && !ask(`${missing} question${missing > 1 ? 's are' : ' is'} not answered. Submit anyway?`)) return
    submit()
  }

  return (
    <div className="as-test">
      <div className="as-bar card">
        <div><div className="muted small">{a.role_name}</div><strong>{a.subject_name}</strong></div>
        <div className="as-progress" aria-label={`${done} of ${total} answered`}>
          <div className="meter"><div style={{ width: `${(100 * done) / total}%` }} /></div>
          <span className="muted small">{done}/{total} answered{saving ? ' - saving...' : ''}</span>
        </div>
        <div className={`as-timer ${left <= (a.per_question ? 10 : 120) ? 'low' : ''}`} role="timer" aria-live={left <= 60 ? 'polite' : 'off'} aria-label={`Time left ${mmss(left)}`}>⏱ {mmss(left)}</div>
        <button className="btn sm secondary" onClick={endTest} disabled={busy}>End test</button>
      </div>

      <div className={`chip ${viol ? 'bad' : 'ok'}`} style={{ margin: '8px 0' }} role="status">Tab switches: {viol} of {maxViol} allowed. The test ends automatically at {maxViol}.</div>
      {warn && (
        <div className="as-warn-back">
          <div className="as-warn" role="alertdialog" aria-modal="true" aria-labelledby="as-warn-h">
            <div className="as-warn-ico" aria-hidden="true">⚠️</div>
            <h2 id="as-warn-h">Warning: cheating attempt detected</h2>
            <p>You left the test page. This is counted as a cheating attempt: <strong>{viol} of {maxViol}</strong>.</p>
            <p className="small">{maxViol - viol === 1 ? 'One more and' : `${maxViol - viol} more and`} your test will end automatically. The timer is still running.</p>
            <button className="btn" onClick={() => setWarn(false)} autoFocus>I understand, back to the test</button>
          </div>
        </div>)}

      {cam === 'on' && <video ref={videoRef} className="as-cam" autoPlay muted playsInline aria-label="Your camera preview" />}

      {cam !== 'on' ? (
        <div className="card as-camgate" role="alert">
          <h2>{cam === 'asking' ? 'Allow your camera' : 'Camera is off'}</h2>
          <p className="muted">{cam === 'asking' ? 'Your camera must be on during the test. The video stays on your device and is not recorded or uploaded. The timer is already running.'
            : `${camMsg} Turn the camera on to continue. The timer keeps running.`}</p>
          <div className="spread" style={{ justifyContent: 'flex-start', gap: 10 }}>
            <button className="btn" onClick={startCam} disabled={cam === 'asking'}>{cam === 'asking' ? 'Waiting for permission...' : 'Turn camera on'}</button>
            <button className="btn secondary" onClick={endTest} disabled={busy}>End test</button>
          </div>
        </div>
      ) : (
      <div className="as-body">
        <div className="card as-q">
          <div className="muted small">Question {i + 1} of {total}</div>
          <h2 className="as-qtext">{q.text}</h2>
          <div role="radiogroup" aria-label={`Question ${i + 1}`} className="as-options">
            {q.options.map((o, k) => (
              <label key={k} className={`as-opt ${answers[q.id] === k ? 'on' : ''}`}>
                <input type="radio" name={q.id} disabled={busy || !left || (a.per_question && saving)} checked={answers[q.id] === k} onChange={() => pick(k)} />
                <span className="as-letter">{'ABCD'[k]}</span><span>{o}</span>
              </label>))}
          </div>
          <div className="spread" style={{ marginTop: 18 }}>
            {a.per_question ? <span className="small muted">Next locks this answer</span> :
              <button className="btn secondary" onClick={() => setI(i - 1)} disabled={i === 0}>Previous</button>}
            {i < total - 1 ? <button className="btn" disabled={busy || saving} onClick={nextQuestion}>Next</button>
              : <button className="btn rb-green" onClick={finish} disabled={busy}>{busy ? 'Submitting...' : 'Submit assessment'}</button>}
          </div>
        </div>

        <aside className="card as-palette" aria-label="Questions">
          <div className="muted small" style={{ marginBottom: 8 }}>{a.per_question ? 'Question progress' : 'Jump to question'}</div>
          <div className="as-grid">
            {a.questions.map((x, k) => (
              <button key={x.id} type="button" className={`${answers[x.id] !== undefined ? 'done' : ''} ${k === i ? 'cur' : ''}`} disabled={a.per_question} onClick={() => setI(k)}
                aria-label={`Question ${k + 1}${answers[x.id] !== undefined ? ', answered' : ''}`} aria-current={k === i ? 'step' : undefined}>{k + 1}</button>))}
          </div>
          <button className="btn rb-green" style={{ width: '100%', marginTop: 14 }} onClick={finish} disabled={busy}>Submit</button>
        </aside>
      </div>)}
    </div>
  )
}

function Finished({ a, auto }) {
  const { data } = useFetch(`/assessments/${a.id}/result`)
  return (
    <div className="as-finished">
      <div className="card as-done-head">
        <Ring pct={a.percent} passed={a.passed} />
        <div>
          <div className="muted small">{a.role_name}</div>
          <h1>{a.subject_name} assessment complete</h1>
          <p>You scored <strong>{a.score} out of {a.total}</strong> - <span className={`chip ${a.passed ? 'ok' : 'bad'}`}>{a.grade}</span></p>
          {a.timed_out && <p className="muted small">Time ran out, so the answers saved until then were graded.</p>}
          {a.ended_for === 'cheating' && <p className="small" style={{ color: '#c0392b' }}>This test was ended because you left the test page {a.violations} times. The answers saved until then were graded.</p>}
        </div>
      </div>
      {data && <AIAvatar key={a.id} result={data} auto={auto} />}
      <div className="as-choices">
        <Link to={`/assessments/${a.id}/result`} className="card as-choice">
          <span className="as-ico" aria-hidden="true">📊</span>
          <h2>Check result</h2>
          <p className="muted">Topic-wise score, your strong and weak topics, and the correct answer with an explanation for every question.</p>
          <span className="btn">View result</span>
        </Link>
        <div className={`card as-choice ${a.passed ? '' : 'locked'}`}>
          <span className="as-ico" aria-hidden="true">🏅</span>
          <h2>Take your certificate</h2>
          {a.passed ? <>
            <p className="muted">Certificate for the <strong>{a.role_name}</strong> role in {a.subject_name}, with a certificate ID employers can verify.</p>
            <button className="btn rb-green" onClick={() => downloadCertificate(a.id, `Certificate_${a.subject_name}_${a.role_name}`)}>Download certificate (PDF)</button>
          </> : <>
            <p className="muted">You need {a.pass_percent}% or more for the certificate. Check your weak topics in the result, practise them, and take it again.</p>
            <button className="btn" disabled>Download certificate</button>
          </>}
        </div>
      </div>
      <p style={{ textAlign: 'center' }}><Link to="/assessments">Back to all assessments</Link></p>
    </div>
  )
}

/* ------------------------------------------------------------------------------------------------
   /assessments/:id/result
------------------------------------------------------------------------------------------------ */
export function AssessmentResult() {
  const { id } = useParams()
  const nav = useNavigate()
  const { data: r, error, loading, reload } = useFetch(`/assessments/${id}/result`)
  const [filter, setFilter] = useState('all')
  if (loading) return <Skeleton n={4} />
  if (error) return <ErrorBox error={error} retry={reload} />
  const review = r.review.filter((x) => filter === 'all' || (filter === 'wrong' ? !x.correct : x.correct))
  const retake = async () => {
    const body = r.role === 'resume' ? { mode: 'resume' } : { role: r.role, subject: r.subject }
    try { const s = await api('/assessments/start', { method: 'POST', body }); nav(`/assessments/${s.id}`) } catch (e) { toast(e.message) }
  }

  return (
    <div className="as-result">
      <p className="small"><Link to="/assessments">Assessments</Link> / Result</p>
      <div className="card as-done-head">
        <Ring pct={r.percent} passed={r.passed} />
        <div style={{ flex: 1 }}>
          <div className="muted small">{r.role_name}</div>
          <h1>{r.subject_name}</h1>
          <div className="as-stats">
            <div><span className="muted small">Score</span><strong>{r.score}/{r.total}</strong></div>
            <div><span className="muted small">Grade</span><strong className={r.passed ? 'as-good' : 'as-bad'}>{r.grade}</strong></div>
            <div><span className="muted small">Time taken</span><strong>{mmss(r.time_taken_seconds)}</strong></div>
            <div><span className="muted small">Not answered</span><strong>{r.unanswered}</strong></div>
          </div>
          <div className="row nogrow" style={{ marginTop: 12 }}>
            {r.passed ? <button className="btn rb-green" onClick={() => downloadCertificate(r.id, `Certificate_${r.subject_name}_${r.role_name}`)}>Download certificate</button>
              : <span className="chip bad">Score {r.pass_percent}%+ to unlock the certificate</span>}
            <button className="btn secondary" onClick={retake}>Take again</button>
          </div>
          {r.certificate_code && <p className="muted small">Certificate ID: <strong>{r.certificate_code}</strong> - <Link to={`/certificate/${r.certificate_code}`}>verification page</Link></p>}
        </div>
      </div>

      <AIAvatar key={id} result={r} />
      <div className="grid g2" style={{ marginTop: 14 }}>
        <div className="card as-strong">
          <h2>💪 Strong topics</h2>
          {r.strong.length ? <ul>{r.strong.map((t) => <li key={t}>{t}</li>)}</ul> : <p className="muted">No strong topic yet. Score 70% or more in a topic to make it strong.</p>}
        </div>
        <div className="card as-weak">
          <h2>📌 Weak topics</h2>
          {r.weak.length ? <>
            <ul>{r.weak.map((t) => <li key={t}>{t}</li>)}</ul>
            {r.learn_url && <a className="res-link" href={r.learn_url} target="_blank" rel="noopener noreferrer">📚 Free study material{r.tailored ? '' : ` for ${r.subject_name}`}</a>}
          </> : <p className="muted">No weak topic. Well done!</p>}
          {r.average.length > 0 && <p className="muted small">Average (revise once more): {r.average.join(', ')}</p>}
        </div>
      </div>

      <div className="card" style={{ marginTop: 14 }}>
        <h2>Topic-wise score</h2>
        <div className="as-topicrows">
          {r.topics.map((t) => (
            <div key={t.topic} className="as-topicrow">
              <div className="spread"><strong>{t.topic}</strong><span><span className={`chip ${LEVEL[t.level][0]}`}>{LEVEL[t.level][1]}</span> {t.correct}/{t.total}</span></div>
              <div className={`as-meter ${t.level}`}><div style={{ width: `${Math.max(t.percent, 3)}%` }} /></div>
              <div className="muted small">{t.tip}</div>
            </div>))}
        </div>
      </div>

      <div className="card" style={{ marginTop: 14 }}>
        <div className="spread">
          <h2>Answer review</h2>
          <div className="tabs" style={{ marginBottom: 0, borderBottom: 0 }}>
            {[['all', 'All'], ['wrong', 'Wrong / skipped'], ['right', 'Correct']].map(([k, t]) => <button key={k} className={filter === k ? 'on' : ''} onClick={() => setFilter(k)}>{t}</button>)}
          </div>
        </div>
        {review.length === 0 && <p className="muted">Nothing here.</p>}
        <ol className="as-review">
          {review.map((x) => (
            <li key={x.id} className={x.correct ? 'right' : 'wrong'}>
              <div className="spread"><span className="muted small">{x.topic}</span><span className={`chip ${x.correct ? 'ok' : 'bad'}`}>{x.correct ? 'Correct' : x.your_answer === null ? 'Not answered' : 'Wrong'}</span></div>
              <p className="as-qtext-sm">{x.text}</p>
              <ul>
                {x.options.map((o, k) => (
                  <li key={k} className={k === x.correct_answer ? 'ans' : k === x.your_answer ? 'mine' : ''}>
                    {o}{k === x.correct_answer && <em> - correct answer</em>}{k === x.your_answer && k !== x.correct_answer && <em> - your answer</em>}
                  </li>))}
              </ul>
              <p className="small as-explain">{x.explain}</p>
            </li>))}
        </ol>
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------------------------------------
   /certificate/:code : public check for employers
------------------------------------------------------------------------------------------------ */
export function CertificateVerify() {
  const { code } = useParams()
  const { data, error, loading } = useFetch(`/assessments/verify/${encodeURIComponent(code)}`)
  if (loading) return <Skeleton n={1} />
  return (
    <div className="card as-verify">
      {error ? <>
        <h1>Certificate not found</h1>
        <p className="muted">No certificate has the ID <strong>{code}</strong>. Check the ID printed on the certificate.</p>
      </> : <>
        <span className="chip ok">✔ Valid certificate</span>
        <h1>{data.name}</h1>
        <p>passed the <strong>{data.subject_name}</strong> assessment for the role of <strong>{data.role_name}</strong>.</p>
        <div className="as-stats">
          <div><span className="muted small">Score</span><strong>{data.percent}%</strong></div>
          <div><span className="muted small">Grade</span><strong>{data.grade}</strong></div>
          <div><span className="muted small">Issued</span><strong>{fmtDate(data.issued_at)}</strong></div>
          <div><span className="muted small">Certificate ID</span><strong>{data.code}</strong></div>
        </div>
        <p className="muted small">Issued by Awake India Jobs after an online multiple-choice skill assessment.</p>
      </>}
    </div>
  )
}
