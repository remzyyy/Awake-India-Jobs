import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, toast, useAuth, useFetch } from '../api'
import { Empty, ErrorBox, Field, JobCard, Pager, ResponseBadge, Skeleton, Stars, fmtDate } from '../components/ui'

function useDebounced(value, ms = 250) {
  const [v, setV] = useState(value)
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t) }, [value, ms])
  return v
}

function CompanyCard({ c }) {
  return (
    <Link to={`/companies/${c.id}`} className="card job selectable" style={{ color: 'inherit', textDecoration: 'none' }}>
      <div className="logo-box" aria-hidden="true">{c.name[0]}</div>
      <div style={{ minWidth: 0 }}>
        <h3 style={{ marginBottom: 2 }}>{c.name}</h3>
        <div className="tags">{c.sector && <span className={`tag ${c.sector === 'IT' ? 'blue' : ''}`}>{c.sector}</span>}{c.industry && <span className="tag">{c.industry}</span>}{c.size && <span className="tag">{c.size} employees</span>}</div>
        <div className="muted small">{[c.location, c.country && c.country !== 'India' ? c.country : ''].filter(Boolean).join(', ') || 'Location not listed'}</div>
        {c.review_count > 0 ? <div><strong>{c.rating}</strong> <Stars value={c.rating} /> <span className="muted small">{c.review_count} review{c.review_count === 1 ? '' : 's'}</span></div> : <div className="muted small">No reviews yet</div>}
        {c.response && <div className="small"><ResponseBadge company={c} /></div>}
        {c.open_jobs > 0 ? <span className="tag blue">{c.open_jobs} open job{c.open_jobs === 1 ? '' : 's'}</span> : null}
      </div>
    </Link>
  )
}

function Worldwide({ q, onAdded }) {
  const { user } = useAuth()
  const nav = useNavigate()
  const [state, setState] = useState({ loading: true, items: [], error: '' })
  const [busy, setBusy] = useState('')
  useEffect(() => {
    let live = true
    setState({ loading: true, items: [], error: '' })
    api('/companies/lookup?q=' + encodeURIComponent(q)).then((r) => live && setState({ loading: false, items: r.items, error: r.error || '' })).catch((e) => live && setState({ loading: false, items: [], error: e.message }))
    return () => { live = false }
  }, [q])
  async function open(e) {
    if (!user) return nav('/login', { state: { from: '/companies' } })
    setBusy(e.wikidata_id)
    try { const r = await api('/companies/import', { method: 'POST', body: { wikidata_id: e.wikidata_id } }); nav('/companies/' + r.id); onAdded?.() } catch (x) { toast(x.message) }
    setBusy('')
  }
  if (state.loading) return <div className="card"><div className="small muted" aria-live="polite">🌐 Searching companies worldwide for “{q}”…</div><Skeleton n={1} h={50} /></div>
  return (
    <div className="card">
      <h3 style={{ marginTop: 0 }}>🌐 More companies matching “{q}”</h3>
      {state.error && <div className="alert warn small">{state.error}</div>}
      {!state.error && !state.items.length && <p className="small muted" style={{ margin: 0 }}>No other companies found for this name.</p>}
      {state.items.map((e) => (
        <div className="spread" key={e.wikidata_id} style={{ padding: '10px 0', borderTop: '1px solid var(--border)' }}>
          <div style={{ minWidth: 0 }}><strong>{e.name}</strong> <span className="muted small">{[e.industry, e.hq, e.country].filter(Boolean).join(' · ')}</span>
            {e.description && <div className="small muted">{e.description}</div>}</div>
          <button className="btn secondary sm" onClick={() => open(e)} disabled={busy === e.wikidata_id}>{busy === e.wikidata_id ? 'Adding…' : user ? 'Open page' : 'Sign in to open'}</button>
        </div>))}
      <p className="small muted" style={{ marginBottom: 0 }}>Source: Wikidata. Opening a company adds it to our directory so you and others can read and write reviews.</p>
    </div>
  )
}

