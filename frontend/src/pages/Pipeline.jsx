import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, getToken, toast, useFetch } from '../api'
import { SendOffer } from './Placements'
import { Avatar, Empty, ErrorBox, MatchBadge, Skeleton, Verified, fmtDate } from '../components/ui'

const REASONS = [['skills', 'Skills do not match'], ['experience', 'Not enough experience'], ['position_filled', 'Position already filled'], ['other', 'Other reason']]

function RejectModal({ card, onClose, onDone }) {
  const [busy, setBusy] = useState(false)
  async function pick(reason) {
    setBusy(true)
    try { await api('/recruiter/applications/' + card.id, { method: 'PATCH', body: { status: 'Rejected', reason } }); toast('Rejected. The candidate gets your reason and an AI improvement tip.'); onDone() } catch (e) { toast(e.message) }
    setBusy(false)
  }
  return (
    <div className="modal-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="rj-t">
        <div className="spread"><h2 id="rj-t" style={{ margin: 0 }}>Reject {card.masked ? card.name : card.name.split(' ')[0]}?</h2><button className="icon-btn" onClick={onClose} aria-label="Close">✕</button></div>
        <p className="muted">Pick one reason. We will send it to the candidate with a short AI tip on how to improve, so they are not left guessing.</p>
        <div className="reasons">{REASONS.map(([k, t]) => <button key={k} className="btn secondary" disabled={busy} onClick={() => pick(k)}>{t}</button>)}</div>
      </div>
    </div>
  )
}

