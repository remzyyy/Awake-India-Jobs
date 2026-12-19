import { useState } from 'react'
import { api, toast } from '../api'

/** Connect GitHub to prove skills. Ownership is proven by putting a one-time code in your GitHub bio. */
export default function GithubVerify({ github, onChange }) {
  const [code, setCode] = useState('')
  const [user, setUser] = useState(github?.username || '')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  async function start() { setErr(''); try { setCode((await api('/candidate/github/start', { method: 'POST' })).code) } catch (e) { setErr(e.message) } }
  async function verify() {
    setBusy(true); setErr('')
    try { await api('/candidate/github/verify', { method: 'POST', body: { username: user.trim() } }); toast('GitHub verified'); onChange() } catch (e) { setErr(e.message) }
    setBusy(false)
  }
  async function disconnect() { try { await api('/candidate/github', { method: 'DELETE' }); setCode(''); onChange() } catch (e) { toast(e.message) } }
  if (github?.verified) {
    return (
      <div className="card" style={{ background: 'var(--surface-2)', boxShadow: 'none' }}>
        <div className="spread"><h3 style={{ margin: 0 }}><span className="verified">✓ Verified skills</span> github.com/{github.username}</h3><button className="btn ghost sm" onClick={disconnect}>Disconnect</button></div>
        <div className="row nogrow" style={{ margin: '10px 0' }}><div className="stat" style={{ fontSize: '1.6rem' }}>{Math.round(github.score)}<span className="muted small">/100 project score</span></div></div>
        {github.breakdown && Object.entries(github.breakdown).map(([k, v]) => <div className="small spread" key={k}><span>{k}</span><span className="muted">{v}</span></div>)}
        <p className="small muted">Score from public repo signals: activity, documentation, size, stars, variety. It is not a code review.</p>
        <div>{github.verified_skills.map((s) => <span className="chip ok" key={s}>{s} ✓</span>)}</div>
        <button className="btn secondary sm" style={{ marginTop: 8 }} onClick={() => { start(); }}>Refresh score</button>
        {code && <p className="small">Add <code>{code}</code> to your GitHub bio again, enter your username, press Verify.</p>}
        {code && <div className="row nogrow"><input value={user} onChange={(e) => setUser(e.target.value)} aria-label="GitHub username" /><button className="btn" onClick={verify} disabled={busy}>Verify</button></div>}
        {err && <div className="alert error">{err}</div>}
      </div>
    )
  }
  return (
    <div className="card" style={{ background: 'var(--surface-2)', boxShadow: 'none' }}>
      <h3 style={{ marginTop: 0 }}>Verified skills (GitHub)</h3>
      <p className="small muted">Recruiters trust projects more than resume claims. Connect GitHub and get a “Verified skills” badge and a project score.</p>
      {!code ? <button className="btn secondary" onClick={start}>1. Get my code</button> : (
        <>
          <ol className="small" style={{ paddingLeft: 18 }}>
            <li>Copy this code: <code className="code">{code}</code></li>
            <li>Paste it in your GitHub bio at <a href="https://github.com/settings/profile" target="_blank" rel="noopener noreferrer">github.com/settings/profile</a> and save (you can remove it afterwards).</li>
            <li>Enter your GitHub username and press Verify.</li>
          </ol>
          <div className="row nogrow" style={{ flexWrap: 'nowrap' }}><input value={user} onChange={(e) => setUser(e.target.value)} placeholder="GitHub username" aria-label="GitHub username" maxLength={39} /><button className="btn" onClick={verify} disabled={busy || !user.trim()}>{busy ? 'Checking…' : 'Verify'}</button></div>
        </>)}
      {err && <div className="alert error" role="alert">{err}</div>}
    </div>
  )
}
