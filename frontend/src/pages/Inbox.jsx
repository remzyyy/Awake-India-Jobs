import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api, toast, useAuth, useFetch } from '../api'
import { Empty, ErrorBox, Skeleton, ago } from '../components/ui'

export function Notifications() {
  const { data, error, loading, reload } = useFetch('/notifications')
  const nav = useNavigate()
  const marked = useRef(false)
  // viewing the list counts as reading: clear the bell badge once it has loaded
  useEffect(() => {
    if (!data || marked.current || !data.unread) return
    marked.current = true
    api('/notifications/read', { method: 'POST' }).then(() => window.dispatchEvent(new Event('notif-refresh'))).catch(() => {})
  }, [data])
  return (
    <>
      <div className="spread"><h1>Notifications</h1><button className="btn secondary sm" onClick={async () => { await api('/notifications/read', { method: 'POST' }); window.dispatchEvent(new Event('notif-refresh')); reload() }}>Mark all read</button></div>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : data?.items.length ? data.items.map((n) => (
        <div key={n.id} className={`card notif ${n.read ? '' : 'unread'}`} style={{ cursor: n.link ? 'pointer' : 'default' }} onClick={() => n.link && nav(n.link)}>
          <strong>{n.title}</strong> <span className="muted small">· {ago(n.at)}</span><div className="small muted">{n.body}</div></div>)) : <Empty icon="🔔" title="You are all caught up">New alerts and application updates appear here.</Empty>}
    </>
  )
}

const toDate = (d) => new Date(String(d) + (String(d).endsWith('Z') ? '' : 'Z'))
const sameDay = (a, b) => a.toDateString() === b.toDateString()
function shortDate(d) {
  const t = toDate(d), now = new Date()
  if (sameDay(t, now)) return t.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', hour12: true })
  return t.toLocaleDateString('en-IN', t.getFullYear() === now.getFullYear() ? { day: 'numeric', month: 'short' } : { day: 'numeric', month: 'short', year: 'numeric' })
}
function dayLabel(d) {
  const t = toDate(d), now = new Date(), y = new Date(now); y.setDate(now.getDate() - 1)
  if (sameDay(t, now)) return 'Today'
  if (sameDay(t, y)) return 'Yesterday'
  return t.toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long', year: t.getFullYear() === now.getFullYear() ? undefined : 'numeric' })
}
const timeOf = (d) => toDate(d).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', hour12: true })
const TONES = ['#0e7c86', '#8a4b1f', '#5b4bb7', '#1f6f43', '#b23a48', '#2f5d9e', '#946200']
const tone = (s = '') => TONES[[...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7) % TONES.length]
const title = (p) => p?.company || p?.name || ''
const ordinal = (n) => n + (n % 10 === 1 && n % 100 !== 11 ? 'st' : n % 10 === 2 && n % 100 !== 12 ? 'nd' : n % 10 === 3 && n % 100 !== 13 ? 'rd' : 'th')
const longDate = (d) => { const t = toDate(d); return `${ordinal(t.getDate())} ${t.toLocaleDateString('en-IN', { month: 'long' })} ${t.getFullYear()}` }
const inr = (n) => '₹' + Math.round(n).toLocaleString('en-IN')
const RATE = { hour: 'an hour', day: 'a day', week: 'a week', month: 'a month', year: 'a year' }
function payText(j) {
  const p = j.pay || {}, per = RATE[p.rate] || 'a year'
  if (p.min || p.max) {
    if (p.mode === 'starting' || (p.min && !p.max)) return `From ${inr(p.min)} ${per}`
    if (p.mode === 'maximum' || (!p.min && p.max)) return `Up to ${inr(p.max)} ${per}`
    if (p.mode === 'exact' || p.min === p.max) return `${inr(p.min)} ${per}`
    return `${inr(p.min)} - ${inr(p.max)} ${per}`
  }
  if (j.salary_min && j.salary_max) return `${inr(j.salary_min * 1e5)} - ${inr(j.salary_max * 1e5)} a year`
  if (j.salary_min || j.salary_max) return `${inr((j.salary_min || j.salary_max) * 1e5)} a year`
  return ''
}
const MODE = { Onsite: 'In-person', Remote: 'Remote', Hybrid: 'Hybrid work' }

