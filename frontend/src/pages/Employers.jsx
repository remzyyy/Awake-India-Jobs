import { useRef, useState } from 'react'
import { Link, Outlet, useMatch, useOutletContext } from 'react-router-dom'
import { useAuth } from '../api'
import ThemeToggle from '../components/ThemeToggle'
import { Login } from './Auth'
import './employers.css'

function PostJobButton({ children, onOpen }) {
  const { user, ready } = useAuth()
  const className = 'btn employer-cta'
  if (user?.role === 'recruiter') return <Link className={className} to="/recruiter/jobs/new">{children}</Link>
  return <button className={className} type="button" aria-haspopup="dialog" disabled={!ready} onClick={onOpen}>{children}</button>
}

function PostJobDialog({ dialogRef, emailRef }) {
  const [email, setEmail] = useState('')
  const [continued, setContinued] = useState(false)

  function reset() {
    setEmail('')
    setContinued(false)
  }

  function submit(e) {
    e.preventDefault()
    setContinued(true)
  }

  return (
    <dialog ref={dialogRef} className="employer-dialog" aria-labelledby="employer-dialog-title"
      onClose={reset} onClick={(e) => { if (e.target === e.currentTarget) e.currentTarget.close() }}>
      <div className="employer-dialog-header">
        <div className="employer-brand notranslate" translate="no">
          <img src="/logo.svg" width="34" height="38" alt="" />
          <span>Awake India Jobs<span>For employers</span></span>
        </div>
        <div className="employer-dialog-controls">
          <ThemeToggle />
          <button className="btn ghost employer-dialog-close" type="button" aria-label="Close sign-in"
            onClick={() => dialogRef.current.close()}><span aria-hidden="true">×</span></button>
        </div>
      </div>
      {continued ? (
        <div className="employer-dialog-body"><Login employer postJob inDialog initialEmail={email.trim()} /></div>
      ) : (
        <form onSubmit={submit}>
          <div className="employer-dialog-body">
            <h2 id="employer-dialog-title">Sign in or create an employer account</h2>
            <p className="muted">Use your work email to continue to job posting.</p>
            <label htmlFor="employer-dialog-email">Email address</label>
            <input id="employer-dialog-email" ref={emailRef} type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
            <p className="small muted">New to Awake India Jobs? <Link to="/employers/register" state={{ email: email.trim() }}>Create an employer account</Link></p>
          </div>
          <div className="employer-dialog-actions">
            <button className="btn" type="submit" disabled={!email.trim()}>Continue</button>
          </div>
        </form>
      )}
    </dialog>
  )
}

export function EmployerLayout() {
  const { user } = useAuth()
  const recruiter = user?.role === 'recruiter'
  const landing = useMatch('/employers')
  const dialogRef = useRef(null)
  const emailRef = useRef(null)

  function openPostJob() {
    dialogRef.current.showModal()
    emailRef.current?.focus()
  }

  return (
    <div className="employer-site">
      <a href="#main" className="skip">Skip to content</a>
      <header className="employer-header">
        <div className="employer-wrap employer-header-inner">
          <Link to="/" className="logo notranslate" translate="no">
            <img src="/logo.svg" alt="" width="34" height="38" />
            <span>Awake India Jobs<small className="logo-subtitle">For employers</small></span>
          </Link>
          <nav className="employer-nav" aria-label="Employer navigation">
            <ThemeToggle />
            <Link to="/job-seekers">For job seekers</Link>
            {landing && <Link to={recruiter ? '/recruiter/jobs' : '/employers/sign-in'}>{recruiter ? 'My jobs' : 'Sign in'}</Link>}
            {landing && <PostJobButton onOpen={openPostJob}>Post a job</PostJobButton>}
          </nav>
        </div>
      </header>
      <main id="main" className={landing ? undefined : 'employer-wrap employer-auth'}>
        <Outlet context={openPostJob} />
      </main>
      {landing && <PostJobDialog dialogRef={dialogRef} emailRef={emailRef} />}
      <footer className="employer-wrap employer-footer">
        <span>© {new Date().getFullYear()} Awake India Jobs</span>
        <nav aria-label="Footer">
          <Link to="/help">Help Center</Link>
          <Link to="/terms">Terms</Link>
          <Link to="/privacy">Privacy</Link>
        </nav>
      </footer>
    </div>
  )
}

export default function Employers() {
  const openPostJob = useOutletContext()
  return (
    <>
      <section className="employer-hero">
        <div className="employer-wrap employer-hero-inner">
          <div className="employer-pitch">
            <h1>Find the right people for your team.</h1>
            <p>Post your openings, review applicants by fit and manage interviews in one place.</p>
            <PostJobButton onOpen={openPostJob}>Post a job <span aria-hidden="true">→</span></PostJobButton>
          </div>
          <div className="employer-preview" aria-hidden="true">
            <div className="employer-board">
              <div className="employer-board-header">
                <img src="/logo.svg" alt="" width="30" height="34" />
                <strong>Hiring pipeline</strong>
              </div>
              <div className="employer-stages">
                <div className="employer-stage"><span className="employer-stage-marker" /><strong>Post a job</strong></div>
                <div className="employer-stage"><span className="employer-stage-marker" /><strong>Shortlist</strong></div>
                <div className="employer-stage"><span className="employer-stage-marker" /><strong>Interview</strong></div>
              </div>
            </div>
          </div>
        </div>
      </section>
      <section className="employer-wrap employer-features" aria-label="Hiring tools">
        <div><h2>Publish your opening</h2><p>Add the role, location, pay and requirements in a guided job form.</p></div>
        <div><h2>Shortlist applicants</h2><p>Compare applications and move promising candidates through your pipeline.</p></div>
        <div><h2>Manage interviews</h2><p>Schedule interviews and keep track of each candidate’s progress.</p></div>
      </section>
    </>
  )
}
