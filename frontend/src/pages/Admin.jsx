import {CompanyJobs, CompanyLogin, Config} from './AdminTools'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, toast, useFetch } from '../api'
import { Empty, ErrorBox, Pager, Skeleton, fmtDate } from '../components/ui'
import { STATUS, Thread, TicketRow } from './Help'

const TABS = ['Overview', 'Config', 'Support', 'Companies', 'Jobs', 'Job sources', 'Users', 'Payments', 'Audit log', 'Emails']

export default function Admin() {
  const [sp, setSp] = useSearchParams()
  const tab = TABS.includes(sp.get('tab')) ? sp.get('tab') : 'Overview'
  const setTab = (t) => setSp(t === 'Overview' ? {} : { tab: t })
  return (
    <>
      <div className="spread"><h1>Admin panel</h1><Link className="btn" to="/placements">Placement analytics & verification</Link></div>
      <div className="tabs" role="tablist">{TABS.map((t) => <button key={t} role="tab" className={tab === t ? 'on' : ''} onClick={() => setTab(t)}>{t}</button>)}</div>
      {tab === 'Overview' && <Overview />}{tab === 'Config' && <Config />}{tab === 'Support' && <Support />}{tab === 'Companies' && <Companies />}{tab === 'Jobs' && <JobsMod />}{tab === 'Job sources' && <JobSources />}{tab === 'Users' && <Users />}{tab === 'Payments' && <PaymentConfig />}{tab === 'Audit log' && <Audit />}{tab === 'Emails' && <Emails />}
    </>
  )
}

function Overview() {
  const { data, error, loading, reload } = useFetch('/admin/metrics')
  if (loading) return <Skeleton h={100} />
  if (error) return <ErrorBox error={error} retry={reload} />
  const sum = (o) => Object.values(o || {}).reduce((a, b) => a + b, 0)
  const cards = [['Users', sum(data.users)], ['New users (7d)', data.new_users_7d], ['Employer companies', Object.values(data.companies).reduce((a, b) => a + b, 0)], ['Live jobs', data.jobs.published || 0], ['Flagged jobs', data.flagged_jobs], ['Applications', data.applications], ['Applications (7d)', data.applications_7d], ['Emails queued', data.emails_queued], ['Support queries waiting', data.support_waiting ?? 0]]
  return (
    <>
      <div className="grid g3">{cards.map(([k, v]) => <div className="card" key={k}><div className="muted small">{k}</div><div className="stat">{v}</div></div>)}</div>
      <div className="grid g2" style={{ marginTop: 14 }}>
        <div className="card"><h3>Users by role</h3>{Object.entries(data.users).map(([k, v]) => <div key={k} className="spread"><span>{k}</span><strong>{v}</strong></div>)}</div>
        <div className="card"><h3>Jobs by status</h3>{Object.entries(data.jobs).map(([k, v]) => <div key={k} className="spread"><span>{k}</span><strong>{v}</strong></div>)}</div>
      </div>
    </>
  )
}

function Companies() {
  const [status, setStatus] = useState('')
  const { data, error, loading, reload } = useFetch('/admin/companies?status=' + status)
  async function review(id, approve) {
    const reason = approve ? '' : prompt('Reason for blocking (shown to the recruiter):') || ''
    try { await api(`/admin/companies/${id}/review`, { method: 'POST', body: { approve, reason } }); toast(approve ? 'Company unblocked' : 'Company blocked'); reload() } catch (e) { toast(e.message) }
  }
  return (
    <>
      <CompanyLogin reload={reload}/>
      <select style={{ width: 'auto', marginBottom: 12 }} value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status"><option value="">All employers</option><option value="approved">Active</option><option value="rejected">Blocked</option></select>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : !data?.length ? <Empty icon="✅" title="Nothing here">No companies with this status.</Empty> : data.map((c) => (
        <div className="card" key={c.id}><div className="spread"><div><h3>{c.name} <span className={`chip ${c.status === 'approved' ? 'ok' : c.status === 'rejected' ? 'bad' : 'warn'}`}>{c.status}</span></h3>
          <div className="small muted">{c.industry} · {c.location} · {c.website || 'no website'} · {c.jobs} jobs</div><div className="small">Owner: {c.owner.name} ({c.owner.email})</div></div>
          <div className="row nogrow">{c.status === 'rejected' && <button className="btn sm" onClick={() => review(c.id, true)}>Unblock</button>}{c.status !== 'rejected' && <button className="btn danger sm" onClick={() => review(c.id, false)}>Block</button>}</div></div><CompanyJobs company={c}/></div>))}
    </>
  )
}

