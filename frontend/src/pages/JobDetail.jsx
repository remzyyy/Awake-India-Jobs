import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, toast, useAuth, useFetch } from '../api'
import { Alumni, Benchmark, CompanySiteApply, QuotaNote, WhatsAppApply } from '../components/JobExtras'
import { JdFile, JdView } from '../components/JdSections'
import MatchExplainer from '../components/MatchExplainer'
import { RichText } from '../components/RichText'
import { ErrorBox, JobCard, Rating, ResponseBadge, Skeleton, ago, salary } from '../components/ui'

function jsonLd(j) {
  const ld = {
    '@context': 'https://schema.org', '@type': 'JobPosting', title: j.title, description: j.description, datePosted: j.posted_at, validThrough: j.expires_at,
    employmentType: (j.job_type || 'Full-time').toUpperCase().replace('-', '_'), hiringOrganization: { '@type': 'Organization', name: j.company.name, sameAs: j.company.website },
    jobLocation: { '@type': 'Place', address: { '@type': 'PostalAddress', addressLocality: j.location, addressCountry: 'IN' } },
  }
  if (j.work_mode === 'Remote') ld.jobLocationType = 'TELECOMMUTE'
  if (j.salary_min || j.salary_max) ld.baseSalary = { '@type': 'MonetaryAmount', currency: 'INR', value: { '@type': 'QuantitativeValue', minValue: (j.salary_min || 0) * 100000, maxValue: (j.salary_max || 0) * 100000, unitText: 'YEAR' } }
  return ld
}