function AddCompany({ initial, onDone }) {
  const { user } = useAuth()
  const nav = useNavigate()
  const [f, setF] = useState({ name: initial || '', industry: '', city: '', website: '', sector: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  async function submit(e) {
    e.preventDefault(); setErr('')
    if (!user) return nav('/login', { state: { from: '/companies' } })
    setBusy(true)
    try { const r = await api('/companies/add', { method: 'POST', body: f }); toast('Company added'); onDone?.(); nav('/companies/' + r.id) } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  return (
    <form className="card" onSubmit={submit}>
      <h3 style={{ marginTop: 0 }}>Company not listed? Add it</h3>
      <p className="small muted">Small or local company? Add it in a minute. Then everyone can find it and review it. Duplicates are blocked.</p>
      <div className="row">
        <Field label="Company name *"><input required minLength={2} maxLength={100} value={f.name} onChange={set('name')} /></Field>
        <Field label="Industry"><input value={f.industry} onChange={set('industry')} maxLength={100} placeholder="e.g. Software, Textiles" /></Field>
        <Field label="City"><input value={f.city} onChange={set('city')} maxLength={100} /></Field>
      </div>
      <div className="row">
        <Field label="Website (optional)"><input value={f.website} onChange={set('website')} placeholder="https://" maxLength={200} /></Field>
        <Field label="Type"><select value={f.sector} onChange={set('sector')}><option value="">Not sure</option><option value="IT">IT</option><option value="Non-IT">Non-IT</option></select></Field>
      </div>
      {err && <div className="alert error" role="alert">{err}</div>}
      <button className="btn" style={{ marginTop: 12 }} disabled={busy}>{busy ? 'Adding…' : user ? 'Add company' : 'Sign in to add'}</button>
    </form>
  )
}

export function Companies() {
  const [sp, setSp] = useSearchParams()
  const [q, setQ] = useState(sp.get('q') || '')
  const dq = useDebounced(q.trim(), 250)
  const get = (k) => sp.get(k) || ''
  const set = (k, v) => { const n = new URLSearchParams(sp); if (v === '' || v === false) n.delete(k); else n.set(k, v === true ? '1' : v); if (k !== 'page') n.delete('page'); setSp(n, { replace: true }) }
  const [world, setWorld] = useState(false)
  const facets = useFetch('/companies/facets')
  const page = Number(get('page') || 1)
  const params = new URLSearchParams({ q: dq, sector: get('sector'), industry: get('industry'), city: get('city'), size: get('size'), sort: get('sort') || 'popular', page: String(page) })
  if (get('hiring')) params.set('hiring', 'true')
  const res = useFetch('/companies?' + params.toString())
  const { error, loading, reload } = res
  const data = res.data || res.previous  // keep the last results on screen while the next ones load
  useEffect(() => { const n = new URLSearchParams(sp); dq ? n.set('q', dq) : n.delete('q'); n.delete('page'); if (n.toString() !== sp.toString()) setSp(n, { replace: true }) // eslint-disable-next-line
  }, [dq])
  useEffect(() => { setWorld(false) }, [dq])
  const f = facets.data
  const key = (s) => s.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]/g, '')
  const exact = !!data?.items.some((c) => key(c.name) === key(dq))
  const few = !loading && data && dq.length >= 2 && data.total < 6 && !exact
  const pill = (v, label) => <button type="button" className={`opt ${get('sector') === v ? 'on' : ''}`} aria-pressed={get('sector') === v} onClick={() => set('sector', v)}>{label}</button>
  return (
    <>
      <h1>Find any company</h1>
      <p className="muted">IT or non-IT, big or small. Search by name or short name, like TCS, L&amp;T or SBI. {f ? `${f.total} companies listed, plus millions more from Wikidata.` : ''}</p>
      <div className="searchbar" role="search"><input autoFocus aria-label="Company name" placeholder="Search any company, e.g. Infosys, Zoho, a local startup…" value={q} onChange={(e) => setQ(e.target.value)} />
        {q && <button type="button" className="btn ghost sm" onClick={() => setQ('')} aria-label="Clear search">✕</button>}</div>
      <div className="filter-row">
        {pill('', 'All')}{pill('IT', 'IT')}{pill('Non-IT', 'Non-IT')}
        <select className="pill-select" aria-label="Industry" value={get('industry')} onChange={(e) => set('industry', e.target.value)}><option value="">Industry</option>{f?.industries.map((i) => <option key={i.value} value={i.value}>{i.value} ({i.count})</option>)}</select>
        <select className="pill-select" aria-label="City" value={get('city')} onChange={(e) => set('city', e.target.value)}><option value="">City</option>{f?.cities.map((i) => <option key={i.value} value={i.value}>{i.value} ({i.count})</option>)}</select>
        <select className="pill-select" aria-label="Company size" value={get('size')} onChange={(e) => set('size', e.target.value)}><option value="">Size</option>{f?.sizes.map((s) => <option key={s} value={s}>{s}</option>)}</select>
        <label className="switch"><input type="checkbox" checked={!!get('hiring')} onChange={(e) => set('hiring', e.target.checked)} /> Hiring now</label>
        <select className="pill-select" style={{ marginLeft: 'auto' }} aria-label="Sort" value={get('sort') || 'popular'} onChange={(e) => set('sort', e.target.value)}><option value="popular">Best match</option><option value="rating">Top rated</option><option value="reviews">Most reviewed</option><option value="jobs">Most jobs</option><option value="name">Name A-Z</option></select>
      </div>
      <ErrorBox error={error} retry={reload} />
      <h2 style={{ fontSize: '1.125rem', margin: '16px 0 10px' }} aria-live="polite">{loading ? 'Searching…' : dq ? `${data?.total ?? 0} result${data?.total === 1 ? '' : 's'} for “${dq}”` : `${data?.total ?? 0} companies`}</h2>
      {loading && !data ? <Skeleton n={4} /> : !data?.items.length ? <Empty icon="🏢" title={dq ? `No listed company matches “${dq}”` : 'No companies match these filters'}>{dq ? 'We are checking worldwide below. You can also add it yourself.' : 'Clear a filter to see more.'}</Empty> : (
        <div className="grid g2" style={{ opacity: loading ? 0.6 : 1 }}>{data.items.map((c) => <CompanyCard key={c.id} c={c} />)}</div>)}
      {data && <Pager page={data.page} pages={data.pages} onPage={(p) => set('page', String(p))} />}
      {dq.length >= 2 && !loading && (
        <div style={{ marginTop: 22 }}>
          {few || world ? <Worldwide q={dq} onAdded={reload} /> : <button className="btn secondary" onClick={() => setWorld(true)}>🌐 Not here? Search worldwide for “{dq}”</button>}
          {!exact && <div style={{ marginTop: 14 }}><AddCompany key={dq} initial={dq} onDone={reload} /></div>}
        </div>)}
    </>
  )
}

function ReviewForm({ id, mine, done }) {
  const [f, setF] = useState({ rating: mine?.rating || 0, title: mine?.title || '', pros: mine?.pros || '', cons: mine?.cons || '', job_title: mine?.job_title || '' })
  const [err, setErr] = useState('')
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  async function submit(e) {
    e.preventDefault(); setErr('')
    if (!f.rating) return setErr('Choose a star rating')
    try { await api(`/companies/${id}/reviews`, { method: 'POST', body: f }); toast('Thanks for your review'); done() } catch (x) { setErr(x.message) }
  }
  return (
    <form className="card" onSubmit={submit}>
      <h3>{mine ? 'Edit your review' : 'Rate this company'}</h3>
      <div role="radiogroup" aria-label="Rating" className="star-input">
        {[1, 2, 3, 4, 5].map((n) => <button type="button" key={n} role="radio" aria-checked={f.rating === n} aria-label={`${n} star${n > 1 ? 's' : ''}`} className={n <= f.rating ? 'on' : ''} onClick={() => setF({ ...f, rating: n })}>★</button>)}
      </div>
      <Field label="Your job title (optional)"><input value={f.job_title} onChange={set('job_title')} maxLength={100} /></Field>
      <Field label="Review headline"><input value={f.title} onChange={set('title')} maxLength={120} /></Field>
      <div className="row"><Field label="Pros"><textarea value={f.pros} onChange={set('pros')} maxLength={1500} style={{ minHeight: 80 }} /></Field><Field label="Cons"><textarea value={f.cons} onChange={set('cons')} maxLength={1500} style={{ minHeight: 80 }} /></Field></div>
      {err && <div className="alert error" role="alert">{err}</div>}
      <button className="btn" style={{ marginTop: 12 }}>Submit review</button>
      {mine && <button type="button" className="btn ghost" onClick={async () => { await api(`/companies/${id}/reviews`, { method: 'DELETE' }); done() }}>Delete my review</button>}
    </form>
  )
}

export function CompanyDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  const { data: c, error, loading, reload } = useFetch('/companies/' + id)
  if (loading) return <Skeleton h={140} n={2} />
  if (error) return <ErrorBox error={error} retry={reload} />
  const mine = c.reviews.find((r) => r.mine)
  const maxD = Math.max(1, ...Object.values(c.distribution))
  return (
    <>
      <Link to="/companies" className="small">← All companies</Link>
      <div className="card" style={{ marginTop: 8 }}><div className="row nogrow"><div className="logo-box job" style={{ width: 60, height: 60, borderRadius: 12, background: 'var(--primary-soft)', color: 'var(--primary)', display: 'grid', placeItems: 'center', fontWeight: 600, fontSize: '1.4rem' }}>{c.name[0]}</div>
        <div><h1 style={{ marginBottom: 2 }}>{c.name}</h1>
          <div className="tags">{c.sector && <span className={`tag ${c.sector === 'IT' ? 'blue' : ''}`}>{c.sector}</span>}{c.industry && <span className="tag">{c.industry}</span>}{c.size && <span className="tag">{c.size} employees</span>}</div>
          <div className="muted">{[c.location, c.country].filter(Boolean).join(', ')}</div>
          <div className="small" style={{ margin: '4px 0' }}><ResponseBadge company={c} full /></div>
          {c.website && <a href={c.website} target="_blank" rel="noopener noreferrer nofollow">{c.website.replace(/^https?:\/\//, '')}</a>}
          {c.aliases && <div className="small muted">Also known as: {c.aliases}</div>}</div></div>
        {c.description && <p>{c.description}</p>}
        {!c.claimed && (
          <div className="info-banner" style={{ marginTop: 10 }}>ℹ️ <span>This is a public listing{c.source === 'community' ? ' added by a community member' : c.source === 'wikidata' ? ' from Wikidata' : ''}, not managed by the company. Details may be incomplete. {c.wikidata_url && <a href={c.wikidata_url} target="_blank" rel="noopener noreferrer">View source</a>} Work in HR here? <Link to={`/register?role=recruiter&company=${encodeURIComponent(c.name)}`}>Claim this company</Link> to post jobs.</span></div>)}
      </div>
      <div className="layout-2" style={{ gridTemplateColumns: '280px 1fr', marginTop: 16 }}>
        <aside>
          <div className="card"><div className="stat">{c.rating ?? '–'}</div><Stars value={c.rating} size={20} /><div className="muted small">{c.review_count} review{c.review_count === 1 ? '' : 's'}</div>
            {[5, 4, 3, 2, 1].map((n) => <div key={n} className="row nogrow small" style={{ flexWrap: 'nowrap', margin: '4px 0' }}><span style={{ width: 28 }}>{n}★</span><div className="meter" style={{ flex: 1 }}><div style={{ width: (c.distribution[n] / maxD) * 100 + '%' }} /></div><span style={{ width: 20 }} className="muted">{c.distribution[n]}</span></div>)}</div>
          {user?.role === 'candidate' && <div style={{ marginTop: 14 }}><ReviewForm key={mine?.id || 'new'} id={c.id} mine={mine} done={reload} /></div>}
          {!user && <div className="card small">Want to share your experience? <Link to="/login">Sign in</Link> to write a review.</div>}
        </aside>
        <section>
          <h2>Reviews</h2>
          {!c.reviews.length ? <Empty icon="⭐" title="No reviews yet">Be the first to review {c.name}.</Empty> : c.reviews.map((r) => (
            <div className="card" key={r.id}><div className="spread"><div><Stars value={r.rating} size={16} /> <strong>{r.title || 'Review'}</strong></div><span className="muted small">{fmtDate(r.at)}</span></div>
              <div className="muted small">{r.job_title || 'Employee'}{r.mine && ' · your review'}</div>
              {r.pros && <p className="small"><strong style={{ color: 'var(--accent)' }}>Pros</strong> {r.pros}</p>}{r.cons && <p className="small"><strong style={{ color: 'var(--danger)' }}>Cons</strong> {r.cons}</p>}</div>))}
          <h2 style={{ marginTop: 22 }}>Open jobs ({c.jobs.length})</h2>
          {c.jobs.length ? c.jobs.map((j) => <JobCard key={j.id} job={j} />) : <p className="muted">No open jobs on Awake India Jobs right now. <Link to={`/jobs?q=${encodeURIComponent(c.name)}`}>Search jobs</Link></p>}
        </section>
      </div>
    </>
  )
}
