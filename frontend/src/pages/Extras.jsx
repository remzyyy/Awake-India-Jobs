import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, getToken, toast, useAuth, useFetch } from '../api'
import { Empty, ErrorBox, Field, PasswordInput, Skeleton } from '../components/ui'
import { addPasskey, forgetDevicePasskey, passkeySupported } from '../passkey'

function Benchmark() {
  const [f, setF] = useState({ title: '', city: '', experience: '' })
  const [res, setRes] = useState(null)
  const [err, setErr] = useState('')
  async function go(e) {
    e.preventDefault(); setErr(''); setRes(null)
    try { setRes(await api(`/salaries/benchmark?title=${encodeURIComponent(f.title)}&city=${encodeURIComponent(f.city)}${f.experience !== '' ? '&experience=' + f.experience : ''}`)) } catch (x) { setErr(x.message) }
  }
  return (
    <div className="card">
      <h2>What should I be paid?</h2>
      <p className="muted small">Anonymous salary reports from people on Awake India Jobs, by role, city and experience.</p>
      <form className="row" onSubmit={go}>
        <input required minLength={2} aria-label="Job title" placeholder="Job title, e.g. Python Developer" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
        <input aria-label="City" placeholder="City (optional)" value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} />
        <input aria-label="Years of experience" type="number" min="0" max="50" placeholder="Years of experience" value={f.experience} onChange={(e) => setF({ ...f, experience: e.target.value })} />
        <button className="btn" style={{ flex: '0 0 auto' }}>Check pay</button>
      </form>
      {err && <div className="alert error" role="alert">{err}</div>}
      {res && (res.enough ? (
        <div style={{ marginTop: 14 }}>
          <div className="muted small">{res.role ? <>Matched role: <strong>{res.role}</strong> · </> : null}{res.experience} yr{res.experience === 1 ? '' : 's'} experience{res.experience_assumed ? ' (assumed, add yours for a better estimate)' : ''}{res.city ? ` · ${res.city}${res.city_known ? '' : ' (smaller city, estimated)'}` : ' · India average'}</div>
          <div className="stat">₹{res.median}L <span className="muted small">median per year · about ₹{res.monthly_gross?.toLocaleString('en-IN')} per month gross</span></div>
          <div className="salary-track" aria-hidden="true"><div style={{ left: (res.p25 / res.max) * 100 + '%', width: Math.max(3, ((res.p75 - res.p25) / res.max) * 100) + '%' }} /></div>
          <div className="spread small muted"><span>Typical range ₹{res.p25}–{res.p75}L</span><span>Low ₹{res.min}L · High ₹{res.max}L</span></div>
          {res.advertised_avg != null && <p className="small">Advertised jobs: about ₹{res.advertised_avg}L average across {res.advertised_jobs} job{res.advertised_jobs === 1 ? '' : 's'}.</p>}
          <p className="small muted">Confidence: <strong>{res.confidence}</strong>. {res.basis} Estimates are approximate. Actual pay depends on company, skills and negotiation.</p>
          <div className="split" style={{ marginTop: 10 }}>
            <div><h4 style={{ margin: '0 0 6px' }}>By experience</h4>
              {res.by_experience?.map((x) => <div className="spread small" key={x.years}><span>{x.years} yrs</span><strong>₹{x.median}L</strong></div>)}</div>
            <div><h4 style={{ margin: '0 0 6px' }}>By city (same experience)</h4>
              {res.by_city?.map((x) => <div className="spread small" key={x.city}><span>{x.city}</span><strong>₹{x.median}L</strong></div>)}</div>
          </div>
        </div>
      ) : <p className="muted" style={{ marginTop: 12 }}>We could not match “{f.title}” to a known role yet. Try a common title like Python Developer, Data Analyst, Sales Executive or Accountant. {res.advertised_avg != null && `Advertised jobs pay about ₹${res.advertised_avg}L on average.`}</p>)}
    </div>
  )
}

