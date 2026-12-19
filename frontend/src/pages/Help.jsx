import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, toast, useAuth, useFetch } from '../api'
import { RichText } from '../components/RichText'
import { Empty, ErrorBox, Skeleton, ago } from '../components/ui'

export const STATUS = {
  ai_answered: ['AI answered', 'info'],
  open: ['With the team', 'warn'],
  answered: ['Team replied', 'ok'],
  closed: ['Closed', ''],
}
const Chevron = <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m9 6 6 6-6 6" /></svg>
const SearchIcon = <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>

function HelpNav() {
  const { user } = useAuth()
  const { pathname } = useLocation()
  const [sp] = useSearchParams()
  const links = [['/help', 'Topics'], ['/help/guides', 'Guides'], ['/help/contact', 'Contact']]
  if (user) links.push(['/help/queries', 'My queries'])
  return (
    <nav className="help-nav" aria-label="Help Center">
      <Link to="/help" className="help-brand">Help Center <span>for students &amp; job seekers</span></Link>
      {links.map(([to, t]) => <NavLink key={to} to={to} end className={({ isActive }) => (isActive ? 'on' : '')}>{t}</NavLink>)}
      {pathname !== '/help' && pathname !== '/help/guides' && <div className="help-nav-search"><SearchBox initial={pathname === '/help/search' ? sp.get('q') || '' : ''} compact /></div>}
    </nav>
  )
}

function HelpFooter() {
  return (
    <section className="help-foot">
      <div>
        <h2>We're here to help</h2>
        <p className="muted">Search the Help Center for quick answers, or ask your question. Our AI replies at once, and the Awake India Tech team takes over when you need a person.</p>
        <div className="row nogrow"><Link to="/help" className="btn secondary">Help Center</Link><Link to="/help/contact" className="btn">Contact support</Link></div>
      </div>
      <div className="help-foot-cols">
        <div><h3>Job seekers</h3><Link to="/profile">Add your resume</Link><Link to="/resume-builder">Resume builder</Link><Link to="/salaries">Salaries</Link><Link to="/jobs">Browse jobs</Link></div>
        <div><h3>Help</h3><Link to="/help/topics/account">Account &amp; login</Link><Link to="/help/topics/payments">Payments &amp; refunds</Link><Link to="/help/topics/technical">Technical support</Link><Link to="/help/articles/scam-warning">Scam warning</Link></div>
      </div>
    </section>
  )
}

function Shell({ children }) {
  return <div className="help"><HelpNav />{children}<HelpFooter /></div>
}

function SearchBox({ initial = '', compact = false }) {
  const [q, setQ] = useState(initial)
  const nav = useNavigate()
  const loc = useLocation()
  useEffect(() => setQ(initial), [initial])
  return (
    <form className={`help-search ${compact ? 'compact' : ''}`} role="search" onSubmit={(e) => {
      e.preventDefault()
      if (!q.trim()) return
      const url = '/help/search?q=' + encodeURIComponent(q.trim())
      // searching the same words again still replays the summary: every search gets a fresh history key
      nav(url, { replace: loc.pathname + loc.search === url, state: { at: Date.now() } })
    }}>
      {SearchIcon}<input value={q} onChange={(e) => setQ(e.target.value)} placeholder={compact ? 'Search for articles' : 'Search how-tos and more'} aria-label="Search the Help Center" maxLength={200} />
    </form>
  )
}

function ArticleRow({ a, onHover, active }) {
  return (
    <Link to={`/help/articles/${a.slug}`} className={`help-row ${active ? 'on' : ''}`} onMouseEnter={onHover} onFocus={onHover}>
      <span>{a.title}</span><span className="help-read">Read article {Chevron}</span>
    </Link>
  )
}

