import { useEffect, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { api, useAuth } from '../api'
import { Field, PasswordInput } from '../components/ui'
import { loginWithPasskey, passkeySupported } from '../passkey'

const HOME = { candidate: '/recommended', recruiter: '/recruiter/candidates', admin: '/admin' }

export function Login({ employer = false, jobSeeker = false, postJob = false, initialEmail = '', inDialog = false }) {
  const { signIn, user } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const [params] = useSearchParams()
  const employerDestination = postJob || params.get('next') === 'post-job' ? '/recruiter/jobs/new' : HOME.recruiter
  const [mode, setMode] = useState('password')
  const [f, setF] = useState({ email: initialEmail, password: '', code: '' })
  const [sent, setSent] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  // always offer the passkey button when the browser supports it (the flag in localStorage can be lost)
  const pkReady = passkeySupported()
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const done = (s) => {
    if (s.otp_required) {
      setF(prev => ({...prev, email:s.email, code:'', password:''}))
      setSent(s)
      return
    }
    if (employer && s.user.role !== 'recruiter') {
      setErr('Use an employer account to post and manage jobs.')
      return
    }
    if (jobSeeker && s.user.role !== 'candidate') {
      setErr('Use your job seeker account to sign in here.')
      return
    }
    signIn(s)
    nav(employer ? employerDestination : loc.state?.from || HOME[s.user.role] || '/')
  }
  async function submit(e) {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      if (mode === 'password' && !sent) {
        const r = await api('/auth/login', { method: 'POST', body: { email: f.email, password: f.password } })
        done(r)
      } else if (!sent) setSent(await api('/auth/otp/request', { method: 'POST', body: { email: f.email } }))
      else done(await api('/auth/otp/verify', { method: 'POST', body: { email: f.email, code: f.code } }))
    } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  async function resend() {
    setBusy(true)
    setErr('')
    setF(prev => ({...prev, code:''}))
    try {
      const r = await api('/auth/otp/request', {method:'POST', body:{email:f.email}})
      setSent({...r, message:'A new code was sent to your email. Only the latest code works'})
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  async function passkey() {
    setErr(''); setBusy(true)
    try { done(await loginWithPasskey()) } catch (x) {
      if (x.notRegistered) setErr('This passkey is no longer registered. Log in with your password, then add it again in Settings.')
      else if (!x.cancelled) setErr(x.message)  // closing the fingerprint popup is not an error
    }
    setBusy(false)
  }
  if (employer && user?.role === 'recruiter') return <Navigate to={employerDestination} replace />

  return (
    <div className={inDialog || jobSeeker ? undefined : 'card'} style={inDialog || jobSeeker ? undefined : { maxWidth: 440, margin: '30px auto' }}>
      {inDialog ? <h2 id="employer-dialog-title">Sign in to post a job</h2> : <h1>{employer ? 'Employer sign in' : jobSeeker ? 'Sign in to your job seeker account' : 'Welcome back'}</h1>}
      {employer && <p className="muted">Sign in to your Awake India Jobs employer account.</p>}
      {!employer && !inDialog && <p>Hiring candidates? <Link to="/employers/sign-in">Recruiter login</Link></p>}
      {employer && !inDialog && !sent && ['localhost','127.0.0.1'].includes(window.location.hostname) &&
        <div className="card" style={{marginBottom:16}}>
          <strong>Recruiter demo</strong>
          <p className="small muted">For a fresh local setup, use the recruiter account listed in the README. For your own company, enter your registered email below.</p>
          <button type="button" className="btn secondary sm" disabled={busy} onClick={()=>{
            setMode('password'); setErr(''); setF({email:'recruiter@awake.in',password:'',code:''})
          }}>Use demo email</button>
        </div>}
      <div className="tabs" role="tablist"><button type="button" role="tab" className={mode === 'password' ? 'on' : ''} onClick={() => { setMode('password'); setSent(null) }}>Password</button><button type="button" role="tab" className={mode === 'otp' ? 'on' : ''} onClick={() => { setMode('otp'); setSent(null) }}>Email OTP</button></div>
      {loc.state?.notice && !sent && <div className="alert ok">{loc.state.notice}</div>}
      <form onSubmit={submit}>
        <Field label="Email"><input type="email" required readOnly={!!sent} value={f.email} onChange={set('email')} autoComplete="email" /></Field>
        {mode === 'password' && !sent && <Field label="Password"><PasswordInput required value={f.password} onChange={set('password')} autoComplete="current-password" autoFocus={inDialog || jobSeeker} /></Field>}
        {sent && (<><div className="alert ok">{sent.message}. Check <strong>{f.email}</strong>. The code expires in 10 minutes.</div><Field label="6-digit code"><input disabled={busy} inputMode="numeric" pattern="[0-9]{6}" maxLength={6} required value={f.code} onChange={set('code')} autoComplete="one-time-code" /></Field></>)}
        {err && <div className="alert error" role="alert">{err}</div>}
        <button className="btn" style={{ width: '100%', marginTop: 16 }} disabled={busy}>{busy ? 'Please wait…' : mode === 'otp' && !sent ? 'Send code' : sent ? 'Verify & log in' : 'Log in'}</button>
      </form>
      {sent && <div className="spread">
        <button type="button" className="btn ghost sm" disabled={busy} onClick={resend}>Resend code</button>
        <button type="button" className="btn ghost sm" disabled={busy} onClick={() => { setSent(null); setErr(''); setF({...f,code:''}) }}>Change email</button>
      </div>}
      {mode === 'password' && !sent && <p className="small" style={{ textAlign: 'right', margin: '10px 0 0' }}><Link to="/forgot-password" state={{ email: f.email }}>Forgot password?</Link></p>}
      {pkReady && !sent && (<>
        <div className="small muted" style={{ textAlign: 'center', margin: '16px 0 8px' }}>or</div>
        <button type="button" className="btn secondary" style={{ width: '100%' }} disabled={busy} onClick={passkey}>
          <span aria-hidden="true">🔐 </span>Login with fingerprint / face
        </button>
      </>)}
      <p className="small muted">New here? <Link to={employer ? '/employers/register' : jobSeeker ? '/job-seekers/register' : '/register'} state={employer || jobSeeker ? { email: f.email } : undefined}>{employer ? 'Create an employer account' : 'Create an account'}</Link></p>
    </div>
  )
}

const LINK_BTN = { background: 'none', border: 0, padding: 0, color: 'var(--primary)', cursor: 'pointer', font: 'inherit', textDecoration: 'underline' }

export function ForgotPassword() {
  const loc = useLocation()
  const [email, setEmail] = useState(loc.state?.email || '')
  const [sent, setSent] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  async function send(e) {
    e?.preventDefault(); setErr(''); setBusy(true)
    try { setSent(await api('/auth/password/forgot', { method: 'POST', body: { email } })) } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  return (
    <div className="card" style={{ maxWidth: 440, margin: '30px auto' }}>
      <h1>Forgot password</h1>
      {!sent ? (<>
        <p className="muted small">Enter the email you use to log in. We will email you a link to create a new password.</p>
        <form onSubmit={send}>
          <Field label="Email"><input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" /></Field>
          {err && <div className="alert error" role="alert">{err}</div>}
          <button className="btn" style={{ width: '100%', marginTop: 16 }} disabled={busy}>{busy ? 'Please wait…' : 'Send reset link'}</button>
        </form>
      </>) : (<>
        <div className="alert ok">{sent.message} (<strong>{email}</strong>). Open the email and click the link. It expires in 30 minutes.</div>
        {err && <div className="alert error" role="alert">{err}</div>}
        <p className="small muted">Didn't get it? Check your spam folder, or <button type="button" style={LINK_BTN} onClick={() => send()} disabled={busy}>send the link again</button> after a minute.</p>
      </>)}
      <p className="small muted"><Link to="/login">Back to log in</Link></p>
    </div>
  )
}

export function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const [check, setCheck] = useState({ loading: true })
  const [f, setF] = useState({ password: '', confirm: '' })
  const [done, setDone] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  useEffect(() => {
    if (!token) { setCheck({ error: 'This reset link is invalid or has expired. Please ask for a new one.' }); return }
    api('/auth/password/reset/check', { method: 'POST', body: { token } })
      .then((r) => setCheck({ email: r.email }))
      .catch((x) => setCheck({ error: x.message }))
  }, [token])
  async function submit(e) {
    e.preventDefault(); setErr('')
    if (f.password.length < 8) return setErr('Password must be at least 8 characters')
    if (f.password !== f.confirm) return setErr('Passwords do not match')
    setBusy(true)
    try { setDone((await api('/auth/password/reset', { method: 'POST', body: { token, new_password: f.password } })).message) } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  return (
    <div className="card" style={{ maxWidth: 440, margin: '30px auto' }}>
      <h1>Create new password</h1>
      {check.loading && <p className="muted">Checking your link…</p>}
      {check.error && (<>
        <div className="alert error" role="alert">{check.error}</div>
        <Link className="btn" style={{ width: '100%', marginTop: 16, textAlign: 'center' }} to="/forgot-password">Send a new link</Link>
      </>)}
      {check.email && !done && (
        <form onSubmit={submit}>
          <p className="muted small">For {check.email}. Use at least 8 characters.</p>
          <Field label="New password"><PasswordInput required minLength={8} value={f.password} onChange={set('password')} autoComplete="new-password" autoFocus /></Field>
          <Field label="Confirm password"><PasswordInput required minLength={8} value={f.confirm} onChange={set('confirm')} autoComplete="new-password" /></Field>
          {err && <div className="alert error" role="alert">{err}</div>}
          <button className="btn" style={{ width: '100%', marginTop: 16 }} disabled={busy}>{busy ? 'Please wait…' : 'Submit'}</button>
        </form>
      )}
      {done && (<>
        <div className="alert ok">{done}</div>
        <Link className="btn" style={{ width: '100%', marginTop: 16, textAlign: 'center' }} to="/login" replace>Go to login</Link>
      </>)}
    </div>
  )
}


const HEARD = ['Search engine (Google, Bing)', 'Friend or colleague', 'Social media', 'Advertisement', 'Event or college', 'Other']

export function Register({ employer = false, jobSeeker = false }) {
  const { signIn } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const [sp] = useSearchParams()
  const [role, setRole] = useState(employer || (!jobSeeker && sp.get('role') === 'recruiter') ? 'recruiter' : 'candidate')
  const [f, setF] = useState({ first: '', last: '', email: employer || jobSeeker ? loc.state?.email || '' : '', password: '', company: sp.get('company') || '', heard: '', phone: '', consent: true })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState(null) // reply from /auth/register/code: the form now asks for the emailed code
  const [code, setCode] = useState('')
  const [wait, setWait] = useState(0)
  useEffect(() => { if (wait > 0) { const t = setTimeout(() => setWait(wait - 1), 1000); return () => clearTimeout(t) } }, [wait])
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  async function sendCode() {
    setErr(''); setBusy(true)
    try { setSent(await api('/auth/register/code', { method: 'POST', body: { email: f.email } })); setCode(''); setWait(30) } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  async function submit(e) {
    e.preventDefault(); setErr('')
    const digits = f.phone.replace(/\D/g, '').slice(-10)
    if (role === 'recruiter' && digits.length !== 10) return setErr('Enter a valid 10-digit phone number')
    if (!sent) return sendCode()
    setBusy(true)
    try {
      const body = { name: `${f.first} ${f.last}`.trim(), email: f.email, password: f.password, role, code: code.trim() }
      if (role === 'recruiter') Object.assign(body, { company_name: f.company, heard_from: f.heard || undefined, phone: digits, marketing_consent: f.consent })
      const s = await api('/auth/register', { method: 'POST', body })
      signIn(s); nav(s.user.role === 'recruiter' ? '/recruiter/jobs/new' : '/profile')
    } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  const emp = role === 'recruiter'
  if (sent) return (
    <div className={jobSeeker ? undefined : 'card'} style={jobSeeker ? undefined : { maxWidth: 460, margin: '30px auto' }}>
      <h1>Verify your email</h1>
      <p className="muted">{sent.message}. Enter it below to finish creating your account. Check your spam folder if you don't see it.</p>
      {sent.dev_code && <div className="alert ok small">Test mode: your code is <strong>{sent.dev_code}</strong></div>}
      <form onSubmit={submit}>
        <Field label="6-digit code"><input disabled={busy} inputMode="numeric" pattern="[0-9]{6}" maxLength={6} required autoFocus value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} autoComplete="one-time-code" style={{ letterSpacing: 6, fontSize: 20, textAlign: 'center' }} /></Field>
        {err && <div className="alert error" role="alert">{err}</div>}
        <button className="btn" style={{ width: '100%', marginTop: 16 }} disabled={busy || code.length !== 6}>{busy ? 'Verifying…' : 'Verify & create account'}</button>
      </form>
      <p className="small muted" style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginTop: 14 }}>
        <button type="button" className="btn ghost sm" onClick={() => { setSent(null); setErr('') }}>← Change email</button>
        <button type="button" className="btn ghost sm" disabled={busy || wait > 0} onClick={sendCode}>{wait > 0 ? `Resend code in ${wait}s` : 'Resend code'}</button>
      </p>
    </div>
  )
  return (
    <div className={jobSeeker ? undefined : 'card'} style={jobSeeker ? undefined : { maxWidth: emp ? 560 : 460, margin: '30px auto' }}>
      <h1>{emp ? 'Create an employer account' : 'Create your account'}</h1>
      {!employer && !jobSeeker && <button type="button" className="btn ghost sm" style={{ paddingLeft: 0 }} onClick={() => setRole(emp ? 'candidate' : 'recruiter')}>{emp ? "I'm looking for a job →" : "I'm hiring →"}</button>}
      <form onSubmit={submit}>
        {emp && <Field label="Company name *"><input required value={f.company} onChange={set('company')} maxLength={150} autoComplete="organization" aria-invalid={!f.company && !!err} /></Field>}
        <div className="row">
          <Field label="First name *"><input required value={f.first} onChange={set('first')} maxLength={50} autoComplete="given-name" /></Field>
          <Field label="Last name *"><input required value={f.last} onChange={set('last')} maxLength={50} autoComplete="family-name" /></Field>
        </div>
        <Field label="Email *"><input type="email" required value={f.email} onChange={set('email')} autoComplete="email" /></Field>
        <Field label="Password *" hint="At least 8 characters"><PasswordInput required minLength={8} value={f.password} onChange={set('password')} autoComplete="new-password" /></Field>
        {emp && (
          <>
            <Field label="How did you hear about us?"><select value={f.heard} onChange={set('heard')}><option value="">Select an option</option>{HEARD.map((h) => <option key={h}>{h}</option>)}</select></Field>
            <Field label="Phone number *" hint="For account communication. Not visible to job seekers.">
              <div className="phone"><span aria-hidden="true">🇮🇳 +91</span><input required inputMode="tel" value={f.phone} onChange={set('phone')} maxLength={14} placeholder="98765 43210" aria-label="Phone number" /></div>
            </Field>
            <label className="check" style={{ marginTop: 12, alignItems: 'flex-start', borderRadius: 12 }}><input type="checkbox" checked={f.consent} onChange={(e) => setF({ ...f, consent: e.target.checked })} /> <span className="small">I agree to receive product updates and tips by phone and message. This is optional and not required to use Awake India Jobs.</span></label>
          </>)}
        {err && <div className="alert error" role="alert">{err}</div>}
        <button className="btn" style={{ width: '100%', marginTop: 16 }} disabled={busy}>{busy ? 'Sending code…' : emp ? 'Continue: verify email' : 'Sign up'}</button>
      </form>
      {emp && <p className="small muted">Your jobs go live the moment you publish them. To manage a company that is already listed, register with your company email address.</p>}
      <p className="small muted">Already registered? <Link to={employer ? '/employers/sign-in?next=post-job' : jobSeeker ? '/job-seekers/sign-in' : '/login'} state={jobSeeker ? { email: f.email } : undefined}>Log in</Link></p>
    </div>
  )
}