function ShareSalary() {
  const { user } = useAuth()
  const [f, setF] = useState({ title: '', city: '', experience_years: '', ctc_lpa: '' })
  if (user?.role !== 'candidate') return null
  async function send(e) {
    e.preventDefault()
    try { await api('/salaries/report', { method: 'POST', body: { ...f, experience_years: Number(f.experience_years || 0), ctc_lpa: Number(f.ctc_lpa) } }); toast('Thank you. Your report is anonymous.'); setF({ title: '', city: '', experience_years: '', ctc_lpa: '' }) } catch (x) { toast(x.message) }
  }
  return (
    <form className="card" onSubmit={send}>
      <h3>Share your salary (anonymous)</h3>
      <p className="muted small">Other people only see ranges across many reports, never who wrote them. It helps everyone negotiate better.</p>
      <div className="row">
        <input required aria-label="Your job title" placeholder="Your job title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} maxLength={80} />
        <input aria-label="City" placeholder="City" value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} maxLength={60} />
        <input aria-label="Experience (years)" type="number" min="0" step="0.5" placeholder="Years of experience" value={f.experience_years} onChange={(e) => setF({ ...f, experience_years: e.target.value })} />
        <input required aria-label="CTC in LPA" type="number" min="1" step="0.1" placeholder="CTC (LPA)" value={f.ctc_lpa} onChange={(e) => setF({ ...f, ctc_lpa: e.target.value })} />
        <button className="btn" style={{ flex: '0 0 auto' }}>Share</button>
      </div>
    </form>
  )
}

export function Salaries() {
  const [q, setQ] = useState('')
  const { data, error, loading, reload } = useFetch('/salaries?q=' + encodeURIComponent(q))
  const top = Math.max(1, ...(data || []).map((r) => r.max))
  return (
    <>
      <h1>Salary guide</h1>
      <Benchmark />
      <div style={{ height: 14 }} />
      <ShareSalary />
      <h2 style={{ marginTop: 22 }}>Advertised pay by job title</h2>
      <p className="muted">Pay ranges (₹ lakh per year) from jobs posted on Awake India Jobs. Every job here shows its salary.</p>
      <div className="searchbar"><input aria-label="Job title" placeholder="Search a job title, e.g. developer" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton n={4} h={70} /> : !data?.length ? <Empty icon="💰" title="No salary data">Try a different title.</Empty> : data.map((r) => (
        <div className="card" key={r.title}>
          <div className="spread"><div><h3><Link to={`/jobs?q=${encodeURIComponent(r.title)}`}>{r.title}</Link></h3><div className="muted small">{r.jobs} job{r.jobs === 1 ? '' : 's'} · {r.locations.join(', ')}</div></div>
            <div style={{ textAlign: 'right' }}><strong>₹{r.avg_min}–{r.avg_max} LPA</strong><div className="muted small">average range</div></div></div>
          <div className="salary-track" aria-hidden="true"><div style={{ left: (r.min / top) * 100 + '%', width: Math.max(2, ((r.max - r.min) / top) * 100) + '%' }} /></div>
          <div className="spread small muted"><span>Lowest ₹{r.min}</span><span>Highest ₹{r.max}</span></div>
        </div>))}
    </>
  )
}

function Toggle({ label, hint, checked, onChange }) {
  return (
    <label className="toggle-row">
      <span><strong>{label}</strong><span className="small muted" style={{ display: 'block' }}>{hint}</span></span>
      <input type="checkbox" role="switch" checked={checked} onChange={(e) => onChange(e.target.checked)} />
    </label>
  )
}