function TopicCards({ topics, all }) {
  const shown = all ? topics : topics.slice(0, 5)
  return (
    <div className="help-topics">
      {shown.map((t) => <Link key={t.slug} to={`/help/topics/${t.slug}`} className="help-topic"><strong><span aria-hidden="true">{t.icon}</span> {t.title}</strong><span className="muted">{t.articles} article{t.articles === 1 ? '' : 's'}</span></Link>)}
      {!all && topics.length > 5 && <Link to="/help/topics" className="help-topic help-all">View all topics {Chevron}</Link>}
    </div>
  )
}

export function HelpHome({ tab = 'topics' }) {
  const { data, error, loading, reload } = useFetch('/help')
  const [peek, setPeek] = useState(0)
  return (
    <Shell>
      <section className="help-hero">
        <h1>Hi, how can we help?</h1>
        <SearchBox />
      </section>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : data && (
        <>
          <section className="help-sec">
            <h2 className="help-h">Popular articles</h2>
            <div className="help-popular">
              <div className="help-list">{data.popular.map((a, i) => <ArticleRow key={a.slug} a={a} active={i === peek} onHover={() => setPeek(i)} />)}</div>
              {data.popular[peek] && <aside className="help-peek" aria-live="polite"><h3>{data.popular[peek].title}</h3><p className="muted">{data.popular[peek].summary}</p><span className="chip">{data.popular[peek].topic_title}</span></aside>}
            </div>
          </section>
          <section className="help-sec">
            <div className="help-tabs" role="tablist">
              <Link role="tab" aria-selected={tab === 'topics'} className={tab === 'topics' ? 'on' : ''} to="/help">Topics</Link>
              <Link role="tab" aria-selected={tab === 'guides'} className={tab === 'guides' ? 'on' : ''} to="/help/guides">Guides</Link>
            </div>
            {tab === 'topics' ? <TopicCards topics={data.topics} /> : (
              <div className="help-topics">{data.guides.map((g) => <Link key={g.slug} to={`/help/articles/${g.slug}`} className="help-topic"><strong>{g.title}</strong><span className="muted">{g.summary}</span></Link>)}</div>
            )}
          </section>
          <AskCta />
        </>
      )}
    </Shell>
  )
}

function AskCta() {
  return (
    <section className="help-ask card">
      <div><h2>Didn't find your answer?</h2><p className="muted">Ask us about the website, the app, jobs, training or internships. Our AI answers in seconds, and the Awake India Tech team replies if you need a person.</p></div>
      <Link to="/help/contact" className="btn">Ask a question</Link>
    </section>
  )
}

export function HelpAllTopics() {
  const { data, error, loading, reload } = useFetch('/help')
  return (
    <Shell>
      <h1 className="help-title">All topics</h1>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : data && <TopicCards topics={data.topics} all />}
      <AskCta />
    </Shell>
  )
}

export function HelpTopic() {
  const { topic } = useParams()
  const home = useFetch('/help')
  const { data, error, loading, reload } = useFetch('/help/articles?topic=' + encodeURIComponent(topic))
  const t = home.data?.topics.find((x) => x.slug === topic)
  return (
    <Shell>
      <div className="help-crumb"><Link to="/help">Help Center</Link> › <Link to="/help/topics">Topics</Link></div>
      <h1 className="help-title">{t ? `${t.icon} ${t.title}` : 'Topic'}</h1>
      {t && <p className="muted">{t.blurb}</p>}
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : <div className="help-list">{data?.map((a) => <ArticleRow key={a.slug} a={a} />)}</div>}
      <AskCta />
    </Shell>
  )
}

const SummaryIcon = <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M6 2h9l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zm8 1.5V8h4.5zM10.5 10a3.5 3.5 0 1 0 1.9 6.4l2.3 2.3 1.1-1.1-2.3-2.3A3.5 3.5 0 0 0 10.5 10zm0 1.5a2 2 0 1 1 0 4 2 2 0 0 1 0-4z" /></svg>

