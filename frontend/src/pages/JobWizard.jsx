import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api, toast } from '../api'
import { BLANK_JD, JdEditor, JdUpload, JdView, formToJd, jdFilled, jdProblem, jdToForm } from '../components/JdSections'
import { RichEditor, RichText } from '../components/RichText'
import { Field, Skeleton } from '../components/ui'
import { localCities } from './Jobs'

const STEPS = ['basics', 'hiring', 'describe', 'pay', 'review']
const TYPES = ['Freelance', 'Permanent', 'Part-time', 'Volunteer', 'Full-time', 'Contractual / Temporary', 'Fresher', 'Internship']
const TIMELINES = ['1 to 3 days', '3 to 7 days', '1 to 2 weeks', '2 to 4 weeks', 'More than 4 weeks']
const LOCATION_TYPES = [['Onsite', 'In person'], ['Hybrid', 'Hybrid'], ['Remote', 'Remote']]
const BENEFITS = ['Flexible schedule', 'Cell phone reimbursement', 'Food provided', 'Paid sick time', 'Provident Fund', 'Commuter assistance', 'Paid time off',
  'Health insurance', 'Life insurance', 'Work from home', 'Performance bonus', 'Gratuity', 'Training and development', 'Relocation assistance']
const PAY_MODES = [['range', 'Range'], ['starting', 'Starting amount'], ['maximum', 'Maximum amount'], ['exact', 'Exact amount']]
const RATES = [['year', 'per year'], ['month', 'per month'], ['week', 'per week'], ['day', 'per day'], ['hour', 'per hour']]
const PER_YEAR = { year: 1, month: 12, week: 52, day: 260, hour: 2080 }
const BLANK = { title: '', work_mode: 'Onsite', location: '', job_types: [], hiring_timeline: '', openings: 1, description: '', jd: BLANK_JD, jd_file_id: null, jd_file_name: '', saved_file: null, skills: '', exp_min: 0, exp_max: 3,
  pay_mode: 'range', pay_rate: 'year', pay_min: '', pay_max: '', benefits: [] }

// Old or common names people type -> the name used in the city list
const OLD_NAMES = { bangalore: 'Bengaluru', gurgaon: 'Gurugram', bombay: 'Mumbai', madras: 'Chennai', calcutta: 'Kolkata', poona: 'Pune', baroda: 'Vadodara',
  trivandrum: 'Thiruvananthapuram', cochin: 'Kochi', mysore: 'Mysuru', mangalore: 'Mangaluru', pondicherry: 'Puducherry', benares: 'Varanasi', banaras: 'Varanasi',
  allahabad: 'Prayagraj', vizag: 'Visakhapatnam', delhi: 'Delhi' }

/** City input with suggestions from the list of Indian cities and states: type "noi" and pick "Noida, Uttar Pradesh". Keyboard: arrows, Enter, Esc. */
function LocationInput({ value, onChange, placeholder }) {
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const q = value.trim().toLowerCase()
  const alias = q.length >= 3 ? Object.entries(OLD_NAMES).find(([old]) => old.startsWith(q))?.[1] : null
  const items = open && q ? [...new Set([...(alias ? localCities(alias).slice(0, 1) : []), ...localCities(value)])].slice(0, 10).filter((c) => c.toLowerCase() !== value.trim().toLowerCase() && c !== 'Remote') : []
  const pick = (v) => { onChange(v); setOpen(false); setActive(-1) }
  function onKey(e) {
    if (!items.length) return
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => (a + 1) % items.length) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => (a - 1 + items.length) % items.length) }
    else if (e.key === 'Enter' && active >= 0) { e.preventDefault(); pick(items[active]) }
    else if (e.key === 'Escape') setOpen(false)
  }
  return (
    <div className="sb-field">
      <input value={value} maxLength={100} placeholder={placeholder} autoComplete="off" role="combobox" aria-expanded={items.length > 0} aria-controls="job-loc-list"
        aria-activedescendant={active >= 0 ? `job-loc-${active}` : undefined}
        onChange={(e) => { onChange(e.target.value); setOpen(true); setActive(-1) }} onFocus={() => setOpen(true)} onBlur={() => setOpen(false)} onKeyDown={onKey} />
      {items.length > 0 && (
        <ul className="sb-menu" id="job-loc-list" role="listbox" style={{ top: 'calc(100% + 4px)' }}>
          {items.map((c, i) => (
            <li key={c} id={`job-loc-${i}`} role="option" aria-selected={i === active} className={i === active ? 'active' : ''}
              onMouseDown={(e) => { e.preventDefault(); pick(c) }} onMouseEnter={() => setActive(i)}>📍 <span>{c}</span></li>
          ))}
        </ul>
      )}
    </div>
  )
}