function PartyAvatar({ p, size = 52 }) {
  const label = title(p)
  if (p?.photo_url) return <img className="mx-av" src={p.photo_url} alt="" width={size} height={size} style={{ width: size, height: size, borderRadius: '50%' }} />
  const ini = label.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('') || '?'
  return <span className="mx-av" aria-hidden="true" style={{ width: size, height: size, background: tone(label), fontSize: size * 0.36, borderRadius: p?.company ? 10 : '50%' }}>{ini}</span>
}

const Dots = <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="12" cy="5" r="2" /><circle cx="12" cy="12" r="2" /><circle cx="12" cy="19" r="2" /></svg>
const People = <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="9" cy="8" r="4" /><path d="M1.5 20c0-4 3.4-6.5 7.5-6.5s7.5 2.5 7.5 6.5z" /><circle cx="17" cy="9" r="3" opacity=".75" /><path d="M17.5 13.6c3 .3 5 2.4 5 5.4H18c0-2-.6-3.8-1.9-5.1z" opacity=".75" /></svg>
const Briefcase = <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M9 3h6a2 2 0 0 1 2 2v2h3a2 2 0 0 1 2 2v3H2V9a2 2 0 0 1 2-2h3V5a2 2 0 0 1 2-2zm0 4h6V5H9zM2 13.5h8V15h4v-1.5h8V19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2z" /></svg>
const Pin = <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M8 3h8M9 3v6l-3 5h12l-3-5V3M12 14v7" /></svg>
const Clip = <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M21 11.5l-8.6 8.6a5.5 5.5 0 0 1-7.8-7.8l8.6-8.6a3.7 3.7 0 0 1 5.2 5.2l-8.6 8.6a1.8 1.8 0 0 1-2.6-2.6L15 7" /></svg>
const fileSize = (n) => (!n ? '' : n < 1024 ? `${n} B` : n < 1048576 ? `${Math.round(n / 1024)} KB` : `${(n / 1048576).toFixed(1)} MB`)
const Star = <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="m12 2 3 6.6 7.2.7-5.4 4.8 1.6 7.1L12 17.5l-6.4 3.7 1.6-7.1L1.8 9.3 9 8.6z" /></svg>

function useOutside(open, close) {
  const ref = useRef()
  useEffect(() => {
    if (!open) return
    const h = (e) => { if (ref.current && !ref.current.contains(e.target)) close() }
    const k = (e) => e.key === 'Escape' && close()
    document.addEventListener('mousedown', h); document.addEventListener('keydown', k)
    return () => { document.removeEventListener('mousedown', h); document.removeEventListener('keydown', k) }
  }, [open, close])
  return ref
}

function JobPanel({ job }) {
  const types = [...(job.job_types?.length ? job.job_types : [job.job_type].filter(Boolean)), MODE[job.work_mode]].filter(Boolean)
  const pay = payText(job)
  const c = job.company
  return (
    <aside className="mx-job card">
      <div className="mx-job-head">
        <PartyAvatar p={{ name: c.name, company: c.name }} size={80} />
        <div className="mx-job-head-text">
          <h2>{job.title}</h2>
          <div className="mx-job-co"><Link to={`/companies/${c.id}`}>{c.name}</Link>{c.rating != null && <Link to={`/companies/${c.id}`} className="mx-rating" aria-label={`Rated ${c.rating} out of 5`}>{c.rating}{Star}</Link>}</div>
          {job.location && <Link to={`/jobs?location=${encodeURIComponent(job.location)}`} className="mx-job-loc">{job.location}</Link>}
        </div>
      </div>
      <div className="mx-job-body">
        {types.length > 0 && <><h3>Job type</h3><ul>{types.map((t) => <li key={t}>{t}</li>)}</ul></>}
        {pay && <><h3>Salary</h3><ul><li>{pay}</li></ul></>}
        {(job.exp_min > 0 || job.exp_max > 0) && <><h3>Experience</h3><ul><li>{job.exp_max ? `${job.exp_min}–${job.exp_max} years` : `${job.exp_min}+ years`}</li></ul></>}
        {job.benefits?.length > 0 && <><h3>Benefits</h3><ul>{job.benefits.slice(0, 6).map((b) => <li key={b}>{b}</li>)}</ul></>}
        <Link className="mx-job-full" to={`/jobs/${job.id}`}>View full job description</Link>
      </div>
    </aside>
  )
}
const BackIcon = <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M15 18l-6-6 6-6" /></svg>
const Illustration = (
  <svg width="260" height="190" viewBox="0 0 260 190" aria-hidden="true">
    <path d="M40 60 L200 48 L222 160 L22 160 Z" fill="#f6cfa4" opacity=".85" />
    <circle cx="178" cy="62" r="50" fill="#ef9a7c" /><path d="M210 92 L238 104 L204 104 Z" fill="#ef9a7c" />
    <rect x="58" y="78" width="138" height="64" rx="16" transform="rotate(-5 127 110)" fill="#1f6f8b" />
    <path d="M84 138 L66 176 L104 140 Z" fill="#1f6f8b" />
    <circle cx="98" cy="114" r="7" fill="#fff" /><circle cx="124" cy="111" r="7" fill="#fff" /><circle cx="150" cy="108" r="7" fill="#fff" />
  </svg>
)

