import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, getToken, toast, useAuth, useFetch } from '../api'
import { Empty, ErrorBox, Skeleton, ago } from '../components/ui'

const fmt = (iso) => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', hour12: true })

async function downloadIcs(id) {
  try {
    const res = await fetch(`/api/interviews/${id}/ics`, { headers: { Authorization: 'Bearer ' + getToken() } })
    if (!res.ok) throw new Error('Could not create the calendar file')
    const a = document.createElement('a')
    a.href = URL.createObjectURL(await res.blob()); a.download = `interview-${id}.ics`; a.click()
  } catch (e) { toast(e.message) }
}

/** Candidate: confirm a time, ask to reschedule, add to calendar. Recruiters see the same list (read-only) at /recruiter/interviews. */
export function Interviews({ recruiter = false }) {
  const { user } = useAuth()
  const { data, error, loading, reload } = useFetch(recruiter ? '/recruiter/interviews' : '/interviews')
  const [ask, setAsk] = useState(null)
  const [text, setText] = useState('')
  const act = async (path, body, msg) => { try { await api(path, { method: 'POST', body }); toast(msg); setAsk(null); setText(''); reload() } catch (e) { toast(e.message) } }
  const label = { proposed: 'Waiting for a time', confirmed: 'Confirmed', reschedule_requested: 'Reschedule requested', completed: 'Done', cancelled: 'Cancelled' }
  return (
    <>
      <h1>{recruiter ? 'Interviews' : 'My interviews'}</h1>
      <p className="muted small">All times are India time (IST). You get a reminder 24 hours and 1 hour before.</p>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : !data?.length ? <Empty icon="📅" title="No interviews yet">{recruiter ? 'Schedule one from a job pipeline.' : 'When a recruiter invites you, it appears here.'}</Empty> : data.map((iv) => (
        <div className="card" key={iv.id}>
          <div className="spread"><div><h3>{iv.job.title} <span className="muted small">· {recruiter ? iv.candidate : iv.company}</span></h3>
            <div className="muted small">{iv.portal_room ? 'Video call on this website' : iv.mode} · {iv.duration_min} min {!iv.portal_room && iv.location && <>· {/^https?:/.test(iv.location) ? <a href={iv.location} target="_blank" rel="noopener noreferrer">{iv.location}</a> : iv.location}</>}</div></div>
            <span className={`chip ${iv.status === 'confirmed' ? 'ok' : iv.status === 'cancelled' ? 'bad' : 'warn'}`}>{label[iv.status]}</span></div>
          {iv.notes && <p className="small">{iv.notes}</p>}
          {iv.scheduled_at && <p><strong>📅 {fmt(iv.scheduled_at)}</strong></p>}
          {iv.candidate_message && <p className="small muted">Candidate: “{iv.candidate_message}”</p>}
          {!recruiter && ['proposed', 'reschedule_requested'].includes(iv.status) && (
            <div><div className="small muted">{iv.status === 'proposed' ? 'Pick a time:' : 'You asked for a new time. Pick one if the recruiter sent new options:'}</div>
              <div className="row nogrow" style={{ margin: '6px 0' }}>{iv.slots.map((s) => <button key={s} className="btn secondary" onClick={() => act(`/interviews/${iv.id}/confirm`, { slot: s }, 'Interview confirmed')}>{fmt(s)}</button>)}</div></div>)}
          {iv.portal_room && iv.status === 'confirmed' && (
            <div className="join-box">
              {iv.can_join ? <Link className="btn" to={`/interviews/${iv.id}/room`}>🎥 Join video interview</Link>
                : <button className="btn" disabled title="The room opens 15 minutes before the interview">🎥 Join video interview</button>}
              {!iv.can_join && iv.opens_at && <span className="small muted">Opens {fmt(iv.opens_at)} (15 minutes before)</span>}
            </div>)}
          <div className="row nogrow">
            {iv.status === 'confirmed' && <><a className="btn secondary sm" href={iv.google_calendar_url} target="_blank" rel="noopener noreferrer">+ Google Calendar</a><button className="btn secondary sm" onClick={() => downloadIcs(iv.id)}>Download .ics (Apple / Outlook)</button></>}
            {!recruiter && ['proposed', 'confirmed'].includes(iv.status) && <button className="btn ghost sm" onClick={() => setAsk(iv.id)}>Request different time</button>}
            {['proposed', 'confirmed', 'reschedule_requested'].includes(iv.status) && <button className="btn ghost sm" onClick={() => confirm('Cancel this interview?') && act(`/interviews/${iv.id}/cancel`, undefined, 'Cancelled')}>Cancel</button>}
            {recruiter && iv.status === 'confirmed' && <button className="btn sm" onClick={() => act(`/recruiter/interviews/${iv.id}/complete`, undefined, 'Marked done')}>Mark done</button>}
            {recruiter && iv.status === 'reschedule_requested' && <Link className="btn sm" to={`/recruiter/jobs/${iv.job.id}/pipeline`}>Send new times</Link>}
          </div>
          {ask === iv.id && <div style={{ marginTop: 8 }}><textarea aria-label="Message to recruiter" placeholder="Which days or times suit you?" value={text} onChange={(e) => setText(e.target.value)} maxLength={500} style={{ minHeight: 70 }} /><button className="btn sm" style={{ marginTop: 6 }} onClick={() => act(`/interviews/${iv.id}/reschedule`, { message: text }, 'Request sent')}>Send request</button></div>}
        </div>))}
    </>
  )
}