const money = (v) => { const d = String(v).replace(/[^\d]/g, '').slice(0, 10); return d ? Number(d).toLocaleString('en-IN') : '' }
const num = (v) => Number(String(v).replace(/[^\d]/g, '')) || 0
const lpa = (amt, rate) => (amt * PER_YEAR[rate]) / 100000

function validate(step, f) {
  if (step === 'basics') {
    if (f.title.trim().length < 3) return 'Add a job title (at least 3 characters)'
    if (f.work_mode !== 'Remote' && !f.location.trim()) return 'Enter the job location'
  }
  if (step === 'hiring') {
    if (!f.job_types.length) return 'Choose at least one job type'
    if (!f.hiring_timeline) return 'Choose the recruitment timeline'
    if (!(f.openings >= 1)) return 'Enter how many people you will hire'
  }
  if (step === 'describe') {
    // the structured JD is the main description; old jobs that only have free text still pass
    if (jdFilled(f.jd)) { const p = jdProblem(f.jd); if (p) return p }
    else if (f.description.trim().length < 20) return jdProblem(f.jd)
  }
  if (step === 'pay') {
    const lo = num(f.pay_min), hi = num(f.pay_max)
    if (['range', 'starting', 'exact'].includes(f.pay_mode) && !lo) return 'Enter the pay amount'
    if (f.pay_mode === 'range' && !hi) return 'Enter the maximum pay'
    if (f.pay_mode === 'maximum' && !hi) return 'Enter the maximum pay'
    if (f.pay_mode === 'range' && lo > hi) return 'Minimum pay cannot be more than maximum pay'
  }
  return ''
}

function toBody(f) {
  const lo = num(f.pay_min), hi = num(f.pay_max)
  return {
    title: f.title.trim(), description: f.description, jd: formToJd(f.jd), jd_file_id: f.jd_file_id, jd_file_name: f.jd_file_name || null, location: f.work_mode === 'Remote' && !f.location.trim() ? 'Remote' : f.location.trim(), work_mode: f.work_mode,
    job_types: f.job_types, hiring_timeline: f.hiring_timeline, openings: Number(f.openings), benefits: f.benefits,
    pay_mode: f.pay_mode, pay_rate: f.pay_rate, pay_min_amount: f.pay_mode === 'maximum' ? null : lo || null, pay_max_amount: ['range', 'maximum'].includes(f.pay_mode) ? hi || null : null,
    exp_min: Number(f.exp_min), exp_max: Number(f.exp_max), skills: f.skills.split(',').map((s) => s.trim()).filter(Boolean),
  }
}

function payText(f) {
  const lo = num(f.pay_min), hi = num(f.pay_max)
  const r = RATES.find(([k]) => k === f.pay_rate)[1]
  const fmt = (n) => '₹' + n.toLocaleString('en-IN')
  if (f.pay_mode === 'range') return `${fmt(lo)} – ${fmt(hi)} ${r}`
  if (f.pay_mode === 'starting') return `From ${fmt(lo)} ${r}`
  if (f.pay_mode === 'maximum') return `Up to ${fmt(hi)} ${r}`
  return `${fmt(lo)} ${r}`
}