function Privacy() {
  const { data, error, loading, reload } = useFetch('/candidate/profile')
  const [company, setCompany] = useState('')
  const { signOut } = useAuth()
  const nav = useNavigate()
  if (loading) return <Skeleton n={2} />
  if (error) return <ErrorBox error={error} retry={reload} />
  const save = async (body, msg = 'Saved') => { try { await api('/candidate/profile', { method: 'PUT', body }); toast(msg); reload() } catch (e) { toast(e.message) } }
  async function exportData() {
    try {
      const res = await fetch('/api/candidate/export', { headers: { Authorization: 'Bearer ' + getToken() } })
      if (!res.ok) throw new Error('Could not export your data')
      const a = document.createElement('a'); a.href = URL.createObjectURL(await res.blob()); a.download = 'my-awake-data.json'; a.click()
    } catch (e) { toast(e.message) }
  }
  async function del() {
    if (!confirm('This permanently deletes your account, resumes, applications and messages. Continue?')) return
    try { await api('/candidate/me', { method: 'DELETE' }); await signOut({deleted:true}); nav('/') } catch (e) { toast(e.message) }
  }
  const add = () => { const c = company.trim(); if (c && !data.blocked_companies.includes(c)) save({ blocked_companies: [...data.blocked_companies, c] }, 'Company hidden from'); setCompany('') }
  return (
    <div className="card">
      <h3>Privacy dashboard</h3>
      <p className="muted small">You decide who sees your profile.</p>
      <Toggle label="Employers can find me" hint="Recruiters can see your profile in candidate search." checked={data.visible} onChange={(v) => save({ visible: v })} />
      <Toggle label="Show my photo to recruiters" hint="If off, recruiters see your initials." checked={!data.hide_photo} onChange={(v) => save({ hide_photo: !v })} />
      <Toggle label="Recruiters can message me first" hint="If off, only companies you applied to can message you." checked={data.allow_messages} onChange={(v) => save({ allow_messages: v })} />
      <h4 style={{ margin: '16px 0 4px' }}>Hide my profile from these companies</h4>
      <p className="small muted" style={{ margin: 0 }}>{data.current_employer ? `Your current employer (${data.current_employer}) is hidden automatically. ` : 'Add your current employer in Profile details to hide it automatically. '}Add others, such as a company you used to work for.</p>
      <div style={{ margin: '8px 0' }}>{data.blocked_companies.map((c) => <span className="chip info" key={c}>{c} <button type="button" className="chip-x" aria-label={`Show profile to ${c} again`} onClick={() => save({ blocked_companies: data.blocked_companies.filter((x) => x !== c) }, 'Removed')}>×</button></span>)}</div>
      <div className="row nogrow" style={{ flexWrap: 'nowrap' }}><input value={company} onChange={(e) => setCompany(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), add())} placeholder="Company name" aria-label="Company to hide from" maxLength={100} /><button type="button" className="btn secondary" onClick={add}>Hide</button></div>
      <h4 style={{ margin: '18px 0 6px' }}>Your data</h4>
      <div className="row nogrow"><button className="btn secondary" onClick={exportData}>Download my data (JSON)</button><button className="btn danger" onClick={del}>Delete my account and data</button></div>
    </div>
  )
}

function WhatsApp() {
  const { data, loading, reload } = useFetch('/candidate/profile')
  const { reload: reloadUser } = useAuth()
  const { data: meta } = useFetch('/meta')
  const [phone, setPhone] = useState(null)
  const [sim, setSim] = useState('')
  const [chat, setChat] = useState([])
  if (loading || !data) return null
  const ph = phone ?? data.phone ?? ''
  async function save(optIn) {
    try { await api('/candidate/profile', { method: 'PUT', body: { phone: ph, whatsapp_opt_in: optIn } }); toast(optIn ? 'WhatsApp updates are on' : 'WhatsApp updates are off'); reload(); reloadUser() } catch (e) { toast(e.message) }
  }
  async function send(e) {
    e.preventDefault()
    if (!sim.trim()) return
    const text = sim; setSim('')
    setChat((c) => [...c, { me: true, text }])
    try { const r = await api('/whatsapp/simulate', { method: 'POST', body: { text } }); setChat((c) => [...c, { text: r.reply }]) } catch (x) { setChat((c) => [...c, { text: x.message }]) }
  }
  return (
    <div className="card">
      <h3>💬 WhatsApp</h3>
      <p className="muted small">Get job alerts, status changes and interview reminders on WhatsApp, and apply by sending a message.</p>
      <div className="row nogrow" style={{ flexWrap: 'nowrap' }}><input value={ph} onChange={(e) => setPhone(e.target.value)} placeholder="10-digit mobile number" inputMode="tel" aria-label="Mobile number" maxLength={20} /><button className="btn secondary" onClick={() => save(data.whatsapp_opt_in)}>Save number</button></div>
      <Toggle label="Send me updates on WhatsApp" hint="Job alerts, interviews, application status, offers, joining reminders, feedback requests and private message alerts. Reply STOP any time." checked={data.whatsapp_opt_in} onChange={save} />
      <p className="small muted">Commands: <code>JOBS python pune</code>, <code>APPLY 12</code>, <code>STATUS</code>, <code>STOP</code>.{meta?.whatsapp_number ? ` Message us on +${meta.whatsapp_number}.` : ' Real WhatsApp delivery needs a WhatsApp Business account (set in backend/.env). Until then you can try the commands below.'}</p>
      {meta?.dev && (
        <div className="wa">
          <div className="wa-log" aria-live="polite">{chat.length === 0 && <div className="small muted">Try: JOBS python</div>}{chat.map((m, i) => <div key={i} className={`bubble ${m.me ? 'mine' : ''}`} style={{ whiteSpace: 'pre-wrap' }}>{m.text}</div>)}</div>
          <form onSubmit={send} className="row nogrow" style={{ flexWrap: 'nowrap', marginTop: 8 }}><input value={sim} onChange={(e) => setSim(e.target.value)} placeholder="Type a command (simulator)" aria-label="WhatsApp command" maxLength={300} /><button className="btn">Send</button></form>
        </div>)}
    </div>
  )
}

