import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, useAuth, useFetch } from '../api'
import { Impact } from './Placements'
import { Empty, ErrorBox, JobCard, Skeleton, SplitJobs } from '../components/ui'
import PayModal, { fmtPay } from '../components/PayModal'
import HomeHifi from './HomeHifi'

// New design for the public home page. Set to false to bring back the previous design (PublicHome below).
const USE_HIFI_HOME = true

const QUICK = ['Python', 'React', 'Data Scientist', 'DevOps', 'Remote', 'Fresher']

function CandidateHome({ user }) {
  const { data, error, loading, reload } = useFetch('/jobs/recommended')
  const prof = useFetch('/candidate/profile')
  const pct = prof.data?.completeness?.percent
  const [payOpen, setPayOpen] = useState(false)
  const pay = prof.data && fmtPay(prof.data.pref_pay_amount, prof.data.pref_pay_period)
  return (
    <>
      <h1>Welcome, {user.name.split(' ')[0]}</h1>
      <div className="row nogrow" style={{ margin: '8px 0 18px' }}>
        {prof.data && <button className="pay-chip" onClick={() => setPayOpen(true)} aria-label={pay ? `Pay preference ${pay}. Edit` : 'Add pay preference'}><span aria-hidden="true">💵</span> {pay || 'Add pay'}</button>}
        <Link to="/profile" className="btn secondary sm">Profile {pct != null ? pct + '%' : ''}</Link>
        <Link to="/applications" className="btn secondary sm">My applications</Link>
        <Link to="/placements" className="btn secondary sm">Offers &amp; joining</Link>
        <Link to="/jobs" className="btn sm">Search all jobs</Link>
      </div>
      {payOpen && <PayModal amount={prof.data.pref_pay_amount} period={prof.data.pref_pay_period} onClose={() => setPayOpen(false)} onSaved={() => { prof.reload(); reload() }} />}
      <h2>Jobs for you</h2>
      <p className="muted small" style={{ marginTop: 0 }}>Based on your profile and skills. Use the thumbs-down on a job to hide it.</p>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton n={4} /> : data?.length ? <SplitJobs jobs={data} onChange={reload} /> : <Empty title="No recommendations yet">Add your skills in your <Link to="/profile">profile</Link> to see matched jobs.</Empty>}
    </>
  )
}

export default function Home() {
  const { user: me } = useAuth()
  return me?.role === 'candidate' ? <CandidateHome user={me} /> : USE_HIFI_HOME ? <HomeHifi /> : <PublicHome />
}

// Feature cards on the public home page. Each opens the feature it describes:
// logged-out visitors go to sign-up, recruiters go to their own tools.
function featureLinks(user) {
  const rec = user?.role === 'recruiter'
  const admin = user?.role === 'admin'
  const cand = (path) => (rec ? '/recruiter/candidates' : admin ? '/jobs' : user ? path : '/register')
  return [
    ['🧠', 'AI match score', 'See why a job fits, and what skills you are missing.', cand('/recommended')],
    ['📄', 'Resume auto-fill', 'Upload a PDF or DOCX and your profile fills itself.', cand('/profile')],
    ['📊', 'Recruiter pipeline', 'Kanban board, AI shortlist and hiring analytics.', rec ? '/recruiter/jobs' : admin ? '/admin' : '/register?role=recruiter'],
  ]
}

function PublicHome() {
  const nav = useNavigate()
  const { user } = useAuth()
  const [q, setQ] = useState('')
  const [loc, setLoc] = useState('')
  const [sugg, setSugg] = useState([])
  const latest = useFetch('/jobs?per_page=6')
  const go = (e) => { e?.preventDefault(); nav(`/jobs?q=${encodeURIComponent(q)}&location=${encodeURIComponent(loc)}`) }
  async function onQ(v) { setQ(v); if (v.length > 1) { try { setSugg(await api('/jobs/suggest?q=' + encodeURIComponent(v))) } catch { setSugg([]) } } else setSugg([]) }
  return (
    <>
      <section className="hero">
        <p className="eyebrow">AI job matching &amp; talent hiring</p>
        <h1>Build skills that lead to real careers</h1>
        <p>AI reads your skills and ranks openings with a match percentage and a clear reason. Recruiters get AI-ranked shortlists in seconds.</p>
        <form className="search" onSubmit={go} role="search">
          <input list="sugg" value={q} onChange={(e) => onQ(e.target.value)} placeholder="Skills, designations, companies" aria-label="Search jobs" />
          <datalist id="sugg">{sugg.map((s) => <option key={s.type + s.value} value={s.value} />)}</datalist>
          <input value={loc} onChange={(e) => setLoc(e.target.value)} placeholder="Location" aria-label="Location" />
          <button className="btn">Search jobs</button>
        </form>
        <div style={{ marginTop: 14 }}>{QUICK.map((t) => <Link key={t} to={`/jobs?q=${t === 'Remote' ? '' : t}${t === 'Remote' ? '&work_mode=Remote' : ''}`} className="chip" style={{ color: '#fff', background: 'rgba(255,255,255,.16)' }}>{t}</Link>)}</div>
      </section>
      <Impact />
      <div className="grid g3" style={{ marginBottom: 26 }}>
        {featureLinks(user).map(([i, t, d, to]) => <Link to={to} className="card feature-card" key={t}><div style={{ fontSize: '1.6rem' }} aria-hidden="true">{i}</div><h3>{t}</h3><div className="muted small">{d}</div></Link>)}
      </div>
      {!user && <div className="card spread" style={{ marginBottom: 26 }}><div><h3>Hiring?</h3><span className="muted">Create a company, post jobs and get ranked applicants.</span></div><Link className="btn" to="/employers">Post a job</Link></div>}
      <div className="spread"><h2>Latest jobs</h2><Link to="/jobs">View all →</Link></div>
      <ErrorBox error={latest.error} retry={latest.reload} />
      {latest.loading ? <Skeleton /> : latest.data?.items.length ? latest.data.items.map((j) => <JobCard key={j.id} job={j} onChange={latest.reload} />) : <Empty title="No jobs yet">Check back soon.</Empty>}
    </>
  )
}