function JobsMod() {
  const [flagged, setFlagged] = useState(true)
  const { data, error, loading, reload } = useFetch('/admin/jobs?flagged=' + flagged)
  async function mod(id, action) { try { await api(`/admin/jobs/${id}/moderate?action=${action}`, { method: 'POST' }); toast(action === 'remove' ? 'Job removed' : 'Job approved & published'); reload() } catch (e) { toast(e.message) } }
  return (
    <>
      <label style={{ display: 'flex', gap: 8, alignItems: 'center', fontWeight: 400 }}><input type="checkbox" style={{ width: 'auto' }} checked={flagged} onChange={(e) => setFlagged(e.target.checked)} /> Only show flagged (spam / fake) jobs</label>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : !data?.length ? <Empty icon="🛡️" title="No jobs to review">The spam filter has not flagged anything.</Empty> : data.map((j) => (
        <div className="card" key={j.id}><div className="spread"><div><h3><Link to={`/jobs/${j.id}`}>{j.title}</Link> <span className="chip">{j.status}</span>{j.flagged && <span className="chip bad">spam score {j.spam_score}</span>}</h3><div className="small muted">{j.company.name} · {j.location}</div></div>
          <div className="row nogrow">{j.status !== 'published' && <button className="btn sm" onClick={() => mod(j.id, 'approve')}>Approve</button>}<button className="btn danger sm" onClick={() => mod(j.id, 'remove')}>Remove</button></div></div>
          {j.spam_reasons?.length > 0 && <ul className="small">{j.spam_reasons.map((r) => <li key={r}>{r}</li>)}</ul>}</div>))}
    </>
  )
}

function Users() {
  const [q, setQ] = useState('')
  const [role, setRole] = useState('')
  const [page, setPage] = useState(1)
  const { data, error, loading, reload } = useFetch(`/admin/users?q=${encodeURIComponent(q)}&role=${role}&page=${page}`)
  async function toggle(u) { try { await api(`/admin/users/${u.id}/toggle`, { method: 'POST' }); reload() } catch (e) { toast(e.message) } }
  return (
    <>
      <div className="row"><input placeholder="Search name or email" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} aria-label="Search users" /><select value={role} onChange={(e) => { setRole(e.target.value); setPage(1) }} aria-label="Role"><option value="">All roles</option><option>candidate</option><option>recruiter</option><option>admin</option></select></div>
      <ErrorBox error={error} retry={reload} />
      <div className="card" style={{ overflowX: 'auto', marginTop: 12 }}>{loading ? <Skeleton n={3} h={30} /> : <table><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Joined</th><th>Status</th><th /></tr></thead><tbody>
        {data.items.map((u) => <tr key={u.id}><td>{u.name}</td><td>{u.email}</td><td>{u.role}</td><td>{fmtDate(u.created_at)}</td><td><span className={`chip ${u.is_active ? 'ok' : 'bad'}`}>{u.is_active ? 'active' : 'suspended'}</span></td><td>{u.role !== 'admin' && <button className="btn secondary sm" onClick={() => toggle(u)}>{u.is_active ? 'Suspend' : 'Activate'}</button>}</td></tr>)}</tbody></table>}</div>
      {data && <Pager page={data.page} pages={data.pages} onPage={setPage} />}
    </>
  )
}