// Reveals text a few words at a time, like the AI is writing it. Screen readers get the full text at once.
function TypeOut({ text, onDone }) {
  const words = text.split(/(\s+)/)
  const reduce = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  const [n, setN] = useState(reduce ? words.length : 0)
  useEffect(() => {
    if (reduce) { onDone?.(); return }
    setN(0)
    let i = 0
    const t = setInterval(() => { i += 2; setN(i); if (i >= words.length) { clearInterval(t); onDone?.() } }, 45)
    return () => clearInterval(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text])
  const done = n >= words.length
  return (
    <p>
      <span className="sr-only">{text}</span>
      <span aria-hidden="true">{words.slice(0, n).join('')}{!done && <span className="type-caret" />}</span>
    </p>
  )
}

export function HelpSearch() {
  const [sp] = useSearchParams()
  const q = sp.get('q') || ''
  const { data, error, loading, reload } = useFetch('/help/search?q=' + encodeURIComponent(q))
  const { key: searchKey } = useLocation()
  const [typed, setTyped] = useState(false)
  useEffect(() => setTyped(false), [q, searchKey])
  return (
    <Shell>
      <div className="help-results">
        <h1 className="help-results-title">Results for “<strong>{q}</strong>”</h1>
        <ErrorBox error={error} retry={reload} />
        {loading ? <Skeleton /> : !data?.results.length ? (
          <Empty icon="🤔" title="No articles found">Try other words, or <Link to={'/help/contact?q=' + encodeURIComponent(q)}>ask the question</Link> and we will answer it.</Empty>
        ) : (
          <>
            {data.summary && (
              <section className="help-summary" aria-label="Top result summary">
                <h2>{SummaryIcon} Top result summary</h2>
                <TypeOut key={searchKey} text={data.summary} onDone={() => setTyped(true)} />
                {typed && <Link to={`/help/articles/${data.top}`} className="small help-fade">Read the full article</Link>}
              </section>)}
            <div className="help-result-list">
              {data.results.map((a) => (
                <Link key={a.slug} to={`/help/articles/${a.slug}`} className="help-result">
                  <div><div className="help-kind">{a.kind}</div><div className="help-result-title">{a.title}</div><div className="muted">{a.summary}</div></div>
                  {Chevron}
                </Link>))}
            </div>
          </>
        )}
        <AskCta />
      </div>
    </Shell>
  )
}

export function HelpArticle() {
  const { slug } = useParams()
  const { data, error, loading, reload } = useFetch('/help/articles/' + slug)
  const [voted, setVoted] = useState(null)
  useEffect(() => setVoted(null), [slug])
  return (
    <Shell>
      {data && <div className="help-crumb"><Link to="/help">Help Center</Link> › <Link to={`/help/topics/${data.topic}`}>{data.topic_title}</Link></div>}
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : data && (
        <div className="help-article-grid">
          <article className="card help-article">
            <h1>{data.title}</h1>
            <p className="muted">{data.summary}</p>
            <RichText text={data.body} />
            <div className="help-vote">
              {voted === null ? <><span>Was this article helpful?</span><button className="btn secondary sm" onClick={() => setVoted(true)}>👍 Yes</button><button className="btn secondary sm" onClick={() => setVoted(false)}>👎 No</button></>
                : voted ? <span>Thanks for telling us! 🙏</span>
                  : <span>Sorry about that. <Link to={'/help/contact?q=' + encodeURIComponent(data.title)}>Ask the team</Link> and we will help you directly.</span>}
            </div>
          </article>
          {data.related.length > 0 && <aside className="card"><h3>More in {data.topic_title}</h3>{data.related.map((r) => <Link key={r.slug} to={`/help/articles/${r.slug}`} className="help-rel">{r.title}</Link>)}</aside>}
        </div>
      )}
    </Shell>
  )
}

