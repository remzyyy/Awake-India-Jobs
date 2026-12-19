import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, toast, useAuth } from '../api'
import { Bookmark, ThumbDown } from './icons'
import JobPanel from './JobPanel'

export const fmtDate = (d) => (d ? new Date(d + (String(d).endsWith('Z') ? '' : 'Z')).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '')
export function ago(d) {
  if (!d) return ''
  const days = Math.floor((Date.now() - new Date(d + (String(d).endsWith('Z') ? '' : 'Z'))) / 864e5)
  return days <= 0 ? 'Today' : days === 1 ? '1 day ago' : `${days} days ago`
}
export const salary = (j) => (j.salary_min || j.salary_max ? `₹${j.salary_min ?? ''}${j.salary_min && j.salary_max ? '–' : ''}${j.salary_max ?? ''} LPA` : 'Not disclosed')

export function Skeleton({ h = 90, n = 3 }) {
  return <div aria-busy="true" aria-label="Loading">{Array.from({ length: n }).map((_, i) => <div key={i} className="skeleton" style={{ height: h, marginBottom: 12 }} />)}</div>
}
export function Empty({ icon = '🔍', title, children }) {
  return <div className="empty card"><div className="big" aria-hidden="true">{icon}</div><h3>{title}</h3><div>{children}</div></div>
}
export function ErrorBox({ error, retry }) {
  return error ? <div className="alert error" role="alert">{error} {retry && <button className="btn sm secondary" onClick={retry}>Retry</button>}</div> : null
}
export function MatchBadge({ m }) {
  if (!m) return null
  const cls = m.score >= 70 ? 'hi' : m.score >= 45 ? 'mid' : 'lo'
  return <span className={`match ${cls}`} title={m.reason}>✨ {Math.round(m.score)}% match</span>
}

export function Avatar({ name = '', src, size = 40 }) {
  const ini = name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('') || '?'
  return src
    ? <img className="av" src={src} alt="" width={size} height={size} style={{ width: size, height: size }} loading="lazy" />
    : <span className="av av-ini" aria-hidden="true" style={{ width: size, height: size, fontSize: size * 0.4 }}>{ini}</span>
}

/** Employer response score: how fast and how often this company replies to applicants. */
export function ResponseBadge({ company, full = false }) {
  const r = company?.response
  if (!r) return full ? <span className="muted small">Not enough applications yet to show a reply score.</span> : null
  const days = r.avg_reply_days == null ? null : r.avg_reply_days < 1 ? 'under a day' : `${Math.round(r.avg_reply_days)} day${Math.round(r.avg_reply_days) === 1 ? '' : 's'}`
  return (
    <span className={`resp ${r.slow ? 'slow' : r.response_rate >= 70 ? 'good' : ''}`} title={`Based on ${r.sample} applications. ${r.ghosted} got no reply after 14 days.`}>
      {r.slow && <strong>Slow to reply · </strong>}
      {days ? `Avg. reply time: ${days}` : 'Replies are rare'} · {r.response_rate}% applications got a reply
      {full && r.ghosted > 0 && <> · {r.ghosted} unanswered for 2+ weeks</>}
    </span>
  )
}

export function Verified({ skills = [], score }) {
  return <span className="verified" title={skills.length ? `Skills proven in GitHub projects: ${skills.join(', ')}` : 'GitHub account verified'}>✓ Verified skills{score != null ? ` · ${Math.round(score)}/100` : ''}</span>
}

export function Stars({ value, size = 14 }) {
  const v = value || 0
  return (
    <span className="stars" role="img" aria-label={`${v} out of 5`} style={{ fontSize: size }}>
      <span className="stars-bg">★★★★★</span><span className="stars-fg" style={{ width: (v / 5) * 100 + '%' }}>★★★★★</span>
    </span>
  )
}
export function Rating({ company }) {
  if (!company?.review_count) return null
  return <Link to={`/companies/${company.id}`} className="rating" onClick={(e) => e.stopPropagation()}>{company.rating} <Stars value={company.rating} size={12} /> <span className="muted">({company.review_count})</span></Link>
}