export function Messages() {
  const [sp, setSp] = useSearchParams()
  const threads = useFetch('/messages/threads')
  const active = sp.get('with')
  const convo = useFetch(active ? '/messages/with/' + active : '/health')
  const [filter, setFilter] = useState('all')
  const [q, setQ] = useState('')
  const [text, setText] = useState('')
  const end = useRef()
  const box = useRef()
  const [online, setOnline] = useState(navigator.onLine)
  const [menu, setMenu] = useState('')
  const closeMenu = useCallback(() => setMenu(''), [])
  const menuRef = useOutside(!!menu, closeMenu)
  useEffect(() => {
    const on = () => setOnline(true), off = () => setOnline(false)
    window.addEventListener('online', on); window.addEventListener('offline', off)
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off) }
  }, [])
  // keep the list and the open chat fresh without a page reload
  useEffect(() => {
    const t = setInterval(() => { threads.reload(); if (active) convo.reload() }, 15000)
    return () => clearInterval(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active])
  const count = convo.data?.messages?.length
  useEffect(() => { end.current?.scrollIntoView?.({ block: 'end' }) }, [count, active])
  useEffect(() => { if (active && convo.data?.user) { window.dispatchEvent(new Event('notif-refresh')); threads.reload() } }, [active, !!convo.data]) // eslint-disable-line react-hooks/exhaustive-deps
  const [file, setFile] = useState(null)
  const fileInput = useRef()
  useEffect(() => { setText(''); setMenu(''); setFile(null) }, [active])
  const [sending, setSending] = useState(false)
  const lock = useRef(false)  // blocks a second submit (double click, Enter + click) while the first is in flight
  async function send(e) {
    e?.preventDefault()
    const body = text.trim()
    if ((!body && !file) || lock.current) return
    lock.current = true; setSending(true); setText('')
    const sent = file
    try {
      if (sent) {
        const fd = new FormData(); fd.append('recipient_id', active); fd.append('body', body); fd.append('file', sent)
        await api('/messages/file', { method: 'POST', form: fd })
        setFile(null)
      } else await api('/messages', { method: 'POST', body: { recipient_id: Number(active), body } })
      convo.reload(); threads.reload()
    } catch (x) { setText(body); toast(x.message) }
    lock.current = false; setSending(false)
    box.current?.focus()
  }
  function pickFile(e) {
    const f = e.target.files[0]
    e.target.value = ''
    if (!f) return
    if (!/\.(pdf|docx?|txt|jpe?g|png|webp)$/i.test(f.name)) return toast('You can send PDF, Word, text or image files (JPG, PNG, WEBP)')
    if (f.size > 5 * 1024 * 1024) return toast('File is too large (max 5 MB)')
    setFile(f)
  }
  async function openFile(m) {
    try { const b = await api(`/messages/${m.id}/file`, { blob: true }); const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = m.file.name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 10000) } catch (x) { toast(x.message) }
  }
  async function togglePin() {
    const on = convo.data?.pinned
    try { await api(`/messages/pin/${active}`, { method: on ? 'DELETE' : 'POST' }); toast(on ? 'Conversation unpinned' : 'Conversation pinned to the top'); convo.reload(); threads.reload() } catch (x) { toast(x.message) }
  }
  const all = threads.data || threads.previous || []
  const s = q.trim().toLowerCase()
  const list = all.filter((t) => (filter === 'unread' ? t.unread > 0 : true) && (!s || `${t.name} ${t.company || ''} ${t.last}`.toLowerCase().includes(s)))
  const unreadTotal = all.reduce((n, t) => n + (t.unread || 0), 0)
  const who = convo.data?.user
  const msgs = convo.data?.messages || []
  const job = convo.data?.job
  const appl = convo.data?.application
  const { user: me } = useAuth()

  return (
    <div className={`mx ${active ? 'mx-open' : ''} ${job ? 'mx-has-job' : ''}`}>
      <aside className="mx-side card">
        <div className="mx-side-head">
          <div className="spread"><h1>Messages</h1><span className={`mx-status ${online ? '' : 'off'}`}><i />{online ? 'Online' : 'Offline'}</span></div>
          <select className="mx-select" value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Show">
            <option value="all">Inbox</option>
            <option value="unread">Unread{unreadTotal ? ` (${unreadTotal})` : ''}</option>
          </select>
          {all.length > 4 && <input className="mx-search" type="search" placeholder="Search messages" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search messages" />}
        </div>
        <div className="mx-list" role="list">
          {threads.loading && !threads.previous ? <div style={{ padding: 16 }}><Skeleton n={3} h={56} /></div>
            : threads.error ? <div style={{ padding: 16 }}><ErrorBox error={threads.error} retry={threads.reload} /></div>
            : list.length ? list.map((t) => {
              const on = String(t.user_id) === active
              return (
                <button key={t.user_id} role="listitem" className={`mx-item ${on ? 'on' : ''} ${t.unread ? 'unread' : ''}`} onClick={() => setSp({ with: t.user_id })} aria-current={on ? 'true' : undefined}>
                  <PartyAvatar p={t} />
                  <span className="mx-item-body">
                    <span className="mx-item-top"><span className="mx-name">{title(t)}</span>{t.pinned && <span className="mx-pinned" title="Pinned" aria-label="Pinned">{Pin}</span>}<span className="mx-date">{shortDate(t.at)}</span></span>
                    {(t.job_title || t.company) && <span className="mx-person">{t.job_title || t.name}</span>}
                    <span className="mx-item-bottom"><span className="mx-last">{t.mine ? 'You: ' : ''}{t.last}</span>{t.unread > 0 && <span className="mx-badge" aria-label={`${t.unread} unread`}>{t.unread}</span>}</span>
                  </span>
                </button>
              )
            }) : <div className="mx-none">{filter === 'unread' ? 'No unread messages.' : s ? `Nothing matches “${q}”.` : <>No conversations yet.<br /><span className="small">When an employer messages you, or you message one, it shows up here.</span></>}</div>}
        </div>
      </aside>

      <section className="mx-main card">
        {!active ? (
          <div className="mx-welcome">{Illustration}<h2>Welcome to Messages</h2><p>Select a conversation to view and respond.</p></div>
        ) : convo.error ? <div style={{ padding: 24 }}><ErrorBox error={convo.error} retry={convo.reload} /></div>
          : !who ? <div style={{ padding: 24 }}><Skeleton n={3} /></div> : (
          <>
            <header className="mx-head">
              <button className="icon-btn mx-back" onClick={() => setSp({})} aria-label="Back to conversations">{BackIcon}</button>
              <PartyAvatar p={job ? { name: job.company.name, company: job.company.name } : who} size={40} />
              <div className="mx-head-text">
                <strong>{job ? job.title : title(who)}</strong>
                <span className="small muted">{job ? (who.role === 'candidate' ? who.name : job.company.name) : who.company ? `${who.name} · Recruiter` : who.role === 'recruiter' ? 'Recruiter' : who.role === 'candidate' ? 'Candidate' : ''}</span>
              </div>
              <div className="mx-head-actions" ref={menuRef}>
                <button className="mx-people" onClick={() => setMenu(menu === 'people' ? '' : 'people')} aria-expanded={menu === 'people'}>{People}<span>2 people</span></button>
                <button className="icon-btn" onClick={() => setMenu(menu === 'more' ? '' : 'more')} aria-label="More options" aria-expanded={menu === 'more'}>{Dots}</button>
                {menu === 'people' && (
                  <div className="mx-pop card" role="dialog" aria-label="People in this conversation">
                    <div className="mx-pop-title">In this conversation</div>
                    <div className="mx-person-row"><PartyAvatar p={who} size={34} /><span><strong>{who.name}</strong><span className="small muted">{who.company ? `Recruiter · ${who.company}` : who.role === 'candidate' ? 'Candidate' : who.role}</span></span></div>
                    <div className="mx-person-row"><PartyAvatar p={{ name: me?.name || me?.email, photo_url: me?.photo_url }} size={34} /><span><strong>{me?.name || me?.email} (you)</strong><span className="small muted">{me?.role === 'candidate' ? 'Candidate' : me?.role === 'recruiter' ? 'Recruiter' : me?.role}</span></span></div>
                  </div>
                )}
                {menu === 'more' && (
                  <div className="mx-pop mx-pop-menu card" role="menu">
                    {job && <Link role="menuitem" to={`/jobs/${job.id}`}>View job</Link>}
                    {job && <Link role="menuitem" to={`/companies/${job.company.id}`}>View company</Link>}
                    {who.role === 'candidate' && job && me?.role === 'recruiter' && <Link role="menuitem" to={`/recruiter/jobs/${job.id}/pipeline`}>Open in pipeline</Link>}
                    {me?.role === 'candidate' && <Link role="menuitem" to="/applications">My applications</Link>}
                    <button role="menuitem" onClick={() => { setMenu(''); setSp({}) }}>Close conversation</button>
                  </div>
                )}
              </div>
            </header>
            <div className="mx-body" aria-live="polite">
              {job && (
                <div className="mx-intro">
                  {appl?.applied_at && <p>{who.role === 'candidate' ? `${who.name} applied` : 'You applied'} to this position on {longDate(appl.applied_at)}.</p>}
                  <Link to={`/jobs/${job.id}`}>View job</Link>
                  <div className="mx-jobcard">
                    <div className="mx-jobcard-head">{Briefcase}<strong>Job details</strong></div>
                    <div className="mx-jobcard-body">
                      <strong className="mx-jobcard-title">{job.title}</strong>
                      {payText(job) && <div><b>Salary:</b> {payText(job)}</div>}
                      {job.location && <div><b>Location:</b> {job.location}</div>}
                      {job.job_type && <div><b>Job type:</b> {job.job_type}</div>}
                    </div>
                  </div>
                </div>
              )}
              {msgs.length === 0 && <div className="mx-none">Say hello to start the conversation.</div>}
              {msgs.map((m, i) => {
                const prev = msgs[i - 1]
                const newDay = !prev || !sameDay(toDate(prev.at), toDate(m.at))
                const grouped = prev && !newDay && prev.mine === m.mine
                return (
                  <div key={m.id}>
                    {newDay && <div className="mx-day"><span>{dayLabel(m.at)}</span></div>}
                    <div className={`mx-row ${m.mine ? 'mine' : ''} ${grouped ? 'grouped' : ''}`}>
                      <div className="mx-bubble">
                        {m.file && <button type="button" className="mx-file" onClick={() => openFile(m)} title="Download">{Clip}<span className="mx-file-name">{m.file.name}</span><span className="mx-file-size">{fileSize(m.file.size)}</span></button>}
                        {m.body}<span className="mx-time">{timeOf(m.at)}</span>
                      </div>
                    </div>
                  </div>
                )
              })}
              <div ref={end} />
            </div>
            <form className="mx-compose" onSubmit={send}>
              <div className="mx-compose-top">
                <textarea ref={box} value={text} rows={3} maxLength={3000} placeholder="Write your message" aria-label="Message"
                  onChange={(e) => setText(e.target.value)}
                  onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }} />
                <button type="button" className={`icon-btn mx-tool ${convo.data?.pinned ? 'on' : ''}`} onClick={togglePin} aria-pressed={!!convo.data?.pinned}
                  aria-label={convo.data?.pinned ? 'Unpin conversation' : 'Pin conversation'} title={convo.data?.pinned ? 'Unpin conversation' : 'Pin conversation to the top'}>{Pin}</button>
              </div>
              {file && <div className="mx-chip">{Clip}<span className="mx-file-name">{file.name}</span><span className="mx-file-size">{fileSize(file.size)}</span><button type="button" className="mx-chip-x" onClick={() => setFile(null)} aria-label="Remove file">×</button></div>}
              <div className="mx-compose-bar">
                <input ref={fileInput} type="file" hidden accept=".pdf,.doc,.docx,.txt,.jpg,.jpeg,.png,.webp" onChange={pickFile} />
                <button type="button" className="icon-btn mx-tool" onClick={() => fileInput.current.click()} aria-label="Attach a file" title="Attach a file (PDF, Word, image · max 5 MB)">{Clip}</button>
                <span className="mx-hint small muted">Enter to send · Shift + Enter for a new line</span>
                <button className="btn mx-send" disabled={sending || (!text.trim() && !file)}>{sending ? 'Sending…' : 'Send'}</button>
              </div>
            </form>
          </>
        )}
      </section>
      {active && job && <JobPanel job={job} />}
    </div>
  )
}