export function RecruiterInterviews() { return <Interviews recruiter /> }

export function Referrals() {
  const { data, error, loading, reload } = useFetch('/referrals')
  const answer = async (id, accept) => { try { await api(`/referrals/${id}/respond`, { method: 'POST', body: { accept } }); toast(accept ? 'Accepted. Please refer them in your company portal.' : 'Declined'); reload() } catch (e) { toast(e.message) } }
  const incoming = data?.filter((r) => !r.mine) || []
  const mine = data?.filter((r) => r.mine) || []
  return (
    <>
      <h1>Referrals</h1>
      <p className="muted small">Ask alumni of your college for a referral from a job page. Offer referrals yourself in Profile details (&ldquo;Open to refer&rdquo;).</p>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : (
        <>
          <h2>Requests to me</h2>
          {!incoming.length ? <p className="muted">No one has asked you yet.</p> : incoming.map((r) => (
            <div className="card" key={r.id}><div className="spread"><div><strong>{r.other.name}</strong> wants a referral for <Link to={`/jobs/${r.job.id}`}>{r.job.title}</Link> at {r.job.company}<div className="small muted">{ago(r.at)}</div>{r.message && <p className="small">“{r.message}”</p>}</div>
              {r.status === 'pending' ? <div className="row nogrow"><button className="btn sm" onClick={() => answer(r.id, true)}>Accept</button><button className="btn secondary sm" onClick={() => answer(r.id, false)}>Decline</button></div> : <span className={`chip ${r.status === 'accepted' ? 'ok' : 'bad'}`}>{r.status}</span>}</div></div>))}
          <h2 style={{ marginTop: 22 }}>My requests</h2>
          {!mine.length ? <p className="muted">You have not asked anyone. Open a job and look for the alumni box.</p> : mine.map((r) => (
            <div className="card" key={r.id}><div className="spread"><div>You asked <strong>{r.other.name}</strong> for <Link to={`/jobs/${r.job.id}`}>{r.job.title}</Link> at {r.job.company}</div><span className={`chip ${r.status === 'accepted' ? 'ok' : r.status === 'declined' ? 'bad' : 'warn'}`}>{r.status}</span></div></div>))}
        </>)}
    </>
  )
}

export function Roadmap() {
  const [target, setTarget] = useState('')
  const [applied, setApplied] = useState('')
  const { data, error, loading, reload } = useFetch('/candidate/roadmap?target=' + encodeURIComponent(applied))
  useEffect(() => { if (data && !target) setTarget(data.target) }, [data, target])
  return (
    <>
      <h1>Your 6-month career roadmap</h1>
      <form className="searchbar" onSubmit={(e) => { e.preventDefault(); setApplied(target) }} role="search">
        <input aria-label="Target role" value={target} onChange={(e) => setTarget(e.target.value)} placeholder="Target role, e.g. Senior Backend Engineer" maxLength={80} />
        <button className="btn">Build plan</button>
      </form>
      {data?.suggested_targets?.length > 0 && <div style={{ margin: '8px 0' }}>{data.suggested_targets.slice(0, 8).map((t) => <button key={t} className="chip info" style={{ cursor: 'pointer', border: 0 }} onClick={() => { setTarget(t); setApplied(t) }}>{t}</button>)}</div>}
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton n={4} /> : data && (
        <>
          <div className="grid g3" style={{ marginTop: 10 }}>
            <div className="card"><div className="muted small">Target</div><div className="stat" style={{ fontSize: '1.2rem' }}>{data.target}</div></div>
            <div className="card"><div className="muted small">Your match with these jobs today</div><div className="stat">{data.avg_match}%</div></div>
            <div className="card"><div className="muted small">Skills to learn</div><div>{data.missing_skills.length ? data.missing_skills.map((s) => <span className="chip bad" key={s}>{s}</span>) : <span className="chip ok">none, you have them all</span>}</div></div>
          </div>
          {data.note && <div className="alert warn">{data.note}</div>}
          <p className="muted small">Based on {data.jobs_considered} live jobs. Skills most asked for: {data.needed_skills.join(', ') || 'n/a'}.</p>
          <ol className="roadmap">
            {data.months.map((m) => (
              <li key={m.month} className="card">
                <div className="month">Month {m.month}</div><h3>{m.title}</h3>
                <ul>{m.tasks.map((t) => <li key={t}>{t}</li>)}</ul>
                {m.resources.map((r) => <a key={r.url} href={r.url} target="_blank" rel="noopener noreferrer" className="res-link">📚 {r.title} <span className="muted">(free)</span></a>)}
              </li>))}
          </ol>
        </>)}
    </>
  )
}
