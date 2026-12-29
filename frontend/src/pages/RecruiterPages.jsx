import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, toast, useFetch } from '../api'
import { Empty, ErrorBox, Field, Skeleton, ago } from '../components/ui'

const STATUS_CHIP = { published: 'ok', draft: '', closed: 'bad', expired: 'warn', removed: 'bad' }

export function RecJobs() {
  const { data, error, loading, reload } = useFetch('/recruiter/jobs')
  const co = useFetch('/recruiter/company')
  const act = async (path, method = 'POST', msg) => { try { await api(path, { method }); if (msg) toast(msg); reload() } catch (e) { toast(e.message) } }
  return (
    <>
      <div className="spread"><h1>My jobs</h1><Link className="btn" to="/recruiter/jobs/new">+ Post a job</Link></div>
      <p><Link to="/placements">Track offers, joining confirmations & invoices →</Link></p>
      {co.data && co.data.status === 'rejected' && <div className="alert error">Your company has been blocked by the portal team, so new jobs cannot be published. <Link to="/recruiter/company">View company</Link></div>}
      {co.data && co.data.status !== 'rejected' && !co.data.verified && <div className="alert warn small">Your jobs go live as soon as you publish. Candidates see a <strong>Verified</strong> badge on companies that registered with a company email address. <Link to="/recruiter/company">Complete company profile</Link></div>}
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : !data?.length ? <Empty icon="📝" title="No jobs yet">Create your first job. Use the AI writer to draft the description.</Empty> : data.map((j) => (
        <div className="card" key={j.id}>
          <div className="spread"><div><h3>{j.title} <span className={`chip ${STATUS_CHIP[j.status] || ''}`}>{j.status}</span>{j.flagged && <span className="chip bad">flagged</span>}{j.sponsored && <span className="tag gold" style={{ marginLeft: 6 }}>Sponsored · {j.sponsor_plan}</span>}</h3>
            <div className="muted small">{[j.location, j.work_mode, `👁 ${j.views} views`, `${j.applications} applicants`].filter(Boolean).join(' · ')}</div></div>
            <div className="row nogrow">
              <Link className="btn secondary sm" to={`/recruiter/jobs/${j.id}/pipeline`}>Pipeline</Link>
              <Link className="btn secondary sm" to={`/recruiter/jobs/${j.id}/edit`}>Edit</Link>
              {j.status !== 'published' && <button className="btn sm" onClick={() => act(`/recruiter/jobs/${j.id}/publish`, 'POST', 'Job published')}>Publish</button>}
              {j.status === 'published' && (j.sponsored ? <button className="btn secondary sm" onClick={() => act(`/recruiter/jobs/${j.id}/sponsor/stop`, 'POST', 'Sponsorship stopped')}>Stop sponsoring</button> : <Link className="btn secondary sm" to={`/recruiter/jobs/${j.id}/sponsor`}>Promote</Link>)}
              {j.status === 'published' && <button className="btn secondary sm" onClick={() => act(`/recruiter/jobs/${j.id}/close`, 'POST', 'Job closed')}>Close</button>}
              <button className="btn secondary sm" onClick={() => act(`/recruiter/jobs/${j.id}/duplicate`, 'POST', 'Duplicated as draft')}>Duplicate</button>
              <button className="btn ghost sm" onClick={() => confirm('Delete this job?') && act(`/recruiter/jobs/${j.id}`, 'DELETE', 'Deleted')}>Delete</button>
            </div></div>
          {j.spam_reasons?.length > 0 && <div className="alert error small">Held for review: {j.spam_reasons.join('; ')}</div>}
        </div>))}
    </>
  )
}