// --------------------------------------------------------------------------------------------- ask a question
export function HelpContact() {
  const { user, ready } = useAuth()
  const [sp] = useSearchParams()
  const nav = useNavigate()
  const home = useFetch('/help')
  const [form, setForm] = useState({ topic: sp.get('topic') || '', subject: '', message: sp.get('q') || '' })
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    try { const t = await api('/support/tickets', { method: 'POST', body: form }); nav(`/help/queries/${t.id}`) } catch (err) { toast(err.message) }
    setBusy(false)
  }
  return (
    <Shell>
      <div className="help-contact">
        <div>
          <h1 className="help-title">Contact support</h1>
          <p className="muted">Ask anything about the Awake India website or app, jobs, applications, payments, training or internships. Hindi and Hinglish are fine.</p>
          <ol className="help-steps">
            <li><strong>Our AI replies at once</strong> using the Help Center.</li>
            <li><strong>Not solved?</strong> Press <em>Talk to the team</em>. Questions about payments, account changes, complaints and fees go to the team straight away.</li>
            <li><strong>The Awake India Tech team replies</strong> in <Link to="/help/queries">My queries</Link>. You also get a notification and an email.</li>
          </ol>
        </div>
        {!ready ? <Skeleton /> : !user ? (
          <div className="card"><h2>Sign in to ask a question</h2><p className="muted">We need your account so the team can reply to you and see your details safely.</p>
            <div className="row nogrow"><Link to="/login" state={{ from: '/help/contact' }} className="btn">Sign in</Link><Link to="/register" className="btn secondary">Create account</Link></div></div>
        ) : (
          <form className="card" onSubmit={submit}>
            <label htmlFor="h-topic">Topic</label>
            <select id="h-topic" value={form.topic} onChange={set('topic')}><option value="">Choose a topic (optional)</option>{home.data?.topics.map((t) => <option key={t.slug} value={t.slug}>{t.title}</option>)}</select>
            <label htmlFor="h-sub">Subject</label>
            <input id="h-sub" value={form.subject} onChange={set('subject')} maxLength={140} placeholder="e.g. Resume upload fails on my phone" />
            <label htmlFor="h-msg">Your question</label>
            <textarea id="h-msg" value={form.message} onChange={set('message')} maxLength={3000} required minLength={5} placeholder="Tell us what happened, on which page, and on which device (phone / laptop, browser)." />
            <div className="spread" style={{ marginTop: 12 }}><span className="small muted">{form.message.length}/3000</span><button className="btn" disabled={busy || form.message.trim().length < 5}>{busy ? 'Getting an answer…' : 'Send question'}</button></div>
          </form>
        )}
      </div>
    </Shell>
  )
}

// --------------------------------------------------------------------------------------------- my queries
export function MyQueries() {
  const { data, error, loading, reload } = useFetch('/support/tickets')
  return (
    <Shell>
      <div className="spread"><h1 className="help-title">My queries</h1><Link to="/help/contact" className="btn">Ask a question</Link></div>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : !data?.length ? <Empty icon="💬" title="No queries yet">Questions you ask from <Link to="/help/contact">Contact support</Link> appear here with every reply.</Empty>
        : <div className="help-list">{data.map((t) => <TicketRow key={t.id} t={t} to={`/help/queries/${t.id}`} />)}</div>}
    </Shell>
  )
}

export function TicketRow({ t, to, onClick, active, admin }) {
  const [label, cls] = STATUS[t.status] || [t.status, '']
  const inner = (
    <>
      <div className="help-q-main">
        <strong>{t.subject}</strong>{(admin ? false : t.user_unread) && <span className="chip bad">New reply</span>}
        <div className="small muted">{admin && t.user ? `${t.user.name || t.user.email} · ` : ''}#{t.id}{t.topic_title ? ` · ${t.topic_title}` : ''} · {ago(t.updated_at)}</div>
        {t.last && <div className="small help-q-last">{t.last.sender === 'ai' ? '🤖 ' : t.last.sender === 'team' ? '🧑‍💼 ' : ''}{t.last.body.replace(/\*\*/g, '')}</div>}
      </div>
      <span className={`chip ${cls}`}>{label}</span>
    </>
  )
  return to ? <Link to={to} className="help-q">{inner}</Link> : <button type="button" className={`help-q ${active ? 'on' : ''}`} onClick={onClick}>{inner}</button>
}

