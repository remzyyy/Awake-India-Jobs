import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { api, toast, useFetch } from '../api'
import { ErrorBox, Field, Skeleton } from '../components/ui'

const inr = (n) => '₹' + Number(n).toLocaleString('en-IN')
const budgetOf = (plan, days) => (days == null ? { amount: plan.daily * 7, label: `${inr(plan.daily * 7)} per week` } : { amount: plan.daily * days, label: `${inr(plan.daily * days)} total` })

/** Optional promotion step shown after a job is published. */
export function Sponsor() {
  const { id } = useParams()
  const nav = useNavigate()
  const job = useFetch('/recruiter/jobs/' + id)
  const { data, error, loading, reload } = useFetch('/recruiter/sponsor/plans')
  const [plan, setPlan] = useState('premium')
  const [days, setDays] = useState('')
  if (loading || job.loading) return <div className="wizard"><Skeleton h={160} n={2} /></div>
  if (error) return <ErrorBox error={error} retry={reload} />
  const chosen = data.plans.find((p) => p.id === plan)
  const d = days === '' ? null : Number(days)
  const b = budgetOf(chosen, d)
  return (
    <div className="wizard" style={{ maxWidth: 940 }}>
      <div className="alert ok" style={{ marginTop: 18 }}>✓ <strong>{job.data?.title}</strong> is live. You can promote it so more matching candidates see it first.</div>
      <h1 style={{ marginTop: 6 }}>Sponsor job</h1>
      <div className="spread"><h3 style={{ margin: 0 }}>Choose a plan</h3></div>
      <div className="plan-grid" role="radiogroup" aria-label="Plan">
        {data.plans.map((p) => (
          <button type="button" key={p.id} role="radio" aria-checked={plan === p.id} className={`plan ${plan === p.id ? 'on' : ''}`} onClick={() => setPlan(p.id)}>
            {p.id === 'premium' && <span className="tag-best">Best for hiring {job.data?.openings || 1} {job.data?.openings === 1 ? 'person' : 'people'}</span>}
            <div className="spread"><strong>{p.name}</strong><span aria-hidden="true">{plan === p.id ? '◉' : '○'}</span></div>
            <div style={{ fontSize: '1.4rem', fontWeight: 600, margin: '8px 0 0' }}>{inr(p.daily)}</div><div className="muted small">daily average</div>
            <ul>{p.features.map((x) => <li key={x}>{x}</li>)}</ul>
          </button>))}
      </div>
      <Field label="Plan duration"><select value={days} onChange={(e) => setDays(e.target.value)} style={{ maxWidth: 360 }}>{data.durations.map((x) => <option key={String(x.days)} value={x.days ?? ''}>{x.label}</option>)}</select></Field>
      <hr style={{ border: 0, borderTop: '1px solid var(--border)', margin: '22px 0' }} />
      <p><strong>Max budget:</strong> {b.label}</p>
      <p className="muted small">You can stop the sponsorship at any time from My jobs. Sponsored jobs always carry a “Sponsored” label. Companies that are slow to reply do not get top placement.</p>
      <div className="wiz-nav" style={{ justifyContent: 'flex-end', alignItems: 'center' }}>
        <button className="btn ghost" onClick={() => nav('/recruiter/jobs')}>No thanks</button>
        <button className="btn" onClick={() => nav(`/recruiter/jobs/${id}/billing`, { state: { plan, days: d } })}>Save and continue</button>
      </div>
    </div>
  )
}

const GSTIN = /^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]$/