export function JobForm() {
  const { id } = useParams()
  const nav = useNavigate()
  const existing = useFetch(id ? '/recruiter/jobs/' + id : '/health')
  const [f, setF] = useState({ title: '', description: '', location: '', work_mode: 'Hybrid', job_type: 'Full-time', salary_min: '', salary_max: '', exp_min: 0, exp_max: 3, skills: '', level: '' })
  const [err, setErr] = useState('')
  const [gen, setGen] = useState(false)
  useEffect(() => { const j = existing.data; if (id && j?.title) setF({ ...j, skills: j.skills.join(', '), salary_min: j.salary_min ?? '', salary_max: j.salary_max ?? '', level: '' }) }, [existing.data, id])
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const skills = () => f.skills.split(',').map((s) => s.trim()).filter(Boolean)
  async function generate() {
    if (!f.title) return setErr('Enter a job title first')
    setGen(true); setErr('')
    try { const r = await api('/recruiter/generate-jd', { method: 'POST', body: { title: f.title, skills: skills(), level: f.level, location: f.location, work_mode: f.work_mode } }); setF((x) => ({ ...x, description: r.description })); toast('Draft written. Review and edit it.') } catch (e) { setErr(e.message) }
    setGen(false)
  }
  async function submit(e, publish = false) {
    e.preventDefault(); setErr('')
    const body = { title: f.title, description: f.description, location: f.location, work_mode: f.work_mode, job_type: f.job_type, salary_min: f.salary_min === '' ? null : Number(f.salary_min), salary_max: f.salary_max === '' ? null : Number(f.salary_max), exp_min: Number(f.exp_min), exp_max: Number(f.exp_max), skills: skills() }
    try {
      const j = await api(id ? '/recruiter/jobs/' + id : '/recruiter/jobs', { method: id ? 'PUT' : 'POST', body })
      if (publish) await api(`/recruiter/jobs/${j.id}/publish`, { method: 'POST' })
      toast(publish ? 'Job published' : 'Saved as draft'); nav('/recruiter/jobs')
    } catch (x) { setErr(x.message) }
  }
  return (
    <form className="card" onSubmit={submit}>
      <h1>{id ? 'Edit job' : 'Post a job'}</h1>
      <div className="row"><Field label="Job title"><input required minLength={3} value={f.title} onChange={set('title')} maxLength={150} /></Field><Field label="Level (for AI writer)"><select value={f.level} onChange={set('level')}><option value="">Any</option><option>Entry</option><option>Mid</option><option>Senior</option><option>Lead</option></select></Field></div>
      <div className="row"><Field label="Location"><input value={f.location} onChange={set('location')} /></Field><Field label="Work mode"><select value={f.work_mode} onChange={set('work_mode')}><option>Onsite</option><option>Hybrid</option><option>Remote</option></select></Field><Field label="Type"><select value={f.job_type} onChange={set('job_type')}><option>Full-time</option><option>Part-time</option><option>Contract</option><option>Internship</option></select></Field></div>
      <div className="row"><Field label="Min salary (LPA) *" hint="Required: jobs with pay get more applicants"><input type="number" required min="0.1" step="0.5" value={f.salary_min} onChange={set('salary_min')} /></Field><Field label="Max salary (LPA) *"><input type="number" required min="0.1" step="0.5" value={f.salary_max} onChange={set('salary_max')} /></Field><Field label="Min experience (yrs)"><input type="number" min="0" value={f.exp_min} onChange={set('exp_min')} /></Field><Field label="Max experience (yrs)"><input type="number" min="0" value={f.exp_max} onChange={set('exp_max')} /></Field></div>
      <Field label="Required skills (comma separated)"><input value={f.skills} onChange={set('skills')} placeholder="python, fastapi, sql" /></Field>
      <div className="spread" style={{ marginTop: 12 }}><label style={{ margin: 0 }} htmlFor="desc">Description</label><button type="button" className="btn secondary sm" onClick={generate} disabled={gen}>{gen ? 'Writing…' : '✨ Write with AI'}</button></div>
      <textarea id="desc" required minLength={20} style={{ minHeight: 280 }} value={f.description} onChange={set('description')} maxLength={10000} />
      {err && <div className="alert error" role="alert">{err}</div>}
      <div className="row nogrow" style={{ marginTop: 16 }}><button className="btn secondary">Save draft</button><button type="button" className="btn" onClick={(e) => submit(e, true)}>Save &amp; publish</button></div>
    </form>
  )
}