export function JobCard({ job, onChange, onSelect, selected }) {
  const { user } = useAuth()
  const cand = user?.role === 'candidate'
  async function toggleSave(e) {
    e.stopPropagation()
    try { await api(`/jobs/${job.id}/save`, { method: job.saved ? 'DELETE' : 'POST' }); toast(job.saved ? 'Removed from saved' : 'Job saved'); onChange?.() } catch (x) { toast(x.message) }
  }
  async function dismiss(e) {
    e.stopPropagation()
    try { await api(`/jobs/${job.id}/dismiss`, { method: 'POST' }); toast('Got it. We will show fewer jobs like this.'); onChange?.() } catch (x) { toast(x.message) }
  }
  const body = (
    <>
      <div className="logo-box" aria-hidden="true">{job.company.name[0]}</div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div className="tags">{job.sponsored && <span className="tag gold" title="The employer paid to promote this job">Sponsored</span>}{job.sponsor_plan === 'premium' && <span className="tag pink">Urgently needed</span>}{job.easy_apply ? <span className="tag blue">Easily apply</span> : <span className="tag" title="You apply on the company's own careers page">Apply on company site</span>}{job.is_new && <span className="tag pink">New</span>}{job.applied && <span className="tag green">Applied</span>}</div>
        <h3>{onSelect ? <span>{job.title}</span> : <Link to={`/jobs/${job.id}`}>{job.title}</Link>}</h3>
        <div className="muted small">{job.company.name} {job.company.verified && <span className="verified" title="This employer registered with a company email address">✓ Verified</span>} <Rating company={job.company} /></div>
        {job.company.response && <div className="small"><ResponseBadge company={job.company} /></div>}
        <div className="muted small">{job.location || 'India'} · {job.work_mode}</div>
        <div className="tags" style={{ marginTop: 6 }}>{(job.salary_min || job.salary_max) && <span className="tag">{salary(job)}</span>}{(job.job_types?.length ? job.job_types : [job.job_type]).slice(0, 2).map((x) => <span className="tag" key={x}>{x}</span>)}<span className="tag">{job.exp_min}–{job.exp_max || job.exp_min}+ yrs</span></div>
        {job.match && <div style={{ marginTop: 6 }}><MatchBadge m={job.match} /></div>}
        {!onSelect && <div style={{ marginTop: 6 }}>{job.skills.slice(0, 6).map((s) => <span className="chip" key={s}>{s}</span>)}</div>}
        <div className="small muted" style={{ marginTop: 4 }}>{ago(job.posted_at)}</div>
      </div>
      {cand && (
        <div className="card-actions">
          <button className="icon-btn" onClick={toggleSave} aria-pressed={job.saved} aria-label={job.saved ? 'Unsave job' : 'Save job'} title={job.saved ? 'Saved' : 'Save'}><Bookmark on={job.saved} /></button>
          <button className="icon-btn" onClick={dismiss} aria-label="Not interested" title="Not interested"><ThumbDown /></button>
        </div>
      )}
    </>
  )
  return onSelect
    ? <article className={`card job selectable ${selected ? 'selected' : ''}`} role="button" tabIndex={0} aria-pressed={selected} onClick={() => onSelect(job.id)} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onSelect(job.id))}>{body}</article>
    : <article className="card job">{body}</article>
}

/** List on the left, details on the right (desktop). On small screens a card opens the job page. */
export function SplitJobs({ jobs, onChange }) {
  const nav = useNavigate()
  const [sel, setSel] = useState(null)
  const [wide, setWide] = useState(() => window.matchMedia('(min-width: 900px)').matches)
  useEffect(() => {
    const mq = window.matchMedia('(min-width: 900px)')
    const f = () => setWide(mq.matches)
    mq.addEventListener('change', f)
    return () => mq.removeEventListener('change', f)
  }, [])
  const current = jobs.find((j) => j.id === sel) ? sel : jobs[0]?.id
  if (!wide) return <div>{jobs.map((j) => <JobCard key={j.id} job={j} onChange={onChange} />)}</div>
  return (
    <div className="split">
      <div className="split-list">{jobs.map((j) => <JobCard key={j.id} job={j} selected={j.id === current} onSelect={(id) => (setSel(id))} onChange={onChange} />)}</div>
      <div className="split-detail">{current && <JobPanel key={current} id={current} onChange={onChange} onOpen={() => nav('/jobs/' + current)} />}</div>
    </div>
  )
}

export function Pager({ page, pages, onPage }) {
  if (pages <= 1) return null
  return (
    <nav className="pager" aria-label="Pagination">
      <button className="btn secondary sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>← Prev</button>
      <span className="small muted">Page {page} of {pages}</span>
      <button className="btn secondary sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next →</button>
    </nav>
  )
}

// Password box with a Show / Hide toggle. Takes the same props as a normal <input>.
export function PasswordInput(props) {
  const [show, setShow] = useState(false)
  return (
    <div style={{ position: 'relative' }}>
      <input {...props} type={show ? 'text' : 'password'} style={{ ...props.style, paddingRight: 64 }} />
      <button type="button" onClick={() => setShow(!show)} aria-label={show ? 'Hide password' : 'Show password'} aria-pressed={show}
        style={{ position: 'absolute', right: 8, top: '50%', transform: 'translateY(-50%)', background: 'none', border: 0, cursor: 'pointer', color: 'var(--muted, #667085)', fontSize: 13, padding: '4px 6px' }}>
        {show ? 'Hide' : 'Show'}
      </button>
    </div>
  )
}

export function Field({ label, children, hint }) {
  return <div><label>{label}</label>{children}{hint && <div className="small muted">{hint}</div>}</div>
}