function Passkeys() {
  const list = useFetch('/auth/passkey/list')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  async function add() {
    setErr(''); setBusy(true)
    try { await addPasskey(); toast('Passkey added. Next time, log in with your fingerprint or face.'); list.reload() } catch (x) { if (!x.cancelled) setErr(x.message) }
    setBusy(false)
  }
  async function remove(p) {
    if (!window.confirm(`Remove passkey "${p.name}"? You can still log in with your password.`)) return
    try {
      await api(`/auth/passkey/${p.id}`, { method: 'DELETE' })
      if ((list.data || []).length <= 1) forgetDevicePasskey()
      toast('Passkey removed'); list.reload()
    } catch (x) { toast(x.message) }
  }
  const when = (s) => s ? new Date(s + 'Z').toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : 'never'
  return (
    <div className="card"><h3>Fingerprint / face login (passkeys)</h3>
      <p className="small muted">Log in with one touch, no password or OTP. Your fingerprint stays on your device; we only keep a public key. Your password login keeps working.</p>
      {!passkeySupported() ? <div className="alert warn small">This browser does not support passkeys. Use Chrome, Edge or Safari.</div> : (<>
        {list.loading ? <Skeleton /> : list.error ? <ErrorBox error={list.error} retry={list.reload} /> : list.data.length === 0
          ? <p className="small muted">No passkeys yet.</p>
          : <ul style={{ listStyle: 'none', padding: 0, margin: '8px 0' }}>{list.data.map((p) => (
              <li key={p.id} className="row" style={{ justifyContent: 'space-between', alignItems: 'center', padding: '8px 0', borderBottom: '1px solid var(--border)' }}>
                <div><strong>{p.name}</strong><div className="small muted">Added {when(p.created_at)} · Last used {when(p.last_used_at)}</div></div>
                <button type="button" className="btn secondary sm" onClick={() => remove(p)}>Remove</button>
              </li>))}</ul>}
        {err && <div className="alert error" role="alert">{err}</div>}
        <button type="button" className="btn" style={{ marginTop: 12 }} disabled={busy} onClick={add}>{busy ? 'Waiting for your device…' : 'Add passkey on this device'}</button>
      </>)}
    </div>
  )
}

export function Settings() {
  const { user, reload } = useAuth()
  const [name, setName] = useState(user.name)
  const [pw, setPw] = useState({ current_password: '', new_password: '' })
  const [err, setErr] = useState('')
  async function saveName(e) { e.preventDefault(); try { await api('/auth/me', { method: 'PUT', body: { name } }); await reload(); toast('Name updated') } catch (x) { toast(x.message) } }
  async function savePw(e) {
    e.preventDefault(); setErr('')
    try { await api('/auth/change-password', { method: 'POST', body: pw }); setPw({ current_password: '', new_password: '' }); toast('Password changed') } catch (x) { setErr(x.message) }
  }
  return (
    <div style={{ maxWidth: 680 }}>
      <h1>Settings</h1>
      <form className="card" onSubmit={saveName}><h3>Account</h3><div className="muted small">{user.email} · {user.role}</div>
        <Field label="Display name"><input value={name} onChange={(e) => setName(e.target.value)} maxLength={100} required /></Field><button className="btn" style={{ marginTop: 12 }}>Save name</button></form>
      <form className="card" onSubmit={savePw}><h3>Change password</h3>
        <Field label="Current password (leave empty if you signed up with a code)"><PasswordInput value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} autoComplete="current-password" /></Field>
        <Field label="New password" hint="At least 8 characters"><PasswordInput minLength={8} required value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} autoComplete="new-password" /></Field>
        {err && <div className="alert error" role="alert">{err}</div>}<button className="btn" style={{ marginTop: 12 }}>Update password</button></form>
      <Passkeys />
      {user.role === 'candidate' && <><Privacy /><WhatsApp /></>}
    </div>
  )
}
