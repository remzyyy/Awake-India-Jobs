import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, toast, useFetch } from '../api'
import { Avatar } from './ui'

/** Market pay for similar roles from anonymous reports + advertised jobs. */
export function Benchmark({ jobId }) {
  const { data: b } = useFetch(`/jobs/${jobId}/benchmark`)
  if (!b || (!b.enough && !b.advertised_jobs)) return null
  return (
    <div className="bench">
      <h3 style={{ marginTop: 0 }}>Is the pay fair?</h3>
      {b.enough ? <p className="small" style={{ margin: 0 }}>Similar roles typically pay <strong>₹{b.p25}–{b.p75} LPA</strong> (median ₹{b.median}L). <span className="muted">{b.basis}</span></p>
        : <p className="small muted" style={{ margin: 0 }}>Not enough salary data for this role yet.</p>}
      {b.advertised_avg != null && <p className="small muted" style={{ margin: '4px 0 0' }}>Advertised on this site: about ₹{b.advertised_avg}L average across {b.advertised_jobs} job{b.advertised_jobs === 1 ? '' : 's'}. <Link to="/salaries">Share your salary</Link></p>}
    </div>
  )
}

/** Ask alumni from your college who work at this company for a referral. */
export function Alumni({ jobId, company }) {
  const { data, reload } = useFetch(`/jobs/${jobId}/alumni`)
  const [open, setOpen] = useState(null)
  const [msg, setMsg] = useState('')
  if (!data) return null
  if (!data.college) return <p className="small muted">Add your college in <Link to="/profile">Profile details</Link> to find alumni who can refer you.</p>
  if (!data.alumni.length) return <p className="small muted">No {data.college} alumni at {company} have offered referrals yet.</p>
  async function ask(id) {
    try { await api('/referrals', { method: 'POST', body: { job_id: jobId, referrer_id: id, message: msg } }); toast('Referral request sent'); setOpen(null); setMsg(''); reload() } catch (e) { toast(e.message) }
  }
  return (
    <div className="bench">
      <h3 style={{ marginTop: 0 }}>🎓 {data.college} alumni at {company}</h3>
      {data.alumni.map((a) => (
        <div key={a.user_id} style={{ margin: '8px 0' }}>
          <div className="spread"><span className="row nogrow" style={{ flexWrap: 'nowrap' }}><Avatar name={a.name} src={a.photo_url} size={34} /><span><strong>{a.name}</strong><div className="small muted">{a.headline}</div></span></span>
            {a.request ? <span className={`chip ${a.request === 'accepted' ? 'ok' : a.request === 'declined' ? 'bad' : 'warn'}`}>{a.request}</span> : <button className="btn secondary sm" onClick={() => setOpen(open === a.user_id ? null : a.user_id)}>Ask for referral</button>}</div>
          {open === a.user_id && <div style={{ marginTop: 6 }}><textarea aria-label="Message" placeholder="Say hello and why you are a good fit (optional)" value={msg} onChange={(e) => setMsg(e.target.value)} maxLength={1000} style={{ minHeight: 70 }} /><button className="btn sm" style={{ marginTop: 6 }} onClick={() => ask(a.user_id)}>Send request</button></div>}
        </div>))}
    </div>
  )
}

/** Daily application limit + quality gate, shown next to the Apply button. */
export function QuotaNote() {
  const { data: q } = useFetch('/applications/quota')
  if (!q) return null
  if (q.gate_reasons.length) return <div className="alert warn small">To apply: {q.gate_reasons.join('; ')}. <Link to="/profile">Update profile</Link></div>
  return <div className="small muted" style={{ margin: '6px 0' }}>Applications left in the last 24 hours: <strong>{q.remaining}</strong> of {q.limit}. Choose the jobs you like most.</div>
}

export function WhatsAppApply({ jobId, title }) {
  const { data: meta } = useFetch('/meta')
  if (!meta?.whatsapp_number) return null
  const text = encodeURIComponent(`APPLY ${jobId}`)
  return <a className="btn secondary" href={`https://wa.me/${meta.whatsapp_number}?text=${text}`} target="_blank" rel="noopener noreferrer" aria-label={`Apply to ${title} on WhatsApp`}>💬 Apply on WhatsApp</a>
}

/** Jobs copied from a company's own careers page: the candidate applies there. */
export function CompanySiteApply({ job, block }) {
  return (
    <div className={block ? 'csa block' : 'csa'}>
      <a className="btn" href={job.apply_url} target="_blank" rel="noopener noreferrer nofollow" style={block ? { width: '100%' } : undefined}>
        Apply on company site
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={{ marginLeft: 6, verticalAlign: '-2px' }}><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></svg>
        <span className="sr-only"> (opens {job.company.name}'s careers page in a new tab)</span>
      </a>
      {job.source === 'adzuna' && <p className="small muted" style={{ margin: '6px 0 0' }}><a href="https://www.adzuna.in" target="_blank" rel="noopener noreferrer">Jobs by Adzuna</a></p>}
      {block && <p className="small muted" style={{ margin: '8px 0 0' }}>This job is listed on {job.company.name}'s own careers page. You apply there, so it will not show in My applications. Save it here to keep track.</p>}
    </div>
  )
}