function InterviewModal({ card, onClose, onDone }) {
  const [slots, setSlots] = useState(['', '', ''])
  const [f, setF] = useState({ mode: 'Portal', location: '', duration_min: 30, notes: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const min = new Date(Date.now() + 5.5 * 3600e3 + new Date().getTimezoneOffset() * 60e3).toISOString().slice(0, 16)
  async function submit(e) {
    e.preventDefault(); setErr('')
    const chosen = slots.filter(Boolean)
    if (!chosen.length) return setErr('Add at least one time')
    setBusy(true)
    try { await api(`/recruiter/applications/${card.id}/interview`, { method: 'POST', body: { slots: chosen, ...f, duration_min: Number(f.duration_min) } }); toast('Interview invitation sent'); onDone() } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  return (
    <div className="modal-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <form className="modal" onSubmit={submit} role="dialog" aria-modal="true" aria-labelledby="iv-t">
        <div className="spread"><h2 id="iv-t" style={{ margin: 0 }}>Schedule interview</h2><button type="button" className="icon-btn" onClick={onClose} aria-label="Close">✕</button></div>
        <p className="muted small">Suggest up to 3 times (India time). The candidate picks one, and both of you get reminders 24 hours and 1 hour before.</p>
        {slots.map((s, i) => <input key={i} type="datetime-local" aria-label={`Time option ${i + 1}`} min={min} value={s} onChange={(e) => setSlots(slots.map((x, k) => (k === i ? e.target.value : x)))} style={{ marginBottom: 8 }} />)}
        <div className="row"><div><label>Where</label><select value={f.mode} onChange={(e) => setF({ ...f, mode: e.target.value })}><option value="Portal">Video call on this website</option><option value="Video">Video (my own meeting link)</option><option value="Phone">Phone call</option><option value="Onsite">In person</option></select></div>
          <div><label>Duration (min)</label><input type="number" min="15" max="240" step="15" value={f.duration_min} onChange={(e) => setF({ ...f, duration_min: e.target.value })} /></div></div>
        {f.mode === 'Portal' ? (
          <div className="info-banner" style={{ marginTop: 12 }}>🎥 <span>No link needed. After the candidate confirms a time, you both join from the <strong>Interviews</strong> page. The room opens 15 minutes before and only the two of you can enter.</span></div>
        ) : (<>
          <label>{f.mode === 'Onsite' ? 'Address' : f.mode === 'Phone' ? 'Phone number to call' : 'Meeting link'}</label>
          <input value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} maxLength={300} placeholder={f.mode === 'Video' ? 'https://meet.google.com/…' : ''} />
        </>)}
        <label>Notes for the candidate (optional)</label><textarea value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} maxLength={1000} style={{ minHeight: 70 }} />
        {err && <div className="alert error" role="alert">{err}</div>}
        <div className="row nogrow" style={{ marginTop: 14 }}><button className="btn" disabled={busy}>{busy ? 'Sending…' : 'Send invitation'}</button><button type="button" className="btn secondary" onClick={onClose}>Cancel</button></div>
      </form>
    </div>
  )
}

export default function Pipeline() {
  const { id } = useParams()
  const nav = useNavigate()
  const { data, error, loading, reload } = useFetch(`/recruiter/jobs/${id}/applications`)
  const co = useFetch('/recruiter/company')
  const placements = useFetch('/placements', [data])
  const [tab, setTab] = useState('board')
  const [over, setOver] = useState('')
  const sl = useFetch(tab === 'ai' ? `/recruiter/jobs/${id}/shortlist` : '/health', [tab, data])
  const shortlist = Array.isArray(sl.data) ? sl.data : []
  const [msg, setMsg] = useState(null)
  const [reject, setReject] = useState(null)
  const [sched, setSched] = useState(null)
  if (loading) return <Skeleton h={200} />
  if (error) return <ErrorBox error={error} retry={reload} />

  const all = Object.values(data.columns).flat()
  async function move(appId, status) {
    if (status === 'Rejected') return setReject(all.find((c) => c.id === appId) || sl.data?.find((c) => c.id === appId))
    try { await api('/recruiter/applications/' + appId, { method: 'PATCH', body: { status } }); reload() } catch (e) { toast(e.message) }
  }
  async function openResume(appId) {
    try {
      const res = await fetch(`/api/recruiter/applications/${appId}/resume`, { headers: { Authorization: 'Bearer ' + getToken() } })
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || 'No resume attached')
      window.open(URL.createObjectURL(await res.blob()), '_blank'); reload()
    } catch (e) { toast(e.message) }
  }
  async function sendMsg() {
    try { await api('/messages', { method: 'POST', body: { recipient_id: msg.id, body: msg.text, job_id: Number(id) } }); toast('Message sent'); setMsg(null) } catch (e) { toast(e.message) }
  }
  async function toggleBlind() {
    try { const r = await api('/recruiter/company/blind', { method: 'PUT', body: { enabled: !co.data.blind_mode } }); toast(r.blind_mode ? 'Blind screening on' : 'Blind screening off'); co.reload(); reload() } catch (e) { toast(e.message) }
  }
  const total = all.length
  const blind = co.data?.blind_mode
  const Card = ({ a }) => (
    <div className="kcard" draggable onDragStart={(e) => e.dataTransfer.setData('app', String(a.id))}>
      <div className="spread"><span className="row nogrow" style={{ flexWrap: 'nowrap', gap: 8 }}>{a.masked ? <span className="av av-ini" style={{ width: 30, height: 30, fontSize: 13 }} aria-hidden="true">?</span> : <Avatar name={a.name} src={a.photo_url} size={30} />}<strong>{a.name}</strong></span><MatchBadge m={{ score: a.match_score, reason: a.match_reason }} /></div>
      <div className="muted small">{a.headline || 'No headline'} · {a.experience_years} yrs{a.location ? ` · ${a.location}` : ''}</div>
      {a.verified && <div style={{ margin: '4px 0' }}><Verified skills={a.verified_skills} score={a.github_score} /></div>}
      <div>{a.skills.slice(0, 4).map((s) => <span className={`chip ${a.verified_skills?.includes(s) ? 'ok' : ''}`} key={s}>{s}{a.verified_skills?.includes(s) ? ' ✓' : ''}</span>)}</div>
      {a.masked && a.projects?.length > 0 && <div className="small muted">Projects: {a.projects.map((p) => p.title).join(', ')}</div>}
      {a.referred_by && <div className="small"><span className="chip info">Referred by {a.referred_by}</span></div>}
      {a.interview && <div className="small"><span className={`chip ${a.interview.status === 'confirmed' ? 'ok' : 'warn'}`}>Interview: {a.interview.status.replace('_', ' ')}{a.interview.scheduled_at ? ` · ${new Date(a.interview.scheduled_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}` : ''}</span></div>}
      {a.interview?.candidate_message && <div className="small muted">“{a.interview.candidate_message}”</div>}
      <div className="row nogrow" style={{ marginTop: 6 }}>
        {a.has_resume && <button className="btn ghost sm" onClick={() => openResume(a.id)} disabled={a.masked} title={a.masked ? 'Hidden until shortlisted (blind screening)' : ''}>Resume</button>}
        {!a.masked && <button className="btn ghost sm" onClick={() => setMsg({ id: a.candidate_id, name: a.name, text: '' })}>Message</button>}
        {!['Rejected', 'Offer'].includes(a.status) && !a.masked && <button className="btn ghost sm" onClick={() => setSched(a)}>Schedule</button>}
        <select aria-label={`Move ${a.name}`} value={a.status} style={{ width: 'auto', padding: '3px 6px' }} onChange={(e) => move(a.id, e.target.value)}>{data.statuses.map((s) => <option key={s}>{s}</option>)}</select>
      </div>
      {placements.data?.records.some(p=>p.id===a.id && (p.sent||p.joined))
        ? <Link to={'/placements?application='+a.id}>Track offer & joining →</Link>
        : !a.masked && ['Shortlisted','Interview','Selected','Offer'].includes(a.status) && <SendOffer id={a.id} name={a.name} reload={reload}/>}
      {a.status === 'Rejected' && a.reject_reason && <div className="small muted">Reason sent: {REASONS.find(([k]) => k === a.reject_reason)?.[1]}</div>}
    </div>
  )
  return (
    <>
      <button className="btn ghost sm" onClick={() => nav('/recruiter/jobs')}>← My jobs</button>
      <div className="spread"><h1>{data.job.title}</h1>
        <div className="row nogrow"><span className="muted">{total} applicants</span>
          {co.data && <label className="switch" title="Hide name, photo, email and resume until you shortlist"><input type="checkbox" checked={!!blind} onChange={toggleBlind} /> Blind screening</label>}</div></div>
      {blind && <div className="info-banner">🕶️ Blind screening is on. Applicants show as “Candidate #…” with skills, projects and experience only. Name, photo, email, college and resume are revealed when you move them to Shortlisted.</div>}
      <div className="tabs"><button className={tab === 'board' ? 'on' : ''} onClick={() => setTab('board')}>Kanban board</button><button className={tab === 'ai' ? 'on' : ''} onClick={() => setTab('ai')}>✨ AI shortlist</button></div>
      {tab === 'ai' && <div className="info-banner">✨ <span><strong>AI shortlist</strong> ranks everyone who applied by how well they fit <em>this</em> job: skills, experience and location. For each person it shows the strengths, the gaps and a short reason, so you can look at the best fits first. Use <strong>Shortlist</strong> or <strong>Reject</strong> right here.</span></div>}
      {total === 0 ? <Empty icon="🧑‍💼" title="No applicants yet">Share the job link to get applications. <Link to="/recruiter/candidates">Search candidates</Link> and message them.</Empty> : tab === 'board' ? (
        <div className="kanban">
          {data.statuses.map((s) => (
            <div key={s} className={`col ${over === s ? 'over' : ''}`} onDragOver={(e) => { e.preventDefault(); setOver(s) }} onDragLeave={() => setOver('')} onDrop={(e) => { e.preventDefault(); setOver(''); const aid = e.dataTransfer.getData('app'); if (aid) move(Number(aid), s) }} aria-label={s}>
              <h3>{s}<span className="chip">{data.columns[s].length}</span></h3>
              {data.columns[s].map((a) => <Card key={a.id} a={a} />)}
            </div>))}
        </div>
      ) : sl.loading ? <Skeleton /> : sl.error ? <ErrorBox error={sl.error} retry={sl.reload} /> : shortlist.map((c) => (
        <div className="card" key={c.id}>
          <div className="spread"><div className="row nogrow" style={{ flexWrap: 'nowrap' }}>{c.masked ? <span className="av av-ini" style={{ width: 44, height: 44 }} aria-hidden="true">?</span> : <Avatar name={c.name} src={c.photo_url} size={44} />}<div><h3>#{c.rank} {c.name} <span className={`chip ${c.match_score >= 70 ? 'ok' : c.match_score >= 45 ? 'warn' : 'bad'}`}>{c.recommendation}</span> {c.verified && <Verified skills={c.verified_skills} score={c.github_score} />}</h3><div className="muted small">{c.headline} · {c.experience_years} yrs · {c.location}</div></div></div><MatchBadge m={{ score: c.match_score, reason: c.summary }} /></div>
          <div className="small"><strong>Strengths:</strong> {c.strengths.length ? c.strengths.map((s) => <span className="chip ok" key={s}>{s}</span>) : 'None matched'}</div>
          <div className="small"><strong>Gaps:</strong> {c.gaps.length ? c.gaps.map((s) => <span className="chip bad" key={s}>{s}</span>) : 'None'}</div>
          <p className="small muted">{c.summary}</p>
          <div className="row nogrow"><button className="btn sm" onClick={() => move(c.id, 'Shortlisted')}>Shortlist</button><button className="btn secondary sm" onClick={() => move(c.id, 'Rejected')}>Reject</button></div>
        </div>))}
      {reject && <RejectModal card={reject} onClose={() => setReject(null)} onDone={() => { setReject(null); reload() }} />}
      {sched && <InterviewModal card={sched} onClose={() => setSched(null)} onDone={() => { setSched(null); reload() }} />}
      {msg && (
        <div className="modal-back" onMouseDown={(e) => e.target === e.currentTarget && setMsg(null)}>
          <div className="modal" role="dialog" aria-label="Send message">
            <h3>Message {msg.name}</h3><textarea autoFocus value={msg.text} onChange={(e) => setMsg({ ...msg, text: e.target.value })} maxLength={3000} />
            <div className="row nogrow" style={{ marginTop: 10 }}><button className="btn" onClick={sendMsg} disabled={!msg.text.trim()}>Send</button><button className="btn secondary" onClick={() => setMsg(null)}>Cancel</button></div>
          </div>
        </div>)}
    </>
  )
}