function PaymentConfig() {
  const { data, error, loading, reload } = useFetch('/admin/payment-config')
  const [keyId, setKeyId] = useState(null)
  const [secret, setSecret] = useState('')
  const [hook, setHook] = useState('')
  const [busy, setBusy] = useState(false)
  async function save(body, msg) {
    setBusy(true)
    try { await api('/admin/payment-config', { method: 'PUT', body }); toast(msg); setKeyId(null); setSecret(''); setHook(''); reload() } catch (e) { toast(e.message) }
    setBusy(false)
  }
  function submit(e) {
    e.preventDefault()
    const body = {}
    if (keyId !== null) body.key_id = keyId
    if (secret) body.key_secret = secret
    if (hook) body.webhook_secret = hook
    if (!Object.keys(body).length) return toast('Nothing changed')
    save(body, 'Razorpay settings saved. They apply right away.')
  }
  const src = (s) => <span className="small muted"> · from {s}</span>
  if (loading) return <Skeleton h={100} />
  if (error) return <ErrorBox error={error} retry={reload} />
  return (
    <>
      <p className="muted" style={{ maxWidth: '75ch' }}>Razorpay API keys for paid features. Get them from Razorpay Dashboard → Account &amp; Settings → API Keys. Saved keys take effect immediately, no restart needed, and override anything in backend/.env.</p>
      <div className="card" style={{ marginBottom: 14 }}>
        <div className="spread"><h3 style={{ margin: 0 }}>Status</h3>
          <span className={`chip ${data.ready ? 'ok' : 'warn'}`}>{data.ready ? (data.live ? 'Live payments on' : 'Test keys on') : 'Keys not set'}</span></div>
        {!data.ready && <p className="small muted" style={{ marginBottom: 0 }}>Without both keys, users only see the practice payment (when dev mode is on) or no payment option.</p>}
        {data.ready && data.live && <p className="small" style={{ marginBottom: 0 }}>Live keys: real money will be charged.</p>}
      </div>
      <form className="card" onSubmit={submit}>
        <label htmlFor="rz-id">Key ID (public){src(data.key_id_source)}</label>
        <input id="rz-id" value={keyId ?? data.key_id} onChange={(e) => setKeyId(e.target.value)} placeholder="rzp_test_xxxxxxxxxxxx" autoComplete="off" spellCheck={false} />
        <label htmlFor="rz-secret" style={{ marginTop: 12 }}>Key Secret{src(data.key_secret_source)}</label>
        <input id="rz-secret" type="password" value={secret} onChange={(e) => setSecret(e.target.value)} placeholder={data.key_secret_set ? `Saved (${data.key_secret_hint}). Type a new one to replace it.` : 'Paste the key secret'} autoComplete="new-password" />
        <label htmlFor="rz-hook" style={{ marginTop: 12 }}>Webhook secret (optional){src(data.webhook_secret_source)}</label>
        <input id="rz-hook" type="password" value={hook} onChange={(e) => setHook(e.target.value)} placeholder={data.webhook_secret_set ? `Saved (${data.webhook_secret_hint}). Type a new one to replace it.` : 'Same secret you set on the Razorpay webhook'} autoComplete="new-password" />
        <p className="small muted">Webhook URL to add in Razorpay (event <code>payment.captured</code>): <code>{data.webhook_url}</code></p>
        <div className="row" style={{ gap: 10 }}>
          <button className="btn" disabled={busy}>{busy ? 'Saving…' : 'Save'}</button>
          <button type="button" className="btn ghost" disabled={busy} onClick={() => window.confirm('Remove the keys saved here? The .env values (if any) will be used instead.') && save({ key_id: '', key_secret: '', webhook_secret: '' }, 'Saved keys removed')}>Remove saved keys</button>
        </div>
      </form>
    </>
  )
}