export default function JobDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  const nav = useNavigate()
  const { data: j, error, loading, reload } = useFetch('/jobs/' + id)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [draftAt, setDraftAt] = useState(null)
  useEffect(() => {
    if (user?.role !== 'candidate') return
    api(`/jobs/${id}/draft`).then((r) => { if (r.draft) { setNote(r.draft.cover_note); setDraftAt(r.draft.updated_at) } }).catch(() => {})
  }, [id, user])
  useEffect(() => {
    if (!j) return
    document.title = `${j.title} at ${j.company.name} | Awake India Jobs`
    const s = document.createElement('script')
    s.type = 'application/ld+json'; s.text = JSON.stringify(jsonLd(j)); document.head.appendChild(s)
    return () => { s.remove(); document.title = 'Awake India Jobs - AI Job Board' }
  }, [j])
  if (loading) return <Skeleton h={160} n={2} />
  if (error) return <ErrorBox error={error} retry={reload} />
  async function apply() {
    if (!user) return nav('/login', { state: { from: '/jobs/' + id } })
    setBusy(true)
    try { await api(`/jobs/${id}/apply`, { method: 'POST', body: { cover_note: note } }); toast('Application sent!'); reload() } catch (e) { toast(e.message) }
    setBusy(false)
  }
  async function saveDraft() {
    try { await api(`/jobs/${id}/draft`, { method: 'PUT', body: { cover_note: note } }); setDraftAt(new Date().toISOString()); toast('Draft saved') } catch (e) { toast(e.message) }
  }
  async function discardDraft() {
    try { await api(`/jobs/${id}/draft`, { method: 'DELETE' }); setDraftAt(null); setNote(''); toast('Draft deleted') } catch (e) { toast(e.message) }
  }
  async function save() {
    if (!user) return nav('/login')
    try { await api(`/jobs/${id}/save`, { method: j.saved ? 'DELETE' : 'POST' }); reload() } catch (e) { toast(e.message) }
  }
  return (
    <div className="layout-2" style={{ gridTemplateColumns: '1fr 320px' }}>
      <article className="card">
        <div className="row nogrow"><div className="logo-box job" style={{ width: 54, height: 54, borderRadius: 12, background: 'var(--primary-soft)', color: 'var(--primary)', display: 'grid', placeItems: 'center', fontWeight: 800 }}>{j.company.name[0]}</div>
          <div><h1 style={{ marginBottom: 2 }}>{j.title}</h1><div className="muted"><Link to={`/companies/${j.company.id}`}>{j.company.name}</Link> <Rating company={j.company} /> · {j.location}</div><div className="small"><ResponseBadge company={j.company} full /></div></div></div>
        <div className="job-meta" style={{ marginTop: 12 }}><span>💼 {j.exp_min}–{j.exp_max || j.exp_min}+ yrs</span><span>💰 {salary(j)}</span><span>🏠 {j.work_mode}</span><span>🕒 {(j.job_types?.length ? j.job_types : [j.job_type]).join(', ')}</span><span>Posted {ago(j.posted_at)}</span></div>
        {j.status !== 'published' && <div className="alert warn">This job is {j.status} and not visible to candidates.</div>}
        <Benchmark jobId={j.id} />
        {user?.role === 'candidate' && !j.applied && j.easy_apply && <Alumni jobId={j.id} company={j.company.name} />}
        <h2 style={{ marginTop: 18 }}>Job description</h2>
        {j.benefits?.length > 0 && <><h3>Benefits</h3><div style={{ marginBottom: 10 }}>{j.benefits.map((b) => <span className="chip ok" key={b}>{b}</span>)}</div></>}
        <JdFile file={j.jd_file} preview="open" />
        <JdView jd={j.jd} />
        {j.jd ? (!j.jd_only && j.description && <><h3 style={{ marginTop: 18 }}>Additional details</h3><RichText text={j.description} /></>) : <RichText text={j.description} />}
        <h3 style={{ marginTop: 18 }}>Skills</h3>
        <div>{j.skills.map((s) => <span key={s} className={`chip ${j.match?.matched.includes(s) ? 'ok' : j.match?.missing.includes(s) ? 'bad' : ''}`}>{s}</span>)}</div>
        {j.company.description && <><h3 style={{ marginTop: 18 }}>About {j.company.name}</h3><p className="muted">{j.company.description}</p></>}
      </article>
      <aside>
        <div className="card">
          {user?.role === 'candidate' && <MatchExplainer jobId={j.id} />}
          {user?.role === 'candidate' && !j.match && <p className="small muted">Add skills to your <Link to="/profile">profile</Link> to see your match score.</p>}
          {(!user || user.role === 'candidate') && j.status === 'published' && !j.easy_apply && <CompanySiteApply job={j} block />}
          {(!user || user.role === 'candidate') && j.status === 'published' && j.easy_apply && (
            j.applied ? <div className="alert ok">✓ You applied. <Link to="/applications">Track it</Link></div> : (
              <>
                {user && <QuotaNote />}<label htmlFor="cn">Note to recruiter (optional)</label><textarea id="cn" value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} style={{ minHeight: 70 }} />
                <button className="btn" style={{ width: '100%', marginTop: 10 }} onClick={apply} disabled={busy}>{busy ? 'Applying…' : 'Apply now'}</button>
                {user?.role === 'candidate' && (
                  <div style={{ marginTop: 8 }}>
                    <button className="btn secondary" style={{ width: '100%' }} onClick={saveDraft} disabled={!note.trim()}>📝 Save as draft</button>
                    {draftAt && <div className="small muted" style={{ marginTop: 4 }}>Draft saved {ago(draftAt)}. <button className="btn ghost sm" onClick={discardDraft}>Delete draft</button></div>}
                  </div>)}
                {user?.role === 'candidate' && <div style={{ marginTop: 8 }}><WhatsAppApply jobId={j.id} title={j.title} /></div>}
              </>))}
          {user?.role === 'candidate' && <Link to={`/assessments?job=${j.id}`} className="btn secondary" style={{ width: '100%', marginTop: 8 }}>📝 Take the skill test for this job</Link>}
          {user?.role === 'candidate' && <Link to={`/mock-interview?job=${j.id}`} className="btn secondary" style={{ width: '100%', marginTop: 8 }}>🎤 Practise a mock interview for this job</Link>}
          {user?.role === 'candidate' && <Link to={`/resume-builder?tab=ats&job=${j.id}`} className="btn secondary" style={{ width: '100%', marginTop: 8 }}>📊 Check my ATS score for this job</Link>}
          {user?.role === 'candidate' && <button className="btn secondary" style={{ width: '100%', marginTop: 8 }} onClick={save}>{j.saved ? '★ Saved' : '☆ Save job'}</button>}
          {user?.role === 'recruiter' && <p className="small muted">Recruiter preview.</p>}
        </div>
        {j.similar?.length > 0 && <div style={{ marginTop: 14 }}><h3>Similar jobs</h3>{j.similar.map((s) => <JobCard key={s.id} job={s} />)}</div>}
      </aside>
    </div>
  )
}