export function Company() {
  const { data, error, loading, reload } = useFetch('/recruiter/company')
  const [f, setF] = useState(null)
  useEffect(() => { if (data) setF(data) }, [data])
  if (loading || !f) return error ? <ErrorBox error={error} retry={reload} /> : <Skeleton h={200} />
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  async function save(e) { e.preventDefault(); try { await api('/recruiter/company', { method: 'PUT', body: f }); toast('Company saved'); reload() } catch (x) { toast(x.message) } }
  return (
    <form className="card" onSubmit={save} style={{ maxWidth: 720 }}>
      <h1>Company profile <span className={`chip ${f.status === 'rejected' ? 'bad' : f.verified ? 'ok' : ''}`}>{f.status === 'rejected' ? 'blocked' : f.verified ? '✓ Verified' : 'Not verified'}</span></h1>
      {!f.verified && f.status !== 'rejected' && <div className="alert warn">Your jobs are live and visible to candidates. To get the <strong>Verified</strong> badge, register with an email address at your company website domain. Add a website and description so candidates trust you.</div>}
      <Field label="Company name"><input required minLength={2} value={f.name} onChange={set('name')} /></Field>
      <div className="row"><Field label="Website"><input value={f.website} onChange={set('website')} placeholder="https://" /></Field><Field label="Industry"><input value={f.industry} onChange={set('industry')} /></Field></div>
      <div className="row"><Field label="Location"><input value={f.location} onChange={set('location')} /></Field><Field label="Company size"><select value={f.size} onChange={set('size')}><option value="">Select</option><option>1-10</option><option>11-50</option><option>51-200</option><option>201-1000</option><option>1000+</option></select></Field></div>
      <Field label="About"><textarea value={f.description} onChange={set('description')} maxLength={3000} /></Field>
      <button className="btn" style={{ marginTop: 14 }}>Save</button>
    </form>
  )
}

export function Analytics() {
  const { data, error, loading, reload } = useFetch('/recruiter/analytics')
  if (loading) return <Skeleton h={120} />
  if (error) return <ErrorBox error={error} retry={reload} />
  const t = data.totals
  const max = Math.max(1, ...data.funnel.map((x) => x.count))
  return (
    <>
      <h1>Hiring analytics</h1>
      <div className="grid g3">
        {[['Jobs published', t.published], ['Total views', t.views], ['Applications', t.applications], ['View → apply', t.view_to_apply + '%'], ['Offers', t.offers], ['Avg days to offer', data.avg_time_to_offer_days ?? '–']].map(([k, v]) => <div className="card" key={k}><div className="muted small">{k}</div><div className="stat">{v}</div></div>)}
      </div>
      <div className="card" style={{ marginTop: 14 }}>
        <h3>Conversion by stage</h3>
        {t.applications === 0 ? <p className="muted">No applications yet.</p> : data.funnel.map((s) => (
          <div key={s.stage} className="row nogrow" style={{ flexWrap: 'nowrap', margin: '6px 0' }}><span style={{ width: 100 }} className="small">{s.stage}</span><div style={{ flex: 1 }}><div className="bar" style={{ width: (s.count / max) * 100 + '%' }}>{s.count}</div></div><span className="small muted" style={{ width: 52 }}>{s.conversion}%</span></div>))}
      </div>
      <div className="card"><h3>By job</h3><table><thead><tr><th>Job</th><th>Views</th><th>Applications</th><th>Conversion</th></tr></thead><tbody>
        {data.per_job.map((j) => <tr key={j.id}><td><Link to={`/recruiter/jobs/${j.id}/pipeline`}>{j.title}</Link></td><td>{j.views}</td><td>{j.applications}</td><td>{j.conversion}%</td></tr>)}</tbody></table></div>
    </>
  )
}