export function Billing() {
  const { id } = useParams()
  const nav = useNavigate()
  const { state } = useLocation()
  const job = useFetch('/recruiter/jobs/' + id)
  const plans = useFetch('/recruiter/sponsor/plans')
  const saved = useFetch('/recruiter/billing')
  const [f, setF] = useState({ address1: '', address2: '', zip: '', city: '', state: '', not_registered: false, gstin: '', deduct_tds: false })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(null)
  useEffect(() => { if (saved.data) setF((x) => ({ ...x, ...saved.data })) }, [saved.data])
  if (!state?.plan) return <div className="wizard"><div className="alert warn">Choose a plan first. <Link to={`/recruiter/jobs/${id}/sponsor`}>Pick a plan</Link></div></div>
  if (plans.loading || job.loading) return <div className="wizard"><Skeleton n={3} /></div>
  const plan = plans.data.plans.find((p) => p.id === state.plan)
  const b = budgetOf(plan, state.days)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  async function submit(e) {
    e.preventDefault(); setErr('')
    const gstin = f.gstin.trim().toUpperCase()
    if (!f.not_registered && !GSTIN.test(gstin)) return setErr("Enter a valid 15-character GSTIN, or tick 'Not a registered person'")
    setBusy(true)
    try {
      await api('/recruiter/billing', { method: 'PUT', body: { ...f, gstin } })
      setDone(await api(`/recruiter/jobs/${id}/sponsor`, { method: 'POST', body: { plan: state.plan, days: state.days } }))
      toast('Sponsorship started')
    } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  if (done) {
    return (
      <div className="wizard"><div className="card" style={{ textAlign: 'center', padding: 36 }}>
        <div style={{ fontSize: '2.4rem' }} aria-hidden="true">🚀</div><h1 style={{ fontSize: '1.6rem' }}>Your job is sponsored</h1>
        <p><strong>{job.data?.title}</strong> · {done.plan} plan · {done.budget.label}</p>
        {done.slow_warning && <div className="alert warn" style={{ textAlign: 'left' }}>Your company is slow to reply to applicants, so this job will not get top placement until your reply rate improves.</div>}
        <p className="muted small">An invoice will be sent to your billing address. This is a demo: nothing was charged.</p>
        <Link className="btn" to="/recruiter/jobs">Go to My jobs</Link></div></div>
    )
  }
  return (
    <div className="wizard" style={{ maxWidth: 940 }}>
      <div className="layout-2" style={{ gridTemplateColumns: '1fr 280px', marginTop: 24 }}>
        <form onSubmit={submit}>
          <h1 style={{ marginTop: 0 }}>Billing and payment</h1>
          <p className="muted small">Prices do not include taxes, which will be added where appropriate. All fields marked with * are required.</p>
          <div className="spread small"><span>Country: <strong>India</strong></span><span>Currency: <strong>INR ₹ (Indian Rupee)</strong></span></div>
          <div className="row"><Field label="Billing address line 1 *"><input required value={f.address1} onChange={set('address1')} maxLength={200} autoComplete="address-line1" /></Field><Field label="Address line 2"><input value={f.address2} onChange={set('address2')} maxLength={200} autoComplete="address-line2" /></Field></div>
          <div className="row"><Field label="ZIP *"><input required inputMode="numeric" pattern="\d{6}" title="6-digit PIN code" value={f.zip} onChange={(e) => setF({ ...f, zip: e.target.value.replace(/\D/g, '').slice(0, 6) })} /></Field>
            <Field label="City *"><input required value={f.city} onChange={set('city')} maxLength={80} autoComplete="address-level2" /></Field>
            <Field label="State/Region *"><select required value={f.state} onChange={set('state')}><option value="">Select</option>{plans.data.states.map((s) => <option key={s}>{s}</option>)}</select></Field></div>
          <div className="row nogrow" style={{ margin: '14px 0' }}>
            <label className="check"><input type="checkbox" checked={f.not_registered} onChange={(e) => setF({ ...f, not_registered: e.target.checked, gstin: e.target.checked ? '' : f.gstin })} /> Not a registered person</label>
            <label className="check"><input type="checkbox" checked={f.deduct_tds} onChange={(e) => setF({ ...f, deduct_tds: e.target.checked })} /> Do you deduct TDS?</label></div>
          <Field label={f.not_registered ? 'GSTIN (not needed)' : 'GSTIN *'}><input value={f.gstin} onChange={(e) => setF({ ...f, gstin: e.target.value.toUpperCase().slice(0, 15) })} disabled={f.not_registered} placeholder="09ABCDE1234F1Z5" style={{ maxWidth: 320 }} /></Field>
          <h3 style={{ marginTop: 22 }}>Payment method</h3>
          <div className="card" style={{ background: 'var(--surface-2)', boxShadow: 'none' }}>
            <label className="check" style={{ border: 0, padding: 0 }}><input type="radio" checked readOnly /> Pay by invoice (demo)</label>
            <p className="small muted" style={{ margin: '8px 0 0' }}>{plans.data.note} In a live setup this step connects to a payment gateway such as Razorpay, which handles cards and UPI securely. We never ask for card numbers here.</p>
          </div>
          {err && <div className="alert error" role="alert">{err}</div>}
          <div className="row nogrow" style={{ marginTop: 20 }}><button type="button" className="btn secondary" onClick={() => nav(-1)}>Back</button><button className="btn" disabled={busy}>{busy ? 'Submitting…' : 'Submit'}</button></div>
        </form>
        <aside className="summary-box">
          <strong>{job.data?.title}</strong>
          <div className="small" style={{ margin: '10px 0' }}>⭐ {plan.name} Sponsored Job</div>
          <div className="small" style={{ margin: '6px 0' }}>📅 {state.days == null ? 'Runs continuously' : `Runs for ${state.days} days`}</div>
          <div className="small" style={{ margin: '6px 0' }}>💰 {inr(plan.daily)} daily average</div>
          <hr style={{ border: 0, borderTop: '1px solid var(--border)' }} />
          <div><strong>Max spend:</strong> {b.label}</div>
        </aside>
      </div>
    </div>
  )
}
