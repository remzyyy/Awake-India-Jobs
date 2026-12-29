// Redesigned public home page ("hi-fi"). The old one stays in Home.jsx: set USE_HIFI_HOME = false there to switch back.
import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Impact } from './Placements'
import { api, useAuth, useFetch } from '../api'
import { Empty, ErrorBox, JobCard, Skeleton } from '../components/ui'
import SearchField from '../components/SearchField'
import './home-hifi.css'

const POPULAR = [['Python', '/jobs?q=Python'], ['React', '/jobs?q=React'], ['Data analyst', '/jobs?q=Data%20analyst'], ['Remote', '/jobs?work_mode=Remote'], ['Fresher', '/jobs?q=Fresher'], ['Internship', '/jobs?q=Internship']]

const Ico = ({ d }) => <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>
const SearchI = <Ico d={<><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></>} />
const PinI = <Ico d={<><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z" /><circle cx="12" cy="9.5" r="2.5" /></>} />

const STEPS = [
  ['Build your profile', 'Upload a resume or speak in Hindi or English. We fill in your skills, education and experience for you.', <Ico d={<><path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z" /><path d="M14 3v5h5M9 13h6M9 17h4" /></>} />],
  ['See how well each job fits', 'Every opening gets a match score with the reasons, and the skills that would raise it.', <Ico d={<><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>} />],
  ['Apply and track every step', 'Apply in one click, get interview invites, and see when an employer views or shortlists you.', <Ico d={<><path d="M4 12l5 5L20 6" /></>} />],
]

// Category icons for "Browse by category" (names come from /jobs/categories)
const CAT_ICON = {
  'Engineering & IT': '💻', 'Data & Analytics': '📊', 'Sales & Business Development': '📈', 'Marketing & Content': '📣', 'Customer Support': '🎧',
  'Finance & Accounts': '💰', 'HR & Recruiting': '🤝', 'Legal & Compliance': '⚖️', 'Design & Creative': '🎨', 'Product & Project': '🧭',
  'Operations & Logistics': '🚚', 'Consulting & Strategy': '🧠', 'Teaching & Training': '🎓', 'Healthcare': '🩺', 'Other': '✨',
}
const fmt = (n) => (n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1).replace(/\.0$/, '') + 'k' : String(n))

function Stats({ s }) {
  if (!s) return <div className="hx-stats" aria-hidden="true">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton" style={{ height: 64 }} />)}</div>
  const items = [[fmt(s.jobs) + '+', 'Live jobs'], [fmt(s.companies) + '+', 'Companies hiring'], [fmt(s.cities) + '+', 'Cities across India'], ['₹0', 'Fee to apply, always']]
  return <ul className="hx-stats" aria-label="Awake India Jobs in numbers">{items.map(([n, l]) => <li key={l}><strong>{n}</strong><span>{l}</span></li>)}</ul>
}

function Browse({ stats, cats }) {
  const top = (cats || []).filter((c) => c.count > 0 && c.name !== 'Other').sort((a, b) => b.count - a.count).slice(0, 8)
  return (
    <>
      {top.length > 0 && (
        <section className="hx-browse" aria-labelledby="hx-cat-h">
          <div className="hx-sec-head"><h2 id="hx-cat-h">Browse jobs by category</h2><Link to="/jobs">All categories</Link></div>
          <ul className="hx-cats">
            {top.map((c) => (
              <li key={c.name}><Link to={`/jobs?category=${encodeURIComponent(c.name)}`}>
                <span className="hx-cat-i" aria-hidden="true">{CAT_ICON[c.name] || '💼'}</span>
                <span><b>{c.name}</b><small>{c.count.toLocaleString('en-IN')} open jobs</small></span>
                <span className="hx-arrow" aria-hidden="true">→</span>
              </Link></li>))}
          </ul>
        </section>)}
      {stats?.top_companies?.length > 0 && (
        <section className="hx-browse" aria-labelledby="hx-co-h">
          <div className="hx-sec-head"><h2 id="hx-co-h">Top companies hiring now</h2><Link to="/companies?hiring=1">See all companies</Link></div>
          <ul className="hx-cos">
            {stats.top_companies.map((c) => (
              <li key={c.id}><Link to={`/companies/${c.id}`}>
                <span className="hx-co-logo" aria-hidden="true">{c.name.trim()[0]?.toUpperCase()}</span>
                <b>{c.name}{c.verified && <span className="hx-verified" title="Verified employer"> ✓</span>}</b>
                <small>{c.industry || 'Hiring now'}</small>
                <span className="hx-co-jobs">{c.jobs} open {c.jobs === 1 ? 'job' : 'jobs'}</span>
              </Link></li>))}
          </ul>
        </section>)}
      {stats?.top_cities?.length > 0 && (
        <section className="hx-browse" aria-labelledby="hx-city-h">
          <div className="hx-sec-head"><h2 id="hx-city-h">Jobs in top cities</h2><Link to="/jobs?work_mode=Remote">Remote jobs</Link></div>
          <ul className="hx-cities">
            {stats.top_cities.map((c) => (
              <li key={c.name}><Link to={`/jobs?location=${encodeURIComponent(c.name)}`}><b>Jobs in {c.name}</b><small>{c.count.toLocaleString('en-IN')} openings</small></Link></li>))}
          </ul>
        </section>)}
    </>
  )
}

// Illustration of what a match looks like. Fixed sample content: it never shows a real employer with a made-up score.
function MatchCard() {
  const title = 'Junior Python Developer'
  const company = 'Sample job'
  const place = 'Pune, hybrid'
  return (
    <figure className="hx-match" aria-label="Example of a job match">
      <figcaption className="hx-match-tag">Example match</figcaption>
      <div className="hx-match-head">
        <div className="hx-ring" style={{ '--p': 86 }}><span>86%</span></div>
        <div><strong>{title}</strong><div className="hx-muted">{company}</div><div className="hx-muted">{place}</div></div>
      </div>
      <ul className="hx-reasons">
        <li><span className="hx-ok" aria-hidden="true">✓</span> 4 of 5 skills match: Python, SQL, Git, REST</li>
        <li><span className="hx-ok" aria-hidden="true">✓</span> Fits your city and work mode</li>
        <li><span className="hx-gap" aria-hidden="true">+</span><span>Add <b>Docker</b> to reach 94%</span></li>
      </ul>
      <div className="hx-bars" aria-hidden="true">
        {[['Skills', 88], ['Profile', 80], ['Experience', 90], ['Location', 100]].map(([k, v]) => <div key={k}><span>{k}</span><i style={{ '--w': v + '%' }} /></div>)}
      </div>
    </figure>
  )
}

function featureTarget(user, path) {
  if (user?.role === 'recruiter') return '/recruiter/candidates'
  if (user?.role === 'admin') return '/jobs'
  return user ? path : '/register'
}

export default function HomeHifi() {
  const nav = useNavigate()
  const { user } = useAuth()
  const [q, setQ] = useState('')
  const [loc, setLoc] = useState('')
  const latest = useFetch('/jobs?per_page=6')
  const stats = useFetch('/jobs/home-stats')
  const cats = useFetch('/jobs/categories')
  const go = (e) => { e?.preventDefault(); nav(`/jobs?q=${encodeURIComponent(q)}&location=${encodeURIComponent(loc)}`) }
  const tiltRef = useRef()
  // the hero card set leans toward the pointer (skipped when the visitor prefers less motion)
  function tilt(e) {
    const el = tiltRef.current
    if (!el || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const r = el.getBoundingClientRect()
    el.style.setProperty('--rx', ((e.clientY - r.top) / r.height - 0.5) * -8 + 'deg')
    el.style.setProperty('--ry', ((e.clientX - r.left) / r.width - 0.5) * 10 + 'deg')
  }
  const untilt = () => { tiltRef.current?.style.removeProperty('--rx'); tiltRef.current?.style.removeProperty('--ry') }
  return (
    <div className="hx">
      <section className="hx-hero">
        <div className="hx-copy">
          <h1>Find work that fits your skills, and know why it fits.</h1>
          <p className="hx-lead">Awake India scores every opening against your profile and shows the reasons behind the score. Freshers and students welcome.</p>
          <form className="hx-search" onSubmit={go} role="search">
            <div className="hx-field">
              <SearchField icon={SearchI} label="Skill, job title or company" placeholder="Skill, job title or company" value={q} onChange={setQ}
                fetcher={(v) => v.trim().length < 2 ? Promise.resolve([]) : api('/jobs/suggest?q=' + encodeURIComponent(v)).then((r) => [...new Set(r.map((x) => x.value))])} />
            </div>
            <div className="hx-field hx-loc">
              <SearchField icon={PinI} label="City or remote" placeholder="City or remote" value={loc} onChange={setLoc}
                fetcher={(v) => api('/jobs/locations?q=' + encodeURIComponent(v.trim())).catch(() => import('./Jobs').then((m) => m.localCities(v)))} />
            </div>
            <button className="hx-btn">Search jobs</button>
          </form>
          <div className="hx-popular"><span>Popular:</span>{POPULAR.map(([t, to]) => <Link key={t} to={to}>{t}</Link>)}</div>
        </div>
        <div className="hx-visual" ref={tiltRef} onPointerMove={tilt} onPointerLeave={untilt}>
          <div className="hx-stage">
            <div className="hx-photo" aria-hidden="true" />
            <MatchCard />
            <div className="hx-float hx-float-a" aria-hidden="true"><span className="hx-dot hx-dot-green">✓</span><div><b>You were shortlisted</b><small>Employer viewed your profile</small></div></div>
            <div className="hx-float hx-float-b" aria-hidden="true"><span className="hx-dot hx-dot-violet">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round"><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M16 3v4M8 3v4M3 11h18" /></svg></span><div><b>Interview tomorrow</b><small>11:00 AM, video call</small></div></div>
          </div>
        </div>
      </section>

      <Stats s={stats.data} />

      <Browse stats={stats.data} cats={cats.data} />

      <section className="hx-steps" aria-labelledby="hx-steps-h">
        <h2 id="hx-steps-h">From profile to offer in three steps</h2>
        <ol>
          {STEPS.map(([t, d, icon], i) => (
            <li key={t} className={`hx-step hx-c${i + 1}`}>
              <Link to={featureTarget(user, ['/profile', '/recommended', '/applications'][i])}>
                <span className="hx-step-n">{i + 1}</span>
                <span className="hx-step-i">{icon}</span>
                <h3>{t}</h3>
                <p>{d}</p>
              </Link>
            </li>))}
        </ol>
      </section>

      <Impact />
      <section className="hx-latest">
        <div className="hx-sec-head"><h2>Latest jobs</h2><Link to="/jobs">See all jobs</Link></div>
        <ErrorBox error={latest.error} retry={latest.reload} />
        {latest.loading ? <Skeleton /> : latest.data?.items.length ? <div className="hx-jobs">{latest.data.items.map((j) => <JobCard key={j.id} job={j} onChange={latest.reload} />)}</div> : <Empty title="No jobs yet">New openings appear here as soon as employers post them.</Empty>}
      </section>

      {!user && (
        <section className="hx-employer">
          <div>
            <h2>Hiring freshers or experienced talent?</h2>
            <p>Post a job for free, get applicants ranked by fit, and move them through a simple pipeline.</p>
          </div>
          <Link className="hx-btn hx-btn-saffron" to="/employers">Post a job</Link>
        </section>)}
    </div>
  )
}
