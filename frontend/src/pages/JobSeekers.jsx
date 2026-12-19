import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { api, useAuth } from '../api'
import SearchField from '../components/SearchField'
import ThemeToggle from '../components/ThemeToggle'
import { Login, Register } from './Auth'
import './job-seekers.css'

const LANDING = '/job-seekers'
const SIGN_IN = '/job-seekers/sign-in'
const REGISTER = '/job-seekers/register'

function Brand() {
  return (
    <Link to="/" className="logo notranslate" translate="no">
      <img src="/logo.svg" alt="" width="34" height="38" />
      <span>Awake India Jobs<small className="logo-subtitle">For a jobseeker</small></span>
    </Link>
  )
}

function JobSearch() {
  const nav = useNavigate()
  const [keyword, setKeyword] = useState('')
  const [location, setLocation] = useState('')

  function submit(event) {
    event.preventDefault()
    const query = new URLSearchParams()
    const city = location.trim()
    if (keyword.trim()) query.set('q', keyword.trim())
    if (city.toLowerCase() === 'remote') query.set('work_mode', 'Remote')
    else if (city) query.set('location', city)
    nav({ pathname: '/jobs', search: query.toString() })
  }

  return (
    <form className="searchbar sb-icons seeker-search" onSubmit={submit} role="search" aria-label="Find jobs">
      <SearchField label="Job title, skill or company" placeholder="Job title, skill or company" value={keyword} onChange={setKeyword}
        fetcher={async (text) => text.trim().length < 2 ? [] : [...new Set((await api('/jobs/suggest?q=' + encodeURIComponent(text.trim()))).map((item) => item.value))]} />
      <span className="sb-divider" aria-hidden="true" />
      <SearchField label="City or remote" placeholder="City or remote" value={location} onChange={setLocation}
        fetcher={(text) => api('/jobs/locations?q=' + encodeURIComponent(text.trim()))} />
      <button className="btn" type="submit">Find jobs</button>
    </form>
  )
}

export default function JobSeekers() {
  const { user } = useAuth()
  const signedIn = user?.role === 'candidate'
  return (
    <div className="seeker-page">
      <a href="#main" className="skip">Skip to content</a>
      <header className="seeker-header">
        <div className="seeker-wrap seeker-nav">
          <Brand />
          <nav aria-label="Job seeker navigation">
            <ThemeToggle />
            <Link to="/companies">Company reviews</Link>
            <Link to="/salaries">Salary guide</Link>
            <Link to="/employers">For employers</Link>
            <Link className="btn secondary sm" to={signedIn ? '/profile' : SIGN_IN}>{signedIn ? 'My profile' : 'Sign in'}</Link>
          </nav>
        </div>
      </header>
      <main id="main" className="seeker-wrap seeker-landing">
        <section className="seeker-hero">
          <h1>Find a job that fits your skills.</h1>
          <p>Search openings across India or get recommendations based on your profile.</p>
          <JobSearch />
          <Link className="btn seeker-start" to={signedIn ? '/recommended' : SIGN_IN}>
            {signedIn ? 'See recommended jobs' : 'Get started'} <span aria-hidden="true">→</span>
          </Link>
        </section>
        <nav className="seeker-quick" aria-label="Popular job searches">
          <Link to="/jobs">Browse all jobs</Link>
          <Link to="/jobs?work_mode=Remote">Remote jobs</Link>
          <Link to="/jobs?q=Fresher">Fresher jobs</Link>
        </nav>
      </main>
      <footer className="seeker-wrap seeker-footer">
        <span>© {new Date().getFullYear()} Awake India Jobs</span>
        <nav aria-label="Footer"><Link to="/terms">Terms</Link><Link to="/privacy">Privacy</Link><Link to="/help">Help Center</Link></nav>
      </footer>
    </div>
  )
}

function AuthPage({ children }) {
  return (
    <main className="seeker-auth">
      <header className="seeker-auth-header">
        <Brand />
        <ThemeToggle />
      </header>
      <section className="seeker-auth-card">{children}</section>
      <Link to={LANDING}>Back to jobs</Link>
    </main>
  )
}

export function JobSeekerSignIn() {
  const { user } = useAuth()
  const { state } = useLocation()
  const [email, setEmail] = useState(state?.email || '')
  const [continued, setContinued] = useState(false)

  if (user?.role === 'candidate') return <Navigate to="/recommended" replace />

  return (
    <AuthPage>
      {continued ? <Login jobSeeker initialEmail={email.trim()} /> : (
        <>
          <h1>Sign in or get started</h1>
          <p className="muted">Use your email to find recommended jobs and track your applications.</p>
          <form className="seeker-email-form" onSubmit={(event) => { event.preventDefault(); setContinued(true) }}>
            <label htmlFor="seeker-email">Email address</label>
            <input id="seeker-email" type="email" autoComplete="email" autoFocus required value={email} onChange={(event) => setEmail(event.target.value)} />
            <button className="btn" type="submit" disabled={!email.trim()}>Continue <span aria-hidden="true">→</span></button>
          </form>
          <p className="small">New to Awake India Jobs? <Link to={REGISTER} state={{ email: email.trim() }}>Create an account</Link></p>
          <p className="muted small seeker-auth-links"><Link to="/terms">Terms</Link><Link to="/privacy">Privacy</Link></p>
        </>
      )}
    </AuthPage>
  )
}

export function JobSeekerRegister() {
  const { user } = useAuth()
  if (user?.role === 'candidate') return <Navigate to="/profile" replace />
  return <AuthPage><Register jobSeeker /></AuthPage>
}