function Audit() {
  const [page, setPage] = useState(1)
  const { data, error, loading, reload } = useFetch('/admin/audit-logs?page=' + page)
  return (
    <>
      <ErrorBox error={error} retry={reload} />
      <div className="card" style={{ overflowX: 'auto' }}>{loading ? <Skeleton n={3} h={30} /> : !data.items.length ? <p className="muted">No admin actions recorded yet.</p> : <table><thead><tr><th>When</th><th>Admin</th><th>Action</th><th>Entity</th><th>Details</th></tr></thead><tbody>
        {data.items.map((l) => <tr key={l.id}><td>{fmtDate(l.at)}</td><td>{l.actor}</td><td>{l.action}</td><td>{l.entity} #{l.entity_id}</td><td className="small muted">{JSON.stringify(l.meta)}</td></tr>)}</tbody></table>}</div>
      {data && <Pager page={page} pages={data.pages} onPage={setPage} />}
    </>
  )
}

function Emails() {
  const { data, loading, error, reload } = useFetch('/admin/emails')
  return (
    <>
      <p className="muted small">Every email the platform sends is logged here. Set SMTP_HOST in backend/.env to deliver them for real.</p>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton /> : data?.map((e) => <div className="card" key={e.id}><div className="spread"><strong>{e.subject}</strong><span className={`chip ${e.sent ? 'ok' : ''}`}>{e.sent ? 'sent' : 'logged'}</span></div><div className="small muted">To {e.to} · {fmtDate(e.at)}</div><div className="small">{e.body}</div></div>)}
    </>
  )
}

function Support() {
  const [sp, setSp] = useSearchParams()
  const [status, setStatus] = useState('open')
  const [q, setQ] = useState('')
  const sel = sp.get('ticket')
  const { data, error, loading, reload, previous } = useFetch(`/support/admin/tickets?status=${status}&q=${encodeURIComponent(q)}`)
  const list = data || previous
  const pick = (id) => setSp({ tab: 'Support', ticket: String(id) })
  const counts = list?.counts || {}
  return (
    <>
      <p className="muted small">Questions from students and users. The AI answers first; a query lands in <strong>Waiting for you</strong> when the AI could not solve it, the user asked for a person, or it is about payments, account changes, complaints or fees. Your reply reaches the user as a notification and an email.</p>
      <div className="row" style={{ marginBottom: 12 }}>
        <div className="opt-chips" role="tablist">{[['open', 'Waiting for you'], ['answered', 'Replied'], ['ai_answered', 'AI answered'], ['closed', 'Closed'], ['', 'All']].map(([k, t]) => (
          <button key={k} role="tab" aria-selected={status === k} className={`opt ${status === k ? 'on' : ''}`} onClick={() => setStatus(k)}>{t}{k && counts[k] !== undefined ? ` (${counts[k]})` : ''}</button>))}</div>
        <input placeholder="Search subject, name or email" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search queries" style={{ maxWidth: 280 }} />
      </div>
      <ErrorBox error={error} retry={reload} />
      <div className="support-admin">
        <div className="help-list">{loading && !list ? <Skeleton n={4} h={60} /> : !list?.items.length ? <Empty icon="🎉" title="Nothing here">{status === 'open' ? 'No query is waiting for a reply.' : 'No queries with this status.'}</Empty>
          : list.items.map((t) => <TicketRow key={t.id} t={t} admin active={String(t.id) === sel} onClick={() => pick(t.id)} />)}</div>
        <div className="card">{sel ? <Thread key={sel} id={sel} admin onChange={reload} /> : <p className="muted">Select a query to read it and reply. Status colours: {Object.values(STATUS).map(([l]) => l).join(', ')}.</p>}</div>
      </div>
    </>
  )
}


function JobSources() {
  const { data, loading, error, reload } = useFetch('/admin/job-sources')
  const [board, setBoard] = useState('')
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(null)
  const [co, setCo] = useState('')
  async function run(key, fn, done) {
    setBusy(key)
    try { const r = await fn(); if (done) toast(done(r)); reload() } catch (e) { toast(e.message) }
    setBusy(null)
  }
  const sum = (r) => r.error ? `Could not refresh: ${r.error}` : `${r.added} new, ${r.updated} updated, ${r.closed} closed`
  const add = (e) => {
    e.preventDefault()
    run('add', () => api('/admin/job-sources', { method: 'POST', body: { board, company_name: name } }), (r) => { setBoard(''); setName(''); return `${r.company_name}: ${sum(r.result)}` })
  }
  return (
    <>
      <p className="muted" style={{ maxWidth: '75ch' }}>Jobs from companies' own careers pages are copied here every {data?.every_hours ?? 6} hours. Candidates apply on the company's site. Jobs the company takes down close here at the next refresh.</p>
      <ErrorBox error={error} retry={reload} />
      <form className="card" onSubmit={add} style={{ marginBottom: 14 }}>
        <h2 style={{ marginTop: 0, fontSize: '1.1rem' }}>Add a company careers page</h2>
        <div className="row" style={{ alignItems: 'flex-end', gap: 10, flexWrap: 'wrap' }}>
          <div style={{ flex: '2 1 280px' }}><label htmlFor="js-board">Careers page link</label><input id="js-board" value={board} onChange={(e) => setBoard(e.target.value)} placeholder="https://jobs.lever.co/company" required /></div>
          <div style={{ flex: '1 1 180px' }}><label htmlFor="js-name">Company name</label><input id="js-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Paytm" /></div>
          <button className="btn" disabled={busy === 'add'}>{busy === 'add' ? 'Adding…' : 'Add and import'}</button>
        </div>
        <p className="small muted" style={{ marginBottom: 0 }}>Works with careers pages hosted on Greenhouse (boards.greenhouse.io/…), Lever (jobs.lever.co/…) and Ashby (jobs.ashbyhq.com/…).</p>
      </form>
      {data?.adzuna_ready && (
        <form className="card" style={{ marginBottom: 14 }} onSubmit={(e) => { e.preventDefault(); run('co', () => api('/admin/job-sources', { method: 'POST', body: { board: 'adzuna-company:' + co.trim() } }), (r) => { setCo(''); return r.result.error ? `${r.company_name}: ${r.result.error}` : r.result.added ? `${r.company_name}: ${r.result.added} jobs added` : `No open jobs found for ${r.company_name} right now. It will be checked again at every refresh.` }) }}>
          <h2 style={{ marginTop: 0, fontSize: '1.1rem' }}>Add a company by name</h2>
          <div className="row" style={{ alignItems: 'flex-end', gap: 10, flexWrap: 'wrap' }}>
            <div style={{ flex: '2 1 280px' }}><label htmlFor="js-co">Company name</label><input id="js-co" value={co} onChange={(e) => setCo(e.target.value)} placeholder="e.g. Infosys, TCS, Wipro, HDFC Bank" required minLength={2} /></div>
            <button className="btn" disabled={busy === 'co'}>{busy === 'co' ? 'Searching…' : 'Find and add jobs'}</button>
          </div>
          <p className="small muted" style={{ marginBottom: 0 }}>For companies whose careers site is not on Greenhouse, Lever or Ashby. Their jobs come through Adzuna; each refresh uses 1 to 2 Adzuna calls.</p>
        </form>)}
      {data && !data.adzuna_ready && <div className="info-banner" role="note">Adzuna feed is off: add a free key from developer.adzuna.com as ADZUNA_APP_ID and ADZUNA_APP_KEY in backend/.env to bring in sales, marketing, support, finance and other jobs from across India.</div>}
      <div className="row" style={{ justifyContent: 'space-between', alignItems: 'center', margin: '14px 0 8px' }}>
        <strong>{data ? `${data.imported_live} jobs live from ${data.items.filter((s) => s.active).length} sources` : ' '}</strong>
        <button className="btn secondary sm" style={{ flex: 'none' }} disabled={busy === 'all'} onClick={() => run('all', () => api('/admin/job-sources/run-all', { method: 'POST' }), (r) => `${r.added} new, ${r.updated} updated, ${r.closed} closed${r.errors ? `, ${r.errors} failed` : ''}`)}>{busy === 'all' ? 'Refreshing… (can take a minute)' : 'Refresh all now'}</button>
      </div>
      <div className="card" style={{ overflowX: 'auto' }}>{loading ? <Skeleton n={4} h={30} /> : !data?.items.length ? <Empty title="No careers pages yet">Add one above.</Empty> : <table><thead><tr><th>Company</th><th>From</th><th>Live jobs</th><th>Last refresh</th><th>Status</th><th /></tr></thead><tbody>
        {[...data.items].sort((a, b) => (a.kind === 'adzuna') - (b.kind === 'adzuna') || (a.company_name || '').localeCompare(b.company_name || '')).map((s) => {
          const noKey = s.kind === 'adzuna' && !data.adzuna_ready
          return (
          <tr key={s.id}>
            <td>{s.company_name || <span className="muted">Many companies</span>}{s.kind === 'adzuna' && <div className="small muted">{s.handle.replace(/-jobs$/, '').replace(/-/g, ' ')}</div>}</td>
            <td>{s.kind_label}<div className="small muted">{s.handle}</div></td>
            <td>{s.live_jobs}</td>
            <td>{s.last_run ? fmtDate(s.last_run) : <span className="muted">Not yet</span>}</td>
            <td>{!s.active ? <span className="chip">off</span> : noKey ? <span className="chip" title="Add the Adzuna key in backend/.env">needs key</span> : s.last_error ? <span className="chip bad" title={s.last_error}>error</span> : <span className="chip ok">on</span>}</td>
            <td style={{ whiteSpace: 'nowrap' }}>
              <button className="btn secondary sm" disabled={!!busy || !s.active || noKey} onClick={() => run(s.id, () => api(`/admin/job-sources/${s.id}/run`, { method: 'POST' }), (r) => `${s.company_name || s.kind_label}: ${sum(r.result)}`)}>{busy === s.id ? 'Refreshing…' : 'Refresh'}</button>{' '}
              <button className="btn ghost sm" disabled={!!busy} onClick={() => run('t' + s.id, () => api(`/admin/job-sources/${s.id}/toggle`, { method: 'POST' }), (r) => r.active ? 'Switched on. Jobs return at the next refresh.' : 'Switched off. Its jobs are hidden.')}>{s.active ? 'Switch off' : 'Switch on'}</button>{' '}
              <button className="btn ghost sm" disabled={!!busy} onClick={() => window.confirm(`Remove ${s.company_name || s.handle}? Its jobs will be closed.`) && run('d' + s.id, () => api(`/admin/job-sources/${s.id}`, { method: 'DELETE' }), () => 'Removed')}>Remove</button>
            </td>
          </tr>)
        })}
      </tbody></table>}</div>
    </>
  )
}
