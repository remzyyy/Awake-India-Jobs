import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, toast, useFetch } from '../api'
import { Empty, ErrorBox, Field, JobCard, Skeleton, SplitJobs, ago, fmtDate } from '../components/ui'

export function Recommended() {
  const { data, error, loading, reload } = useFetch('/jobs/recommended')
  return (
    <>
      <h1>Recommended for you</h1>
      <p className="muted">Ranked by AI similarity between your profile and each job. <Link to="/profile">Improve your profile</Link> for better matches.</p>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton n={4} /> : data?.length ? <SplitJobs jobs={data} onChange={reload} /> : <Empty title="No recommendations yet">Add skills to your profile first.</Empty>}
    </>
  )
}

const STAGES = ['Applied', 'Viewed', 'Shortlisted', 'Interview', 'Selected', 'Offer']
export function Applications() {
  const placements = useFetch('/placements')
  async function report(id) {
    if (!window.confirm('Report an offer received outside Awake India? The employer and admin will be notified.')) return
    try {
      await api('/placements/'+id+'/status',{method:'POST',body:{status:'offered'}})
      placements.reload()
      toast('Offer reported. Open Offers & joining to confirm your status.')
    } catch (e) { toast(e.message) }
  }
  const { data, error, loading, reload } = useFetch('/applications')
  async function withdraw(id) {
    if (!confirm('Withdraw this application?')) return
    try { await api('/applications/' + id, { method: 'DELETE' }); reload() } catch (e) { toast(e.message) }
  }
  const drafts = useFetch('/drafts')
  async function dropDraft(jobId) {
    if (!confirm('Delete this draft?')) return
    try { await api(`/jobs/${jobId}/draft`, { method: 'DELETE' }); drafts.reload() } catch (e) { toast(e.message) }
  }
  return (
    <>
      <div className="spread"><h1>My applications</h1><Link className="btn" to="/placements">Offers & joining</Link></div>
      {drafts.data?.length > 0 && (
        <section aria-label="Drafts">
          <h2>Drafts</h2>
          {drafts.data.map((d) => (
            <div className="card" key={d.id}>
              <div className="spread"><div><h3>{d.job.title}</h3><div className="muted small">{d.job.company.name} · Saved {ago(d.updated_at)}</div></div><span className="chip">Draft</span></div>
              <p className="small muted" style={{ whiteSpace: 'pre-wrap' }}>{d.cover_note.slice(0, 160)}{d.cover_note.length > 160 ? '…' : ''}</p>
              <Link className="btn sm" to={`/jobs/${d.job.id}`}>Continue &amp; apply</Link> <button className="btn ghost sm" onClick={() => dropDraft(d.job.id)}>Delete</button>
            </div>))}
          <h2>Submitted</h2>
        </section>)}
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : !data?.length ? <Empty icon="📭" title="No applications yet">Find a role on the <Link to="/jobs">jobs page</Link>.</Empty> : data.map((a) => {
        const idx = STAGES.indexOf(a.status)
        return (
          <div className="card" key={a.id}>
            <div className="spread"><div><h3><Link to={`/jobs/${a.job.id}`}>{a.job.title}</Link></h3><div className="muted small">{a.job.company.name} · Applied {ago(a.applied_at)} · {Math.round(a.match_score)}% match</div></div>
              <span className={`chip ${a.status === 'Rejected' ? 'bad' : a.status === 'Offer' ? 'ok' : 'info'}`}>{a.status}</span></div>
            <ol aria-label="Progress" style={{ display: 'flex', listStyle: 'none', padding: 0, gap: 6, flexWrap: 'wrap', margin: '12px 0' }}>
              {STAGES.map((s, i) => <li key={s} className={`chip ${a.status === 'Rejected' ? '' : i <= idx ? 'ok' : ''}`}>{i <= idx && a.status !== 'Rejected' ? '✓ ' : ''}{s}</li>)}
              {a.status === 'Rejected' && <li className="chip bad">Rejected</li>}
            </ol>
            {a.status === 'Rejected' && (a.feedback || a.reject_reason) && (
              <div className="feedback"><strong>Why: {{ skills: 'Skills did not match', experience: 'Not enough experience', position_filled: 'Position already filled', other: 'Other reason' }[a.reject_reason] || 'Not selected'}</strong>
                {a.feedback && <div className="small">💡 {a.feedback}</div>}</div>)}
            {a.referred && <div className="small"><span className="chip info">Referral attached</span></div>}
            <details className="small muted"><summary>History</summary>{a.history.map((h, i) => <div key={i}>{h.status} · {fmtDate(h.at)}</div>)}</details>
            {placements.data?.records.some(p=>p.id===a.id) ?
              <Link className="btn sm secondary" to={'/placements?application='+a.id}>Offer, joining & feedback</Link> :
              <><button className="btn sm secondary" onClick={()=>report(a.id)}>Report an outside offer</button>
              {['Applied', 'Viewed'].includes(a.status) && <button className="btn ghost sm" onClick={() => withdraw(a.id)}>Withdraw</button>}</>}
          </div>
        )
      })}
    </>
  )
}

export function Saved() {
  const { data, error, loading, reload } = useFetch('/saved')
  return (
    <>
      <h1>Saved jobs</h1>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : data?.length ? data.map((j) => <JobCard key={j.id} job={j} onChange={reload} />) : <Empty icon="⭐" title="Nothing saved">Tap Save on any job to keep it here.</Empty>}
    </>
  )
}

export function Alerts() {
  const { data, error, loading, reload } = useFetch('/alerts')
  const blank = { keywords: '', location: '', work_mode: '', min_salary: '', frequency: 'instant' }
  const [f, setF] = useState(blank)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  async function add(e) {
    e.preventDefault()
    try { await api('/alerts', { method: 'POST', body: { ...f, min_salary: f.min_salary === '' ? null : Number(f.min_salary) } }); setF(blank); toast('Alert created'); reload() } catch (x) { toast(x.message) }
  }
  return (
    <>
      <h1>Job alerts</h1>
      <p className="muted">We notify you (and email you) when a new job matches.</p>
      <form className="card" onSubmit={add}>
        <div className="row">
          <Field label="Keywords (comma separated)"><input value={f.keywords} onChange={set('keywords')} placeholder="python, django" /></Field>
          <Field label="Location"><input value={f.location} onChange={set('location')} /></Field>
          <Field label="Work mode"><select value={f.work_mode} onChange={set('work_mode')}><option value="">Any</option><option>Remote</option><option>Hybrid</option><option>Onsite</option></select></Field>
          <Field label="Min salary (LPA)"><input type="number" min="0" value={f.min_salary} onChange={set('min_salary')} /></Field>
          <Field label="Frequency"><select value={f.frequency} onChange={set('frequency')}><option value="instant">Instant</option><option value="daily">Daily</option><option value="weekly">Weekly</option></select></Field>
        </div>
        <button className="btn" style={{ marginTop: 14 }}>Create alert</button>
      </form>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton n={1} /> : data?.map((a) => (
        <div className="card spread" key={a.id}><div><strong>{a.keywords || 'Any keyword'}</strong> <span className="muted small">· {a.location || 'Anywhere'} · {a.work_mode || 'Any mode'} · {a.min_salary ? `₹${a.min_salary}+ LPA` : 'Any salary'} · {a.frequency}</span></div>
          <button className="btn danger sm" onClick={async () => { await api('/alerts/' + a.id, { method: 'DELETE' }); reload() }}>Delete</button></div>))}
    </>
  )
}
