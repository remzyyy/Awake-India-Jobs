import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, toast, useAuth, useFetch } from '../api'
import { Bookmark, Share, ThumbDown } from './icons'
import { Alumni, Benchmark, CompanySiteApply, QuotaNote, WhatsAppApply } from './JobExtras'
import { JdFile, JdView } from './JdSections'
import MatchExplainer from './MatchExplainer'
import { RichText } from './RichText'
import { ErrorBox, Rating, ResponseBadge, Skeleton, ago, salary } from './ui'

/** Job details shown in the right pane of the split view. */
export default function JobPanel({ id, onChange, onOpen }) {
  const { user } = useAuth()
  const nav = useNavigate()
  const { data: j, error, loading, reload } = useFetch('/jobs/' + id)
  const [busy, setBusy] = useState(false)
  const [quotaKey, setQuotaKey] = useState(0)
  if (loading) return <div className="card"><Skeleton h={120} n={3} /></div>
  if (error) return <ErrorBox error={error} retry={reload} />
  async function apply() {
    if (!user) return nav('/login', { state: { from: '/jobs/' + id } })
    setBusy(true)
    try { await api(`/jobs/${id}/apply`, { method: 'POST', body: {} }); toast('Application sent!'); reload(); onChange?.(); setQuotaKey((k) => k + 1) } catch (e) { toast(e.message) }
    setBusy(false)
  }
  async function save() {
    if (!user) return nav('/login')
    try { await api(`/jobs/${id}/save`, { method: j.saved ? 'DELETE' : 'POST' }); toast(j.saved ? 'Removed from saved' : 'Job saved'); reload(); onChange?.() } catch (e) { toast(e.message) }
  }
  async function dismiss() {
    if (!user) return nav('/login')
    try { await api(`/jobs/${id}/dismiss`, { method: 'POST' }); toast('Got it. We will show fewer jobs like this.'); onChange?.() } catch (e) { toast(e.message) }
  }
  async function share() {
    const url = `${window.location.origin}/jobs/${id}`
    const text = `${j.title} at ${j.company.name}`
    if (navigator.share) {
      try { await navigator.share({ title: text, text, url }) } catch { /* user closed the share sheet */ }
      return
    }
    try { await navigator.clipboard.writeText(url); toast('Link copied') } catch { window.prompt('Copy this link:', url) }
  }
  const cand = user?.role === 'candidate'
  return (
    <article className="card panel">
      <h2 style={{ marginBottom: 2 }}>{j.title}</h2>
      <div><Link className="panel-company" to={`/companies/${j.company.id}`}>{j.company.name}</Link> <Rating company={j.company} /></div>
      <div className="small" style={{ margin: '2px 0' }}><ResponseBadge company={j.company} full /></div>
      <div className="muted small">{j.location} · {j.work_mode}</div>
      {cand && !j.applied && j.easy_apply && <QuotaNote key={quotaKey} />}
      <div className="row nogrow" style={{ margin: '12px 0' }}>
        {(!user || cand) && !j.easy_apply && <CompanySiteApply job={j} />}
        {(!user || cand) && j.easy_apply && (j.applied ? <span className="alert ok" style={{ margin: 0 }}>✓ Applied</span> : <button className="btn" onClick={apply} disabled={busy}>{busy ? 'Applying…' : 'Apply now'}</button>)}
        {cand && !j.applied && j.easy_apply && <WhatsAppApply jobId={j.id} title={j.title} />}
        {(!user || cand) && <button className="panel-icon" onClick={save} aria-pressed={!!j.saved} aria-label={j.saved ? 'Unsave job' : 'Save job'} title={j.saved ? 'Saved' : 'Save'}><Bookmark on={j.saved} /></button>}
        {(!user || cand) && <button className="panel-icon" onClick={dismiss} aria-label="Not interested" title="Not interested"><ThumbDown /></button>}
        <button className="panel-icon" onClick={share} aria-label="Share job" title="Share"><Share /></button>
        <button className="btn ghost" onClick={onOpen}>Open full page ↗</button>
      </div>
      {cand && <MatchExplainer jobId={j.id} />}
      <h3>Job details</h3>
      <div className="detail-grid">
        <div><span className="muted small">Pay</span><div>{salary(j)}</div></div>
        <div><span className="muted small">Job type</span><div>{(j.job_types?.length ? j.job_types : [j.job_type]).join(', ')}</div></div>
        <div><span className="muted small">Experience</span><div>{j.exp_min}–{j.exp_max || j.exp_min}+ years</div></div>
        <div><span className="muted small">Posted</span><div>{ago(j.posted_at)}</div></div>
      </div>
      <Benchmark jobId={j.id} />
      {cand && !j.applied && <Alumni jobId={j.id} company={j.company.name} />}
      <h3 style={{ marginTop: 14 }}>Skills</h3>
      <div>{j.skills.map((s) => <span key={s} className={`chip ${j.match?.matched.includes(s) ? 'ok' : j.match?.missing.includes(s) ? 'bad' : ''}`}>{s}</span>)}</div>
      {j.benefits?.length > 0 && <><h3 style={{ marginTop: 14 }}>Benefits</h3><div>{j.benefits.map((b) => <span className="chip ok" key={b}>{b}</span>)}</div></>}
      {j.sponsored && <p className="small muted" style={{ marginTop: 10 }}>Sponsored: the employer paid to promote this job.</p>}
      <h3 style={{ marginTop: 14 }}>{j.jd ? 'Job description (JD)' : 'Full job description'}</h3>
      <JdFile file={j.jd_file} preview="closed" />
      <JdView jd={j.jd} compact />
      {j.jd ? (!j.jd_only && j.description && <><h3 style={{ marginTop: 14 }}>Additional details</h3><RichText text={j.description} /></>) : <RichText text={j.description} />}
    </article>
  )
}
