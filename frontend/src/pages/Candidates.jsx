import { useState } from 'react'
import { api, toast, useFetch } from '../api'
import { Avatar, Empty, ErrorBox, Field, Pager, Skeleton, Verified } from '../components/ui'

export default function Candidates() {
  const jobs = useFetch('/recruiter/jobs')
  const [f, setF] = useState({ q: '', skills: '', location: '', min_exp: '', max_exp: '', job_id: '' })
  const [applied, setApplied] = useState(f)
  const [page, setPage] = useState(1)
  const [msg, setMsg] = useState(null)
  const qs = new URLSearchParams(Object.entries(applied).filter(([, v]) => v !== '')).toString()
  const { data, error, loading, reload } = useFetch(`/recruiter/candidates?${qs}&page=${page}`)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  async function send() {
    try { await api('/messages', { method: 'POST', body: { recipient_id: msg.id, body: msg.text } }); toast('Message sent'); setMsg(null) } catch (e) { toast(e.message) }
  }
  return (
    <>
      <h1>Find talent</h1>
      <form className="card" onSubmit={(e) => { e.preventDefault(); setApplied(f); setPage(1) }}>
        <div className="row">
          <Field label="Keywords"><input value={f.q} onChange={set('q')} placeholder="backend developer" /></Field>
          <Field label="Must-have skills"><input value={f.skills} onChange={set('skills')} placeholder="python, sql" /></Field>
          <Field label="Location"><input value={f.location} onChange={set('location')} /></Field>
          <Field label="Min exp"><input type="number" min="0" value={f.min_exp} onChange={set('min_exp')} /></Field>
          <Field label="Max exp"><input type="number" min="0" value={f.max_exp} onChange={set('max_exp')} /></Field>
          <Field label="Rank against job (AI)"><select value={f.job_id} onChange={set('job_id')}><option value="">None</option>{jobs.data?.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}</select></Field>
        </div>
        <button className="btn" style={{ marginTop: 14 }}>Search</button>
      </form>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton n={3} /> : !data?.items.length ? <Empty title="No candidates found">Loosen the filters. Only candidates with a visible profile appear.</Empty> : data.items.map((c) => (
        <div className="card" key={c.id}>
          <div className="spread"><div className="row nogrow" style={{ flexWrap: 'nowrap', minWidth: 0 }}>{c.masked ? <span className="av av-ini" style={{ width: 46, height: 46 }} aria-hidden="true">?</span> : <Avatar name={c.name} src={c.photo_url} size={46} />}<div style={{ flex: '1 1 auto', minWidth: 0, overflowWrap: 'anywhere' }}><h3>{c.name} {c.verified && <Verified skills={c.verified_skills} score={c.github_score} />}</h3><div className="muted small">{c.headline || 'No headline'} · {c.location} · {c.experience_years} yrs{c.expected_ctc ? ` · expects ₹${c.expected_ctc} LPA` : ''}</div></div></div>
            {(applied.job_id || applied.q || applied.skills) && <span className={`match ${c.score >= 70 ? 'hi' : c.score >= 45 ? 'mid' : 'lo'}`}>✨ {Math.round(c.score)}%</span>}</div>
          <div>{c.skills.slice(0, 10).map((s) => <span className={`chip ${c.verified_skills?.includes(s) ? 'ok' : ''}`} key={s}>{s}{c.verified_skills?.includes(s) ? ' ✓' : ''}</span>)}</div>
          {c.masked && c.projects?.length > 0 && <div className="small muted">Projects: {c.projects.map((p) => p.title).join(', ')}</div>}
          {c.reason && <div className="small muted">{c.reason}</div>}
          <button className="btn secondary sm" style={{ marginTop: 8 }} disabled={!c.open_to_messages} title={c.open_to_messages ? '' : 'This candidate only accepts messages from companies they applied to'} onClick={() => setMsg({ id: c.id, name: c.name, text: '' })}>Message</button>
        </div>))}
      {data && <Pager page={data.page} pages={data.pages} onPage={setPage} />}
      {msg && (
        <div className="card" style={{ position: 'fixed', left: '50%', top: '30%', transform: 'translateX(-50%)', zIndex: 40, width: 'min(460px, 92vw)' }} role="dialog" aria-label="Send message">
          <h3>Message {msg.name}</h3><textarea autoFocus value={msg.text} onChange={(e) => setMsg({ ...msg, text: e.target.value })} maxLength={3000} />
          <div className="row nogrow" style={{ marginTop: 10 }}><button className="btn" onClick={send} disabled={!msg.text.trim()}>Send</button><button className="btn secondary" onClick={() => setMsg(null)}>Cancel</button></div>
        </div>)}
    </>
  )
}