export default function JobWizard() {
  const { id } = useParams()
  const nav = useNavigate()
  const key = 'jobDraft:' + (id || 'new')
  const [step, setStep] = useState(id ? 'review' : 'basics')
  const [f, setF] = useState(() => { try { const s = JSON.parse(sessionStorage.getItem(key) || '{}'); return { ...BLANK, ...s, jd: { ...BLANK_JD, ...(s.jd || {}) } } } catch { return BLANK } })
  const [loading, setLoading] = useState(!!id && !sessionStorage.getItem(key))
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [moreBen, setMoreBen] = useState(false)
  const [preview, setPreview] = useState(false)
  const [ai, setAi] = useState(false)
  const [jdFile, setJdFile] = useState(null) // the uploaded File, kept while moving between steps
  const [manual, setManual] = useState(false)
  const idx = STEPS.indexOf(step)

  useEffect(() => {
    if (!id || sessionStorage.getItem(key)) return
    api('/recruiter/jobs/' + id).then((j) => {
      setF({ ...BLANK, title: j.title, description: j.jd_only ? '' : j.description, jd: jdToForm(j.jd), saved_file: j.jd_file || null, location: j.location, work_mode: j.work_mode, job_types: j.job_types?.length ? j.job_types : [j.job_type],
        hiring_timeline: j.hiring_timeline || '', openings: j.openings || 1, skills: j.skills.join(', '), exp_min: j.exp_min, exp_max: j.exp_max, benefits: j.benefits || [],
        pay_mode: j.pay?.mode || 'range', pay_rate: j.pay?.rate || 'year',
        pay_min: j.pay?.min ? money(j.pay.min) : j.salary_min ? money(Math.round(j.salary_min * 100000)) : '', pay_max: j.pay?.max ? money(j.pay.max) : j.salary_max ? money(Math.round(j.salary_max * 100000)) : '' })
      setLoading(false)
    }).catch((e) => { setErr(e.message); setLoading(false) })
  }, [id, key])
  useEffect(() => { sessionStorage.setItem(key, JSON.stringify(f)) }, [f, key])

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const toggle = (k, v) => setF({ ...f, [k]: f[k].includes(v) ? f[k].filter((x) => x !== v) : [...f[k], v] })
  function go(to) { setErr(''); setStep(to); window.scrollTo(0, 0) }
  function next() { const m = validate(step, f); if (m) return setErr(m); go(STEPS[idx + 1]) }
  async function writeWithAi() {
    if (f.title.trim().length < 2) return setErr('Add a job title first')
    setAi(true); setErr('')
    try {
      const r = await api('/recruiter/generate-jd', { method: 'POST', body: { title: f.title, skills: f.skills.split(',').map((s) => s.trim()).filter(Boolean), level: '', location: f.location, work_mode: f.work_mode } })
      setF((x) => (r.jd ? { ...x, jd: jdToForm(r.jd) } : { ...x, description: r.description })); setManual(true); toast('JD written. Please review and edit it.')
    } catch (e) { setErr(e.message) }
    setAi(false)
  }
  function fillFromFile(r) {
    if (!r.jd?.about && !r.jd?.responsibilities?.length && !r.jd?.requirements?.length) { setManual(true); return 'We could not find JD sections in this file. Please fill them below.' }
    setF((x) => ({
      ...x, jd: jdToForm(r.jd), jd_file_id: r.file_id || null, jd_file_name: r.filename || '',
      skills: x.skills.trim() ? x.skills : (r.skills || []).join(', '),
      ...(r.exp_min != null ? { exp_min: r.exp_min, exp_max: r.exp_max ?? r.exp_min } : {}),
    }))
    setManual(true); setErr('')
    toast('JD filled from your file. Please check it once.')
    return ''
  }
  async function confirm() {
    for (const s of STEPS.slice(0, 4)) { const m = validate(s, f); if (m) { setStep(s); return setErr(m) } }
    setBusy(true); setErr('')
    let job
    try { job = await api(id ? '/recruiter/jobs/' + id : '/recruiter/jobs', { method: id ? 'PUT' : 'POST', body: toBody(f) }) } catch (e) { setErr(e.message); setBusy(false); return }
    sessionStorage.removeItem(key)
    try {
      await api(`/recruiter/jobs/${job.id}/publish`, { method: 'POST' })
      toast('Job published')
      nav(`/recruiter/jobs/${job.id}/sponsor`)
    } catch (e) {
      toast('Saved as a draft. ' + e.message)
      nav('/recruiter/jobs')
    }
    setBusy(false)
  }

  if (loading) return <div className="wizard"><Skeleton h={80} n={4} /></div>
  const lo = num(f.pay_min), hi = num(f.pay_max)
  const approx = f.pay_mode === 'range' && lo && hi ? `≈ ₹${+lpa(lo, f.pay_rate).toFixed(2)}–${+lpa(hi, f.pay_rate).toFixed(2)} lakh per year` : lo || hi ? `≈ ₹${+lpa(lo || hi, f.pay_rate).toFixed(2)} lakh per year` : ''
  const benefits = moreBen ? BENEFITS : BENEFITS.slice(0, 7)
  const rows = [
    ['Job title', f.title, 'basics'], ['Number of openings', f.openings, 'hiring'], ['Country and language', 'India · English', null],
    ['Location', f.work_mode === 'Remote' ? 'Remote' : `${f.location}${f.work_mode === 'Hybrid' ? ' (hybrid)' : ''}`, 'basics'], ['Job type', f.job_types.join(', '), 'hiring'],
    ['Recruitment timeline', f.hiring_timeline, 'hiring'], ['Pay', payText(f), 'pay'], ['Benefits', f.benefits.join(', ') || 'None added', 'pay'],
    ['Skills', f.skills || 'None added', 'describe'], ['Experience', `${f.exp_min}–${f.exp_max} years`, 'describe'],
  ]
  return (
    <div className="wizard">
      <div className="steps" role="progressbar" aria-valuemin="1" aria-valuemax="5" aria-valuenow={idx + 1} aria-label={`Step ${idx + 1} of 5`}>{STEPS.map((s, i) => <span key={s} className={i <= idx ? 'on' : ''} />)}</div>

      {step === 'basics' && (
        <>
          <h1>Add job basics</h1>
          <p className="muted">The job post will be in <strong>English</strong> in <strong>India</strong>.</p>
          <Field label="Job title *"><input value={f.title} onChange={set('title')} maxLength={150} autoFocus placeholder="e.g. Full Stack Developer" /></Field>
          <Field label="Job location type *"><select value={f.work_mode} onChange={set('work_mode')}>{LOCATION_TYPES.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></Field>
          <Field label={f.work_mode === 'Remote' ? 'Location (optional)' : 'What is the job location? *'} hint="Type a few letters and pick the city from the list"><LocationInput value={f.location} onChange={(v) => setF((x) => ({ ...x, location: v }))} placeholder="e.g. Noida, Uttar Pradesh" /></Field>
        </>)}

      {step === 'hiring' && (
        <>
          <h1>Add hiring details</h1>
          <label style={{ marginTop: 0 }}>Job type *</label>
          <div className="opt-chips" role="group" aria-label="Job type">{TYPES.map((t) => <button type="button" key={t} className={`opt ${f.job_types.includes(t) ? 'on' : ''}`} aria-pressed={f.job_types.includes(t)} onClick={() => toggle('job_types', t)}>{f.job_types.includes(t) ? '✓' : '+'} {t}</button>)}</div>
          <hr style={{ border: 0, borderTop: '1px solid var(--border)', margin: '26px 0' }} />
          <Field label="Recruitment timeline for this job *"><select value={f.hiring_timeline} onChange={set('hiring_timeline')}><option value="">Select an option</option>{TIMELINES.map((t) => <option key={t}>{t}</option>)}</select></Field>
          <label>Number of people to hire in the next 30 days *</label>
          <div className="stepper"><input type="number" min="1" max="500" value={f.openings} onChange={(e) => setF({ ...f, openings: Math.max(1, Number(e.target.value) || 1) })} aria-label="Number of people to hire" />
            <button type="button" aria-label="Fewer" onClick={() => setF({ ...f, openings: Math.max(1, f.openings - 1) })}>−</button><button type="button" aria-label="More" onClick={() => setF({ ...f, openings: Math.min(500, f.openings + 1) })}>+</button></div>
        </>)}

      {step === 'describe' && (
        <>
          <h1>Describe the job</h1>
          <p className="muted small" style={{ marginTop: 0 }}>Upload your JD file and we fill everything for you. Candidates see it on the job page.</p>
          <JdUpload file={jdFile} onParsed={fillFromFile} saved={f.jd_file_id === '' ? null : f.saved_file}
            onFile={(x) => { setJdFile(x); if (!x) setF((y) => ({ ...y, jd_file_id: y.saved_file ? '' : null, jd_file_name: '' })) }}
            onRemoveSaved={() => setF((y) => ({ ...y, jd_file_id: '', jd_file_name: '' }))} />
          {!(manual || jdFilled(f.jd)) ? (
            <div className="row nogrow" style={{ justifyContent: 'center', gap: 10 }}>
              <span className="muted small">No JD file?</span>
              <button type="button" className="btn secondary sm" onClick={writeWithAi} disabled={ai}>{ai ? 'Writing…' : '✨ Write JD with AI'}</button>
              <button type="button" className="btn ghost sm" onClick={() => setManual(true)}>Type it myself</button>
            </div>
          ) : (
            <>
              <div className="spread" style={{ marginTop: 4 }}><h3 style={{ margin: 0 }}>Check your JD</h3><button type="button" className="btn ghost sm" onClick={writeWithAi} disabled={ai}>{ai ? 'Writing…' : '✨ Rewrite with AI'}</button></div>
              <JdEditor value={f.jd} onChange={(jd) => setF((x) => ({ ...x, jd }))} />
            </>
          )}
          {(manual || jdFilled(f.jd) || f.description.trim()) && <>
            <label htmlFor="jd-extra">Additional details (optional)</label>
            <div style={{ marginTop: 6 }}><RichEditor id="jd-extra" value={f.description} onChange={(v) => setF({ ...f, description: v })} /></div>
          </>}
          <div className="row" style={{ marginTop: 6 }}>
            <Field label="Required skills (comma separated)"><input value={f.skills} onChange={set('skills')} placeholder="python, fastapi, sql" /></Field>
            <Field label="Experience (years)"><div className="row nogrow" style={{ flexWrap: 'nowrap' }}><input type="number" min="0" max="50" value={f.exp_min} onChange={set('exp_min')} aria-label="Minimum years" /><span>to</span><input type="number" min="0" max="50" value={f.exp_max} onChange={set('exp_max')} aria-label="Maximum years" /></div></Field>
          </div>
        </>)}

      {step === 'pay' && (
        <>
          <h1>Add pay and benefits</h1>
          <h3 style={{ marginBottom: 2 }}>Pay</h3>
          <p className="muted small" style={{ marginTop: 0 }}>Jobs that show pay get more applicants, and pay is required to publish.</p>
          <div className="row">
            <Field label="Show pay by"><select value={f.pay_mode} onChange={set('pay_mode')}>{PAY_MODES.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></Field>
            {f.pay_mode !== 'maximum' && <Field label={f.pay_mode === 'range' ? 'Minimum' : 'Amount'}><div className="money"><span aria-hidden="true">₹</span><input inputMode="numeric" value={f.pay_min} onChange={(e) => setF({ ...f, pay_min: money(e.target.value) })} aria-label="Minimum pay" /></div></Field>}
            {['range', 'maximum'].includes(f.pay_mode) && <Field label="Maximum"><div className="money"><span aria-hidden="true">₹</span><input inputMode="numeric" value={f.pay_max} onChange={(e) => setF({ ...f, pay_max: money(e.target.value) })} aria-label="Maximum pay" /></div></Field>}
            <Field label="Rate"><select value={f.pay_rate} onChange={set('pay_rate')}>{RATES.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></Field>
          </div>
          {approx && <p className="small muted">{approx}</p>}
          <hr style={{ border: 0, borderTop: '1px solid var(--border)', margin: '24px 0' }} />
          <h3>Benefits</h3>
          <div className="opt-chips">{benefits.map((b) => <button type="button" key={b} className={`opt ${f.benefits.includes(b) ? 'on' : ''}`} aria-pressed={f.benefits.includes(b)} onClick={() => toggle('benefits', b)}>{f.benefits.includes(b) ? '✓' : '+'} {b}</button>)}</div>
          <button type="button" className="btn ghost sm" style={{ paddingLeft: 0, marginTop: 8 }} onClick={() => setMoreBen(!moreBen)}>{moreBen ? 'Show fewer ▴' : `Show ${BENEFITS.length - 7} more ▾`}</button>
        </>)}

      {step === 'review' && (
        <>
          <h1>Review</h1>
          <h3>Job details</h3>
          {rows.map(([k, v, to]) => (
            <div className="review-row" key={k}><span className="k">{k}</span><span>{v}</span>
              {to ? <button type="button" className="icon-btn" onClick={() => go(to)} aria-label={`Edit ${k}`} title="Edit">✎</button> : <span />}</div>))}
          <div className="review-row"><span className="k">JD file</span><span>{f.jd_file_name || (f.jd_file_id !== '' && f.saved_file?.name) || 'None (only the sections below)'}</span><button type="button" className="icon-btn" onClick={() => go('describe')} aria-label="Edit JD file" title="Edit">✎</button></div>
          {jdFilled(f.jd) && <div className="review-row"><span className="k">Job description (JD)</span><div style={{ maxHeight: 260, overflow: 'auto' }}><JdView jd={formToJd(f.jd)} compact /></div><button type="button" className="icon-btn" onClick={() => go('describe')} aria-label="Edit job description" title="Edit">✎</button></div>}
          <div className="review-row"><span className="k">{jdFilled(f.jd) ? 'Additional details' : 'Description'}</span><div style={{ maxHeight: 180, overflow: 'auto' }}>{f.description.trim() ? <RichText text={f.description} /> : <span className="muted">None added</span>}</div><button type="button" className="icon-btn" onClick={() => go('describe')} aria-label="Edit Description" title="Edit">✎</button></div>
          <p className="small muted" style={{ marginTop: 16 }}>By selecting Confirm you agree that this job post reflects your requirements. Confirm publishes the job straight away and candidates can see it at once. Posts that look like scams (for example asking candidates for money) are stopped automatically.</p>
        </>)}

      {err && <div className="alert error" role="alert" style={{ marginTop: 18 }}>{err}</div>}
      <div className="wiz-nav">
        {idx > 0 ? <button type="button" className="btn secondary" onClick={() => go(STEPS[idx - 1])}>← Back</button> : <button type="button" className="btn secondary" onClick={() => nav('/recruiter/jobs')}>Cancel</button>}
        {step === 'review'
          ? <div className="row nogrow"><button type="button" className="btn secondary" onClick={() => setPreview(true)}>Preview 👁</button><button type="button" className="btn" onClick={confirm} disabled={busy}>{busy ? 'Posting…' : 'Confirm →'}</button></div>
          : <button type="button" className="btn" onClick={next}>Continue →</button>}
      </div>

      {preview && (
        <div className="modal-back" onMouseDown={(e) => e.target === e.currentTarget && setPreview(false)}>
          <div className="modal" style={{ width: 'min(680px, 100%)' }} role="dialog" aria-modal="true" aria-label="Job preview">
            <div className="spread"><span className="muted small">This is how candidates will see it</span><button className="icon-btn" onClick={() => setPreview(false)} aria-label="Close">✕</button></div>
            <h2 style={{ marginBottom: 2 }}>{f.title}</h2><div className="muted small">{f.work_mode === 'Remote' ? 'Remote' : f.location} · {f.work_mode}</div>
            <div className="tags" style={{ margin: '10px 0' }}>{f.job_types.map((t) => <span className="tag" key={t}>{t}</span>)}<span className="tag blue">{payText(f)}</span></div>
            {f.benefits.length > 0 && <div style={{ marginBottom: 8 }}>{f.benefits.map((b) => <span className="chip ok" key={b}>{b}</span>)}</div>}
            <JdView jd={formToJd(f.jd)} />
            {f.description.trim() && <>{jdFilled(f.jd) && <h4>Additional details</h4>}<RichText text={f.description} /></>}
          </div>
        </div>)}
    </div>
  )
}