export function Thread({ id, admin = false, onChange }) {
  const { data, error, loading, reload } = useFetch('/support/tickets/' + id)
  const [t, setT] = useState(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef()
  useEffect(() => { if (data) setT(data) }, [data])
  useEffect(() => { end.current?.scrollIntoView?.({ block: 'nearest' }) }, [t])
  async function call(path, body) {
    setBusy(true)
    try { const r = await api(`/support/tickets/${id}${path}`, { method: 'POST', body }); setT(r); onChange?.(); return true } catch (e) { toast(e.message); return false } finally { setBusy(false) }
  }
  async function send(e) { e.preventDefault(); if (text.trim() && await call('/messages', { body: text.trim() })) { setText(''); if (admin) toast('Reply sent. The student gets a notification and an email.') } }
  if (loading && !t) return <Skeleton />
  if (error) return <ErrorBox error={error} retry={reload} />
  if (!t) return null
  const [label, cls] = STATUS[t.status] || [t.status, '']
  const lastAi = t.messages[t.messages.length - 1]?.sender === 'ai'
  return (
    <div className="help-thread">
      <div className="spread help-thread-head">
        <div><h2>{t.subject}</h2><div className="small muted">#{t.id}{t.topic_title ? ` · ${t.topic_title}` : ''}{admin && t.user ? ` · ${t.user.name || ''} <${t.user.email}> (${t.user.role})` : ''}{t.escalated_reason && admin ? ` · Sent to team: ${t.escalated_reason}` : ''}</div></div>
        <span className={`chip ${cls}`}>{label}</span>
      </div>
      <div className="help-msgs">
        {t.messages.map((m) => (
          <div key={m.id} className={`help-msg ${m.sender}`}>
            <div className="small help-msg-who">{m.sender === 'ai' ? '🤖' : m.sender === 'team' ? '🧑‍💼' : '🙂'} <strong>{admin && m.sender === 'user' ? (t.user?.name || 'Student') : m.author}</strong> · {ago(m.at)}</div>
            <RichText text={m.body} />
            {m.articles?.length > 0 && <div className="help-msg-arts">{m.articles.map((a) => <Link key={a.slug} to={`/help/articles/${a.slug}`} target={admin ? '_blank' : undefined}>📄 {a.title}</Link>)}</div>}
          </div>))}
        <div ref={end} />
      </div>
      {!admin && t.status === 'ai_answered' && lastAi && (
        <div className="help-solved card">
          <span>Did this answer your question?</span>
          <div className="row nogrow"><button className="btn secondary sm" disabled={busy} onClick={() => call('/resolve')}>👍 Yes, solved</button><button className="btn sm" disabled={busy} onClick={() => call('/escalate')}>🧑‍💼 No, talk to the team</button></div>
        </div>)}
      {!admin && t.status === 'open' && <div className="info-banner small">⏳ Your question is with the Awake India Tech team. You will get a notification and an email when they reply.</div>}
      <form className="help-compose" onSubmit={send}>
        <textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={3000} aria-label={admin ? 'Reply to the student' : 'Add a message'}
          placeholder={admin ? 'Write your reply to the student…' : t.status === 'closed' ? 'Write here to reopen this query…' : 'Add more details or reply…'} />
        <div className="spread">
          {t.status !== 'closed' ? <button type="button" className="btn ghost sm" disabled={busy} onClick={() => call('/resolve')}>{admin ? 'Close query' : 'Mark as solved'}</button> : <span className="small muted">This query is closed.</span>}
          <button className="btn" disabled={busy || !text.trim()}>{admin ? 'Send reply' : 'Send'}</button>
        </div>
      </form>
    </div>
  )
}

export function QueryPage() {
  const { id } = useParams()
  return (
    <Shell>
      <div className="help-crumb"><Link to="/help">Help Center</Link> › <Link to="/help/queries">My queries</Link></div>
      <div className="card"><Thread id={id} onChange={() => window.dispatchEvent(new Event('notif-refresh'))} /></div>
    </Shell>
  )
}
